from typing import Annotated, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

from app.graph.store import GraphFact
from app.rag.retriever import RetrievedChunk


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]  # 멀티턴 대화 이력
    user_rank_level: int          # 검색 권한 필터에 사용 (매 요청 주입)
    route: Literal["rag", "direct"]
    query: str                    # 검색용 쿼리 (재작성 반영)
    documents: list[RetrievedChunk]
    graph_facts: list[GraphFact]  # 지식그래프 1-hop 컨텍스트 (직급 필터 적용)
    relevance: Literal["yes", "no"]
    rewrite_count: int
    answer: str
