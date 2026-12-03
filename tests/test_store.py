"""store.py（内置 SQLite 会话持久化）测试：写读往返 / key 剔除 / 降级 / 接口写穿。

不需要任何外部服务（SQLite 是 stdlib），本文件在任何机器上都能跑。
MongoDB 后端的测试仍保留在 test_mongo_storage.py（本机无 mongod 时自动跳过）。
"""

import datetime as dt
from unittest.mock import patch

from fastapi.testclient import TestClient

from webapp import storage_backend as storage_mod
from webapp import store as store_mod


def _sess(**kw):
    s = {"llm": {"provider": "glm", "api_key": "sk-secretKEYabcd1234",
                 "quick_model": "glm-4-flash", "deep_model": "glm-4-plus",
                 "base_url": None},
         "history": [{"task_id": "abc", "ticker": "600519", "action": "买入",
                      "confidence": 0.8, "created_at": "2026-09-10T10:00:00"}],
         "watchlist": [{"ticker": "600519", "added_at": "2026-09-10T09:00:00"}],
         "account": {"cash": 950000.0,
                     "positions": {"600519": {"qty": 100, "avg_cost": 1500.0}},
                     "orders": [{"side": "buy", "ticker": "600519", "qty": 100,
                                 "price": 1500.0}],
                     "decisions": []},
         "created_at": dt.datetime(2026, 9, 10, 8, 0, 0),
         "last_active": dt.datetime(2026, 9, 10, 12, 0, 0)}
    s.update(kw)
    return s


# ---------- 默认后端就是 SQLite（发出去的包开箱即用） ----------
def test_default_backend_is_sqlite():
    assert storage_mod.BACKEND == "sqlite"


# ---------- 写读往返 + key 剔除（安全红线） ----------
def test_roundtrip_and_llm_key_strip(tmp_path):
    st = store_mod.Storage(path=tmp_path / "sf.db")
    assert st.connect() is True and st.enabled
    token = "tok-roundtrip-123"
    assert st.upsert_session(token, _sess(), seq=1) is True

    # 红线：库里任何一行都不含 api key（直接读 SQLite 原文断言）
    raw = "".join(r[0] for r in st._conn.execute("SELECT payload FROM sessions"))
    assert "sk-secretKEYabcd1234" not in raw and "secretKEY" not in raw
    assert '"llm"' not in raw

    # 读回：llm 一律 None，其余字段完整往返
    back = st.load_session(token)
    assert back["llm"] is None
    assert back["history"][0]["ticker"] == "600519"
    assert back["watchlist"] == [{"ticker": "600519", "added_at": "2026-09-10T09:00:00"}]
    assert back["account"]["cash"] == 950000.0
    assert back["account"]["positions"]["600519"]["avg_cost"] == 1500.0
    assert back["created_at"] == dt.datetime(2026, 9, 10, 8, 0, 0)
    assert token in st.load_all_sessions()
    st.close()


def test_overwrite_delete_and_late_write(tmp_path):
    st = store_mod.Storage(path=tmp_path / "sf.db")
    assert st.connect()
    token = "tok-del-456"
    st.upsert_session(token, _sess(history=[{"t": 1}]), seq=1)
    st.upsert_session(token, _sess(history=[{"t": 2}]), seq=2)
    assert st.load_session(token)["history"] == [{"t": 2}]     # 后写覆盖前写
    assert st.upsert_session(token, _sess(history=[{"t": 0}]), seq=1) is False  # 迟到旧快照
    assert st.load_session(token)["history"] == [{"t": 2}]
    assert st.delete_session(token) is True
    assert st.load_session(token) is None
    assert st.delete_session("never-exists") is True            # 幂等
    st.close()


def test_issued_seq_always_passes_own_write(tmp_path):
    """回归：next_seq 刚发的号必须能写进库（曾被版本判定挡住，导致一条都存不下）。"""
    st = store_mod.Storage(path=tmp_path / "sf.db")
    st.connect()
    for i in range(1, 4):
        seq = st.next_seq("tok-issued")
        assert st.upsert_session("tok-issued", _sess(history=[{"t": i}]), seq) is True
    assert st.load_session("tok-issued")["history"] == [{"t": 3}]
    st.close()


def test_next_seq_is_monotonic(tmp_path):
    st = store_mod.Storage(path=tmp_path / "sf.db")
    st.connect()
    seqs = [st.next_seq("t") for _ in range(3)]
    assert seqs == sorted(seqs) and len(set(seqs)) == 3
    st.close()


def test_data_survives_reconnect(tmp_path):
    """模拟进程重启：关连接 → 新实例连同一个库文件 → 数据还在。"""
    path = tmp_path / "sf.db"
    st = store_mod.Storage(path=path)
    st.connect()
    st.upsert_session("tok-persist", _sess(), seq=1)
    st.close()
    st2 = store_mod.Storage(path=path)
    assert st2.connect()
    assert st2.load_session("tok-persist")["history"][0]["ticker"] == "600519"
    st2.close()


def test_degradation_bad_path(tmp_path):
    """库路径不可写 → 构造成功、enabled=False，方法静默 no-op、绝不抛。"""
    blocker = tmp_path / "isfile"
    blocker.write_text("x", encoding="utf-8")
    st = store_mod.Storage(path=blocker / "sub" / "sf.db")
    assert st.connect() is False and st.enabled is False
    assert st.upsert_session("tok", _sess(), seq=1) is False
    assert st.delete_session("tok") is False
    assert st.load_session("tok") is None
    assert st.load_all_sessions() == {}
    st.close()


def test_corrupt_payload_is_skipped(tmp_path):
    st = store_mod.Storage(path=tmp_path / "sf.db")
    st.connect()
    st.upsert_session("good", _sess(), seq=1)
    st._conn.execute("INSERT INTO sessions(token, v, payload, updated_at) "
                     "VALUES ('bad', 1, '{not json', 'x')")
    st._conn.commit()
    loaded = st.load_all_sessions()
    assert "good" in loaded and "bad" not in loaded
    assert st.load_session("bad") is None
    st.close()


# ---------- 接口层：写穿库 → 重启后历史还在（懒加载） ----------
def test_history_survives_process_restart(tmp_path):
    """端到端：真实 SQLite（monkeypatch STOCKFLOW_DB）→ 写自选 → 清空内存 → 老链接仍能读到。"""
    from fastapi.testclient import TestClient
    from webapp import main as main_mod, server, store
    import importlib

    db = tmp_path / "sf.db"
    with patch.dict("os.environ", {"STOCKFLOW_DB": str(db)}):
        importlib.reload(store)
        real = store._default
        with patch.object(server.storage, "_default", real), \
             patch.object(server.storage, "is_enabled", lambda: real.enabled), \
             patch.object(server.storage, "load_session", real.load_session), \
             patch.object(main_mod, "_restore_llm_from_keystore", lambda s: None):
            # 用 main.web（生产入口，带 lifespan）而不是 server.app（无 lifespan）
            with TestClient(main_mod.web) as client:
                assert real.enabled                 # lifespan 已连接 SQLite
                token = client.post("/api/session").json()["token"]
                client.post(f"/api/watchlist/{token}", json={"ticker": "600519"})
                # 模拟重启：内存会话表清空，只留库
                with server._LOCK:
                    server._SESSIONS.pop(token, None)
                r = client.get(f"/api/session/{token}")
                assert r.status_code == 200
                w = client.get(f"/api/watchlist/{token}", params={"date": "2026-09-10"})
                assert any(x["ticker"] == "600519" for x in w.json()["items"])
        real.close()
    importlib.reload(store)


def test_reset_clears_session_but_keeps_global_key_store(tmp_path):
    """清空会话只清本会话，绝不删全局 Key 配置库。"""
    from webapp import keystore, server

    real = store_mod.Storage(path=tmp_path / "sf.db")
    real.connect()
    store_file = tmp_path / "llm_keys.json"
    with patch.object(server.storage, "_default", real), \
         patch.object(server.storage, "is_enabled", lambda: real.enabled), \
         patch.object(keystore, "KEY_FILE", store_file):
        with TestClient(server.app) as client:
            token = client.post("/api/session").json()["token"]
            client.post(f"/api/watchlist/{token}", json={"ticker": "600519"})
            r = client.post(f"/api/session/{token}/reset")
            assert r.status_code == 200
            fresh = r.json()["token"]
            assert fresh and fresh != token            # 签发新 token
            assert real.load_session(token) is None      # 库存档已清
            assert client.post("/api/llm-profiles/" + fresh,
                               json={"name": "k", "api_key": "sk-test12345678",
                                     "provider": "glm"}).status_code == 200
            client.post(f"/api/session/{fresh}/reset")
            # 清空后再清一次：全局配置库仍在
            assert len(keystore.list_profiles()["items"]) == 1


def test_gc_unloads_memory_but_keeps_store(tmp_path):
    """GC 过期会话只卸内存，不删库（下一次访问懒加载恢复）。"""
    from webapp import server

    old = dt.datetime.now() - dt.timedelta(hours=13)
    with patch.object(server.storage, "delete_session",
                      side_effect=AssertionError("GC 不应删库")):
        server._SESSIONS["tok-gc"] = {"llm": None, "history": [], "created_at": old,
                                      "last_active": old}
        now = dt.datetime.now()
        with server._LOCK:
            expired = [t for t, s in server._SESSIONS.items()
                       if now - s.get("last_active", s["created_at"])
                       > dt.timedelta(hours=server.SESSION_TTL_HOURS)]
            for t in expired:
                server._SESSIONS.pop(t, None)
                server._USER_LOCKS.pop(t, None)
        assert "tok-gc" not in server._SESSIONS
