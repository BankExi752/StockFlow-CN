# AI 交接文档

> 给接手的 AI 助手：先读完本文件再动任何东西。最后更新：2026-11-25。

## 一、项目是什么

**StockFlow-CN** —— 轻量级多智能体 A 股投资分析框架，复刻 TradingAgents-CN 核心架构的简化实现。

流水线：4 个分析师（技术面/基本面/新闻/情绪，带 AKShare/腾讯工具）→ 多空研究员辩论（N 轮）→ 研究经理裁决 → 交易员出交易方案 → 激进/保守/中性三方风险辩论 → 风险经理最终裁决 → 结构化 JSON 决策（`{action, target_price, confidence, risk_score, reasoning}`）。

技术栈：Python ≥3.10、LangGraph 状态图、Quick/Deep 双模型（OpenAI 兼容：glm / stepfun / deepseek / openai / qwen）、AKShare + 腾讯双数据源、diskcache 本地缓存；Web 层 FastAPI + Vue3 工作台。详见 `README.md`、`webapp/README.md`、`PLAN.md`。

## 二、目录结构

| 路径 | 内容 |
|---|---|
| `main.py` / `cli.py` | 入口：单次分析 / 交互式 CLI（`python cli.py analyze`） |
| `start.ps1` / `start.bat` | **一键启动**：建 venv → 装依赖 → 构建前端 → 起 uvicorn（默认 8823） |
| `stockflow/` | 框架本体：agents、graph、dataflows、llm 工厂 |
| `webapp/` | Web 服务（FastAPI）：52 条 API + 前端托管 |
| `webapp/static/dist/` | 新版工作台构建产物（`npm run build` 输出，已入库以保证无 Node 也能用） |
| `webapp/static/index.html` | 旧版单页（CDN React+Babel），dist 缺失时回退 |
| `frontend/` | **新版前端源码**：Vue 3 + Vite + TS + Element Plus + ECharts（11 个页面） |
| `docs/screenshots/` | 界面截图（README 引用） |
| `tests/` | pytest：373 通过 / 2 跳过 |
| `backtest.py` | 回测（Mock 模式无需 key / `--live` 真实 LLM） |
| `joinquant/` | 聚宽 7 策略代写委托的交付物（策略源码、回测截图、指标 txt、summary） |
| `_archive/TradingAgentsCN-20261022/` | TradingAgentsCN 3.0.0-beta.4 的归档副本（配置模板、文档、课程材料），仅参考，不参与运行 |
| `AUDIT-2026-11-25.md` | 2026-11-25 安装/可用性审计报告（问题清单与置信度） |

聚宽交付的实际回测口径（10 年 2016-10-29 ~ 2026-10-28，10 万本金，基准沪深300）：
- 交付版：策略收益 +115.33%，年化 8.22%，最大回撤 56.53%
- 优化版：策略收益 +82.26%，年化 6.38%，最大回撤 35.31%（2026 年转正，近 1 年 +17.3%）
- 数字以 `joinquant/summary*.md` 为准，勿在对话里凭记忆复述。

## 三、运行方式

```powershell
.\install-autostart.ps1         # 常驻：登录自启 + 崩溃自愈，立即启动（推荐日常）
.\start.ps1                     # 前台：一条命令搞定（自动建 venv/装依赖/构建前端）
.\start.ps1 -Port 9000 -Lan     # 换端口 / 局域网访问
.\start.ps1 -SkipBuild          # 跳过前端构建

# 手动
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env          # CLI 需要；Web 在页面里填 key
.\.venv\Scripts\python.exe -m uvicorn webapp.main:web --host 127.0.0.1 --port 8823

# 前端开发（热更新，/api 代理到 8823）
cd frontend; npm install; npm run dev

# 测试
.\.venv\Scripts\python.exe -m pytest -q
```

## 四、Git 与 GitHub 现状（重要）

- 2026-11-25 起本地已 `git init` 建立基线（此前 zip 内无 `.git`）。
- 远端 `https://github.com/Z666601/StockFlow-CN.git` 仍然 **404**（2026-11-14 账号被 suspended，API 返回 `Not Found`）。2026-11-25 复核：用户与仓库均 404，申诉无结果。
- 账号恢复前：**不要重复申诉、不要反复尝试推送**。本地工作不受影响。
- 恢复后：先验证 `gh api user` 正常，再 `git push origin master`。

## 五、安全红线（务必遵守）

1. **`_archive/TradingAgentsCN-20261022/keys/` 绝不进仓库**：里面是 env 模板 + 真实密钥备份（含火山引擎 ark key、MongoDB 默认口令）。`.gitignore` 已排除整个 `keys/`。
2. `config/settings.json` 里的火山引擎 API key 已脱敏为 `ark-YOUR_API_KEY_HERE`。**不要从本地备份文件把真实 key 填回并提交**——2026-11-14 正是真实 key 被 GitHub Push Protection 拦截才引出一连串事件。
3. 已排除：`__pycache__/`、`*.pyc`、`*.log`、`data/`、`results/`、`.env`、`*.tmp`、`.venv/`、`frontend/node_modules/`。
4. 推送前自查：`git diff --cached | grep -iE 'key|secret|token|password'`。
5. 若 key 曾出现在推送尝试里（即使被拦截），该 key 应视为已泄露，去服务商控制台轮换。

## 六、已知问题 / 待办（2026-11-25 更新）

已修复：
- 新增阶跃星辰 StepFun provider（`step-5-preview` / `step-3.5-flash`），Key 配置库支持按 profile 存 provider
- `requirements.txt` 补 fastapi/uvicorn/requests/numpy/curl_cffi，`pyproject.toml` 同步并升到 0.2.1
- akshare 1.18/1.20 日线接口改名双兼容（`stock_zh_a_hist` / `stock_zh_a_hist_em`），5 个失败测试全部转绿
- `_TokenScrub` 日志过滤器不再把 int 参数 str()，消除每请求 `TypeError: %d format` 刷屏
- 东财 https 被 TLS 指纹拦截 → `_em_get()` 依次尝试 http / https / curl_cffi，工作台涨跌家数与行业板块恢复
- 新增 Vue3 工作台（11 页面），FastAPI 优先托管 `webapp/static/dist`
- MongoDB 路径改为环境变量 + 常见路径探测（`STOCKFLOW_MONGOD` 可覆盖）

仍未解决：
- GitHub 远端 404（见第四节）
- ~~本机无 mongod → 纯内存模式，重启丢会话~~ **已解决（2026-12-03）**：会话持久化默认改用内置 SQLite（`webapp/store.py` → `data/stockflow.db`），无需 mongod；MongoDB 降级为可选后端（`STOCKFLOW_PERSIST=mongo`）
- 服务常驻：`serve.ps1` + 启动文件夹 `StockFlow-CN.cmd`（计划任务因权限不足改用兜底方案），日志 `logs/`
- 模拟盘「决策跟踪 / 准确率 / 即时浮盈」三个接口逐只拉 K 线，慢（8–20s），前端已用按钮手动触发
- 回测数据（`backtest_*.json`、`pool240_progress.json` 等）是历史产物，仅供对照，不必重新生成
