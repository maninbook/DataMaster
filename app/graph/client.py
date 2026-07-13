"""Neo4j 드라이버 관리. Neo4j가 없으면 그래프 기능만 조용히 비활성화되고
나머지 기능(RAG·인증 등)은 정상 동작한다 (fail-soft)."""
import logging
import threading

from neo4j import GraphDatabase

from app.config import get_settings

logger = logging.getLogger(__name__)

_driver = None
_lock = threading.Lock()
_unavailable = False  # 연결 실패 기록 → 반복 재시도로 요청 지연되는 것 방지


def get_driver():
    """연결 가능한 Neo4j 드라이버를 반환. 불가하면 None."""
    global _driver, _unavailable
    settings = get_settings()
    if not settings.graph_enabled or _unavailable:
        return None
    if _driver is not None:
        return _driver
    with _lock:
        if _driver is not None:
            return _driver
        try:
            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                connection_timeout=5,
            )
            driver.verify_connectivity()
            _driver = driver
        except Exception as exc:
            logger.warning("Neo4j 연결 실패 — 그래프 기능 비활성: %s", exc)
            _unavailable = True
            return None
    return _driver


def graph_available() -> bool:
    return get_driver() is not None


def init_graph_schema() -> None:
    """엔티티 유니크 제약 + 전문(full-text) 인덱스 생성 (idempotent)."""
    driver = get_driver()
    if driver is None:
        return
    with driver.session() as session:
        session.run(
            "CREATE CONSTRAINT entity_name IF NOT EXISTS "
            "FOR (e:Entity) REQUIRE e.name IS UNIQUE"
        )
        session.run(
            "CREATE FULLTEXT INDEX entity_fulltext IF NOT EXISTS "
            "FOR (e:Entity) ON EACH [e.name]"
        )
