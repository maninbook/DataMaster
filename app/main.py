import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, chat, documents, graph, health
from app.auth import router as auth_router
from app.db import init_db
from app.graph.client import init_graph_schema

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    init_graph_schema()  # Neo4j 미가동 시 그래프 기능만 비활성 (fail-soft)
    yield


app = FastAPI(
    title="DataMaster",
    description=(
        "사내 기밀문서를 위한 직급 기반 접근제어(RBAC) 문서 지식 에이전트. "
        "VLM 문서 파싱 · RAG · LangGraph 에이전트 · JWT 인증"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# 로컬 프론트 개발용 (운영은 nginx 동일 오리진 프록시라 CORS 불필요)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(graph.router)
app.include_router(health.router)
