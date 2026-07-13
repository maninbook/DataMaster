from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.auth.deps import AdminUser
from app.db import get_session
from app.models import User, UserOut, UserRankUpdate

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(_: AdminUser, session: Annotated[Session, Depends(get_session)]):
    users = session.exec(select(User).order_by(User.id)).all()
    return [UserOut.from_user(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user_rank(
    user_id: int,
    body: UserRankUpdate,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_session)],
):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    if user.id == admin.id and body.is_admin is False:
        raise HTTPException(status_code=400, detail="자기 자신의 관리자 권한은 해제할 수 없습니다.")

    user.rank_level = body.rank_level
    if body.is_admin is not None:
        user.is_admin = body.is_admin
    session.add(user)
    session.commit()
    session.refresh(user)
    return UserOut.from_user(user)
