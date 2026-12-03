"""会话持久化后端选择（server.py / main.py 统一从这里拿 storage）。

- 默认 **SQLite**（webapp/store.py）：stdlib 自带，零外部依赖，任何机器重启都
  能恢复历史/自选/模拟盘。这是「发给别人就能用」的默认路径。
- `STOCKFLOW_PERSIST=mongo` 时退回旧版 **MongoDB**（webapp/storage.py，需要本机
  mongod），行为与之前完全一致。
- 两者对外接口相同：is_enabled / connect / close / ping / next_seq /
  upsert_session / delete_session / load_session / load_all_sessions / Storage。
"""

import importlib
import os

BACKEND = (os.environ.get("STOCKFLOW_PERSIST") or "sqlite").strip().lower()
if BACKEND not in ("sqlite", "mongo"):
    BACKEND = "sqlite"

_impl = importlib.import_module("webapp.storage" if BACKEND == "mongo" else "webapp.store")

Storage = _impl.Storage
_default = _impl._default        # 当前后端的默认实例（测试可替换）
is_enabled = _impl.is_enabled
connect = _impl.connect
close = _impl.close
next_seq = _impl.next_seq
upsert_session = _impl.upsert_session
delete_session = _impl.delete_session
load_all_sessions = _impl.load_all_sessions


def load_session(token: str):
    """单会话懒加载；Mongo 后端没有单查接口时退回全量读后取键。"""
    fn = getattr(_impl, "load_session", None)
    if fn is not None:
        return fn(token)
    return _impl.load_all_sessions().get(token)


def ping(uri: str = "", timeout_ms: int = 2000) -> bool:
    """探测数据库是否可达（Mongo 后端才是真实探测；SQLite 永远是本地文件）。"""
    fn = getattr(_impl, "ping", None)
    if fn is None:
        return False
    try:
        return fn(uri, timeout_ms=timeout_ms)
    except TypeError:
        return fn(uri)
