# AGENTS.md

## 交互与工作流规范

- **语言**：与用户交互时尽量使用中文，包括思考过程。
- **先规划后编码**：执行任何代码修改任务前，必须先给出实现方案并征得用户确认后再动手改动，严禁未经确认直接改代码（用户明确要求直接实施的除外）。
- **自动提交**：每个完整任务完成并验证通过后，自动将本次改动提交至 Git（遵循 Conventional Commits，仅本地 commit，不主动 push）。
- **注释**：禁用 99% 的注释，严禁添加描述代码功能的注释；仅在违反常规、存在隐蔽陷阱或特殊兼容处理时写简短注释说明原因。

## 项目概览

这是一个前后端分离的 Demo / 原型验证项目。在此完成验证与实现的功能将作为参考样例交付公司用于生产环境落地，代码与结构应保持清晰、规范、易于迁移：
- `backend/`：Python (>=3.11) + Django 5.2 + DRF + SimpleJWT + `drf-spectacular`，使用 `uv` 管理依赖。业务应用位于 `backend/apps/`，配置位于 `backend/config/`。
- `frontend/`：JavaScript + Vue 3 + Vite + Pinia + Vue Router + Element Plus（已全局注册组件与图标），使用 `npm` 管理依赖。

## 关键约定

### 后端
- 所有 Python/Django 命令通过 `cd backend && uv run ...` 或根目录 `Makefile` 执行；新增依赖使用 `cd backend && uv add <pkg>`，不要使用系统 `pip`。
- 项目使用自定义用户模型 `accounts.User`，关联或查询用户时应通过 `settings.AUTH_USER_MODEL` / `get_user_model()` 引用。
- DRF 全局默认权限为 `IsAuthenticated`（JWT + Session 鉴权）；公开接口必须显式声明 `AllowAny`。
- 修改 Model 后需执行 `make makemigrations && make migrate`。
- 新增 App 需注册到 `backend/config/settings.py` 的 `INSTALLED_APPS`，并在 `backend/config/urls.py` 挂载路由。

### 前端
- 接口请求统一使用 `frontend/src/api/http.js`：已配置 `baseURL: '/api'`（Vite 代理至 `127.0.0.1:8000`），自动携带 Bearer Token、处理 401 无感刷新并全局弹窗提示错误；响应拦截器直接返回 `response.data`。
- 新增业务页面需同步在 `frontend/src/router/index.js`（`MainLayout` 子路由）和 `frontend/src/layouts/MainLayout.vue` 菜单中注册。

## 验证命令

- 后端测试：`make test`
- 后端代码检查与格式化：`make lint` / `make format`（Ruff，行宽 100）、`make typecheck`（ty）
- 前端检查与构建：`cd frontend && npm run lint && npm run build`
- Git pre-commit 钩子：`make pre-commit`（提交时自动检查后端 Ruff/ty 与前端 ESLint/Prettier）
- 常用开发命令：`make dev`（前后端同时启动，演示账号 `admin` / `admin123`）、`make seed`
