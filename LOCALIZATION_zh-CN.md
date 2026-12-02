# 简体中文汉化说明（zh-CN localization）

本仓库在 `feature/zh-cn-localization` 分支上做了二次开发：去掉各页面 Logo、加入简体中文语言包与语言切换器。
英文（`gb`）始终是默认语言与兜底语言，因此**未翻译的键会回落为英文**，界面永远不会显示成裸键名。

## 1. 如何切换语言

有两处入口，切换后写入 `localStorage`（键名 `flowfile.locale.v1`），下次启动保持：

| 位置 | 说明 |
| --- | --- |
| 登录 / 初始化页右上角 | `English / 中文` 两个按钮 |
| 左侧栏底部「更多」菜单 → 「语言」 | `English / 简体中文`，当前语言带勾选标记 |

首次启动且系统/浏览器语言为 `zh*` 时自动选择中文；否则保持英文
（这也是英文 Playwright 用例仍按英文断言的原因）。

## 2. 实现方式

- 语言包：`flowfile_frontend/src/renderer/app/i18n/locales/gb.json`（英文，原始目录）与 `zh.json`（中文）。
  文件通过 `import.meta.glob("./locales/*.json")` 自动加载，**新增语言只需新增同名 JSON 文件**。
- 运行时：`flowfile_frontend/src/renderer/app/i18n/index.ts`
  - `SUPPORTED_LOCALES = ["gb", "zh"]`，`DEFAULT_LOCALE = "gb"`
  - `resolveInitialLocale()`：已保存的选择 > 浏览器语言 > 英文
  - `currentLocale()` / `setLocale()`：读取与切换，同时同步 `<html lang>`（`en` / `zh-CN`）
  - `missingWarn: false, fallbackWarn: false`：半翻译状态不刷控制台、不阻塞渲染
- 组件内用法：
  ```vue
  <script setup lang="ts">
  import { useI18n } from "vue-i18n";
  const { t } = useI18n();
  </script>
  <template>{{ t("secrets.title") }}</template>
  ```
  > 只要模板里用到 `t()`，`<script setup>` 里就必须有 `const { t } = useI18n();`，
  > 否则 `vue-tsc` 会报 `t is not defined`。

## 3. 汉化范围（已覆盖）

| 区域 | 覆盖内容 |
| --- | --- |
| 登录 / 初始化 / 关于 | 全部文案、按钮、错误提示 |
| 侧边栏与帮助菜单 | 菜单项、文档入口、检查更新、语言、主题、退出 |
| 首页 Welcome | 标题、说明、最近流程、快速入口 |
| 设计器外壳 | 顶栏按钮与气泡（保存/打开/新建/运行/代码/智能助手）、流程设置对话框、运行状态、上下文菜单、绘图区空状态、代码面板标签、标签页菜单 |
| 节点面板（左） | 分组名（输入源 / 转换 / 合并操作 / 聚合 / 机器学习 / 输出操作）、搜索占位符；**节点类型名保留英文** |
| 节点设置抽屉 | 标题、通用设置、结构校验；External Source、Read/Csv/Output、Sort、Unique、Sample、Record Count、Join、Cross Join、Group By、Filter（含操作符与帮助文案）、Flow Input（含示例数据编辑器：加列/加行/JSON/粘贴 CSV/全部复制） |
| 目录（Catalog） | 页签、目录树（Flows/Models/Tables/Visualizations/Notebooks 分区、收藏、删除、缺失提示）、总览面板、运行历史表、表/流程/运行/调度详情面板 |
| 连接 | 概览、数据库、云存储、Kafka、Google Analytics（含 OAuth 引导步骤与提示）、密钥（Secrets） |
| 计算与设置 | 计算（Compute）、后端、内核管理标题区、AI 设置、隐私与备份面板、管理（Admin）、文件管理 |
| 其他 | 模板页、运行结果、状态栏提示、遥测同意弹窗、新手引导按钮、列选择器、文件浏览器、保存/打开/新建对话框、用户组（Groups） |

当前 `zh.json` 约 **1,300 个词条**、53 个顶级分区。

## 4. 有意保留英文的内容

汉化的目标是「符合工具与语义」，而不是逐字翻译。以下内容保持英文原样，以保证可读性与可复制性：

1. **节点类型名**：`External source`、`Join`、`Group By`、`Sort`、`Filter`、`Polars code` 等。
   它们同时是画布节点标题、错误信息与代码导出里的标识，翻译会破坏与文档、社区示例、报错信息的一致性。
   节点面板的分组名**已汉化**，分组内的类型名保持英文——这也正是"分类中文、类型英文"的初衷。
2. **品牌与产品名**：Flowfile、Polars、FlowFrame、Kafka、Delta、Google Analytics、GitHub、SQL……
3. **技术标识符**：列名、表名、库名/模式名、环境变量（`FLOWFILE_*`）、文件路径、连接名、密钥名、
   数据类型（`String`、`Int64`、`Boolean` 等）、cron 表达式、SQL / 公式 / Python 代码片段。
4. **系统命名空间**：`General`、`Local Flows`、`Unnamed Flows`、`default` —— 它们是后端写入的数据名称，
   随时可能被流程引用，翻译后反而无法对照。
5. **日志与后端返回的错误详情**：日志内容、异常堆栈属于技术排查材料，保持原文。

## 4.1 已知尚未汉化的位置（下一轮继续）

以下界面仍为英文，属于下一步的收尾工作，不影响现有功能：

- 告警（Alerts）面板与通知规则编辑、API 发布面板（ApiEndpointPanel / ApisPanel / ApiConsumersPanel）
- 可视化（Visualizations）页签、可视化编辑器、SQL 编辑器面板、笔记本面板
- 仪表盘（DashboardsView 全套：画布、卡片、筛选栏、KPI 设置）
- 项目（ProjectView 全套：介绍、管理、版本历史、恢复对话框）
- 节点设计器（NodeDesigner 页面与其 designer/* 子组件）
- 内核管理列表卡片/详情弹窗、AI 设置内的 Providers/Assistant 子面板
- 各连接表单内部字段标签（数据库 / 云存储 / Kafka / Google Analytics 表单体）
- 设计器内的日志查看器、拖放上传对话框、保存确认弹窗、弹出窗口外壳
- Cron 预览句子（`cron-builder.ts` 的 `describeCron`，含时区显示）

## 4.2 剩余英文提示的清理计划

### 4.2.1 先量化，再动手

提示类文案（`ElMessage` / `ElNotification` / `ElMessageBox`）散落在 26 个目录里，靠肉眼找会漏。仓库内提供了一个检查脚本：

```bash
cd flowfile_frontend
npm run check:i18n          # 列出全部未翻译提示 + 按目录统计
npm run check:i18n:strict   # 有任何一条就退出码 1（可用于 CI / pre-commit）
```

它扫描 `src/renderer/app/**`（排除测试），只报"看起来是英文的一句话"，跳过 `t("key")`、单字段名、含中文的字符串。

**基线（本轮开始时）**：281 条 / 26 个目录。
**当前**：265 条 / 19 个目录。

### 4.2.2 分批推进（按用户可见度排序，不按代码结构）

| 批次 | 范围 | 条数 | 说明 |
| --- | --- | --- | --- |
| A ✅ | `composables/*`、`utils/tableExport`、`components/{common,sharing,settings}` | 16 | 全局工具与共享弹窗，改一次全局受益 |
| B | `views/CatalogView` 拆 3 小批：B1 告警+API（`AlertsPanel`/`ApisPanel`/`ApiConsumersPanel`/`ApiEndpointPanel`）→ B2 可视化+笔记本 → B3 表/调度/产物面板 | 97 | 单个最大来源，按页签拆分，便于逐页回归 |
| C | `components/nodes` 剩余节点抽屉 + 共享控件 | 42 | 与已完成的抽屉同一套写法 |
| D | `views/AiSettingsView` + `features/designer` + `views/DesignerView` | 34 | AI 设置、设计器右键菜单/运行提示 |
| E | 连接类：`Kafka` 11 / `GoogleAnalytics` 14 / `Database` 4 及 `Compute`/`Kernel`/`Project`/`Templates`/`Home`/`Groups`/`Popout` | 40 | 各连接页与零散页面 |
| F | `pages/nodeDesigner` + `pages/NodeDesigner.vue` | 30 | 开发者工具，优先级最低 |

### 4.2.3 每个文件的固定动作（5 步，缺一不可）

1. `npm run check:i18n` 拿到该文件的条目；
2. 在 `zh.json` 的对应命名空间加键（提示类统一放 `toasts.*`，模块内文案放 `nodeUi.*` 等）；
3. **同时在 `gb.json` 写入原英文**——英文是默认语言，缺键会退化成按 key 生成的标签；
4. 替换：组件用 `t("...")`，`.ts` 模块/store 用 `i18n.global.t("...")`；**后端返回的错误文本**一律走 `translateServerMessage()`（见 4.2.4）；
5. 校验：`npx vue-tsc --noEmit` → `npx vitest run --config vitest.config.ts` → 再跑一次 `check:i18n`，确认该目录计数归零。

### 4.2.4 两类文案区别对待

- **前端自造文案**：直接进语言包，中英各一份。
- **后端返回文案**（如 `join_input: Field required`）：不翻译后端，前端在展示层用 `i18n/serverMessages.ts::translateServerMessage()` 把已知短语映射成中文，字段名保持原样（它是标识符）。新增短语只需往 `MESSAGE_MAP` 加一行。

### 4.2.5 完成标准（Definition of Done）

- `npm run check:i18n` 计数为 **0**；
- 中文界面无英文句子（节点类型名、品牌、字段名、日志内容除外，见第 4 节）；
- 英文界面**无裸键**（现有机制：`gb` 缺键时按 key 生成可读标签，实测为 0）；
- `vue-tsc` 与 Vitest 全绿。

## 5. 二次开发注意

- 新增 UI 文案时，**不要直接写死字符串**：在 `gb.json` 与 `zh.json` 的对应分区加键，模板用 `t("section.key")`。
- 需要变量时使用 vue-i18n 插值：`t("runHistory.showAllRuns", { count: total })`。
- 数字与单位建议随语言变化，例如 `{count} 行` / `{count} rows`。
- 修改后请运行：

  ```bash
  cd flowfile_frontend
  npx prettier --write src/renderer/app/i18n/locales/zh.json   # 保持格式
  npx vue-tsc --noEmit                                         # 类型检查
  npx vitest run --config vitest.config.ts                     # 单测
  ```

- 校验语言包 JSON 是否合法：
  ```bash
  node -e "require('./src/renderer/app/i18n/locales/zh.json')"
  ```

## 6. Logo 处理

用户可见的 Logo/图标已移除：侧边栏顶部标识、登录页与初始化页标识、关于对话框标识。
相关容器与样式已一并清理，欢迎页改为纯文字标题。

## 7. 本地启动（开发模式）

根目录提供了一个启动脚本 `start.sh`，一条命令拉起 core、worker 与前端开发服务器
（默认端口：core `63578`、worker `63579`、前端 `8080`）。

```bash
./start.sh            # core + worker + 前端热更新开发服务器
./start.sh backend    # 只启动后端（core + worker）
./start.sh status     # 查看三个服务是否在线
./start.sh stop       # 停止脚本启动的进程（并清理占用开发端口的进程）
```

- 日志写到 `.dev-logs/{core,worker,web}.log`（该目录已被 `.gitignore` 忽略）。
- 前台运行时按 `Ctrl+C` 会一起停掉三个服务。
- 端口被占用时会直接报错而不是静默换端口；可用环境变量覆盖：
  `FLOWFILE_CORE_PORT`、`FLOWFILE_WORKER_PORT`、`FLOWFILE_WEB_PORT`。
- Python 端的启动方式按顺序自动探测：`FLOWFILE_PYTHON` 指定的解释器 →
  仓库内 `.venv/bin/flowfile_core` → `poetry run` → `uv run`；都没有时会给出安装
  提示。
- 前端首次运行需要依赖：`cd flowfile_frontend && npm install`。

等价的纯命令（不使用脚本时）：

```bash
poetry install                                # 首次
poetry run flowfile_core &                    # 端口 63578
poetry run flowfile_worker &                  # 端口 63579
cd flowfile_frontend && npm install && npm run dev:web   # http://localhost:8080

# 或者整栈 Docker
docker compose up -d                          # 前端 http://localhost:8080
```

启动后打开 <http://localhost:8080>，用管理员账号登录；语言开关在左侧栏底部
「更多 → 语言」或登录页右上角。
