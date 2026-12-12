import httpx
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import evaluations, reports
from app.api.providers import get_provider_http_transport
from app.common.auth_deps import require_console_user
from app.common.envelope import ok_response
from app.common.errors import AppError
from app.config import Settings, get_settings
from app.datasets import excel
from app.db.models import Evaluation
from app.db.session import get_db

router = APIRouter(prefix="/evaluations", dependencies=[Depends(require_console_user)])


def get_task(db, task_id):
    task = db.get(Evaluation, task_id)
    if not task:
        raise AppError("任务不存在", 404)
    return task


@router.get("")
def tasks(db: Session = Depends(get_db)):
    return ok_response(
        [reports.info(t) for t in db.scalars(select(Evaluation).order_by(Evaluation.id.desc()))]
    )


def dispatch(db, task, provider, background, cfg, transport):
    if provider:
        db.expunge(provider)
    background.add_task(
        evaluations.execute, db.get_bind(), task.id, task.attempt, provider, cfg, transport
    )
    return ok_response(reports.info(task))


@router.post("")
def start(
    data: evaluations.Launch,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    cfg: Settings = Depends(get_settings),
    transport: httpx.AsyncBaseTransport | None = Depends(get_provider_http_transport),
):
    task, provider = evaluations.launch(db, data, cfg)
    return dispatch(db, task, provider, background, cfg, transport)


@router.post("/{task_id}/retry")
def retry(
    task_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    cfg: Settings = Depends(get_settings),
    transport: httpx.AsyncBaseTransport | None = Depends(get_provider_http_transport),
):
    task = get_task(db, task_id)
    provider = evaluations.retry(db, task, cfg)
    return dispatch(db, task, provider, background, cfg, transport)


@router.post("/{task_id}/stop")
def stop(task_id: int, db: Session = Depends(get_db)):
    result = db.execute(
        update(Evaluation)
        .where(Evaluation.id == task_id, Evaluation.status == "running")
        .values(status="stopped")
    )
    if not result.rowcount:
        raise AppError("任务未在运行", 409)
    db.commit()
    return ok_response({"id": task_id})


@router.get("/{task_id}")
def detail(task_id: int, db: Session = Depends(get_db)):
    return ok_response(reports.report(db, get_task(db, task_id)))


@router.get("/{task_id}/progress")
def progress(task_id: int, db: Session = Depends(get_db)):
    return ok_response(reports.info(get_task(db, task_id)))


@router.get("/{task_id}/export")
def export(task_id: int, db: Session = Depends(get_db)):
    task = get_task(db, task_id)
    report = reports.report(db, task)
    return excel(reports.export_rows(task, report["rows"]), "report", reports.summary_rows(report))


@router.get("/{task_id}/compare/{other_id}")
def compare(task_id: int, other_id: int, db: Session = Depends(get_db)):
    return ok_response(reports.compare(db, get_task(db, task_id), get_task(db, other_id)))
