from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile

from fastapi import Response, UploadFile
from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, WriteOnlyCell
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.common.errors import AppError

COLUMNS = {
    "code": "样本编号",
    "question": "问题",
    "answer": "实际回答",
    "reference": "参考答案",
    "context": "参考上下文",
    "tags": "标签",
}
ALIASES = {
    "code": ("id", "case_code"),
    "question": ("query", "input_text", "用户咨询内容", "用户问题"),
    "answer": ("actual_output", "response", "机器人回复", "AI回答", "回答"),
    "reference": ("expected_output", "标准答案", "人工标注答案"),
    "context": ("reference_contexts_json", "上下文"),
    "tags": ("tag",),
}


class SampleData(BaseModel):
    model_config = ConfigDict(str_max_length=32767, extra="forbid")
    question: str = Field(min_length=1, pattern=r"\S")
    answer: str = Field(min_length=1, pattern=r"\S")
    code: str = ""
    reference: str = ""
    context: str = ""
    tags: str = ""
    extra: dict[str, str] = Field(default_factory=dict, max_length=100)


def _text(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    return "" if value is None else str(value)


def _rows(file: UploadFile, errors: list):
    suffix = Path(file.filename or "").suffix.lower()
    if (file.size or 0) > 20 * 1024**2:
        raise AppError("文件不能超过 20 MB")
    if suffix == ".xlsx":
        with ZipFile(file.file) as archive:
            if sum(i.file_size for i in archive.infolist()) > 100 * 1024**2:
                raise AppError("工作簿解压后超过 100 MB，请分批导入")
        book = load_workbook(file.file, read_only=True, data_only=True, keep_links=False)
        try:
            sheet = book.worksheets[0]
            if (sheet.max_column or 0) > 100 or (sheet.max_row or 0) > 10001:
                raise AppError("每次最多导入 100 列、10000 条样本")
            yield from _tabular(sheet.values, errors)
        finally:
            book.close()
    elif suffix in (".jsonl", ".csv"):
        stream = io.StringIO(file.file.read().decode("utf-8-sig"), newline="")
        if suffix == ".csv":
            yield from _tabular(csv.reader(stream, strict=True), errors)
        else:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict) or not row or any(not key.strip() for key in row):
                        raise ValueError
                    yield number, {key: _text(value) for key, value in row.items()}
                except ValueError:
                    errors.append(f"第 {number} 行必须是有效的 JSON 对象")
    else:
        raise AppError("请选择 Excel (.xlsx)、CSV 或 JSONL 文件")


def _tabular(rows, errors):
    headers = [_text(h).strip() for h in next(rows, [])]
    if not headers or not all(headers) or len(set(headers)) != len(headers):
        raise AppError("首行需要填写完整且不重复的列名")
    for number, values in enumerate(rows, 2):
        if not any(value is not None and value != "" for value in values):
            continue
        if len(headers) != len(values):
            errors.append(f"第 {number} 行列数与表头不一致")
        else:
            yield number, dict(zip(headers, map(_text, values)))


def read_samples(file: UploadFile, mapping: dict[str, str] | None):
    errors, rows, columns = [], [], {}
    try:
        for number, row in _rows(file, errors):
            columns.update(dict.fromkeys(row))
            rows.append((number, row))
            if len(columns) > 100 or len(rows) > 10000:
                raise AppError("每次最多导入 100 列、10000 条样本")
    except AppError:
        raise
    except Exception as exc:
        raise AppError("无法读取文件，请检查工作簿格式或使用 UTF-8 编码") from exc
    if not rows:
        raise AppError(errors[0] if errors else "文件没有样本")
    if mapping is None:
        mapping = {
            k: next((h for h in columns if h in (k, label, *ALIASES[k])), "")
            for k, label in COLUMNS.items()
        }
    chosen = [v for v in mapping.values() if v]
    if (
        mapping.keys() - COLUMNS.keys()
        or set(chosen) - columns.keys()
        or len(chosen) != len(set(chosen))
    ):
        raise AppError("请为不同字段选择不同的文件列")
    samples = []
    for number, row in rows:
        fields = {k: row.get(h, "") for k, h in mapping.items()}
        try:
            sample = SampleData(**fields, extra={k: v for k, v in row.items() if k not in chosen})
        except ValidationError:
            errors.append(f"第 {number} 行缺少问题或实际回答，或字段超过 32767 字符")
        else:
            samples.append(sample.model_dump())
    preview = {
        "columns": list(columns),
        "mapping": mapping,
        "rows": [row for _, row in rows[:5]],
        "valid": len(samples),
        "invalid": len(errors),
        "errors": errors[:50],
    }
    return preview, samples


def _write_sheet(sheet, rows):
    sheet.freeze_panes = "A2"
    for row in rows:
        cells = []
        for value in row:
            if isinstance(value, str):
                # Never interpret an imported answer as an Excel formula.
                value = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", value))
                value.data_type = "s"
            cells.append(value)
        sheet.append(cells)


def excel(rows, filename, summary=None):
    workbook = Workbook(write_only=True)
    _write_sheet(workbook.create_sheet("样本"), rows)
    if summary is not None:
        _write_sheet(workbook.create_sheet("评测汇总"), summary)
    buf = io.BytesIO()
    workbook.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}.xlsx"'},
    )


def sample_rows(samples):
    extras = list(dict.fromkeys(k for s in samples for k in s["extra"]))
    yield [*COLUMNS.values(), *[f"自定义·{key}" if key in COLUMNS.values() else key for key in extras]]
    for s in samples:
        yield [*(s[k] for k in COLUMNS), *(s["extra"].get(k, "") for k in extras)]
