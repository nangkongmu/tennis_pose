"""내 정보 조회·수정."""

from __future__ import annotations

from fastapi import APIRouter

from app.deps import DbDep, UserDep
from app.models import User
from app.schemas import UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def get_me(user: UserDep) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UserUpdate, user: UserDep, db: DbDep) -> User:
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is not None or key in ("nickname", "skill_level", "height_cm"):
            setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user
