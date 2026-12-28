"""Check an uploaded file and get its text (from the PDF text layer, or OCR)."""

import io
import threading
from contextlib import closing
from dataclasses import dataclass

import pypdfium2
import pytesseract
from PIL import Image, UnidentifiedImageError

# A page with less text than this is treated as a scan.
MIN_TEXT_LAYER_CHARS = 40
MAX_IMAGE_PIXELS = 40_000_000
# PDFium is not thread-safe: two uploads read at once can crash the whole process. Everything taken
# from it is also closed while the lock is held, never left to garbage collection.
_PDFIUM = threading.Lock()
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


def page_count(data: bytes) -> int:
    """How many pages of a stored file can be shown."""
    if detect_mime_type(data) != "application/pdf":
        return 1
    try:
        with _PDFIUM, closing(pypdfium2.PdfDocument(data)) as pdf:
            return len(pdf)
    except pypdfium2.PdfiumError as error:
        raise DocumentError("The PDF is damaged or password protected.") from error


def page_image(data: bytes, number: int) -> tuple[bytes, str] | None:
    """One page as a picture and its type, so that any screen can show it. None if there is none."""
    mime_type = detect_mime_type(data)
    if mime_type != "application/pdf":
        return (data, mime_type) if number == 1 else None
    try:
        with _PDFIUM, closing(pypdfium2.PdfDocument(data)) as pdf:
            if number > len(pdf):
                return None
            with closing(pdf[number - 1]) as page:
                width, height = page.get_size()
                # A page can claim any size, so large ones are drawn smaller.
                scale = min(1.6, (MAX_IMAGE_PIXELS / 4 / max(width * height, 1)) ** 0.5)
                with closing(page.render(scale=scale)) as bitmap:
                    image = bitmap.to_pil().copy()  # the original shares PDFium's memory
    except pypdfium2.PdfiumError as error:
        raise DocumentError("The PDF is damaged or password protected.") from error
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue(), "image/png"


def _pdf_text(data: bytes, max_pages: int, ocr_timeout: int) -> str:
    try:
        with _PDFIUM:
            pdf = pypdfium2.PdfDocument(data)
            page_count = len(pdf)
        try:
            if page_count > max_pages:
                raise DocumentError(f"PDF has {page_count} pages; the limit is {max_pages}.")
            pages = []
            for index in range(page_count):
                text, scan = _read_page(pdf, index)
                # OCR is slow, so it runs outside the lock.
                pages.append(_ocr(scan, ocr_timeout) if scan else text)
        finally:
            with _PDFIUM:
                pdf.close()
    except pypdfium2.PdfiumError as error:
        raise DocumentError("The PDF is damaged or password protected.") from error
    return "\n".join(pages)


def _read_page(pdf: pypdfium2.PdfDocument, index: int) -> tuple[str, Image.Image | None]:
    """The page's text, and its picture if it has too little text and needs OCR."""
    with _PDFIUM, closing(pdf[index]) as page:
        with closing(page.get_textpage()) as text_page:
            text = text_page.get_text_bounded()
        if len(text.strip()) >= MIN_TEXT_LAYER_CHARS:
            return text, None
        width, height = page.get_size()
        if width * height * 4 > MAX_IMAGE_PIXELS:
            raise DocumentError("PDF page is too large.")
        with closing(page.render(scale=2)) as bitmap:
            return text, bitmap.to_pil().copy()  # the original shares PDFium's memory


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
