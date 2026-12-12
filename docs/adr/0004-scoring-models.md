# 让两种评分模型共用评测任务和报告

[ADR 0001](0001-unified-system-one-multi-provider-kernel.md) 采用统一的 System One 协议，便于合批判别和保留原始概率，但也限制了可选的评分模型。第一阶段保留这条评分路径，同时支持通过兼容 OpenAI 的接口接入通用大模型，用户在系统设置中统一管理评分模型并指定默认模型。两种方式共用百分制报告，任务记录评分方式、模型和指标版本，只有实际返回评分依据时才展示，不能把不同评分标尺下的分差直接解释为回答质量变化。

此决定扩展了 [ADR 0003](0003-evaluate-imported-answers.md) 中的评分模型接入范围。[ADR 0002](0002-domain-agnostic-schema-with-sut-adapters-and-probability-ledger.md) 的原始概率账本仍适用于提供原始概率分布的判别结果。
