# Django + Vue 3 + Element Plus 原型实验模板

一套开箱即用的前后端分离模板项目，适合快速开展原型实验与 Django / Vue 生态插件试用。

## 技术栈

- **后端 (`backend/`)**：Python (`uv`) + Django + Django REST Framework + `drf-spectacular` (Swagger/ReDoc) + `djangorestframework-simplejwt` + 自定义 `User` 模型 + SQLite (`django-environ` 可随时切换 PostgreSQL) + `ruff`
- **前端 (`frontend/`)**：JavaScript (`npm`) + Vite + Vue 3 + Vue Router + Pinia + Axios + Element Plus（全局引入 + 图标库）

## 目录结构

```text
django-demo/
├── Makefile                  # 常用开发命令
├── backend/                  # Django + DRF 后端（uv 管理）
│   ├── pyproject.toml        # Python 依赖与 Ruff 配置
│   ├── .env.example          # 环境变量模板
│   ├── manage.py
│   ├── config/               # Django 核心配置与根路由
│   └── apps/
│       ├── accounts/         # 自定义 User 模型 & JWT 认证接口
│       └── notes/            # 「实验笔记」CRUD 示例 & seed_demo 命令
└── frontend/                 # Vue 3 + Element Plus 前端
    ├── vite.config.js        # Vite 配置（/api 代理到 :8000）
    └── src/
        ├── api/              # Axios 封装（JWT 自动携带与无感刷新）
        ├── stores/           # Pinia 状态管理
        ├── router/           # 路由与登录守卫
        ├── layouts/          # 极简后台布局（侧边栏 + 顶栏）
        └── views/            # 登录页、实验笔记、Playground 实验页
```

## 快速开始

### 1. 一键初始化

```bash
make setup
```

该命令会自动完成：
1. 复制 `backend/.env.example` 为 `backend/.env`（若不存在）
2. 安装后端 Python 依赖（`uv sync`）
3. 执行数据库迁移并写入演示数据（账号 `admin` / `admin123` + 3 条示例笔记）
4. 安装前端依赖（`npm install`）

### 2. 启动开发服务

```bash
# 同时启动前后端
make dev

# 或分别启动
make backend   # http://127.0.0.1:8000
make frontend  # http://127.0.0.1:5173
```

### 3. 常用入口

- **前端页面**：<http://localhost:5173>（演示账号：`admin` / `admin123`）
- **Swagger UI 文档**：<http://127.0.0.1:8000/api/docs/>
- **ReDoc 文档**：<http://127.0.0.1:8000/api/redoc/>
- **Django Admin**：<http://127.0.0.1:8000/admin/>
- **健康检查**：<http://127.0.0.1:8000/api/health/>

## 如何快速新增一个实验模块

### 前端新增页面
1. 在 `frontend/src/views/` 新建 `.vue` 文件（或直接在 `PlaygroundView.vue` 中试验）。
2. 在 `frontend/src/router/index.js` 的 `MainLayout` 子路由中注册路由。
3. 在 `frontend/src/layouts/MainLayout.vue` 的 `el-menu` 中增加对应菜单项。

### 后端新增 App / 插件
1. 使用 `cd backend && uv add <package>` 安装插件。
2. 在 `backend/apps/` 下新建应用并注册到 `backend/config/settings.py` 的 `INSTALLED_APPS`。
3. 在 `backend/config/urls.py` 下挂载路由，`/api/docs/` 会自动收录新接口。

## 常用命令

```bash
make test       # 运行后端单元测试
make lint       # 运行 Ruff 检查
make format     # 使用 Ruff 格式化后端代码
make typecheck  # 运行 ty 类型检查
make pre-commit # 手动全量运行 pre-commit 钩子
make seed       # 重新执行幂等演示数据填充
```
