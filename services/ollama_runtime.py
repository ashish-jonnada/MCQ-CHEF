import json
import os
import shutil
import subprocess
import threading
import urllib.error
import urllib.request

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
PREFERRED_MODEL = "gemma3:4b"
ALTERNATIVE_MODEL = "qwen3.5:9b"
MODEL_INFERENCE_DEFAULTS = {
    "qwen3.5:9b": {"think": False, "temperature": 0.2, "num_predict": 160},
    "gemma3:4b": {"temperature": 0.2, "num_predict": 160, "num_ctx": 1024},
}
_MODEL_LOCK = threading.Lock()


def get_configured_model(override: str | None = None) -> str:
    """Return explicit model override, MCQ_CHEF_OLLAMA_MODEL env var, or preferred quality candidate."""
    chosen = (override or os.environ.get("MCQ_CHEF_OLLAMA_MODEL") or PREFERRED_MODEL).strip()
    return chosen or PREFERRED_MODEL


def get_model_options(model: str) -> dict:
    """Return model-specific inference defaults without mutating global config."""
    return dict(MODEL_INFERENCE_DEFAULTS.get(model, {"temperature": 0.2, "num_predict": 160}))


def get_system_memory() -> dict:
    """Read MemTotal, MemAvailable, SwapTotal, SwapFree (in MiB) from /proc/meminfo."""
    info = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    info[parts[0].rstrip(":")] = int(parts[1]) // 1024
    except OSError:
        return {"mem_total_mb": 0, "mem_available_mb": 0, "swap_total_mb": 0, "swap_free_mb": 0}
    return {
        "mem_total_mb": info.get("MemTotal", 0),
        "mem_available_mb": info.get("MemAvailable", 0),
        "swap_total_mb": info.get("SwapTotal", 0),
        "swap_free_mb": info.get("SwapFree", 0),
    }


def get_gpu_memory() -> dict | None:
    """Query NVIDIA GPU VRAM (in MiB) via nvidia-smi if available."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return None
        parts = [p.strip() for p in res.stdout.strip().splitlines()[0].split(",")]
        return {
            "name": parts[0],
            "vram_total_mb": int(parts[1]),
            "vram_used_mb": int(parts[2]),
            "vram_free_mb": int(parts[3]),
        }
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def check_resource_guard(
    min_ram_mb: int = 1536,
    min_vram_mb: int = 512,
    min_swap_free_mb: int = 256,
) -> dict:
    """Verify sufficient RAM, free swap, and GPU VRAM before model load or inference."""
    ram = get_system_memory()
    gpu = get_gpu_memory()
    if ram["mem_available_mb"] < min_ram_mb:
        return {
            "ok": False,
            "reason": f"Insufficient available RAM: {ram['mem_available_mb']} MiB < {min_ram_mb} MiB",
            "ram": ram,
            "gpu": gpu,
        }
    if ram["swap_total_mb"] > 0 and ram["swap_free_mb"] < min_swap_free_mb:
        return {
            "ok": False,
            "reason": f"High swap pressure: {ram['swap_free_mb']} MiB free < {min_swap_free_mb} MiB",
            "ram": ram,
            "gpu": gpu,
        }
    if gpu is not None and gpu["vram_free_mb"] < min_vram_mb:
        return {
            "ok": False,
            "reason": f"Insufficient free VRAM: {gpu['vram_free_mb']} MiB < {min_vram_mb} MiB",
            "ram": ram,
            "gpu": gpu,
        }
    return {"ok": True, "reason": "", "ram": ram, "gpu": gpu}


def _ollama_request(path: str, payload: dict | None = None, timeout: float = 5.0) -> dict:
    """Perform a local HTTP request to Ollama without external network calls."""
    url = f"{OLLAMA_BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def is_ollama_available(timeout: float = 2.0) -> bool:
    try:
        _ollama_request("/api/tags", timeout=timeout)
        return True
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return False


def list_installed_models(timeout: float = 3.0) -> list[dict]:
    return _ollama_request("/api/tags", timeout=timeout).get("models", [])


def list_loaded_models(timeout: float = 3.0) -> list[dict]:
    return _ollama_request("/api/ps", timeout=timeout).get("models", [])


def unload_other_models(target_model: str, timeout: float = 5.0) -> list[str]:
    """Unload any loaded model other than target_model to enforce single-model execution."""
    unloaded = []
    for m in list_loaded_models(timeout=timeout):
        name = m.get("name") or m.get("model") or ""
        if name and name != target_model:
            try:
                _ollama_request("/api/generate", {"model": name, "keep_alive": 0}, timeout=timeout)
                unloaded.append(name)
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
    return unloaded


def health_check(
    model: str | None = None,
    min_ram_mb: int = 1536,
    min_vram_mb: int = 512,
    min_swap_free_mb: int = 256,
) -> dict:
    """Verify Ollama API reachability, model installation (never downloads), and memory guard."""
    target = get_configured_model(model)
    res_guard = check_resource_guard(min_ram_mb=min_ram_mb, min_vram_mb=min_vram_mb, min_swap_free_mb=min_swap_free_mb)
    if not res_guard["ok"]:
        return {"ok": False, "model": target, "reason": res_guard["reason"], "installed_models": [], "resources": res_guard}

    try:
        installed = list_installed_models(timeout=3.0)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "model": target, "reason": f"Ollama API unreachable: {exc}", "installed_models": [], "resources": res_guard}

    names = [m.get("name", "") for m in installed]
    if target not in names:
        return {"ok": False, "model": target, "reason": f"Model '{target}' is not installed.", "installed_models": names, "resources": res_guard}

    return {"ok": True, "model": target, "reason": "", "installed_models": names, "resources": res_guard}


def generate_single(
    model: str | None,
    prompt: str,
    options: dict | None = None,
    timeout: float = 60.0,
) -> dict:
    """Execute one sequential inference request under _MODEL_LOCK with pre/post-load resource guards."""
    target = get_configured_model(model)
    with _MODEL_LOCK:
        # 1. Check resources & model installation before loading
        hc = health_check(model=target)
        if not hc["ok"]:
            return {"ok": False, "resource_paused": not hc["resources"]["ok"], "error": hc["reason"], "health": hc}

        unload_other_models(target)

        # 2. Load model if not already loaded, then check resources immediately post-load
        loaded_names = {m.get("name") or m.get("model") or "" for m in list_loaded_models()}
        if target not in loaded_names:
            try:
                _ollama_request("/api/generate", {"model": target, "keep_alive": "5m"}, timeout=timeout)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                return {"ok": False, "resource_paused": False, "error": f"Ollama load error: {exc}", "health": hc}
            post_load_guard = check_resource_guard()
            if not post_load_guard["ok"]:
                return {"ok": False, "resource_paused": True, "error": post_load_guard["reason"], "health": hc}

        # 3. Re-check resources immediately before inference
        pre_inf_guard = check_resource_guard()
        if not pre_inf_guard["ok"]:
            return {"ok": False, "resource_paused": True, "error": pre_inf_guard["reason"], "health": hc}

        merged_opts = get_model_options(target)
        if options:
            merged_opts.update(options)
        think_flag = merged_opts.pop("think", None)

        payload = {"model": target, "prompt": prompt, "stream": False, "options": merged_opts}
        if think_flag is not None:
            payload["think"] = think_flag

        try:
            resp = _ollama_request("/api/generate", payload=payload, timeout=timeout)
            return {"ok": True, "response": resp, "health": hc}
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            return {"ok": False, "resource_paused": False, "error": f"Ollama runtime error: {exc}", "health": hc}
