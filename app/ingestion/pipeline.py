"""업로드된 문서의 백그라운드 인덱싱 파이프라인.

변환 → VLM 파싱 → 청킹 → 임베딩/인덱싱 순으로 실행하고 Document 상태를 갱신한다.
FastAPI BackgroundTasks에서 동기 함수로 실행된다(threadpool).
"""
import logging
from pathlib import Path

from sqlmodel import Session

from app.db import get_engine
from app.ingestion.chunker import chunk_pages
from app.ingestion.converter import document_to_page_images
from app.ingestion.indexer import index_chunks
from app.ingestion.vlm_parser import parse_page_image
from app.models import Document

logger = logging.getLogger(__name__)


def process_document(document_id: str, file_path: str) -> None:
    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        if doc is None:
            logger.error("document not found: %s", document_id)
            return
        try:
            images = document_to_page_images(Path(file_path))
            page_markdowns = [parse_page_image(img) for img in images]
            chunks = chunk_pages(page_markdowns)
            count = index_chunks(doc.id, doc.filename, doc.min_rank_level, chunks)

            doc.page_count = len(images)
            doc.chunk_count = count
            doc.status = "ready"
            doc.error = None
            logger.info("indexed %s: %d pages, %d chunks", doc.filename, len(images), count)
        except Exception as exc:  # 실패 사유를 상태로 남긴다
            logger.exception("indexing failed for %s", document_id)
            doc.status = "failed"
            doc.error = str(exc)[:1000]
        session.add(doc)
        session.commit()
