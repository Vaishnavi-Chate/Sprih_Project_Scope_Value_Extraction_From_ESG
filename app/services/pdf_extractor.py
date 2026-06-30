from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image

from app.core.config import get_settings


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str
    method: str


@dataclass(frozen=True)
class TextExtractionResult:
    pages: list[PageText]
    page_count: int
    text_chars: int
    method_summary: str

    @property
    def text(self) -> str:
        return "\n\n".join(page.text for page in self.pages)


class PDFTextExtractor:
    def __init__(self) -> None:
        self.settings = get_settings()

    def extract(self, path: Path) -> TextExtractionResult:
        doc = fitz.open(path)
        pages: list[PageText] = []
        ocr_pages = 0
        text_pages = 0

        for index, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            method = "embedded_text"
            if self._needs_ocr(text) and ocr_pages < self.settings.max_ocr_pages:
                ocr_text = self._ocr_page(page)
                if len(ocr_text.strip()) > len(text.strip()):
                    text = ocr_text
                    method = "ocr"
                    ocr_pages += 1
            else:
                text_pages += 1
            pages.append(PageText(page_number=index, text=text.strip(), method=method))

        method_summary = "ocr_fallback" if ocr_pages else "embedded_text"
        if ocr_pages and text_pages:
            method_summary = "mixed_text_ocr"
        return TextExtractionResult(
            pages=pages,
            page_count=len(pages),
            text_chars=sum(len(page.text) for page in pages),
            method_summary=method_summary,
        )

    def _needs_ocr(self, text: str) -> bool:
        return self.settings.enable_ocr and len(text.strip()) < self.settings.ocr_min_page_chars

    @staticmethod
    def _ocr_page(page: fitz.Page) -> str:
        try:
            import pytesseract

            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
            return pytesseract.image_to_string(image)
        except Exception:
            return ""

