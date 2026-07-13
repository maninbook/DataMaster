"""LangGraph StateGraph 에이전트.

router ─┬─ direct ──────────────────────────────► END
        └─ rag: retrieve → grade ─┬─ yes → generate ─► END
                                  └─ no  → rewrite ──► retrieve (최대 N회)
"""
import sqlite3
from functools import lru_cache
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from pydantic import BaseModel

from app.agent import prompts
from app.agent.state import AgentState
from app.config import get_settings
from app.graph.store import GraphFact, search_graph
from app.rag.retriever import RetrievedChunk, retrieve


def _llm() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(model=settings.openai_agent_model, api_key=settings.openai_api_key)


class RouteDecision(BaseModel):
    route: Literal["rag", "direct"]


class GradeDecision(BaseModel):
    relevance: Literal["yes", "no"]


def _last_user_message(state: AgentState) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return msg.content if isinstance(msg.content, str) else str(msg.content)
    return ""


def _format_docs(docs: list[RetrievedChunk]) -> str:
    return "\n\n---\n\n".join(f"[{d.filename} p.{d.page}]\n{d.text}" for d in docs)


# ---------- 노드 ----------

def router_node(state: AgentState) -> dict:
    question = _last_user_message(state)
    decision = _llm().with_structured_output(RouteDecision).invoke(
        [SystemMessage(content=prompts.ROUTER_PROMPT), HumanMessage(content=question)]
    )
    return {"route": decision.route, "query": question, "rewrite_count": 0}


def retrieve_node(state: AgentState) -> dict:
    docs = retrieve(state["query"], user_rank_level=state["user_rank_level"])
    # GraphRAG: 벡터 검색과 병행해 지식그래프 1-hop 관계 조회 (동일 직급 필터)
    facts = search_graph(state["query"], user_rank_level=state["user_rank_level"])
    return {"documents": docs, "graph_facts": facts}


def grade_node(state: AgentState) -> dict:
    docs = state.get("documents") or []
    if not docs:
        return {"relevance": "no"}
    prompt = prompts.GRADE_PROMPT.format(
        question=_last_user_message(state), documents=_format_docs(docs)
    )
    decision = _llm().with_structured_output(GradeDecision).invoke([HumanMessage(content=prompt)])
    return {"relevance": decision.relevance}


def rewrite_node(state: AgentState) -> dict:
    prompt = prompts.REWRITE_PROMPT.format(
        question=_last_user_message(state), query=state["query"]
    )
    response = _llm().invoke([HumanMessage(content=prompt)])
    new_query = response.content.strip() if isinstance(response.content, str) else state["query"]
    return {"query": new_query, "rewrite_count": state.get("rewrite_count", 0) + 1}


def _format_graph_facts(facts: list[GraphFact]) -> str:
    if not facts:
        return "(관련 지식그래프 정보 없음)"
    return "\n".join(
        f"- ({f.source}) -[{f.relation}]-> ({f.target})  [{f.filename} p.{f.page}]" for f in facts
    )


def generate_node(state: AgentState) -> dict:
    docs = state.get("documents") or []
    if not docs or state.get("relevance") == "no":
        answer = prompts.NOT_FOUND_ANSWER
        return {"answer": answer, "documents": [], "messages": [AIMessage(content=answer)]}
    system = SystemMessage(
        content=prompts.GENERATE_PROMPT.format(
            documents=_format_docs(docs),
            graph_facts=_format_graph_facts(state.get("graph_facts") or []),
        )
    )
    response = _llm().invoke([system, *state["messages"]])
    answer = response.content if isinstance(response.content, str) else str(response.content)
    return {"answer": answer, "messages": [AIMessage(content=answer)]}


def direct_node(state: AgentState) -> dict:
    response = _llm().invoke(
        [SystemMessage(content=prompts.DIRECT_PROMPT), *state["messages"]]
    )
    answer = response.content if isinstance(response.content, str) else str(response.content)
    return {"answer": answer, "documents": [], "messages": [AIMessage(content=answer)]}


# ---------- 분기 ----------

def route_branch(state: AgentState) -> str:
    return "retrieve" if state["route"] == "rag" else "direct"


def grade_branch(state: AgentState) -> str:
    if state.get("relevance") == "yes":
        return "generate"
    if state.get("rewrite_count", 0) >= get_settings().max_query_rewrites:
        return "generate"  # 루프 상한 도달 → 못 찾음 응답 처리
    return "rewrite"


# ---------- 그래프 빌드 ----------

@lru_cache
def get_agent():
    settings = get_settings()
    settings.ensure_dirs()

    graph = StateGraph(AgentState)
    graph.add_node("router", router_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("grade", grade_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("generate", generate_node)
    graph.add_node("direct", direct_node)

    graph.set_entry_point("router")
    graph.add_conditional_edges("router", route_branch, {"retrieve": "retrieve", "direct": "direct"})
    graph.add_edge("retrieve", "grade")
    graph.add_conditional_edges("grade", grade_branch, {"generate": "generate", "rewrite": "rewrite"})
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("generate", END)
    graph.add_edge("direct", END)

    conn = sqlite3.connect(settings.checkpoint_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    return graph.compile(checkpointer=checkpointer)
