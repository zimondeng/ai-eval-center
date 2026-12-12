---
name: "AI 评测中心 (AI Evaluation Center)"
description: "以数据集为入口的问答评测工作区"
author: "zimondeng"
colors:
  page-bg: "#F7F9FC"
  card-bg: "#FFFFFF"
  panel-bg: "#F8FAFC"
  primary: "#1D4ED8"
  primary-hover: "#1E40AF"
  primary-active: "#1E3A8A"
  primary-subtle: "#EFF6FF"
  text-primary: "#0F172A"
  text-secondary: "#475569"
  text-tertiary: "#64748B"
  border-subtle: "#E2E8F0"
  border-strong: "#CBD5E1"
  success: "#15803D"
  success-subtle: "#F0FDF4"
  warning: "#B45309"
  warning-subtle: "#FFFBEB"
  danger: "#B91C1C"
  danger-subtle: "#FEF2F2"
  neutral-badge: "#475569"
  neutral-subtle: "#F1F5F9"
typography:
  headline:
    fontFamily: "Inter, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei UI', system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.4
  title:
    fontFamily: "Inter, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei UI', system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.5
  body:
    fontFamily: "Inter, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei UI', system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.57
  label:
    fontFamily: "Inter, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei UI', system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.4
  mono:
    fontFamily: "'JetBrains Mono', 'Cascadia Mono', 'SFMono-Regular', Consolas, ui-monospace, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.5
rounded:
  sm: "4px"
  md: "6px"
  lg: "8px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.card-bg}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  button-secondary:
    backgroundColor: "{colors.card-bg}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  card-surface:
    backgroundColor: "{colors.card-bg}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.lg}"
    padding: "16px 20px"
---


# AI 评测中心界面规范

用户从一份问答文件开始，完成导入、发起评测、查看报告和定位问题样本。页面使用 Vue 3 和 Element Plus。业务术语见 [GLOSSARY.md](GLOSSARY.md)。

## 页面与主操作

| 页面 | 主操作 | 默认内容 |
| --- | --- | --- |
| 数据集 | 导入数据集 | 搜索、标签筛选、样本数、更新时间、开始评测 |
| 数据集详情 | 开始评测 | 样本预览、搜索、编辑、追加和导出 |
| 评测任务 | 新建评测 | 状态、进度、评分模型、创建时间，勾选两项可对比 |
| 评测报告 | 导出报告 | 综合得分、通过率、有效样本、失败数、各项得分、样本明细 |
| 评测指标 | 新建指标 | 内置指标可复制和试评，自定义指标可编辑和查看版本 |
| 系统设置 | 添加评分模型 | 模型名称、评分方式、默认模型和编辑入口 |

## 布局和交互

- 首页为数据集。左侧依次放数据集、评测任务、评测指标，底部放系统设置和账号操作。侧栏可折叠。通过任务进入报告，保留返回任务列表的入口。
- 使用浅灰画布、白色表面、细分隔线和 6 至 10 像素圆角。主按钮、当前导航和链接使用蓝色。正文 14 像素，表格数字使用等宽数字。色彩变量见 `web/src/styles/tokens.css`。
- 用业务语言标注字段。新建任务自动填写名称、带入数据集、推荐指标和默认模型。权重、抽样和及格分放进高级设置。缺少字段时在指标旁显示原因。
- 导入预览显示文件名、映射、前五行、有效行数和错误原因。用户主动勾选跳过错误行，并确认数据已脱敏且允许用于评测。删除样本和停止任务前需确认。
- 报告使用百分制和水平条形图。无有效得分显示「—」。状态始终用文字区分通过、未通过、不适用、评测失败和未评测。样本详情只显示可用的评分依据。
- 保留键盘操作、可见焦点、表单标签和图标按钮的可访问名称。正文对比度至少 4.5:1。窄屏自动折叠侧栏，表单改为单列，宽表格在自身容器内滚动。加载、空数据、提交中和请求失败应分别给出反馈。
