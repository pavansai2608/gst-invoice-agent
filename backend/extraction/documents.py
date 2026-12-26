"""Check an uploaded file and get its text (from the PDF text layer, or OCR)."""

import io
from dataclasses import dataclass

import pypdfium2
import pytesseract
from PIL import Image, UnidentifiedImageError

# A page with less text than this is treated as a scan.
MIN_TEXT_LAYER_CHARS = 40
MAX_IMAGE_PIXELS = 40_000_000
_MAGIC = {
    b"%PDF-": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


class DocumentError(ValueError):
    """The file cannot be accepted. The message is safe to show to the caller."""


@dataclass(frozen=True)
class Document:
    data: bytes
    mime_type: str
    text: str


def detect_mime_type(data: bytes) -> str:
    """Trust the file's own bytes, not its name or the client's content type."""
    for magic, mime_type in _MAGIC.items():
        if data.startswith(magic):
            return mime_type
    raise DocumentError("Only PDF, PNG and JPEG files are accepted.")


def load_document(data: bytes, max_pages: int, ocr_timeout: int) -> Document:
    mime_type = detect_mime_type(data)
    if mime_type == "application/pdf":
        text = _pdf_text(data, max_pages, ocr_timeout)
    else:
        text = _image_text(data, ocr_timeout)
    return Document(data=data, mime_type=mime_type, text=text)


def _pdf_text(data: bytes, max_pages: int, ocr_timeout: int) -> str:
    try:
        pdf = pypdfium2.PdfDocument(data)
        page_count = len(pdf)
        if page_count > max_pages:
            raise DocumentError(f"PDF has {page_count} pages; the limit is {max_pages}.")
        pages = []
        for page in pdf:
            text = page.get_textpage().get_text_bounded()
            if len(text.strip()) < MIN_TEXT_LAYER_CHARS:
                width, height = page.get_size()
                if width * height * 4 > MAX_IMAGE_PIXELS:
                    raise DocumentError("PDF page is too large.")
                text = _ocr(page.render(scale=2).to_pil(), ocr_timeout)
            pages.append(text)
    except pypdfium2.PdfiumError as error:
        raise DocumentError("The PDF is damaged or password protected.") from error
    return "\n".join(pages)


def _image_text(data: bytes, ocr_timeout: int) -> str:
    try:
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise DocumentError("Image resolution is too large.")
        image.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise DocumentError("The image is damaged.") from error
    return _ocr(image, ocr_timeout)


def _ocr(image: Image.Image, timeout: int) -> str:
    try:
        return pytesseract.image_to_string(image, timeout=timeout)
    except RuntimeError as error:  # pytesseract raises this on timeout and on engine errors
        raise DocumentError("Text recognition failed or took too long.") from error
