"""회원가입·로그인 (JWT)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import DbDep
from app.models import User
from app.schemas import LoginIn, SignupIn, TokenOut, UserOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, db: DbDep) -> User:
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 가입된 이메일이에요")
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
        dominant_hand=body.dominant_hand,
        skill_level=body.skill_level,
        height_cm=body.height_cm,
        data_consent=body.data_consent,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as e:  # 가입 버튼을 거의 동시에 두 번 누른 경우
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 가입된 이메일이에요") from e
    db.refresh(user)
    return user


def _login(db, email: str, password: str) -> TokenOut:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "이메일 또는 비밀번호가 틀렸어요")
    return TokenOut(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: DbDep) -> TokenOut:
    """앱에서 쓰는 로그인 (JSON)."""
    return _login(db, body.email, body.password)


@router.post("/token", response_model=TokenOut, include_in_schema=False)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbDep) -> TokenOut:
    """API 문서(/docs)의 Authorize 버튼용. username 칸에 이메일을 넣는다."""
    return _login(db, form.username, form.password)
