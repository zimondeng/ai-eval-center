from fastapi import APIRouter, Depends, Form, Request, UploadFile
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.auth_deps import require_console_user
from app.common.envelope import ok_response
from app.common.errors import AppError
from app.datasets import COLUMNS, SampleData, excel, read_samples, sample_rows
from app.db.base import utcnow_naive
from app.db.models import ImportedDataset, Sample
from app.db.session import get_db

router = APIRouter(prefix="/imports", dependencies=[Depends(require_console_user)])


def dataset(db, dataset_id):
    ds = db.get(ImportedDataset, dataset_id)
    if ds is None:
        raise AppError("数据集不存在", 404)
    return ds


def samples(db, dataset_id):
    return db.scalars(select(Sample).where(Sample.dataset_id == dataset_id).order_by(Sample.id)).all()


@router.get("")
def catalog(db: Session = Depends(get_db)):
    entries = {
        d.id: {
            "id": d.id,
            "name": d.name,
            "updated": d.updated,
            "count": 0,
            "reference": 0,
            "context": 0,
            "tags": set(),
        }
        for d in db.scalars(select(ImportedDataset).order_by(ImportedDataset.updated.desc()))
    }
    for key, ref, ctx, tags in db.execute(
        select(
            Sample.dataset_id,
            Sample.data["reference"].as_string(),
            Sample.data["context"].as_string(),
            Sample.data["tags"].as_string(),
        )
    ):
        item = entries[key]
        item["count"] += 1
        item["reference"] += bool(ref.strip())
        item["context"] += bool(ctx.strip())
        item["tags"].update(t.strip() for t in tags.replace("，", ",").split(",") if t.strip())
    return ok_response(list(entries.values()))


@router.get("/template")
def template():
    return excel(
        [
            list(COLUMNS.values()),
            ["Q01", "支持哪些支付方式？", "支持微信", "微信、支付宝", "本店支持微信和支付宝", "支付"],
        ],
        "template",
    )


@router.post("")
def upload(
    file: UploadFile,
    mapping: str = Form("null"),
    save: bool = Form(False),
    confirmed: bool = Form(False),
    skip_invalid: bool = Form(False),
    name: str = Form("", max_length=128),
    dataset_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    try:
        fields = TypeAdapter(dict[str, str] | None).validate_json(mapping)
    except ValidationError as exc:
        raise AppError("列映射无效") from exc
    preview, data = read_samples(file, fields)
    if not save:
        return ok_response(preview)
    if not confirmed:
        raise AppError("请确认数据已脱敏且允许用于评测")
    if not data or (preview["invalid"] and not skip_invalid):
        raise AppError("请修正错误行或选择跳过，至少保留一条有效样本")
    if dataset_id is not None:
        ds = dataset(db, dataset_id)
        ds.updated = utcnow_naive()
    else:
        if not name.strip():
            raise AppError("请填写数据集名称")
        ds = ImportedDataset(name=name.strip())
        db.add(ds)
        db.flush()
    db.add_all(Sample(dataset_id=ds.id, data=row) for row in data)
    db.commit()
    return ok_response({"id": ds.id, "count": len(data)})


@router.get("/{dataset_id}")
def detail(dataset_id: int, db: Session = Depends(get_db)):
    ds = dataset(db, dataset_id)
    return ok_response(
        {"id": ds.id, "name": ds.name, "samples": [dict(id=r.id, **r.data) for r in samples(db, ds.id)]}
    )


@router.get("/{dataset_id}/export")
def export(dataset_id: int, db: Session = Depends(get_db)):
    ds = dataset(db, dataset_id)
    return excel(sample_rows([r.data for r in samples(db, ds.id)]), "dataset")


@router.put("/{dataset_id}/{sample_id}")
@router.delete("/{dataset_id}/{sample_id}")
def change(
    dataset_id: int,
    sample_id: int,
    request: Request,
    payload: SampleData | None = None,
    confirmed: bool = False,
    db: Session = Depends(get_db),
):
    ds = dataset(db, dataset_id)
    row = db.get(Sample, sample_id)
    if not row or row.dataset_id != ds.id:
        raise AppError("样本不存在", 404)
    if request.method == "DELETE":
        db.delete(row)
    elif not confirmed:
        raise AppError("请确认修改后的样本已脱敏且允许用于评测")
    elif payload is not None:
        row.data = payload.model_dump()
    else:
        raise AppError("请填写样本")
    ds.updated = utcnow_naive()
    db.commit()
    return ok_response({"id": sample_id})
