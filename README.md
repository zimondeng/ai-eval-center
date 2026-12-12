# AI 评测中心

导入已有问答，选择指标，查看每条回答的评分并导出 Excel。支持 System One、兼容 OpenAI 的通用大模型和本地规则。登录后从「数据集」开始，无需连接被测应用或业务数据库。

## 本地启动

在项目根目录使用 Python 3.11+ 和 Node.js 20+。下例在 PowerShell 中用本地 SQLite 创建独立的体验环境。已有部署继续使用现有的 `DATABASE_URL`。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm ci --prefix web
npm run build --prefix web
$env:DATABASE_URL = 'sqlite:///./eval-local.db'
$env:DEFAULT_ADMIN_PASSWORD = Read-Host '首次初始化的管理员密码' -MaskInput
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18200
```

访问 `http://127.0.0.1:18200`，用 `admin` 和初始化密码登录。首次体验可以按[操作手册](docs/05-user-manual-and-guide.md)创建一条本地规则，无需模型密钥。

## 升级与验证

默认启动时自动创建缺失表。关闭自动初始化的 MySQL 部署需执行 [建表脚本](docs/sql/01_schema.sql) 中从 `ev_imported_dataset` 开始的五条建表语句。原有实验记录仍在原表中，可通过原接口查询。新工作区只展示文件导入的数据集及其评测任务。

后端在 `backend` 目录执行 `python -m pytest -q`。前端执行 `npm run test:unit --prefix web` 和 `npm run build --prefix web`。

[领域词汇](GLOSSARY.md) · [产品需求](docs/01-requirements-and-spec.md) · [架构](docs/02-architecture-and-design.md) · [数据库](docs/03-database-design.md) · [API](docs/04-api-specification.md) · [架构决策](docs/adr/)
