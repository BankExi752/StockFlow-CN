# 部署与使用说明（给接手的人）

> 拿到这个包，按下面三步就能在本机跑起来。不需要数据库服务、不需要装 Node。

## 1. 环境要求

| 项目 | 要求 | 说明 |
|---|---|---|
| 操作系统 | Windows 10/11（推荐） | Linux/macOS 也能跑：用 `bash` 执行等价命令即可 |
| Python | **3.10 – 3.12** | 3.13 未验证；推荐 3.12 |
| 磁盘 | ≥ 1 GB | Python 依赖约 600 MB |
| 网络 | 能访问东财/腾讯/新浪行情接口 | 分析要调用你选的 LLM 云端 API |
| LLM API Key | **必须有**（用于 AI 分析） | 智谱免费申请：<https://open.bigmodel.cn>（glm-4-flash 免费） |
| MongoDB | **不需要** | 已改为内置 SQLite，数据存在 `data/stockflow.db` |
| Node.js | 不需要 | 前端已构建好，在 `webapp/static/dist/` |

## 2. 启动

### 方式 A：一键（Windows，推荐）

**双击 `StockFlow启动.bat`** —— 就这一下：

- 首次运行会自动建环境、装依赖、建库（约 2–5 分钟），之后约 10 秒就绪
- 浏览器自动打开 <http://127.0.0.1:8823>
- 服务在后台常驻：关掉命令行窗口不影响；进程崩溃 5 秒内自动重启
- 重复双击不会起多个实例：已在运行时只打开浏览器
- 停止服务：双击 `StockFlow停止.bat`

首次访问会自动签发一个专属链接 `http://127.0.0.1:8823/?token=xxxxx`——
**这个链接就是你的身份**，收藏它即可。

### 方式 B：前台运行（要看日志/调试时用）

```powershell
.\start.ps1            # 或双击 start.bat；Ctrl+C 停止
```

### 方式 C：手动

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn webapp.main:web --host 127.0.0.1 --port 8823
```

### 开机自动启动

```powershell
.\install-autostart.ps1              # 登录自启 + 崩溃 5 秒后自动重启（与双击启动共用同一守护进程）
.\install-autostart.ps1 -Uninstall   # 取消自启并停止服务
```

装过之后**每次开机/登录服务自动就绪，直接打开收藏的链接即可**，不用再双击。

## 3. 配置 AI Key（必做）

两种方式任选：

- **页面里配**：打开「智能分析 → 配置 AI 引擎」，或「设置 → API Key 配置库」，
  选提供商、粘贴 key、保存。key 以 Windows DPAPI 密文存在 `data/llm_keys.json`，
  只认本机本用户，不入会话库、不进日志。
- **`.env` 里配**（CLI/回测用）：`copy .env.example .env`，填 `ZHIPU_API_KEY=...`

支持的提供商：智谱 GLM、阶跃星辰 StepFun、DeepSeek、OpenAI、通义千问。

## 4. 数据存在哪（重点）

| 文件 | 内容 | 会不会丢 |
|---|---|---|
| `data/stockflow.db` | 全部会话：历史决策、自选股、模拟盘账户/持仓/成交 | **重启不丢**；备份/迁移就拷这一个文件 |
| `data/reports/*.json` | 每次分析的完整报告（最多 200 份，超出按时间淘汰） | 重启不丢 |
| `data/schedule/*.json` | 定时任务与运行历史 | 重启不丢 |
| `data/llm_keys.json` | Key 配置库（DPAPI 密文） | 重启不丢；**拷到别的机器/别的 Windows 用户解不开** |
| `data/library/` | 资料库 Markdown | 重启不丢 |
| `.cache/` | 行情快照缓存 | 可随时删，删了只是重新拉一次 |

- 会话空闲 12 小时后从**内存**卸载，但库里一直在；用老链接再打开会自动捞回来。
- 「清空当前会话」只清这一个会话（并换发新链接），**不会**动 Key 配置库。

### 备份 / 迁移

```powershell
# 备份
Compress-Archive -Path data -DestinationPath stockflow-backup.zip
# 换个地方恢复：把 data 目录放回项目根目录即可
```

## 5. 给局域网其他人用

```powershell
.\start.ps1 -Lan          # 监听 0.0.0.0
```

对方打开 `http://你的IP:8823`，每人有自己的 token 链接，数据互不可见。
注意：所有人都共享同一台机器上的 Key 配置库文件，**不要把带 key 的机器直接暴露到公网**。

## 6. 常见问题

| 现象 | 处理 |
|---|---|
| 打开是旧版单页 | 删掉 `webapp/static/dist` 后重跑 `cd frontend; npm run build`，或用 `-SkipBuild` 前先确认 dist 存在 |
| 分析报「请先配置 LLM API key」 | 第 3 步配 key |
| 分析报模型不存在 | 检查提供商与模型名是否匹配（glm 用 glm-4-flash；stepfun 用 step-3.5-flash） |
| 行情接口 502 | 上游临时不可用，等 30–60 秒重试 |
| 端口被占用 | `.\start.ps1 -Port 8824` |
| 想用 MongoDB | `STOCKFLOW_PERSIST=mongo` + `STOCKFLOW_MONGOD=路径` |

## 7. 安全说明

- 仓库里**不含**任何 key、`.env`、`data/`、`.venv/`、`node_modules/`。
- 若你把本项目给别人，对方首次启动是全新的空库。
- 本工具只做数据分析，不构成投资建议。
