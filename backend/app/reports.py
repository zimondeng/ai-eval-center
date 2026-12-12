from collections import Counter
from statistics import mean

from sqlalchemy import select

from app.common.errors import AppError
from app.datasets import sample_rows
from app.db.models import EvaluationItem


def info(task):
    return {
        "id": task.id,
        "name": task.name,
        "dataset_id": task.dataset_id,
        "dataset_name": task.dataset_name,
        "model": task.model["name"] if task.model else "规则评测",
        "threshold": task.threshold,
        "status": task.status,
        "done": task.done,
        "total": task.total,
        "created": task.created,
    }


def items(db, task):
    data = []
    for item in db.scalars(
        select(EvaluationItem)
        .where(EvaluationItem.evaluation_id == task.id)
        .order_by(EvaluationItem.id)
    ):
        row = dict(
            sample=item.sample,
            sample_id=item.sample_id,
            **(item.result or {"status": "pending", "scores": {}}),
        )
        if row["status"] == "scored":
            row["status"] = "passed" if row["score"] >= task.threshold else "rejected"
        data.append(row)
    return data


def averages(rows, metrics):
    def stats(values):
        return {"count": len(values), "value": round(mean(values), 2) if values else None}

    result = {"overall": stats([r["score"] for r in rows if "score" in r])}
    for m in metrics:
        key = m["code"]
        result[key] = stats([r["scores"][key]["score"] for r in rows if key in r["scores"]])
    return result


def report(db, task):
    rows = items(db, task)
    counts = Counter(r["status"] for r in rows)
    stats = averages(rows, task.metrics)
    n = stats["overall"]["count"]
    return dict(
        **info(task),
        metrics=task.metrics,
        rows=rows,
        stats=stats,
        counts=counts,
        rate=round(100 * counts["passed"] / n, 2) if n else None,
    )


def summary_rows(report):
    yield ["任务", report["name"]]
    yield ["数据集", report["dataset_name"]]
    yield ["评分模型", report["model"]]
    yield ["及格分数", report["threshold"]]
    yield ["样本数", report["total"]]
    yield ["评测失败", report["counts"]["failed"]]
    yield ["通过率 (%)", report["rate"]]
    yield ["指标", "平均分", "有效样本数", "版本", "权重", "评分标准"]
    overall = report["stats"]["overall"]
    yield ["综合得分", overall["value"], overall["count"]]
    for m in report["metrics"]:
        metric = report["stats"][m["code"]]
        yield [
            m["name"],
            metric["value"],
            metric["count"],
            m["version"],
            m["weight"],
            m["instructions"],
        ]


def export_rows(task, rows):
    status = {
        "passed": "通过",
        "rejected": "未通过",
        "failed": "评测失败",
        "na": "不适用",
        "pending": "未评测",
    }
    samples = sample_rows([r["sample"] for r in rows])
    columns = [
        f"{m['name']} v{m['version']} {suffix}" for m in task.metrics for suffix in ("得分", "依据")
    ]
    yield [*next(samples), "任务", "评分模型", "及格分", "综合得分", "状态", "异常", *columns]
    for r, values in zip(rows, samples):
        cells = []
        for m in task.metrics:
            result = r["scores"].get(m["code"], {})
            cells.extend([result.get("score"), result.get("reason")])
        yield [
            *values,
            task.name,
            info(task)["model"],
            task.threshold,
            r.get("score"),
            status[r["status"]],
            r.get("error"),
            *cells,
        ]


def compare(db, left, right):
    def signature(task):
        return task.model, task.threshold, sorted(task.metrics, key=lambda m: m["code"])

    if left.id == right.id or left.status == "running" or right.status == "running":
        raise AppError("请选择两个已结束的任务")
    if signature(left) != signature(right):
        raise AppError("评分模型、指标版本、权重或及格分不同，无法直接对比")
    first, second = items(db, left), items(db, right)

    # An optional external ID may have been omitted in one of the files.
    common_ids = {r["sample"]["code"].strip() for r in first} & {
        r["sample"]["code"].strip() for r in second
    }
    common_ids.discard("")
    questions_a = Counter(r["sample"]["question"] for r in first)
    questions_b = Counter(r["sample"]["question"] for r in second)

    def identity(r):
        if left.dataset_id == right.dataset_id:
            return r["sample_id"]
        return (
            ("code", r["sample"]["code"].strip())
            if r["sample"]["code"].strip() in common_ids
            else ("question", r["sample"]["question"])
        )

    ca, cb = Counter(map(identity, first)), Counter(map(identity, second))
    by_key = {identity(b): b for b in second if cb[identity(b)] == 1}
    pairs = []
    fields = {"question"}.union(*(m["needs"] for m in left.metrics))
    for a in first:
        key = identity(a)
        b = by_key.get(key)
        if ca[key] != 1 or not b or "score" not in a or "score" not in b:
            continue
        if isinstance(key, tuple) and key[0] == "question":
            if questions_a[key[1]] != 1 or questions_b[key[1]] != 1:
                continue
            if a["sample"]["code"].strip() and b["sample"]["code"].strip():
                continue
        if any(a["sample"][k] != b["sample"][k] for k in fields):
            continue
        pairs.append((a, b))
    if not pairs:
        raise AppError("没有匹配的有效样本，请检查编号、重复问题、参考信息或失败记录")
    changes = [
        {
            "question": a["sample"]["question"],
            "before": a["sample"]["answer"],
            "after": b["sample"]["answer"],
            "old": a["score"],
            "new": b["score"],
            "delta": round(b["score"] - a["score"], 2),
        }
        for a, b in pairs
    ]
    return {
        "left": averages([a for a, _ in pairs], left.metrics),
        "right": averages([b for _, b in pairs], right.metrics),
        "metrics": left.metrics,
        "excluded": [len(first) - len(pairs), len(second) - len(pairs)],
        "changes": sorted(changes, key=lambda c: c["delta"]),
    }
