"""회원가입·로그인 (JWT)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.deps import DbDep
from app.models import User
from app.schemas import LoginIn, SignupIn, TokenOut, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.services import rate_limit
from app.services.rate_limit import CounterDep

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_WINDOW = 15 * 60
SIGNUP_WINDOW = 60 * 60


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, request: Request, db: DbDep, counter: CounterDep) -> User:
    rate_limit.check(counter, "signup-ip", _ip(request), get_settings().signups_per_ip, SIGNUP_WINDOW)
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


def _login(db, counter, request: Request, email: str, password: str) -> TokenOut:
    email, s = email.lower(), get_settings()
    # 비밀번호를 확인하기 전에 센다. 맞으면 아래에서 0으로 되돌린다
    rate_limit.check(counter, "login-ip", _ip(request), s.logins_per_ip, LOGIN_WINDOW)
    rate_limit.check(counter, "login-email", email, s.login_fails_per_email, LOGIN_WINDOW)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "이메일 또는 비밀번호가 틀렸어요")
    rate_limit.clear(counter, "login-email", email)
    return TokenOut(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: DbDep, counter: CounterDep) -> TokenOut:
    """앱에서 쓰는 로그인 (JSON)."""
    return _login(db, counter, request, body.email, body.password)


@router.post("/token", response_model=TokenOut, include_in_schema=False)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, db: DbDep,
          counter: CounterDep) -> TokenOut:
    """API 문서(/docs)의 Authorize 버튼용. username 칸에 이메일을 넣는다."""
    return _login(db, counter, request, form.username, form.password)
