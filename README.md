# StockFlow-CN

轻量级多智能体 A 股投资分析框架 —— 复刻 [TradingAgents-CN](https://github.com/hsliuping/TradingAgents-CN) 核心架构的简化实现。

多角色 AI 智能体协作完成一次股票分析：**4 个分析师（带数据工具）→ 多空研究员辩论 → 研究经理裁决 → 交易员出方案 → 激进/保守/中性三方风险辩论 → 风险经理最终裁决 → 结构化决策输出**。

三种入口：**Web 工作台**（新版 Vue 前端）、**旧版单页**（无构建，CDN 依赖）、**CLI**。

> ⚠️ 免责声明：本工具仅提供数据分析，不构成任何投资建议。分析结果由 AI 生成，仅供参考。

## 界面

![工作台](docs/screenshots/workbench.png)

| 个股详情 | 选股器 |
|---|---|
| ![个股](docs/screenshots/stock.png) | ![选股](docs/screenshots/screener.png) |

完整截图：`docs/screenshots/`（工作台 / 个股 / 选股 / 智能分析 / 模拟盘 / 设置 / 运维）。

## 快速开始（Windows，推荐）

**双击 `StockFlow启动.bat`**：自动建环境/装依赖/起服务，浏览器自动打开；后台常驻、崩溃自愈，重复双击不会重复启动。停止用 `StockFlow停止.bat`。

想要打开电脑就能用，再执行一次 `install-autostart.ps1`（登录自启）。

也可以前台运行：双击 `start.bat` 或 `.\start.ps1`。
浏览器打开 <http://127.0.0.1:8823>，首次访问自动签发专属 token（链接即身份，可分享给局域网同事）。

常用参数：

| 参数 | 说明 |
|---|---|
| `-Port 9000` | 换端口（默认 8823，也可用环境变量 `STOCKFLOW_PORT`） |
| `-Lan` | 监听 `0.0.0.0`，局域网可访问 |
| `-SkipBuild` | 跳过前端构建（用已有 `webapp/static/dist`） |
| `-Reinstall` | 强制重装 Python 依赖 |

### 常驻运行（推荐日常使用）

```powershell
.\install-autostart.ps1      # 登录自启 + 崩溃自愈（5 秒后自动重启），并立刻启动
.\install-autostart.ps1 -Uninstall   # 停止并取消自启
StockFlow启动.bat / StockFlow停止.bat   # 手动一键启停（与自启共用同一守护进程）
```

- 后台进程独立于终端，关掉窗口/结束会话都不影响；日志在 `logs/`（`uvicorn.err.log` 是运行日志）
- 有权限时注册计划任务，权限不足时自动退回「启动文件夹 + WMI 拉起」（普通用户即可）
- 如果用 `start.ps1` 前台启动，关掉那个窗口服务就停了——这是上一次「打不开」的原因
### 手动启动

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend; npm install; npm run build; cd ..
.\.venv\Scripts\python.exe -m uvicorn webapp.main:web --host 127.0.0.1 --port 8823
```

> 没有 Node.js 也能跑：服务会自动回退到旧版单页 `webapp/static/index.html`（依赖 unpkg/jsdelivr CDN）。

### CLI

```powershell
copy .env.example .env      # 填 ZHIPU_API_KEY（https://open.bigmodel.cn 免费申请）
.\.venv\Scripts\python.exe main.py            # 跑一次 600036
.\.venv\Scripts\python.exe cli.py analyze     # 交互式 CLI
.\.venv\Scripts\python.exe backtest.py        # Mock 回测（无需 key）
.\.venv\Scripts\python.exe backtest.py --live --samples 5
```

Web 界面不需要 `.env`：key 在页面里填，只存在于服务器内存 / 浏览器 sessionStorage。

## Web 工作台（frontend/）

Vue 3 + Vite + TypeScript + Element Plus + ECharts，构建产物由 FastAPI 直接托管（单进程、单端口）。

| 页面 | 能力 | 对应后端 |
|---|---|---|
| 工作台 | 6 大指数、涨跌家数、涨停/跌停、市况判读、成交额榜、涨幅榜、行业板块、涨停梯队、自选速览 | `/api/dashboard` `/api/market-overview` `/api/limit-up` |
| 智能分析 | 配 key → 选深度/分析师 → 进度条 → 决策卡（动作/置信度/风险/一致率/仓位）→ K 线 → 7 份报告 → 辩论记录 → 链路追踪 | `/api/analyze` `/api/task` `/api/report` `/api/tasks/{id}/trace` |
| 个股详情 | 结构化快照、日/周/月 K 线、当日分时、主力资金流、新闻、规则信号回测 | `/api/snapshot` `/api/kline` `/api/intraday` `/api/moneyflow` `/api/stock` `/api/backtest` |
| 自选股 | 增删查 + 实时涨跌 | `/api/watchlist` |
| 批量分析 | 最多 10 只并发分析 + 逐项进度 + 报告回看 | `/api/batch` |
| 模拟盘 | 账户/持仓/委托、市价下单（含佣金印花税过户费）、决策胜率、准确率分层、即时浮盈 | `/api/paper` |
| 选股器 | 行业/市值/PE 筛选 + 8 种排序 | `/api/screen` |
| 定时任务 | 新建/编辑/删除、立即跑、运行历史 | `/api/schedule` |
| 资料库 | 分类树 + 全文搜索 + Markdown 阅读 + 新建/编辑/删除（`data/library`，写接口需 token） | `/api/library` |
| 设置 | Key 配置库（DPAPI 加密）、交易费率、清空会话 | `/api/llm-profiles` `/api/prefs` |
| 运维 | 行情缓存统计/清理、日志查看（关键词/级别/尾部） | `/api/cache` `/api/logs` |

前端开发（热更新）：

```powershell
cd frontend
npm run dev     # http://127.0.0.1:5173，/api 代理到 8823
npm run build   # 产物写到 webapp/static/dist/
```

## 模型提供商

全部走 OpenAI 兼容协议，`provider` 决定端点与默认模型：

| provider | 环境变量 | 默认 base_url | 默认 quick / deep |
|---|---|---|---|
| `glm`（默认） | `ZHIPU_API_KEY` | `https://open.bigmodel.cn/api/paas/v4/` | `glm-4-flash` / `glm-4-plus` |
| `stepfun` | `STEPFUN_API_KEY` | `https://api.stepfun.com/v1` | `step-3.5-flash` / `step-5-preview` |
| `deepseek` | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1` | `deepseek-chat` / `deepseek-reasoner` |
| `openai` | `OPENAI_API_KEY` | `https://api.openai.com/v1` | `gpt-4o-mini` / `gpt-4o` |
| `qwen` | `DASHSCOPE_API_KEY` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` / `qwen-max` |

阶跃星辰示例（`.env`）：

```ini
STEPFUN_API_KEY=你的key
STOCKFLOW_LLM_PROVIDER=stepfun
STOCKFLOW_QUICK_MODEL=step-3.5-flash
STOCKFLOW_DEEP_MODEL=step-5-preview
STOCKFLOW_BACKEND_URL=https://api.stepfun.com/v1
# 走 Step Plan 额度时改为 https://api.stepfun.com/step_plan/v1
```

Web 端不用改 `.env`：在「智能分析 → 配置 AI 引擎」或「设置 → API Key 配置库」里选提供商、填 key 即可；
Key 配置库里的每条记录都带 `provider`，切换时自动带上对应端点与默认模型。
## 架构

```
                        ┌─────────────────────────────────────┐
                        │  4 个分析师（quick LLM + 数据工具）    │
                        │  技术面 ─ 基本面 ─ 新闻 ─ 情绪        │
                        └────────────────┬────────────────────┘
                                         ▼
                        ┌─────────────────────────────────────┐
                        │  多空辩论（Bull ⇄ Bear，N 轮）        │
                        └────────────────┬────────────────────┘
                         研究经理（deep LLM）→ 裁决 + 交易计划
                                         ▼
                         交易员（quick LLM）→ 可执行交易方案
                                         ▼
                        ┌─────────────────────────────────────┐
                        │  风险辩论（激进 → 保守 → 中性，N 轮）  │
                        └────────────────┬────────────────────┘
                         风险经理（deep LLM）→ 最终交易决策
                                         ▼
                         信号提取 → {action, target_price, confidence, risk_score, reasoning}
```

**与原项目对照**：

| 设计 | 原项目 | StockFlow-CN |
|---|---|---|
| 编排 | LangGraph StateGraph | 相同 |
| 节点模式 | 闭包工厂 `create_xxx(llm)` | 相同 |
| 辩论机制 | 共享 history + count 路由 | 相同 |
| quick/deep 双模型 | 多 provider | glm / openai / deepseek / qwen / stepfun（OpenAI 兼容） |
| 数据源 | AKShare/Tushare/BaoStock/美股 | AKShare + 腾讯（双源容灾） |
| 界面 | FastAPI + Vue + CLI | FastAPI + Vue3 工作台 + 旧单页 + CLI |
| 缓存 | Mongo/Redis/文件三层 | diskcache 单层 TTL |

## v0.2 增强（准确率与稳定性）

| 增强 | 说明 |
|---|---|
| 多时间框架 | 1D/5D/20D/60D 涨跌 + 60 日均线方向/溢价率 |
| 量价背离 | 价涨量缩 / 价跌放量自动警示 |
| 结构化裁决 | 风险经理末行强制 JSON schema，解析校验 + 正则兜底 |
| 自洽性投票 | 最终裁决独立采样 3 次多数表决，输出 `agreement` |
| 温度分层 | 裁决 0.2，分析/辩手 0.7 |
| 双源容灾 | 东财失败切腾讯，指数退避重试，全失败优雅降级 |

## 项目结构

```
stockflow/                    # 核心包：agents / dataflows / graph / llm / config
webapp/
├── main.py                   # 入口：API 路由 + 前端托管（dist 优先，回退旧单页）
├── server.py                 # 会话/任务/报告/行情/模拟盘/批量（52 条 API 的主体）
├── store.py                  # 会话持久化：内置 SQLite（data/stockflow.db），零依赖
├── storage.py                # 可选的 MongoDB 后端（STOCKFLOW_PERSIST=mongo 时启用）
├── library.py / scheduler.py / screen.py / prefs.py / trace.py / ops.py
└── static/
    ├── index.html            # 旧版单页（CDN React + Babel，无构建）
    └── dist/                 # 新版工作台构建产物（npm run build 生成）
frontend/                     # 新版前端源码（Vue3 + Vite + Element Plus + ECharts）
tests/                        # pytest：373 通过 / 2 跳过（跳过的是本机无 mongod 的可选 Mongo 集成用例）
start.ps1 / start.bat         # 一键启动
main.py / cli.py / backtest.py
data/                         # 运行时：stockflow.db（会话库）reports/ schedule/ library/ llm_keys.json（已 gitignore）
results/                      # 每次分析落盘：decision.json + 各报告 md
```

## API

52 条路径、58 个方法，自带交互文档：启动后访问 <http://127.0.0.1:8823/docs>。

鉴权：`/api/session/{token}` 系列用路径里的 token（`POST /api/session` 签发）；`/api/schedule|prefs|cache|logs|screen` 用 `?token=`；行情类接口公开。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q     # 373 passed, 2 skipped
```

测试不消耗 API key、不依赖网络数据源（LLM 与 AKShare 均 mock）。

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| 打开只看到旧版界面 | 没构建前端：`cd frontend && npm run build`，或删掉 `webapp/static/dist` 让 `start.ps1` 重建 |
| 重启后历史/自选/模拟盘清空 | 默认使用内置 SQLite（`data/stockflow.db`），正常情况下不会丢。只有 `STOCKFLOW_PERSIST=mongo` 且 mongod 连不上才会退回纯内存模式 |
| 页面能开但分析报“请先配置 LLM API key” | 在「智能分析 → 配置 AI 引擎」或「设置 → API Key 配置库」填 key |
| 端口被占用 | `.\start.ps1 -Port 8824` |
| 行情接口 502 | 上游（东财/腾讯/新浪）临时不可用，等 30–60 秒重试 |

## 版本说明

- **v0.2.2（当前）**：会话持久化改为**内置 SQLite**（零依赖开箱即用，重启不丢历史/自选/模拟盘）；启动时从 `data/reports/` 自动找回旧历史；修复「清空会话」误删全局 Key 配置库；空闲会话只卸内存不删库（懒加载恢复）
- **v0.2.1**：新增 Vue3 Web 工作台（11 个页面）、一键启动脚本、依赖锁定与 akshare 1.18/1.20 双兼容、东财 TLS 兜底、MongoDB 路径探测
- **v0.2.0**：准确率与稳定性增强（多时间框架、量价背离、结构化裁决、自洽性投票、温度分层、双源容灾）
- **v0.1.0**：初始版本，复刻 TradingAgents-CN v1.1.0 核心架构

## 致谢与许可

- [TradingAgents-CN](https://github.com/hsliuping/TradingAgents-CN)（hsliuping）— 架构蓝本
- [TradingAgents](https://github.com/TauricResearch/TradingAgents)（TauricResearch / 密歇根大学）— 原始论文与框架
- [AKShare](https://github.com/akfamily/akshare) — 数据源

Apache 2.0（本项目独立实现，未复制原项目专有代码；仅复用其公开 Apache 2.0 部分的架构思想）。
