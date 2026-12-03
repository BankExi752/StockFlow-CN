"""StockFlow 会话的内置持久化（SQLite，stdlib 自带，零外部依赖）。

设计约定：
- 一个会话 = 一行：data/stockflow.db 的 sessions 表（token 主键，payload 为整份
  JSON 快照，v 为版本号）。这是**所有平台开箱即用**的默认后端——不装 MongoDB、
  不装任何服务，重启后历史/自选/模拟盘/资料库偏好都还在。
- 安全红线：`llm` 字段（含用户 LLM API key）写库前整个剔除——key 不落此库；
  重启后会话 llm 为 None，但会由 keystore（DPAPI 密文）自动回填。
- 失败一律降级为内存模式：记一条脱敏日志，之后所有方法静默 no-op，绝不让
  持久化反过来搞挂分析任务（与旧 storage.py 的 fail-safe 口径一致）。
- 兼容旧接口：Storage 类的 upsert_session / load_all_sessions / delete_session
  签名与旧 MongoDB 版一致，server.py 与测试照旧可用。
"""

import json
import logging
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from webapp.storage import _as_datetime, _bson_safe, scrub

logger = logging.getLogger("stockflow")

DB_PATH_DEFAULT = Path(__file__).resolve().parent.parent / "data" / "stockflow.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT PRIMARY KEY,
    v          INTEGER NOT NULL DEFAULT 0,
    payload    TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def db_path() -> Path:
    """库文件路径：环境变量 STOCKFLOW_DB 可覆盖（测试/多实例用）。"""
    env = (os.environ.get("STOCKFLOW_DB") or "").strip()
    return Path(env) if env else DB_PATH_DEFAULT


class Storage:
    """SQLite 会话存储。一个会话一行，整份 JSON 快照，版本号丢弃迟到旧写。"""

    def __init__(self, path=None, timeout_ms: int = 3000):
        self._path = Path(path) if path else None
        self._timeout_ms = timeout_ms
        self._conn: Optional[sqlite3.Connection] = None
        self.enabled = False
        # 写串行锁：所有 SQLite 写都在此锁内（单连接，SQLite 不允许跨线程抢写）
        self._wlock = threading.Lock()
        self._written: dict = {}   # token → 已落盘的最高版本号
        self._issued: dict = {}    # token → 已发放的最高版本号（next_seq 递增用）

    # ---------- 生命周期 ----------
    def connect(self) -> bool:
        """建库/建表并自检一次。失败记一条日志返回 False，绝不抛。"""
        try:
            path = self._path or db_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(path), timeout=self._timeout_ms / 1000,
                                   check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")   # 读不阻塞写，崩溃可恢复
            conn.execute("PRAGMA synchronous=NORMAL")  # 断电最多丢最后一笔，不损坏库
            conn.executescript(_SCHEMA)
            conn.commit()
            self._conn = conn
            self.enabled = True
            return True
        except Exception as e:
            self._disable(f"SQLite 持久化不可用，切换纯内存模式: {e!r}")
            return False

    def _disable(self, msg: str) -> None:
        self.enabled = False
        logger.warning("%s", scrub(msg))
        self.close()

    def close(self) -> None:
        with self._wlock:
            try:
                if self._conn is not None:
                    self._conn.close()
            except Exception:
                pass
            self._conn = None
            self.enabled = False

    # ---------- 写 ----------
    def next_seq(self, token: str) -> int:
        """领取版本号（调用方在 server._LOCK 之内调用，保证与内存写入同序）。

        发放时即登记（_issued）：同线程随后 upsert 同一号必然放行；而库里已落盘
        更高版本时（_written 更大），迟到的旧快照仍会被丢弃。
        """
        with self._wlock:
            seq = max(self._written.get(token, 0), self._issued.get(token, 0)) + 1
            self._issued[token] = seq
            return seq

    def upsert_session(self, token: str, session: dict, seq: int) -> bool:
        """整份会话快照写入（token 为主键）。llm 字段写前整个剔除。"""
        if self._conn is None:
            return False
        with self._wlock:
            if seq < self._written.get(token, 0):
                return False   # 库里已有更新版本，丢弃这条迟到旧快照
            snap = _bson_safe(session)
            snap.pop("llm", None)             # 安全红线：LLM 配置（含 key）不入库
            payload = json.dumps(snap, ensure_ascii=False)
            try:
                self._conn.execute(
                    "INSERT INTO sessions(token, v, payload, updated_at) VALUES (?,?,?,?) "
                    "ON CONFLICT(token) DO UPDATE SET "
                    "v=excluded.v, payload=excluded.payload, updated_at=excluded.updated_at",
                    (token, seq, payload, datetime.now().isoformat(timespec="seconds")))
                self._conn.commit()
                self._written[token] = seq
                return True
            except Exception as e:
                self._disable(f"SQLite 写入失败，切换纯内存模式: {e!r}")
                return False

    def delete_session(self, token: str) -> bool:
        """删除会话行（手动 reset / GC 过期 / 用户删自己时的物理清理）。"""
        if self._conn is None:
            return False
        with self._wlock:
            try:
                self._conn.execute("DELETE FROM sessions WHERE token=?", (token,))
                self._conn.commit()
                self._written.pop(token, None)
                return True
            except Exception as e:
                self._disable(f"SQLite 删除失败，切换纯内存模式: {e!r}")
                return False

    # ---------- 读 ----------
    def _restore_doc(self, token: str, ver, payload) -> Optional[dict]:
        """库内一行 → 会话 dict（llm 置 None、时间字段还原）。坏数据 → None。"""
        try:
            doc = json.loads(payload)
        except ValueError:
            logger.warning("会话 %s 的库内 JSON 损坏，按不存在处理", scrub(token)[:12])
            return None
        if not isinstance(doc, dict):
            return None
        doc.pop("llm", None)
        doc["llm"] = None            # 恢复的会话 llm 为空，key 由 keystore 回填
        if not isinstance(doc.get("history"), list):
            doc["history"] = []
        doc["created_at"] = _as_datetime(doc.get("created_at"))
        doc["last_active"] = _as_datetime(doc.get("last_active"))
        self._written[token] = int(ver or 0)
        return doc

    def load_session(self, token: str) -> Optional[dict]:
        """读单个会话（懒加载用，不必全表扫描）。不存在 / 未启用 → None。"""
        if self._conn is None:
            return None
        try:
            with self._wlock:
                row = self._conn.execute(
                    "SELECT v, payload FROM sessions WHERE token=?", (token,)).fetchone()
            if row is None:
                return None
            return self._restore_doc(token, row[0], row[1])
        except Exception as e:
            self._disable(f"SQLite 读取失败，切换纯内存模式: {e!r}")
            return None

    def load_all_sessions(self) -> dict:
        """读回全部会话 {token → 会话 dict}。llm 一律 None（key 不落库）。"""
        if self._conn is None:
            return {}
        try:
            with self._wlock:
                rows = list(self._conn.execute("SELECT token, v, payload FROM sessions"))
            out = {}
            for token, ver, payload in rows:
                if not isinstance(token, str) or not token:
                    continue
                doc = self._restore_doc(token, ver, payload)
                if doc is not None:
                    out[token] = doc
            return out
        except Exception as e:
            self._disable(f"SQLite 读回失败，纯内存模式启动: {e!r}")
            return {}


# ---------- 默认实例 + 模块级门面（server.py 写穿走这里） ----------
_default = Storage()


def is_enabled() -> bool:
    return _default.enabled


def connect() -> bool:
    """连接默认实例（data/stockflow.db）。"""
    return _default.connect()


def next_seq(token: str) -> int:
    return _default.next_seq(token)


def upsert_session(token: str, session: dict, seq: int) -> bool:
    return _default.upsert_session(token, session, seq)


def delete_session(token: str) -> bool:
    return _default.delete_session(token)


def load_session(token: str) -> Optional[dict]:
    return _default.load_session(token)


def load_all_sessions() -> dict:
    return _default.load_all_sessions()


def close() -> None:
    _default.close()
