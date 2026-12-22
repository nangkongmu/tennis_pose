"""기준 버전이 바뀌면 예전 기준 스윙은 꺼지고 새 기준만 켜진다."""

from sqlalchemy import select


def test_new_version_replaces_old_one(client):
    from app.db import get_sessionmaker
    from app.models import MetricStandard, ReferenceSwing
    from app.services.references import active_reference, sync_reference_data

    with get_sessionmaker()() as db:
        db.query(ReferenceSwing).delete()
        db.query(MetricStandard).delete()
        sync_reference_data(db, "v1")
        sync_reference_data(db)
        sync_reference_data(db)  # 두 번 불러도 그대로
        refs = db.scalars(select(ReferenceSwing).order_by(ReferenceSwing.id)).all()
        assert [(r.name, r.is_active) for r in refs] == [("포핸드 기준 스윙 (v1)", False), ("알카라스 포핸드", True)]
        assert active_reference(db).name == "알카라스 포핸드"
        active = db.scalars(select(MetricStandard.version).where(MetricStandard.is_active.is_(True))).all()
        assert set(active) == {"v3"}
