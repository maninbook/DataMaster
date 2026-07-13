"""업로드된 문서의 백그라운드 인덱싱 파이프라인.

변환 → VLM 파싱(병렬) → 임베딩/인덱싱 → 지식그래프 추출(병렬) 순으로 실행하고
Document의 단계(phase)와 진행률(pages_done/page_count)을 갱신한다.
FastAPI BackgroundTasks에서 동기 함수로 실행된다(threadpool).
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.graph.client import graph_available
from app.graph.extractor import extract_page_graph
from app.graph.store import delete_document_graph, store_page_relations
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


def _run_parallel_with_progress(document_id: str, items: list, worker) -> list:
    """items를 병렬 처리하며 완료 수를 pages_done에 기록. 입력 순서 보존."""
    settings = get_settings()
    done = 0
    lock = threading.Lock()

    def run_one(indexed):
        nonlocal done
        index, item = indexed
        result = worker(item)
        with lock:
            done += 1
            current = done
        _update(document_id, pages_done=current)
        return index, result

    results = [None] * len(items)
    with ThreadPoolExecutor(max_workers=settings.vlm_concurrency) as executor:
        for index, result in executor.map(run_one, enumerate(items)):
            results[index] = result
    return results


def process_document(document_id: str, file_path: str) -> None:
    try:
        with Session(get_engine()) as session:
            doc = session.get(Document, document_id)
            if doc is None:
                logger.error("document not found: %s", document_id)
                return
            filename, min_rank = doc.filename, doc.min_rank_level

        # 1) 변환: 문서 → 페이지 이미지
        _update(document_id, phase="convert")
        images = document_to_page_images(Path(file_path))
        _update(document_id, page_count=len(images), pages_done=0, phase="parse")

        # 2) VLM 파싱 (병렬)
        page_markdowns = _run_parallel_with_progress(document_id, images, parse_page_image)

        # 3) 청킹 + 임베딩/인덱싱
        _update(document_id, phase="embed")
        chunks = chunk_pages(page_markdowns)
        count = index_chunks(document_id, filename, min_rank, chunks)

        # 4) 지식그래프 추출·저장 (Neo4j 가용 시, 병렬)
        relation_count = 0
        if graph_available():
            _update(document_id, phase="graph", pages_done=0)
            delete_document_graph(document_id)  # 재인덱싱 잔여물 제거
            page_relations = _run_parallel_with_progress(
                document_id, page_markdowns, extract_page_graph
            )
            for page_num, relations in enumerate(page_relations, start=1):
                relation_count += store_page_relations(
                    document_id, filename, min_rank, page_num, relations
                )
        else:
            logger.info("Neo4j unavailable — skipping graph extraction")

        _update(document_id, status="ready", chunk_count=count, error=None)
        logger.info(
            "indexed %s: %d pages, %d chunks, %d graph relations",
            filename, len(images), count, relation_count,
        )
    except Exception as exc:  # 실패 사유를 상태로 남긴다
        logger.exception("indexing failed for %s", document_id)
        _update(document_id, status="failed", error=str(exc)[:1000])
