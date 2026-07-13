from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile
from sqlmodel import Session, select

from app.auth.deps import CurrentUser
from app.config import MAX_RANK, MIN_RANK, RANK_LABELS, get_settings
from app.db import get_session
from app.graph.store import delete_document_graph
from app.ingestion.converter import SUPPORTED_EXTENSIONS
from app.ingestion.indexer import delete_document_vectors
from app.ingestion.pipeline import process_document
from app.models import Document, DocumentOut

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=202)
async def upload_document(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_session)],
    background: BackgroundTasks,
    file: UploadFile,
    min_rank_level: Annotated[int, Form(ge=MIN_RANK, le=MAX_RANK, description="열람 가능 최소 직급 레벨")] = MIN_RANK,
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"지원하지 않는 형식입니다: {ext}. 지원: {sorted(SUPPORTED_EXTENSIONS)}",
        )
    # RBAC: 자신의 직급보다 높은 열람등급의 문서는 업로드 불가
    if min_rank_level > user.rank_level:
        raise HTTPException(
            status_code=403,
            detail=f"본인 직급({RANK_LABELS[user.rank_level]})보다 높은 열람등급을 설정할 수 없습니다.",
        )

    settings = get_settings()
    settings.ensure_dirs()
    doc = Document(filename=file.filename, owner_id=user.id, min_rank_level=min_rank_level)
    saved_path = settings.upload_dir / f"{doc.id}{ext}"
    saved_path.write_bytes(await file.read())

    session.add(doc)
    session.commit()
    session.refresh(doc)

    background.add_task(process_document, doc.id, str(saved_path))
    return DocumentOut.from_doc(doc)


@router.get("", response_model=list[DocumentOut])
def list_documents(user: CurrentUser, session: Annotated[Session, Depends(get_session)]):
    # 자기 직급 이하 열람등급 문서만 노출 (관리자는 전체)
    query = select(Document).order_by(Document.created_at.desc())
    if not user.is_admin:
        query = query.where(Document.min_rank_level <= user.rank_level)
    docs = session.exec(query).all()
    return [DocumentOut.from_doc(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str, user: CurrentUser, session: Annotated[Session, Depends(get_session)]
):
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="문서를 찾을 수 없습니다.")
    if not user.is_admin and doc.min_rank_level > user.rank_level:
        # 존재 여부도 노출하지 않는다
        raise HTTPException(status_code=404, detail="문서를 찾을 수 없습니다.")
    return DocumentOut.from_doc(doc)


@router.post("/{document_id}/reindex", response_model=DocumentOut, status_code=202)
def reindex_document(
    document_id: str,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_session)],
    background: BackgroundTasks,
):
    """실패/중단된 문서를 저장된 원본 파일로 재인덱싱한다 (재업로드 불필요)."""
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="문서를 찾을 수 없습니다.")
    if not (user.is_admin or doc.owner_id == user.id):
        raise HTTPException(status_code=403, detail="업로더 본인 또는 관리자만 재시도할 수 있습니다.")
    if doc.status == "processing":
        raise HTTPException(status_code=409, detail="이미 처리 중인 문서입니다.")

    settings = get_settings()
    stored = sorted(settings.upload_dir.glob(f"{doc.id}.*"))
    if not stored:
        raise HTTPException(status_code=410, detail="원본 파일이 없습니다. 다시 업로드해 주세요.")

    delete_document_vectors(doc.id)  # 부분 인덱싱 잔여물 제거
    doc.status = "processing"
    doc.phase = "convert"
    doc.pages_done = 0
    doc.page_count = None
    doc.chunk_count = None
    doc.error = None
    session.add(doc)
    session.commit()
    session.refresh(doc)

    background.add_task(process_document, doc.id, str(stored[0]))
    return DocumentOut.from_doc(doc)


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: str, user: CurrentUser, session: Annotated[Session, Depends(get_session)]
):
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="문서를 찾을 수 없습니다.")
    if not (user.is_admin or doc.owner_id == user.id):
        raise HTTPException(status_code=403, detail="업로더 본인 또는 관리자만 삭제할 수 있습니다.")

    delete_document_vectors(doc.id)
    delete_document_graph(doc.id)
    settings = get_settings()
    for path in settings.upload_dir.glob(f"{doc.id}.*"):
        path.unlink(missing_ok=True)
    session.delete(doc)
    session.commit()
