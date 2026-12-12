import asyncio
import logging
import random

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.db.models import Evaluation, EvaluationItem, ImportedDataset, Sample
from app.db.session import build_session_factory
from app.metrics import catalog
from app.scoring import model_for, score, snapshot


class Launch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    dataset_id: int
    name: str = Field(min_length=1, max_length=128)
    weights: dict[str, float] = Field(min_length=1, max_length=64)
    provider: str | None = None
    threshold: int = Field(default=80, ge=0, le=100)
    limit: int | None = Field(default=None, gt=0)


def launch(db: Session, data: Launch, cfg):
    ds = db.get(ImportedDataset, data.dataset_id)
    if not ds:
        raise AppError("数据集不存在", 404)
    options = catalog(db)
    metrics = []
    for key, weight in data.weights.items():
        if key not in options or not 0 < weight <= 10000:
            raise AppError("请选择有效指标并填写正权重")
        metrics.append(dict(**options[key], weight=weight))
    rows = db.scalars(select(Sample).where(Sample.dataset_id == ds.id).order_by(Sample.id)).all()
    if not rows or (data.limit and data.limit > len(rows)):
        raise AppError("没有样本或抽样数量超出数据集范围")
    for metric in metrics:
        if not any(all(s.data[k].strip() for k in metric["needs"]) for s in rows):
            raise AppError(f"{metric['name']} 缺少所需参考信息")
    if data.limit:
        rows = random.sample(rows, data.limit)
    provider = model_for(db, metrics, data.provider, cfg)
    task = Evaluation(
        name=data.name,
        dataset_id=ds.id,
        dataset_name=ds.name,
        metrics=metrics,
        threshold=data.threshold,
        model=snapshot(provider),
        total=len(rows),
    )
    db.add(task)
    db.flush()
    db.add_all(EvaluationItem(evaluation_id=task.id, sample_id=s.id, sample=s.data) for s in rows)
    db.commit()
    return task, provider


def retry(db, task, cfg):
    provider = model_for(db, task.metrics, (task.model or {}).get("code"), cfg)
    if snapshot(provider) != task.model:
        raise AppError("模型配置已变化，请新建评测任务")
    claimed = db.execute(
        update(Evaluation)
        .where(Evaluation.id == task.id, Evaluation.status != "running")
        .values(status="running", attempt=Evaluation.attempt + 1)
    )
    if not claimed.rowcount:
        raise AppError("任务正在执行", 409)
    reset = db.execute(
        update(EvaluationItem)
        .where(
            EvaluationItem.evaluation_id == task.id,
            EvaluationItem.result["status"].as_string() == "failed",
        )
        .values(result={"status": "pending", "scores": {}})
        .execution_options(synchronize_session=False)
    )
    if not reset.rowcount:
        raise AppError("没有失败样本")
    task.done -= reset.rowcount
    db.commit()
    return provider


async def execute(engine, task_id, attempt, provider, cfg, transport):
    factory = build_session_factory(engine)
    # A stopped worker must never write into a later retry of the same task.
    active = (Evaluation.id == task_id, Evaluation.attempt == attempt, Evaluation.status == "running")
    running = update(Evaluation).where(*active)
    status = EvaluationItem.result["status"].as_string()
    with factory() as db:
        try:
            task = db.get(Evaluation, task_id)
            ids = db.scalars(
                select(EvaluationItem.id)
                .where(
                    EvaluationItem.evaluation_id == task_id,
                    status.is_(None) if attempt == 1 else status == "pending",
                )
                .order_by(EvaluationItem.id)
            ).all()
            db.commit()
            for item_id in ids:
                await asyncio.sleep(0)
                if not db.scalar(select(Evaluation.id).where(*active)):
                    return
                item = db.get(EvaluationItem, item_id)
                db.commit()
                result = await score(item.sample, task.metrics, provider, cfg, transport)
                if not db.execute(running.values(done=Evaluation.done + 1)).rowcount:
                    return
                item.result = result
                db.commit()
            db.execute(running.values(status="completed" if task.done == task.total else "stopped"))
            db.commit()
        except Exception:
            db.rollback()
            logging.getLogger(__name__).exception("评测任务 %s 执行中断", task_id)
            db.execute(running.values(status="interrupted"))
            db.commit()
