import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, EmailStr, Field as PField
from sqlmodel import Field, SQLModel

from app.config import MAX_RANK, MIN_RANK, RANK_LABELS


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------- 테이블 ----------

class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    name: str
    hashed_password: str
    rank_level: int = Field(default=MIN_RANK)  # 1=사원 ... 6=임원
    is_admin: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utcnow)


class Document(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    filename: str
    owner_id: int = Field(foreign_key="user.id", index=True)
    min_rank_level: int = Field(default=MIN_RANK, index=True)  # 열람 가능 최소 직급
    status: str = Field(default="processing")  # processing | ready | failed
    phase: str = Field(default="convert")  # convert | parse | embed | graph (processing 중 단계)
    page_count: int | None = None
    pages_done: int = Field(default=0)  # 현재 단계 완료 페이지 수 (진행률용)
    chunk_count: int | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


# ---------- API 스키마 ----------

class SignupRequest(BaseModel):
    email: EmailStr
    password: str = PField(min_length=8)
    name: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    rank_level: int
    rank_label: str
    is_admin: bool

    @classmethod
    def from_user(cls, u: User) -> "UserOut":
        return cls(
            id=u.id,
            email=u.email,
            name=u.name,
            rank_level=u.rank_level,
            rank_label=RANK_LABELS.get(u.rank_level, str(u.rank_level)),
            is_admin=u.is_admin,
        )


class UserRankUpdate(BaseModel):
    rank_level: int = PField(ge=MIN_RANK, le=MAX_RANK)
    is_admin: bool | None = None


class DocumentOut(BaseModel):
    id: str
    filename: str
    owner_id: int
    min_rank_level: int
    min_rank_label: str
    status: str
    phase: str
    page_count: int | None
    pages_done: int
    chunk_count: int | None
    error: str | None
    created_at: datetime

    @classmethod
    def from_doc(cls, d: Document) -> "DocumentOut":
        return cls(
            id=d.id,
            filename=d.filename,
            owner_id=d.owner_id,
            min_rank_level=d.min_rank_level,
            min_rank_label=RANK_LABELS.get(d.min_rank_level, str(d.min_rank_level)),
            status=d.status,
            phase=d.phase,
            page_count=d.page_count,
            pages_done=d.pages_done,
            chunk_count=d.chunk_count,
            error=d.error,
            created_at=d.created_at,
        )


class ChatRequest(BaseModel):
    message: str = PField(min_length=1)
    thread_id: str | None = None  # 미지정 시 새 대화 시작


class SourceOut(BaseModel):
    filename: str
    page: int
    document_id: str


class ChatResponse(BaseModel):
    answer: str
    route: str  # rag | direct
    sources: list[SourceOut]
    thread_id: str
