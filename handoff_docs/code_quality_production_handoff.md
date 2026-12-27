# Code Quality 工程配置与基线规则管理 — 生产环境迁移与适配交接文档

> **目标读者**：公司内网 Coding Agent（GLM-5.3）及负责 Review 的开发工程师
> **参考原型仓库**：本仓库（`backend/apps/code_quality/` + `frontend/src/views/CodeQualityProjectsView.vue` + `frontend/src/views/RuleBaseView.vue`）
> **核心目标**：在不改动生产库既有表结构的前提下，将原型中已验证通过的「Code Quality 工程配置管理」与「基线规则管理」前后端功能，安全、规范地重新实现并适配到公司生产环境中。

> [!WARNING]
> **重要前提：原型中的表名与字段名仅供参考，可能与生产环境存在差异！**
> 原型中的表名（如 `tbl_code_quality_project_info`、`tbl_rule_base`、`tbl_summary_group`）和各字段名（如 `auto_id`、`whitebox_rule_set_id`、`new_rule_expire`、`sub_group`、`support_tools` 等）均是基于记忆整理的原型命名，**与公司生产库/生产代码中的实际命名可能不完全一致**（包括拼写、大小写、前缀、字段类型、枚举值、主键名，甚至多出或缺少部分字段）。
> **实施时一律以公司生产环境的真实表结构（DDL / 现有 Model）为准**：
> - 在 Step 0 必须先通过搜索生产代码或查看真实 DDL，建立一份完整的**《原型名称 → 生产真实名称映射表》**（涵盖表名、主键、字段名、类型与枚举值）并经人工确认；
> - 后端 Model、ORM 查询、Serializer、CSV 列头以及前端字段绑定均需按生产真实命名进行适配，**绝不可生搬硬套原型命名**，更不得通过改表来迎合原型。

---

## 1. 给 GLM-5.3 Agent 的执行纪律与红线

在执行本交接任务时，你**必须**严格遵守以下规则，不得跳过或自行变通：

1. **严禁直接改代码，先做 Step 0 环境探测**：在编写任何业务代码之前，必须先扫描公司生产仓库，输出《生产环境差异对照表》并经人工确认后再动工。
2. **严禁破坏生产表结构**：
   - 生产库中 `tbl_code_quality_project_info`、`tbl_rule_base`、`tbl_summary_group` 均为既有生产表，迁移成本与风险高，**严禁新增/删除/重命名字段、严禁把弱关联改成外键约束、严禁生成 `AlterField` / `RemoveField` / `DeleteModel` 等破坏性迁移**。
   - 若生产仓库中已有对应 Model，**直接复用现有 Model**；若无对应 Model 但数据库表已存在，在 `Meta` 中设置 `managed = False` 与 `db_table = "<实际表名>"`，字段定义必须与生产库真实 `SHOW CREATE TABLE` / DDL 100% 对齐。
3. **5000 行量级性能红线**：
   - 生产环境单个 `search_version` 对应约 **4000~5000 行工程配置** 与 **约 5000 条基线规则**。
   - 严禁在前端一次性拉取全量列表；所有列表接口必须分页（默认 `page_size=20`，最大 `200`）。
   - 严禁在列表序列化器中逐行查库（N+1 问题）；规则集存在性与规则数必须按当前页批量一次查询并注入 `serializer.context`。
   - 所有批量写入/替换/克隆操作必须使用 `queryset.iterator(chunk_size=1000)` + `bulk_create/bulk_update(..., batch_size=1000)` + `transaction.atomic()`。
4. **分阶段小步提交**：严格按本文档第 8 节的 6 个阶段依次推进，**每完成一个阶段运行对应检查与测试，通过后再进入下一阶段**，不要试图在一个回合内修改全部前后端文件。
5. **批量高危操作必须支持预检（`dry_run`）**：批量修改、批量查找替换、批量删除、跨版本克隆、清理过期新规则均须支持 `dry_run: true`，前端必须先调用预检展示受影响条数或变更前后 diff，再由用户二次确认后执行。

---

## 2. Step 0：生产环境差异探测清单（动工前必做）

请先在公司生产仓库中核查以下 8 项，整理成表格向开发者汇报并确认：

| # | 探测项 | 核查内容 | 适配决策 |
| --- | --- | --- | --- |
| 1 | 生产库真实表名与 DDL（最高优先级） | **不要假设原型表名/字段名完全准确**。在生产代码与数据库中定位对应的「工程配置表」「基线规则表」「组件汇总分组表」，核对真实表名、主键名、每个字段的真实名称/类型/长度/默认值/`NULL` 约束/枚举取值，以及生产表中是否存在原型未列出的额外字段 | 输出**《原型 → 生产表名与字段名映射表》**并经人工确认；所有代码严格以生产真实命名为准；若 `new_rule_expire` 为 `DATE` 或 `VARCHAR`、或枚举值不同，需同步适配解析与前端表单 |
| 2 | 现有 Model 情况 | 搜索生产代码中是否已定义上述三张表的 Django Model | 已有则复用；没有则新建 `managed = False` 的 Model |
| 3 | 数据库引擎与时区 | 确认是 MySQL / PostgreSQL / 其他，以及 `settings.USE_TZ`（`True` 或 `False`） | 若 `USE_TZ = False`，时间比较统一用 `datetime.now()` / `timezone.now()`（不带 tzinfo），避免 naive/aware 混用报错 |
| 4 | 后端框架版本 | 确认 Python、Django、DRF 版本及分页/统一响应包装规范（例如是否统一返回 `{code, msg, data}`） | 按生产规范包装响应体与分页字段，前端 `api/codeQuality.js` 同步适配解包逻辑 |
| 5 | 鉴权与权限控制 | 确认生产环境的权限类（RBAC、角色权限、部门数据隔离、是否需记录操作审计日志） | 将原型默认的 `IsAuthenticated` 替换为生产权限类；高危批量接口按需接入审计日志 |
| 6 | 路由前缀与 App 归属 | 确认新接口应挂在独立 App 还是已有质量平台 App，以及 URL 前缀规范 | 保持 REST 路径清晰，避免与既有接口冲突 |
| 7 | 前端技术栈 | 确认 Vue 版本（Vue 2 / Vue 3）、UI 组件库（Element Plus / Element UI / Ant Design Vue）、HTTP 工具、路由与侧边栏菜单注册方式 | 按生产前端规范重写页面组件，保留全部核心交互能力 |
| 8 | 定时任务调度体系 | 确认生产环境定时任务使用 Celery Beat、APScheduler、Crontab 还是平台任务调度 | 将 `cleanup_expired_new_rules` 封装为可被生产调度器调用的独立函数 + Management Command |

---

## 3. 原型参考代码地图

生产适配时请直接对照阅读本仓库以下文件：

### 后端 (`backend/apps/code_quality/`)
| 文件 | 职责与核心内容 |
| --- | --- |
| `models.py` | `SummaryGroup` (`tbl_summary_group`)、`CodeQualityProjectInfo` (`tbl_code_quality_project_info`)、`RuleBase` (`tbl_rule_base`, PK=`auto_id`) 及联合索引定义 |
| `services.py` | 全部核心运维逻辑：`normalize_csv_tokens`、`apply_csv_token_update`、`get_valid_rule_set_map`、`batch_replace_queryset`、`clone_projects_to_version`、`clone_rules_to_version`、`cleanup_expired_new_rules`、`extend_rule_expire`、CSV 导入导出 |
| `serializers.py` | CRUD 序列化器（含 `group_id`/`group_name` 互相回填、逗号分隔字段标准化、`rule_set_valid`/`rule_set_rule_count` 校验字段）及各批量操作请求参数校验器 |
| `views.py` | `SummaryGroupViewSet`、`CodeQualityProjectInfoViewSet`、`RuleBaseViewSet`，含 `_distinct_values`、`filter_projects_queryset`、`filter_rules_queryset` 及全部自定义 `@action` |
| `urls.py` & `pagination.py` | `DefaultRouter` 路由注册与分页配置（`page_size=20, max_page_size=200`） |
| `management/commands/cleanup_expired_new_rules.py` | 后台定时清理已过期 `new` 规则命令（支持 `--dry-run`、`--search-version`） |
| `management/commands/seed_code_quality.py` | 演示/压测数据灌入命令（支持 `--reset`、`--projects-per-version`、`--rules-per-set`） |
| `tests.py` | 涵盖筛选一致性、组件回填、去重选项、双模式批量更新、多字段子串替换、跨版本克隆、过期清理、CSV 导入导出的单元测试 |

### 前端 (`frontend/src/`)
| 文件 | 职责与核心内容 |
| --- | --- |
| `api/codeQuality.js` | 统一 API 封装（含 CSV Blob 下载和 `multipart/form-data` 上传） |
| `views/CodeQualityProjectsView.vue` | CQ 工程配置管理页（异常概览条、多维/高级筛选、跨页勾选+全量筛选双模式、批量修改、批量查找替换+diff 预览、跨版本克隆、CSV 导入导出、组件分组抽屉） |
| `views/RuleBaseView.vue` | 基线规则管理页（顶部版本与过期清理条、左侧规则集目录+关联工程数跳转、右侧规则明细表、双模式批量设/延期/清除 `new`、查找替换、克隆、CSV 导入导出） |
| `router/index.js` & `layouts/MainLayout.vue` | 路由与侧边栏菜单注册 |

---

## 4. 数据模型与字段契约（原型参考）

> [!NOTE]
> 以下表名、主键名与字段名仅为**原型参考命名**，用于表达业务语义与表间关系。落地到生产环境时，请严格对照 Step 0 产出的《原型 → 生产表名与字段名映射表》替换为生产真实名称，并妥善处理生产表中多出或不同的字段。

### 4.1 `tbl_summary_group`（组件汇总分组）
- `id`: `INT` 主键自增
- `group_name`: `VARCHAR(128)` 唯一，组件名（如 `HERT BBU`、`MARP`、`SSP`、`SAIE`）

### 4.2 `tbl_code_quality_project_info`（工程配置表）
| 字段 | 类型（原型参考） | 说明 |
| --- | --- | --- |
| `id` | `AutoField` (PK) | 主键 |
| `search_version` | `CharField(64)` | 版本，如 `27A`/`27B`/`28A` |
| `group_name` | `CharField(128)` | 组件名 |
| `group_id` | `IntegerField(null=True)` | 逻辑对应 `tbl_summary_group.id`（**弱关联，不建外键**） |
| `c_version` | `CharField(128)` | C 版本号，如 `HERT BBU 52C10` |
| `domain` | `CharField(128)` | 子 domain，默认 `Default` |
| `domain_id` | `CharField(128)` | 外部 API 获取的 domain_id |
| `data_type` | `CharField(32)` | 工程级别：`全量源码级` / `版本级` |
| `project_name` | `CharField(255)` | 工程名，如 `hert_4g`、`hert_5g` |
| `project_real_name` | `CharField(255)` | 带版本空间数字前缀的真实工程名，如 `211231234_hert_4g` |
| `source_type` | `CharField(64)` | 代码类型：`self_dev`、`self_tool`、`adapt`、`risk_mbts`、`bsdiy` 等 |
| `lan` | `CharField(64)` | 语言：`clike`、`python`、`lua` 等 |
| `sub_group` | `CharField(500)` | 逗号分隔子模块列表，如 `others,hert_others,platform` |
| `code_level` | `SmallIntegerField` | 代码级别：`1` 或 `2` |
| `whitebox_rule_set_id` | `CharField(128)` | 逻辑对应 `tbl_rule_base.whitebox_rule_set_id`（**弱关联**） |
| `support_tools` | `CharField(500)` | 逗号分隔工具列表，如 `codestyle,codemars,clang-tidy,secbrella,cmetrics` |

### 4.3 `tbl_rule_base`（基线规则表）
| 字段 | 类型（原型参考） | 说明 |
| --- | --- | --- |
| `auto_id` | `AutoField` (PK) | 自增主键（**注意主键名不是 `id`，DRF ViewSet 需设置 `lookup_field = "auto_id"`**） |
| `search_version` | `CharField(64)` | 版本 |
| `whitebox_rule_set_id` | `CharField(128)` | 基线规则集名称，如 `27B_HERT`、`27B_PYTHON` |
| `rule_name` | `CharField(255)` | 规则名称 |
| `sub_rule_name` | `CharField(255)` | 子规则名 |
| `rule_id` | `CharField(128)` | 规则 ID（用于缺失规则对比检查） |
| `type` | `CharField(32)` | `new` 表示新增规则（告警分开展示和提单），默认空字符串 `""` |
| `new_rule_expire` | `DateTimeField(null=True)` | 新规则超期时间；到期后后台任务自动将 `type` 置为空 |

### 4.4 生产数据库索引建议（若 DBA 允许在线加索引）
- `tbl_code_quality_project_info`: `(search_version, whitebox_rule_set_id)`、`(search_version, group_name)`、`(search_version, c_version)`
- `tbl_rule_base`: `(search_version, whitebox_rule_set_id)`、`(type, new_rule_expire)`

---

## 5. 后端 API 完整契约（基准前缀 `/api/code-quality/`）

### 5.1 组件分组 `/summary-groups/`
- `GET /summary-groups/?all=true&search=...`：支持分页或 `?all=true` 返回全量下拉选项，每条附带 `project_count`（按 `group_id` 一次性聚合，避免 N+1）。
- `POST /summary-groups/`、`PATCH /summary-groups/<id>/`、`DELETE /summary-groups/<id>/`。

### 5.2 工程配置 `/projects/`
- **列表 `GET /projects/`**：
  - 查询参数：`page`、`page_size`、`search`、`search_version`、`group_name`、`group_id`、`c_version`、`domain`、`data_type`、`source_type`、`lan`、`code_level`、`whitebox_rule_set_id`、`sub_group`、`support_tools`、`rule_set_status`（`valid` / `missing` / `unbound`）。
  - 返回字段除模型全部字段外，每条附带：
    - `rule_set_valid`: `true`（规则集在同版本 `tbl_rule_base` 存在） / `false`（缺失） / `null`（未绑定）；
    - `rule_set_rule_count`: 该 `(search_version, whitebox_rule_set_id)` 在 `tbl_rule_base` 中的规则数。
- **下拉选项与异常统计 `GET /projects/filter-options/`**：
  - 接收与列表相同的筛选参数（其中选项集合按 `search_version` 范围去重返回，`summary` 按当前完整筛选条件计算）。
  - 返回：`search_versions`、`group_names`、`c_versions`、`source_types`、`lans`、`whitebox_rule_set_ids`、`defined_rule_set_ids`、`sub_groups`、`support_tools`，以及 `summary: { total_count, unbound_count, missing_rule_set_count }`。
- **新建/编辑 `POST /projects/`、`PATCH /projects/<id>/`**：
  - `sub_group`、`support_tools` 自动去空格、去重、重新以 `,` 拼接。
  - 若仅传 `group_id` 自动回填 `group_name`，仅传 `group_name` 自动回填 `group_id`。
- **双模式批量修改 `POST /projects/batch-update/`**：
  ```json
  {
    "scope": "ids | filter",
    "ids": [1, 2],
    "filters": { "search_version": "27B", "group_name": "HERT BBU" },
    "dry_run": true,
    "whitebox_rule_set_id": "27B_HERT",
    "code_level": 1,
    "data_type": "版本级",
    "lan": "clike",
    "source_type": "self_dev",
    "sub_group": "CRM,BSP",
    "sub_group_mode": "replace | add | remove",
    "support_tools": "clang-tidy",
    "support_tools_mode": "replace | add | remove"
  }
  ```
  - 返回：`{ "matched_count": 120, "updated_count": 120 }`（`dry_run=true` 时 `updated_count` 为 `0`）。
- **双模式批量查找替换 `POST /projects/batch-replace/`**：
  ```json
  {
    "scope": "ids | filter",
    "ids": [],
    "filters": { "search_version": "27B" },
    "replacements": [
      { "field": "c_version", "find": "51C10", "replace": "52C00" },
      { "field": "project_name", "find": "51c10", "replace": "52c00" }
    ],
    "dry_run": true
  }
  ```
  - 允许字段：`search_version`, `group_name`, `c_version`, `domain`, `domain_id`, `project_name`, `project_real_name`, `source_type`, `lan`, `sub_group`, `whitebox_rule_set_id`, `support_tools`。
  - **执行语义**：同一字段配置多条规则时，**按数组顺序依次链式执行**。
  - 返回：`{ "matched_count": 120, "changed_count": 45, "updated_count": 0, "previews": [{ "id": 1, "label": "...", "changes": { "c_version": { "before": "...", "after": "..." } } }] }`（最多返回前 20 条样例）。
- **双模式批量删除 `POST /projects/batch-delete/`**：入参 `{ scope, ids, filters, dry_run }`，返回 `{ matched_count, deleted_count }`。
- **跨版本克隆 `POST /projects/clone-version/`**：
  - 入参 `{ source_search_version, target_search_version, filters, replacements, dry_run }`（`replacements` 不允许再替换 `search_version`）。
  - 返回 `{ source_count, created_count, previews }`。
- **CSV 导入导出**：
  - `GET /projects/export-csv/`（带当前筛选参数，返回 UTF-8 BOM CSV）；
  - `GET /projects/import-template/`（下载模板）；
  - `POST /projects/import-csv/`（`multipart/form-data`，字段名 `file`，返回 `{ created_count, error_count, errors }`）。

### 5.3 基线规则 `/rules/`
- **左侧规则集目录聚合 `GET /rules/rule-sets/?search_version=...&search=...`**：
  - 返回数组，每项包含：`search_version`、`whitebox_rule_set_id`、`rule_count`、`new_rule_count`、`expired_new_rule_count`、`expiring_soon_count`（7 天内过期）、`project_count`（引用该规则集的工程数）。
- **统计与版本选项 `GET /rules/filter-options/?search_version=...`**：
  - 返回 `search_versions` 与 `summary: { total_rules, new_rules, expired_new_rules, expiring_soon_rules }`。
- **规则明细 CRUD `GET/POST /rules/`、`PATCH/DELETE /rules/<auto_id>/`**：
  - 筛选参数：`search`、`search_version`、`whitebox_rule_set_id`、`type`（`new` / `normal`）、`expire_status`（`active_new` / `expiring_soon` / `expired_new`）。
- **双模式批量管理 `POST /rules/batch-update/`**：
  - `action` 支持：`set_new`（设 `type="new"` + `new_rule_expire`）、`extend_expire`（按 `extend_days` 顺延或指定 `new_rule_expire`）、`clear_new`（置 `type=""`, `new_rule_expire=None`）、`set_rule_set`（修改 `whitebox_rule_set_id`）。
- **双模式批量查找替换 `POST /rules/batch-replace/`**：允许字段：`search_version`, `whitebox_rule_set_id`, `rule_name`, `sub_rule_name`, `rule_id`。
- **双模式批量删除 `POST /rules/batch-delete/`**：返回 `{ matched_count, deleted_count, affected_project_count }`，用于在删除规则集前向运维提示有多少工程正在引用该规则集。
- **跨版本/跨规则集克隆 `POST /rules/clone/`**：入参 `{ source_search_version, target_search_version, source_rule_set_id, target_rule_set_id, replacements, keep_new_flag, new_rule_expire_override, dry_run }`。
- **一键清理过期新规则 `POST /rules/cleanup-expired/`**：入参 `{ search_version, dry_run }`，返回 `{ matched_count, cleaned_count }`。
- **CSV 导入导出**：`GET /rules/export-csv/`、`GET /rules/import-template/`、`POST /rules/import-csv/`。

---

## 6. 前端页面与交互设计规范

### 6.1 CQ 工程配置管理页 (`CodeQualityProjectsView`)
1. **顶部运维概览条**：展示「当前命中工程数」「无效规则集数（红）」「未绑定规则集数（黄）」，点击异常指标一键切换 `rule_set_status` 筛选；右侧放置「跨版本克隆」「CSV 导入」「导出 CSV」「组件分组」「新建工程」。
2. **多维筛选栏**：常用行（版本、组件名、C版本号、基线规则集、规则集校验状态、关键词搜索）+ 可折叠高级筛选（工程级别、语言、代码类型、代码级别、子模块、支持工具）。支持通过 URL query（`search_version`、`whitebox_rule_set_id`）进入时自动回填筛选。
3. **跨页勾选 + 双模式批量工具栏**：
   - 使用 `Map` 按行 `id` 记忆跨页勾选；翻页后调用 `toggleRowSelection` 恢复勾选态。
   - 批量修改 / 批量查找替换 / 批量删除弹窗均提供「已勾选行（N 条）」和「当前筛选全部命中行（M 条）」切换。
   - 批量查找替换与跨版本克隆弹窗均具备**「预览变更 / 预览克隆」**按钮，表格直观展示 before → after diff。
4. **表单细节**：选择组件自动联动回填 `group_id`；`sub_group` 与 `support_tools` 使用可自由输入的多选标签组件，提交时 `.join(',')`；基线规则集列有效项可点击跳转至基线规则页定位该规则集。

### 6.2 基线规则管理页 (`RuleBaseView`)
1. **顶部版本栏**：切换 `search_version`，展示总规则/新规则/7天内过期/已过期计数；存在已过期新规则时展示「一键清理已过期新规则」按钮。
2. **左右双栏布局**：
   - 左侧规则集目录（宽约 300px）：顶部搜索框 +「全部规则集」项 + 各规则集卡片（展示规则数、新规则数、过期标红、可点击的「工程 N」跳转到工程配置页、快捷克隆/删除按钮）。
   - 右侧规则明细表：搜索框 + 类型/超期状态筛选 + 跨页勾选与双模式批量操作（批量设/延期/清除 New、批量查找替换、批量删除）+ 单条编辑弹窗（`is_new` 开关联动 `new_rule_expire` 日期时间选择器，规则集下拉使用按版本去重后的 `ruleSetNameOptions`）。

---

## 7. 关键实现陷阱与生产适配要点（Gotchas）

> [!CAUTION]
> 以下为原型开发及实测中已踩过或生产迁移极易踩到的坑，**实现时必须逐条核对**：

1. **Django `Meta.ordering` 导致 `.distinct()` 失效**：
   - 若 Model 配置了 `ordering = ["id"]` 或 `ordering = ["auto_id"]`，调用 `qs.values_list("field", flat=True).distinct()` 会把主键隐式加入 `SELECT DISTINCT`，导致下拉列表返回几千条重复值。
   - **必须写法**：`qs.order_by().values_list(field, flat=True).distinct()`，再在 Python 层 `sorted({v for v in values if v})`。
2. **主键字段名差异**：
   - `tbl_rule_base` 主键为 `auto_id`，DRF `ModelViewSet` 必须显式指定 `lookup_field = "auto_id"`，前端勾选记忆也以 `row.auto_id` 为键。
3. **列表页避免 N+1 查询**：
   - `CodeQualityProjectInfoViewSet.list()` 中，严禁在 Serializer 里逐行查 `RuleBase.objects.filter(...)`；必须先收集当前页的 `search_version` 集合，一次性调用 `get_valid_rule_set_map(versions)` 传入 `serializer.context["rule_set_map"]`。
4. **MySQL 字符集与 `USE_TZ` 差异**：
   - 若生产为 MySQL 且 `USE_TZ = False`，`timezone.now()` 返回 naive datetime，CSV 导入解析时间时不要调用 `timezone.make_aware()`（需先判断 `settings.USE_TZ`）。
   - MySQL 默认大小写不敏感（`utf8mb4_general_ci`），如生产环境对 `rule_id` 或 `project_name` 大小写敏感，需留意 `replace` 和去重逻辑。
5. **CSV 中文乱码**：
   - 导出 CSV 必须在首部写入 UTF-8 BOM（`\ufeff`），导入时使用 `utf-8-sig` 解码，确保运维用 Excel 直接打开和回传不乱码。
6. **大批量操作的锁表风险**：
   - 单版本 5000 行执行 `batch-update` / `batch-replace` / `clone` 时，保持 `BULK_BATCH_SIZE = 1000`；若生产库为高并发 MySQL，可将批次缩小至 `500`，并避免把外部 IO 放入 `transaction.atomic()` 内。
7. **前端 `RuleBaseView` 编辑弹窗规则集下拉去重**：
   - 左侧 `ruleSets` 是按 `(search_version, whitebox_rule_set_id)` 聚合的，编辑弹窗下拉必须经过 `Set` 去重（参考原型中的 `ruleSetNameOptions`）。

---

## 8. 分阶段实施计划（推荐 GLM-5.3 按步执行）

- **阶段 0（环境探测）**：按第 2 节扫描生产仓库与 DDL，输出差异清单，等待人工确认。
- **阶段 1（模型适配）**：复用或创建 `managed = False` 的 Model，确保 `python manage.py check` 通过且**不产生破坏性迁移**。
- **阶段 2（后端 Service 与 API）**：按生产规范实现 `services.py`、`serializers.py`、`views.py`、`urls.py`，完成路由注册。
- **阶段 3（管理命令与单元测试）**：实现 `cleanup_expired_new_rules` 并编写完整单元测试（至少覆盖：一致性校验、下拉去重、双模式批量更新、多字段顺序查找替换、跨版本克隆、过期清理、CSV 导入导出），全部通过。
- **阶段 4（前端 API、路由与导航）**：适配生产 HTTP 封装，新增 API 模块、路由与菜单项。
- **阶段 5（前端两个业务页面）**：先实现并编译验证 `CodeQualityProjectsView`，再实现并编译验证 `RuleBaseView`。
- **阶段 6（联调与验收）**：执行全量自动化检查与下表人工验收清单。

### 验收清单
- [ ] 工程配置列表分页流畅，所有筛选下拉与表单下拉均无重复值。
- [ ] 工程配置可按「无效规则集 / 未绑定」一键筛选异常项，有效规则集可点击跳转基线规则页。
- [ ] 工程配置支持「勾选行」和「当前筛选全部命中行」批量修改 `whitebox_rule_set_id` 及 `sub_group`/`support_tools`（覆盖/追加/移除）。
- [ ] 批量查找替换与跨版本克隆支持同一字段多条规则按顺序链式执行，且执行前可预览变更 diff。
- [ ] 基线规则页左侧目录正确统计规则数、新规则数、过期数与关联工程数，点击工程数可跳转过滤。
- [ ] 基线规则支持批量设/延期/清除 `new` 标志，支持页面一键清理与定时命令清理过期新规则。
- [ ] 两张表均支持按当前筛选导出 CSV（Excel 打开无乱码）、下载模板与批量导入（错误行号可回显）。
- [ ] 确认未对生产库既有表执行任何破坏性 DDL 变更。

---

## 9. 可直接使用的 GLM-5.3 启动提示词（Kickoff Prompt）

在公司内网使用 GLM-5.3 时，可将本交接文档与原型代码一起提供，并发送以下提示词：

```markdown
你需要参考交接文档 `handoff_docs/code_quality_production_handoff.md` 以及原型代码，在当前公司生产仓库中重新实现并适配「Code Quality 工程配置管理」与「基线规则管理」前后端功能。

请严格遵守以下工作流程：
1. 现在**不要修改任何代码**，先执行文档中的「Step 0：生产环境差异探测清单」，重点检查当前生产仓库的：
   - **真实表名与字段名差异**（原型中的表名和字段名仅为参考，可能与生产不一致）：先定位生产环境对应的工程配置表、基线规则表、组件分组表的现有 Model 或真实 DDL，列出完整的**《原型名称 → 生产真实名称映射表》**（含表名、主键、字段名、类型、枚举值及生产额外字段）；
   - 数据库引擎、`USE_TZ`、Django/DRF 版本、统一响应格式与分页规范、权限体系；
   - 前端框架/UI 库版本、HTTP 封装、路由与菜单注册方式。
2. 将探测结果整理为《生产环境差异与适配方案》汇报给我，明确哪些地方需要适配（例如 `managed = False`、响应包装、权限类、UI 组件库写法）。
3. 等我确认后，再严格按照文档第 8 节的「阶段 1 -> 阶段 6」分阶段实施，每完成一个阶段运行检查与测试并向我汇报，禁止跨阶段一次性修改所有文件。
4. 全程牢记文档第 7 节的 7 条 Gotchas（尤其是 `Meta.ordering` 导致 `DISTINCT` 失效、主键 `auto_id`、避免 N+1、`dry_run` 预检、禁止破坏性迁移）。
```
