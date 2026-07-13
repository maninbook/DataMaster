from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, func, select

from app.auth.deps import CurrentUser
from app.auth.security import create_access_token, hash_password, verify_password
from app.config import MAX_RANK
from app.db import get_session
from app.models import SignupRequest, TokenResponse, User, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut, status_code=201)
def signup(body: SignupRequest, session: Annotated[Session, Depends(get_session)]):
    exists = session.exec(select(User).where(User.email == body.email)).first()
    if exists:
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다.")

    user_count = session.exec(select(func.count()).select_from(User)).one()
    is_first = user_count == 0

    user = User(
        email=body.email,
        name=body.name,
        hashed_password=hash_password(body.password),
        # 최초 가입자는 관리자(최고 직급). 이후 가입자는 최하위 직급으로 시작 → 관리자가 승급.
        rank_level=MAX_RANK if is_first else 1,
        is_admin=is_first,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return UserOut.from_user(user)


@router.post("/login", response_model=TokenResponse)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[Session, Depends(get_session)],
):
    user = session.exec(select(User).where(User.email == form.username)).first()
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
    token = create_access_token(user.id, user.rank_level, user.is_admin)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return UserOut.from_user(user)
