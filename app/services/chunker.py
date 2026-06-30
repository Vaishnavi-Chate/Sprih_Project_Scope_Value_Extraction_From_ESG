import re
from dataclasses import dataclass

from app.services.pdf_extractor import PageText


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    text: str
    page_start: int
    page_end: int


def chunk_pages(pages: list[PageText], chunk_size: int, overlap: int) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    current_text = ""
    current_start = 1
    current_end = 1

    for page in pages:
        page_text = normalize_text(page.text)
        if not page_text:
            continue
        segments = split_into_segments(page_text, chunk_size)
        for segment in segments:
            if not current_text:
                current_start = page.page_number
            candidate = f"{current_text}\n{segment}".strip()
            if len(candidate) <= chunk_size:
                current_text = candidate
                current_end = page.page_number
                continue

            if current_text:
                chunks.append(
                    TextChunk(
                        chunk_index=len(chunks),
                        text=current_text,
                        page_start=current_start,
                        page_end=current_end,
                    )
                )
            carry = current_text[-overlap:] if overlap and current_text else ""
            current_text = f"{carry}\n{segment}".strip()
            current_start = page.page_number
            current_end = page.page_number

    if current_text:
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                text=current_text,
                page_start=current_start,
                page_end=current_end,
            )
        )
    return chunks


def split_into_segments(text: str, chunk_size: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
    segments: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= chunk_size:
            segments.append(paragraph)
            continue
        for start in range(0, len(paragraph), chunk_size):
            segments.append(paragraph[start : start + chunk_size])
    return segments


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

