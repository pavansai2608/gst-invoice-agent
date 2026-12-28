"""Turn a PDF into page images for the screen."""

import threading
from contextlib import closing

import pypdfium2
from PIL import Image

# PDFium is not thread-safe, and Streamlit runs each browser session on its own thread.
_PDFIUM = threading.Lock()


def pdf_pages(data: bytes) -> list[Image.Image]:
    images = []
    with _PDFIUM, closing(pypdfium2.PdfDocument(data)) as pdf:
        for index in range(len(pdf)):
            with closing(pdf[index]) as page, closing(page.render(scale=1.6)) as bitmap:
                images.append(bitmap.to_pil().copy())  # the original shares PDFium's memory
    return images
