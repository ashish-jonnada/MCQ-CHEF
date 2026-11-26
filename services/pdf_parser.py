import os
import shutil
import subprocess
import tempfile
import pymupdf


MIN_TEXT_CHARS_PER_PAGE = 20


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def _ocr_page(page: pymupdf.Page) -> str:
    """Render a PyMuPDF page to PNG and extract text via Tesseract CLI."""
    pix = page.get_pixmap(dpi=250)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        pix.save(tmp_path)
        result = subprocess.run(
            ["tesseract", tmp_path, "stdout", "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return ""
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _order_blocks_for_layout(blocks: list, page_width: float) -> tuple[list[str], str]:
    """
    Order PyMuPDF text blocks respecting single-column and two-column layouts.
    Each block is (x0, y0, x1, y1, text, block_no, block_type).
    """
    text_blocks = [
        b for b in blocks
        if len(b) >= 7 and b[6] == 0 and b[4] and b[4].strip()
    ]
    if not text_blocks:
        return [], "empty"

    mid = page_width / 2.0
    margin = 18.0

    # Identify full-width blocks (e.g. titles, section headers spanning across center)
    def is_full_width(b):
        x0, _, x1, _ = b[0], b[1], b[2], b[3]
        return (x1 - x0) > (page_width * 0.55) and x0 < (mid - margin) and x1 > (mid + margin)

    # Sort all blocks top-to-bottom first
    text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))

    # Segment into vertical bands separated by full-width blocks
    bands = []
    current_band = []
    for b in text_blocks:
        if is_full_width(b):
            if current_band:
                bands.append(("band", current_band))
                current_band = []
            bands.append(("full", [b]))
        else:
            current_band.append(b)
    if current_band:
        bands.append(("band", current_band))

    ordered_texts = []
    detected_two_col = False

    for kind, group in bands:
        if kind == "full":
            ordered_texts.append(group[0][4].strip())
            continue

        left = [b for b in group if ((b[0] + b[2]) / 2.0) < mid and b[2] <= (mid + 30.0)]
        right = [b for b in group if b not in left and b[0] >= (mid - 30.0)]
        other = [b for b in group if b not in left and b not in right]

        # Treat as two-column only if both left and right sides have meaningful blocks
        if len(left) >= 2 and len(right) >= 2:
            detected_two_col = True
            left.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
            right.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in left:
                ordered_texts.append(b[4].strip())
            for b in right:
                ordered_texts.append(b[4].strip())
            if other:
                other.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
                for b in other:
                    ordered_texts.append(b[4].strip())
        else:
            group.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in group:
                ordered_texts.append(b[4].strip())

    layout = "two-column" if detected_two_col else "single"
    return ordered_texts, layout


def extract_pdf_pages(pdf_path: str) -> dict:
    """
    Extract ordered text per page from a PDF file.
    Falls back to Tesseract OCR for scanned pages if installed.
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    tesseract_ok = is_tesseract_available()
    pages = []
    scanned_pages = 0
    ocr_unavailable_pages = 0

    with pymupdf.open(pdf_path) as doc:
        page_count = len(doc)
        for idx, page in enumerate(doc, start=1):
            blocks = page.get_text("blocks")
            ordered_blocks, layout = _order_blocks_for_layout(blocks, page.rect.width)
            page_text = "\n".join(ordered_blocks).strip()

            is_scanned = False
            if len(page_text) < MIN_TEXT_CHARS_PER_PAGE and len(page.get_images(full=False)) > 0:
                is_scanned = True
                scanned_pages += 1
                if tesseract_ok:
                    ocr_text = _ocr_page(page)
                    if ocr_text:
                        page_text = ocr_text
                        layout = "ocr"
                else:
                    ocr_unavailable_pages += 1

            pages.append(
                {
                    "page_number": idx,
                    "text": page_text,
                    "layout": layout,
                    "is_scanned": is_scanned,
                }
            )

    ocr_required = ocr_unavailable_pages > 0 and all(len(p["text"]) < MIN_TEXT_CHARS_PER_PAGE for p in pages)
    return {
        "page_count": page_count,
        "pages": pages,
        "scanned_pages": scanned_pages,
        "ocr_required": ocr_required,
        "tesseract_available": tesseract_ok,
    }
