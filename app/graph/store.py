"""지식 그래프 저장·검색. RBAC 원칙은 벡터 검색과 동일:
관계(RELATES)에 문서의 min_rank_level을 저장하고, 모든 조회 쿼리에서
`r.min_rank_level <= 사용자 직급` 필터를 강제한다."""
import logging
from dataclasses import dataclass

from app.graph.client import get_driver
from app.graph.extractor import Relation

logger = logging.getLogger(__name__)


@dataclass
class GraphFact:
    source: str
    relation: str
    target: str
    filename: str
    page: int
    document_id: str


def store_page_relations(
    document_id: str, filename: str, min_rank_level: int, page: int, relations: list[Relation]
) -> int:
    driver = get_driver()
    if driver is None or not relations:
        return 0
    rows = [
        {
            "source": r.source.strip(),
            "source_type": r.source_type.strip(),
            "relation": r.relation.strip(),
            "target": r.target.strip(),
            "target_type": r.target_type.strip(),
        }
        for r in relations
        if r.source.strip() and r.target.strip() and r.source.strip() != r.target.strip()
    ]
    if not rows:
        return 0
    with driver.session() as session:
        session.run(
            """
            UNWIND $rows AS row
            MERGE (s:Entity {name: row.source}) ON CREATE SET s.type = row.source_type
            MERGE (t:Entity {name: row.target}) ON CREATE SET t.type = row.target_type
            MERGE (s)-[r:RELATES {type: row.relation, document_id: $document_id}]->(t)
            SET r.filename = $filename, r.page = $page, r.min_rank_level = $min_rank_level
            """,
            rows=rows,
            document_id=document_id,
            filename=filename,
            page=page,
            min_rank_level=min_rank_level,
        )
    return len(rows)


def delete_document_graph(document_id: str) -> None:
    driver = get_driver()
    if driver is None:
        return
    with driver.session() as session:
        session.run(
            "MATCH ()-[r:RELATES {document_id: $document_id}]->() DELETE r",
            document_id=document_id,
        )
        # 관계가 모두 사라진 고아 엔티티 정리
        session.run("MATCH (e:Entity) WHERE NOT (e)--() DELETE e")


def search_graph(query: str, user_rank_level: int, limit: int = 20) -> list[GraphFact]:
    """질의어와 관련된 엔티티의 1-hop 관계를 직급 필터와 함께 조회."""
    driver = get_driver()
    if driver is None or not query.strip():
        return []
    try:
        with driver.session() as session:
            result = session.run(
                """
                CALL db.index.fulltext.queryNodes('entity_fulltext', $q) YIELD node, score
                WITH node ORDER BY score DESC LIMIT 5
                MATCH (node)-[r:RELATES]-(other:Entity)
                WHERE r.min_rank_level <= $rank
                WITH node, r, other,
                     startNode(r) AS s, endNode(r) AS t
                RETURN DISTINCT s.name AS source, r.type AS relation, t.name AS target,
                       r.filename AS filename, r.page AS page, r.document_id AS document_id
                LIMIT $limit
                """,
                q=_fulltext_query(query),
                rank=user_rank_level,
                limit=limit,
            )
            return [
                GraphFact(
                    source=rec["source"],
                    relation=rec["relation"],
                    target=rec["target"],
                    filename=rec["filename"] or "",
                    page=int(rec["page"] or 0),
                    document_id=rec["document_id"] or "",
                )
                for rec in result
            ]
    except Exception as exc:
        logger.warning("graph search failed: %s", exc)
        return []


def network_graph(user_rank_level: int, q: str = "", limit: int = 200) -> dict:
    """시각화용 노드·엣지 집합.
    q가 있으면 해당 엔티티(fulltext 상위)로부터 2-hop 이웃, 없으면 전체 상위 관계."""
    driver = get_driver()
    if driver is None:
        return {"nodes": [], "links": []}
    try:
        with driver.session() as session:
            if q.strip():
                result = session.run(
                    """
                    CALL db.index.fulltext.queryNodes('entity_fulltext', $q) YIELD node, score
                    WITH node ORDER BY score DESC LIMIT 3
                    MATCH path = (node)-[:RELATES*1..2]-(:Entity)
                    WITH relationships(path) AS rels
                    UNWIND rels AS r
                    WITH DISTINCT r WHERE r.min_rank_level <= $rank
                    WITH r, startNode(r) AS s, endNode(r) AS t
                    RETURN s.name AS source, s.type AS source_type,
                           t.name AS target, t.type AS target_type,
                           r.type AS relation, r.filename AS filename, r.page AS page
                    LIMIT $limit
                    """,
                    q=_fulltext_query(q), rank=user_rank_level, limit=limit,
                )
            else:
                result = session.run(
                    """
                    MATCH (s:Entity)-[r:RELATES]->(t:Entity)
                    WHERE r.min_rank_level <= $rank
                    RETURN s.name AS source, s.type AS source_type,
                           t.name AS target, t.type AS target_type,
                           r.type AS relation, r.filename AS filename, r.page AS page
                    LIMIT $limit
                    """,
                    rank=user_rank_level, limit=limit,
                )
            nodes: dict[str, dict] = {}
            links = []
            for rec in result:
                for name, etype in ((rec["source"], rec["source_type"]), (rec["target"], rec["target_type"])):
                    node = nodes.setdefault(name, {"id": name, "type": etype or "기타", "degree": 0})
                    node["degree"] += 1
                links.append(
                    {
                        "source": rec["source"],
                        "target": rec["target"],
                        "relation": rec["relation"],
                        "filename": rec["filename"] or "",
                        "page": int(rec["page"] or 0),
                    }
                )
            return {"nodes": list(nodes.values()), "links": links}
    except Exception as exc:
        logger.warning("network graph failed: %s", exc)
        return {"nodes": [], "links": []}


def graph_stats(user_rank_level: int) -> dict:
    driver = get_driver()
    if driver is None:
        return {"available": False, "entities": 0, "relations": 0}
    try:
        with driver.session() as session:
            rec = session.run(
                """
                MATCH ()-[r:RELATES]->() WHERE r.min_rank_level <= $rank
                WITH count(r) AS rels
                MATCH (e:Entity)-[r2:RELATES]-() WHERE r2.min_rank_level <= $rank
                RETURN rels, count(DISTINCT e) AS ents
                """,
                rank=user_rank_level,
            ).single()
            if rec is None:
                return {"available": True, "entities": 0, "relations": 0}
            return {"available": True, "entities": rec["ents"], "relations": rec["rels"]}
    except Exception as exc:
        logger.warning("graph stats failed: %s", exc)
        return {"available": False, "entities": 0, "relations": 0}


def _fulltext_query(query: str) -> str:
    """Lucene 특수문자 제거 + OR 검색어 구성."""
    import re

    terms = [t for t in re.sub(r"[^\w가-힣\s]", " ", query).split() if len(t) >= 2]
    return " OR ".join(terms[:8]) if terms else query
