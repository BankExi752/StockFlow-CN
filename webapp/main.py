"""StockFlow-CN Web 入口：API + 前端单页托管（一个进程搞定）。

启动：py -m uvicorn webapp.main:web --host 0.0.0.0 --port 8823

MongoDB 持久化（会话/历史/自选/模拟盘重启不丢）：
- 默认后端是内置 **SQLite**（data/stockflow.db，webapp/store.py）：零外部依赖，
  任何机器开箱即用，重启后历史/自选/模拟盘原样还在。
- 设 STOCKFLOW_PERSIST=mongo 才启用下面这套 MongoDB 流程（需要本机 mongod）：
  127.0.0.1:27017 已有实例则直接复用（关停不杀）；否则以普通子进程启动
  （dbpath=data/mongo，绝不碰 Windows 服务），退出时 taskkill 树杀。
  mongod 拉不起 / pymongo 缺失 → 只记一条脱敏日志，后端照常纯内存模式运行
  （启动卡死等待是致命 bug）。mongod 路径可用环境变量 STOCKFLOW_MONGOD 覆盖。
- LLM key 不入库：落库前整个剔除 llm 字段；重启后由 keystore（DPAPI 密文）
  自动回填，页面无需重输。
- 启动时还会从 data/reports/ 对账找回早先只存内存的历史分析。
"""

import glob
import json
import logging
import os

from dotenv import load_dotenv   # .env 对 Web 同样生效（SF_* 开关、可选默认 key）
load_dotenv()
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).parent.parent))

_MONGOD_ENV = "STOCKFLOW_MONGOD"
_MONGO_URI = "mongodb://127.0.0.1:27017/"
_MONGO_PORT_WAIT_S = 20.0
logger = logging.getLogger("stockflow")


def _find_mongod() -> str:
    """按「环境变量 → 常见安装路径」找 mongod；找不到返回空串（=纯内存模式）。"""
    env = os.environ.get(_MONGOD_ENV, "").strip()
    if env:
        return env
    candidates = [
        r"D:\MongoDB\bin\mongod.exe",
        r"C:\MongoDB\bin\mongod.exe",
        r"C:\Program Files\MongoDB\Server\*\bin\mongod.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "MongoDB", "bin", "mongod.exe"),
    ]
    for c in candidates:
        hits = glob.glob(c) if "*" in c else ([c] if os.path.exists(c) else [])
        if hits:
            return sorted(hits)[-1]
    return ""

# api_app 导入后 _SESSIONS 才存在；lifespan 里经 server 模块引用同一对象
from webapp import storage_backend as storage
from webapp.server import _SESSIONS, _LOCK, _restore_llm_from_keystore, _persist


def _spawn_mongod() -> subprocess.Popen:
    dbpath = Path(__file__).parent.parent / "data" / "mongo"
    dbpath.mkdir(parents=True, exist_ok=True)
    exe = _find_mongod()
    return subprocess.Popen(
        [exe, "--dbpath", str(dbpath), "--bind_ip", "127.0.0.1",
         "--port", "27017",
         "--logpath", str(dbpath / "mongod.log"), "--logappend"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=0x08000000)   # CREATE_NO_WINDOW


def _start_mongo_backend():
    """STOCKFLOW_PERSIST=mongo 时：复用/拉起 mongod 并连接。返回本进程拉起的
    mongod 句柄（关停时树杀；复用他人实例则返回 None）。失败 → 纯内存模式。"""
    # 已有实例 → 直接复用（关停时绝不杀它）
    if storage.ping(_MONGO_URI, timeout_ms=2000):
        logger.info("检测到已运行的 MongoDB(127.0.0.1:27017)，直接复用")
        storage.connect()
        return None
    mongod_proc = None
    mongod_exe = _find_mongod()
    if mongod_exe and Path(mongod_exe).exists():
        try:
            mongod_proc = _spawn_mongod()
        except Exception as e:
            logger.warning("mongod 启动失败，纯内存模式运行: %r", e)
    else:
        logger.warning("找不到 mongod（可用环境变量 %s 指定），纯内存模式运行："
                       "会话/自选/模拟盘重启即丢", _MONGOD_ENV)
    # 就绪轮询：仅当本进程已拉起 mongod 才等它（0.5s 间隔，上限 20s）；
    # mongod 没起/不存在时绝不空等 20s——直接一次 connect()（失败即降级）。
    if mongod_proc is not None:
        deadline = time.monotonic() + _MONGO_PORT_WAIT_S
        while time.monotonic() < deadline:
            if storage.ping(_MONGO_URI, timeout_ms=1000):
                break
            if mongod_proc.poll() is not None:
                break   # mongod 进程已退出，不再空等
            time.sleep(0.5)
    storage.connect()
    return mongod_proc


def _restore_sessions_from_store() -> None:
    """把库里的会话恢复进内存热缓存；并给每个会话回填 keystore 里的 active key
    （key 不入库，但 DPAPI 密文在 data/llm_keys.json，重启后自动可用，免重输）。"""
    restored = storage.load_all_sessions()
    if not restored:
        return
    with _LOCK:
        for tok, doc in restored.items():
            if tok in _SESSIONS:
                continue
            _restore_llm_from_keystore(doc)   # 库里 llm=None → 用配置库里的 key 回填
            _SESSIONS[tok] = doc
    logger.info("已从 %s 恢复 %s 个会话（含 history/自选/模拟盘）",
                storage.BACKEND, len(restored))


def _recover_history_from_reports() -> int:
    """把 data/reports/ 下已落盘、但历史里没有的分析结果补进各会话历史。

    背景：早期版本没装 MongoDB 时历史只存内存，重启即丢，但报告文件一直在
    data/reports/{task_id}.json。这里做一次性对账（可重复执行，按 task_id 去重）：
    报告自带 token → 属于哪个会话就补到哪个会话，会话不存在则先建一个（老链接
    继续有效）。key 配置库里 active 的 key 会回填到这些会话上，打开老链接即可用。
    永不抛：任何一份坏文件只跳过它。
    """
    from webapp.server import _report_dir, _TASK_ID_RE
    try:
        names = os.listdir(_report_dir())
    except OSError:
        return 0
    recovered = 0
    for name in names:
        stem, ext = os.path.splitext(name)
        if ext != ".json" or not _TASK_ID_RE.match(stem or ""):
            continue
        try:
            with open(os.path.join(_report_dir(), name), encoding="utf-8") as f:
                rep = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(rep, dict) or rep.get("status") != "done":
            continue
        token, task_id = rep.get("token"), rep.get("task_id") or stem
        if not isinstance(token, str) or not token:
            continue
        decision = rep.get("decision") or {}
        with _LOCK:
            sess = _SESSIONS.get(token)
            if sess is None:
                sess = {"llm": None, "history": [], "created_at": datetime.now(),
                        "last_active": datetime.now()}
                _restore_llm_from_keystore(sess)
                _SESSIONS[token] = sess
            if any(h.get("task_id") == task_id for h in sess["history"]):
                continue   # 已在历史里，不重复补
            sess["history"].append({
                "task_id": task_id, "ticker": rep.get("ticker"),
                "trade_date": rep.get("trade_date"),
                "action": decision.get("action"),
                "confidence": decision.get("confidence"),
                "risk_score": decision.get("risk_score"),
                "agreement": decision.get("agreement"),
                "created_at": rep.get("finished_at") or rep.get("created_at")
                             or datetime.now().isoformat(timespec="seconds"),
                "recovered": True,
            })
            sess["history"].sort(key=lambda h: str(h.get("created_at") or ""))
            if len(sess["history"]) > 200:
                sess["history"] = sess["history"][-200:]
            _persist(token, sess)
        recovered += 1
    if recovered:
        logger.info("已从 data/reports 找回 %s 条历史分析（补进对应会话）", recovered)
    return recovered


@asynccontextmanager
async def lifespan(web: FastAPI):
    mongod_proc = None
    try:
        if storage.BACKEND == "mongo":
            mongod_proc = _start_mongo_backend()
        else:
            if storage.connect():
                logger.info("会话持久化已启用：SQLite（%s）——重启不丢历史",
                            getattr(storage._impl, "db_path", lambda: "data/stockflow.db")())
            else:
                logger.warning("SQLite 初始化失败，纯内存模式运行：会话重启即丢")
        _restore_sessions_from_store()
    except Exception as e:
        logger.warning("会话持久化初始化异常，纯内存模式运行: %r", e)
        mongod_proc = None   # 异常路径不掌握进程句柄 → 关停不杀（宁漏勿误杀）
    _recover_history_from_reports()
    # 调度线程寄生在本进程内（不注册 Windows 计划任务、不另起进程，
    # 否则与启动器的 Job Object / 「点停止就真停」语义打架）
    try:
        from webapp import scheduler
        scheduler.start_scheduler()
    except Exception as e:
        logger.warning("定时调度启动失败，不影响其余功能: %r", e)
    try:
        yield
    finally:
        try:
            from webapp import scheduler
            scheduler.stop_scheduler()
        except Exception:
            pass
        try:
            storage.close()
        finally:
            if mongod_proc is not None and mongod_proc.poll() is None:
                # 本进程拉起的 mongod 才树杀（复用的实例不动）；先关 MongoClient 连接
                subprocess.run(["taskkill", "/PID", str(mongod_proc.pid), "/T", "/F"],
                              capture_output=True, creationflags=0x08000000)


web = FastAPI(title="StockFlow-CN Web", lifespan=lifespan)
web.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])

# API 路由在 server.py 里已带 /api 前缀，这里无前缀引入即可
# （勿用 mount：它会给子应用路由再加一层前缀导致 /api/api/*）
from webapp.server import app as api_app
web.include_router(api_app.router)

# 资料库、定时任务、选股、用户偏好、链路追踪、运维（缓存/日志）的 router
# 自带 /api 前缀（同样勿 mount）
from webapp import library, scheduler, screen, prefs, trace, ops
web.include_router(library.router)
web.include_router(scheduler.router)
web.include_router(screen.router)
web.include_router(prefs.router)
web.include_router(trace.router)
web.include_router(ops.router)

_STATIC_DIR = Path(__file__).parent / "static"
_DIST_DIR = _STATIC_DIR / "dist"
_LEGACY_INDEX = (_STATIC_DIR / "index.html").read_text(encoding="utf-8")

# 新版前端（frontend/ 的 Vite 构建产物）：存在则优先托管；
# 否则回退旧版单页 index.html，保证「只装了 Python 也能用」。
if (_DIST_DIR / "assets").exists():
    web.mount("/assets", StaticFiles(directory=str(_DIST_DIR / "assets")), name="assets")


@web.get("/", response_class=HTMLResponse)
def index():
    dist_index = _DIST_DIR / "index.html"
    if dist_index.exists():
        return dist_index.read_text(encoding="utf-8")
    return _LEGACY_INDEX


@web.get("/favicon.ico")
def favicon():
    f = _DIST_DIR / "favicon.ico"
    if f.exists():
        return FileResponse(f)
    raise HTTPException(404, "not found")


@web.get("/health")
def health():
    return {"ok": True}


@web.get("/api/meta")
def meta():
    """前端启动自检：当前托管的是新界面还是旧单页。"""
    return {"frontend": "dist" if (_DIST_DIR / "index.html").exists() else "legacy",
            "version": "0.2.1"}
