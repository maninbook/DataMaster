"""업로드된 문서의 백그라운드 인덱싱 파이프라인.

변환 → VLM 파싱(페이지 병렬) → 청킹 → 임베딩/인덱싱 순으로 실행하고
Document 상태와 진행률(pages_done/page_count)을 갱신한다.
FastAPI BackgroundTasks에서 동기 함수로 실행된다(threadpool).
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.ingestion.chunker import chunk_pages
from app.ingestion.converter import document_to_page_images
from app.ingestion.indexer import index_chunks
from app.ingestion.vlm_parser import parse_page_image
from app.models import Document

logger = logging.getLogger(__name__)


def _update(document_id: str, **fields) -> None:
    """짧은 세션으로 문서 필드 갱신 (병렬 워커에서 진행률 기록용)."""
    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        if doc is None:
            return
        for key, value in fields.items():
            setattr(doc, key, value)
        session.add(doc)
        session.commit()


def _parse_pages_parallel(document_id: str, images: list[str]) -> list[str]:
    """페이지 이미지를 병렬로 VLM 파싱하고, 완료될 때마다 진행률을 DB에 기록."""
    settings = get_settings()
    done = 0
    lock = threading.Lock()

    def parse_one(indexed: tuple[int, str]) -> tuple[int, str]:
        nonlocal done
        index, image = indexed
        markdown = parse_page_image(image)
        with lock:
            done += 1
            current = done
        _update(document_id, pages_done=current)
        return index, markdown

    results: list[str] = [""] * len(images)
    with ThreadPoolExecutor(max_workers=settings.vlm_concurrency) as executor:
        for index, markdown in executor.map(parse_one, enumerate(images)):
            results[index] = markdown
    return results


def process_document(document_id: str, file_path: str) -> None:
    try:
        # 1) 변환: 문서 → 페이지 이미지 (page_count 확정 → 진행률 분모)
        images = document_to_page_images(Path(file_path))
        _update(document_id, page_count=len(images), pages_done=0)

        # 2) VLM 파싱 (병렬, 페이지 순서 보존)
        page_markdowns = _parse_pages_parallel(document_id, images)

        # 3) 청킹 + 임베딩/인덱싱
        with Session(get_engine()) as session:
            doc = session.get(Document, document_id)
            if doc is None:
                logger.error("document not found: %s", document_id)
                return
            filename, min_rank = doc.filename, doc.min_rank_level
        chunks = chunk_pages(page_markdowns)
        count = index_chunks(document_id, filename, min_rank, chunks)

        _update(document_id, status="ready", chunk_count=count, error=None)
        logger.info("indexed %s: %d pages, %d chunks", filename, len(images), count)
    except Exception as exc:  # 실패 사유를 상태로 남긴다
        logger.exception("indexing failed for %s", document_id)
        _update(document_id, status="failed", error=str(exc)[:1000])
