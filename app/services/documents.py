"""Text extraction from uploaded files.

  .txt            -> decoded directly
  .pdf            -> native text layer (pypdf); scanned PDFs are flagged for review
  .docx           -> paragraphs (python-docx)
  .jpg/.jpeg/.png -> OCR with Tesseract (pytesseract). If Tesseract is not
                     installed the document is kept with confidence 0, which
                     sends the request to a specialist instead of failing.
"""
import io
import secrets
from pathlib import Path

LOW_OCR = 0.75


def _doc(name: str, ftype: str, size: int, method: str, conf: float, pages: int, text: str) -> dict:
    return {
        "id": f"d{secrets.token_hex(4)}", "fileName": name, "fileType": ftype or "application/octet-stream",
        "sizeKb": max(1, round(size / 1024)), "method": method, "ocrConfidence": round(conf, 2),
        "pages": pages, "extractedText": text,
    }


def _ocr_image(data: bytes) -> tuple[str, float]:
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        try:
            lang = "eng+rus+kaz"
            d = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
        except pytesseract.TesseractError:  # some language pack missing
            d = pytesseract.image_to_data(img, lang="eng", output_type=pytesseract.Output.DICT)
        words = [(w, float(c)) for w, c in zip(d["text"], d["conf"]) if w.strip() and float(c) >= 0]
        if not words:
            return "", 0.0
        text = " ".join(w for w, _ in words)
        return text, sum(c for _, c in words) / len(words) / 100
    except Exception as e:
        return f"[OCR unavailable: {type(e).__name__}. Install Tesseract and pytesseract.]", 0.0


def extract(name: str, ftype: str, data: bytes) -> dict:
    ext = Path(name).suffix.lower()
    size = len(data)
    if ext == ".txt":
        return _doc(name, ftype, size, "native", 1.0, 1, data.decode("utf-8", errors="replace")[:20000])
    if ext == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((p.extract_text() or "") for p in reader.pages).strip()
            if text:
                return _doc(name, ftype, size, "native", 1.0, len(reader.pages), text[:20000])
            return _doc(name, ftype, size, "ocr", 0.0, len(reader.pages), "[scanned PDF: no text layer, OCR needed]")
        except Exception:
            return _doc(name, ftype, size, "ocr", 0.0, 1, "[could not read this PDF]")
    if ext == ".docx":
        try:
            from docx import Document

            doc = Document(io.BytesIO(data))
            text = "\n".join(p.text for p in doc.paragraphs).strip()
            return _doc(name, ftype, size, "native", 1.0, 1, text[:20000])
        except Exception:
            return _doc(name, ftype, size, "native", 0.0, 1, "[could not read this DOCX]")
    # images
    text, conf = _ocr_image(data)
    return _doc(name, ftype, size, "ocr", conf, 1, text[:20000])
