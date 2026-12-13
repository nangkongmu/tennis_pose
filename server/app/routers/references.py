"""기준 스윙 목록과 모범 동작 데이터."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import DbDep, UserDep
from app.models import ReferenceSwing
from app.schemas import ReferenceDetail, ReferenceOut
from app.services.references import reference_motion

router = APIRouter(prefix="/references", tags=["references"])


@router.get("", response_model=list[ReferenceOut])
def list_references(_: UserDep, db: DbDep) -> list[ReferenceSwing]:
    return list(db.scalars(select(ReferenceSwing).order_by(ReferenceSwing.id)).all())


@router.get("/{reference_id}", response_model=ReferenceDetail)
def get_reference(reference_id: int, _: UserDep, db: DbDep) -> ReferenceDetail:
    ref = db.get(ReferenceSwing, reference_id)
    if ref is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "기준 스윙을 찾을 수 없어요")
    out = ReferenceDetail.model_validate(ref)
    out.motion = reference_motion(ref)
    return out
