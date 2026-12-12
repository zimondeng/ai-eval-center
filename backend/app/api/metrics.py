import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.providers import get_provider_http_transport
from app.common.auth_deps import require_console_user
from app.common.envelope import ok_response
from app.common.errors import AppError
from app.config import Settings, get_settings
from app.datasets import SampleData
from app.db.base import new_uuid_hex
from app.db.models import MetricVersion
from app.db.session import get_db
from app.metrics import Metric, catalog
from app.scoring import model_for, score

router = APIRouter(prefix="/metrics", dependencies=[Depends(require_console_user)])


@router.get("")
def listing(db: Session = Depends(get_db)):
    return ok_response(list(catalog(db).values()))


@router.get("/{code}/versions")
def versions(code: str, db: Session = Depends(get_db)):
    rows = db.scalars(
        select(MetricVersion).where(MetricVersion.code == code).order_by(MetricVersion.version.desc())
    )
    return ok_response([dict(version=r.version, **r.definition) for r in rows])


@router.post("")
def save(metric: Metric, code: str | None = None, version: int = 0, db: Session = Depends(get_db)):
    if code:
        current = catalog(db).get(code)
        if not current or current["builtin"] or current["version"] != version:
            raise AppError("内置指标请先复制，已修改的指标请刷新后再试", 409)
    else:
        code = "m_" + new_uuid_hex()
        version = 0
    row = MetricVersion(code=code, version=version + 1, definition=metric.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        raise AppError("指标版本已更新，请刷新后重试", 409) from exc
    return ok_response({"code": code, "version": row.version})


class Trial(BaseModel):
    metric: Metric
    sample: SampleData
    provider: str | None = None


@router.post("/trial")
async def trial(
    payload: Trial,
    db: Session = Depends(get_db),
    cfg: Settings = Depends(get_settings),
    transport: httpx.AsyncBaseTransport | None = Depends(get_provider_http_transport),
):
    metrics = [dict(code="trial", weight=1, **payload.metric.model_dump())]
    provider = model_for(db, metrics, payload.provider, cfg)
    return ok_response(await score(payload.sample.model_dump(), metrics, provider, cfg, transport))
