"""파싱된 페이지 마크다운을 검색 단위 청크로 분할."""
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings


@dataclass
class Chunk:
    text: str
    page: int  # 1-based


def chunk_pages(page_markdowns: list[str]) -> list[Chunk]:
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        # 헤더/문단 경계 우선 분할 → 표(연속 라인)는 최대한 온전하게 유지
        separators=["\n## ", "\n### ", "\n\n", "\n", " "],
    )
    chunks: list[Chunk] = []
    for page_num, md in enumerate(page_markdowns, start=1):
        text = (md or "").strip()
        if not text or text == "(빈 페이지)":
            continue
        for piece in splitter.split_text(text):
            chunks.append(Chunk(text=piece, page=page_num))
    return chunks
