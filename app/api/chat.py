import uuid

from fastapi import APIRouter
from langchain_core.messages import HumanMessage

from app.agent.graph import get_agent
from app.auth.deps import CurrentUser
from app.models import ChatRequest, ChatResponse, SourceOut

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def chat(body: ChatRequest, user: CurrentUser):
    agent = get_agent()
    thread_id = body.thread_id or uuid.uuid4().hex
    # thread_id에 유저 ID를 접두해 타인 세션 접근을 차단
    config = {"configurable": {"thread_id": f"user{user.id}:{thread_id}"}}

    result = agent.invoke(
        {
            "messages": [HumanMessage(content=body.message)],
            "user_rank_level": user.rank_level,  # 검색 권한 필터 — 매 요청 최신 직급 주입
        },
        config=config,
    )

    seen: set[tuple[str, int]] = set()
    sources: list[SourceOut] = []
    for d in result.get("documents") or []:
        key = (d.document_id, d.page)
        if key not in seen:
            seen.add(key)
            sources.append(SourceOut(filename=d.filename, page=d.page, document_id=d.document_id))

    return ChatResponse(
        answer=result.get("answer", ""),
        route=result.get("route", "direct"),
        sources=sources,
        thread_id=thread_id,
    )
