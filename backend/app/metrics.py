from typing import Literal

import regex
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MetricVersion


class Metric(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["model", "contains", "exact", "regex", "length"] = "model"
    instructions: str = Field(default="", max_length=4000)
    needs: list[Literal["reference", "context"]] = Field(default_factory=list, max_length=2)
    criteria: list[str] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def check(self):
        if self.kind == "exact":
            self.needs = ["reference"]
            self.instructions = ""
        elif not self.instructions:
            raise ValueError("请填写评分标准或规则")
        if self.kind == "length" and not (
            self.instructions.isdecimal() and 0 < int(self.instructions) <= 32767
        ):
            raise ValueError("长度上限必须是 1 到 32767 的整数")
        if self.kind == "regex":
            try:
                regex.compile(self.instructions)
            except (regex.error, OverflowError, RecursionError) as exc:
                raise ValueError("正则表达式无效") from exc
        if self.kind != "model":
            self.criteria = []
            if self.kind != "exact":
                self.needs = []
        if self.criteria and (
            len(self.criteria) < 2
            or not all(self.criteria)
            or len(set(self.criteria)) != len(self.criteria)
        ):
            raise ValueError("量表需要至少两个不同的档位")
        return self


DEFAULTS = [
    ("relevance", "回答相关性", "回答是否切题且直接回应用户问题？", []),
    ("correctness", "回答正确性", "回答的事实和结论是否与参考答案一致？", ["reference"]),
    ("completeness", "回答完整性", "回答是否覆盖参考答案的所有关键内容？", ["reference"]),
    ("faithfulness", "回答忠实度", "回答中的每个事实是否都有参考上下文支持？", ["context"]),
    ("clarity", "表达质量", "回答是否准确表意、清晰连贯且简洁易懂？", []),
    ("instruction", "指令遵循", "回答是否遵循问题中所有明确要求，包括格式和范围？", []),
]


def catalog(db: Session):
    items = {
        code: dict(
            code=code,
            version=1,
            builtin=True,
            **Metric(name=name, instructions=text, needs=needs).model_dump(),
        )
        for code, name, text, needs in DEFAULTS
    }
    for row in db.scalars(select(MetricVersion).order_by(MetricVersion.version)):
        items[row.code] = dict(code=row.code, version=row.version, builtin=False, **row.definition)
    return items
