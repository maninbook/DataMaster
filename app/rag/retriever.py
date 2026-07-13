"""권한 필터가 강제되는 검색 계층.

핵심 보안 설계: user_rank_level은 기본값 없는 필수 인자이며, 벡터 검색의
where 필터로 직접 전달된다. 권한 밖 문서의 청크는 검색 결과에 포함될 수 없으므로
LLM 컨텍스트에 진입하는 일 자체가 없다 (프롬프트 인젝션으로도 유출 불가).
"""
from dataclasses import dataclass

from app.config import get_settings
from app.ingestion.indexer import get_vectorstore


@dataclass
class RetrievedChunk:
    text: str
    document_id: str
    filename: str
    page: int
    score: float


def retrieve(query: str, user_rank_level: int, k: int | None = None) -> list[RetrievedChunk]:
    settings = get_settings()
    vs = get_vectorstore()
    results = vs.similarity_search_with_relevance_scores(
        query,
        k=k or settings.retrieval_k,
        filter={"min_rank_level": {"$lte": user_rank_level}},  # 직급 RBAC 강제 지점
    )
    return [
        RetrievedChunk(
            text=doc.page_content,
            document_id=doc.metadata.get("document_id", ""),
            filename=doc.metadata.get("filename", ""),
            page=int(doc.metadata.get("page", 0)),
            score=float(score),
        )
        for doc, score in results
    ]
