# 🏥 灵枢智能客服平台

> 从基础 CRUD 到 AI Agent 的完整进阶项目

## 功能概览

| 模块 | 说明 |
|------|------|
| 工单管理 | 创建、筛选、分页、状态流转 |
| 分类 / 快捷回复 | 工单分类与模板回复 |
| 用户认证 | JWT 登录、角色权限（admin / agent / user） |
| 知识库 | 文档上传、切片、关键词检索 |
| AI 问答 | RAG + DeepSeek 流式对话 |
| AI Agent | ReAct 多工具（查知识库、建工单、查状态） |

## 启动

```bash
pip install -r requirements.txt
cp .env.example .env   # 填入 DEEPSEEK_API_KEY
uvicorn app.main:app --reload --port 8000
```

- 首页（工单管理）：http://localhost:8000/
- AI 问答：http://localhost:8000/chat
- Agent 模式：http://localhost:8000/agent
- API 文档：http://localhost:8000/docs

首次启动自动创建管理员账号，默认 `admin / admin123`（可通过 `ADMIN_INITIAL_PASSWORD` 环境变量修改）。

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | — |
| `DEEPSEEK_BASE_URL` | API 地址 | `https://api.deepseek.com` |
| `AI_MODEL` | 模型名称 | `deepseek-chat` |
| `ADMIN_INITIAL_PASSWORD` | 初始管理员密码 | `admin123` |
| `ALLOW_PUBLIC_REGISTER` | 是否允许公开注册 | `true` |
| `CORS_ORIGINS` | 允许的跨域来源 | `localhost:8000` |
| `AI_RATE_LIMIT` | AI 接口每分钟请求上限 | `30` |

## 角色权限

| 操作 | user | agent | admin |
|------|:----:|:-----:|:-----:|
| 创建工单 / AI 对话 | ✓ | ✓ | ✓ |
| 查看自己的工单 | ✓ | ✓ | ✓ |
| 查看全部工单 / 编辑工单 | | ✓ | ✓ |
| 知识库读写 | | ✓ | ✓ |
| 删除工单 / 分类 / 知识库 | | | ✓ |
| 用户管理 | | | ✓ |

## 项目结构

```
ling-shu/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── database.py          # JSON 持久化存储
│   ├── json_store.py        # 通用 JSON 存储（防抖写入）
│   ├── deps.py              # 权限依赖
│   ├── rate_limit.py        # AI 接口限流
│   ├── middleware.py        # JWT 认证中间件
│   ├── models.py            # Pydantic 数据模型
│   ├── routers/             # API 路由
│   ├── services/            # 业务逻辑（LLM、RAG、Agent、Auth）
│   └── static/              # 前端页面 + common.js
├── data/                    # 运行时 JSON 数据（users.json 勿提交）
├── requirements.txt
└── .env.example
```

## API 列表

| 方法 | 路径 | 说明 |
|:---:|:---|:---|
| POST | /api/v1/auth/login | 登录 |
| POST | /api/v1/auth/register | 注册 |
| GET | /api/v1/auth/me | 当前用户 |
| POST | /api/v1/tickets | 创建工单 |
| GET | /api/v1/tickets | 查询工单列表 |
| PUT | /api/v1/tickets/{id} | 更新工单（agent+） |
| DELETE | /api/v1/tickets/{id} | 删除工单（admin） |
| POST | /api/v1/knowledge/documents | 上传知识文档 |
| POST | /api/v1/chat | AI 智能问答（流式） |
| POST | /api/v1/agent/chat | Agent 对话（SSE） |

完整接口见 Swagger：http://localhost:8000/docs
