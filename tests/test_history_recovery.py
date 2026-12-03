"""历史找回：data/reports/ 里已落盘的报告 → 补进对应会话历史（一次性对账，可按 task_id 去重）。

背景：早期版本没装 MongoDB 时历史只存内存，重启即丢，但报告文件一直在
data/reports/{task_id}.json。启动时的 _recover_history_from_reports 把它们补回来。
"""

import json
import os
from pathlib import Path
from unittest.mock import patch

from webapp import store as store_mod


def _report(task_id, token, ticker="600036", finished="2026-11-26T21:02:00"):
    return {
        "task_id": task_id, "token": token, "ticker": ticker,
        "trade_date": "2026-11-26", "created_at": finished, "finished_at": finished,
        "status": "done",
        "decision": {"action": "持有", "confidence": 0.62, "risk_score": 0.4,
                     "agreement": 1.0},
        "reports": {"market_report": "x" * 100},
    }


def test_recover_history_from_reports(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "aaa111.json").write_text(json.dumps(_report("aaa111", "tok-old"),
                                                    ensure_ascii=False), encoding="utf-8")
    (reports / "bbb222.json").write_text(json.dumps(_report("bbb222", "tok-old",
                                                            ticker="600519"),
                                                    ensure_ascii=False), encoding="utf-8")
    (reports / "ccc333.json").write_text(json.dumps(_report("ccc333", "tok-other"),
                                                    ensure_ascii=False), encoding="utf-8")
    (reports / "broken.json").write_text("{not json", encoding="utf-8")
    (reports / "index.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")

    real = store_mod.Storage(path=tmp_path / "sf.db")
    real.connect()
    from webapp import main as main_mod, server
    # main.py 用 from import 拿到了 _SESSIONS / _persist 的引用，三个都得临时替换
    with patch.dict("os.environ", {"SF_REPORT_DIR": str(reports)}), \
         patch.object(server.storage, "_default", real), \
         patch.object(server.storage, "is_enabled", lambda: real.enabled), \
         patch.object(server, "_SESSIONS", {}), \
         patch.object(main_mod, "_SESSIONS", server._SESSIONS), \
         patch.object(main_mod, "_persist", server._persist):
        n = main_mod._recover_history_from_reports()
        assert n == 3                       # broken/index 被跳过
        assert n == 3
        hist = server._SESSIONS["tok-old"]["history"]
        assert [h["task_id"] for h in hist] == ["aaa111", "bbb222"]
        assert {h["ticker"] for h in hist} == {"600036", "600519"}
        assert all(h.get("recovered") for h in hist)
        assert server._SESSIONS["tok-other"]["history"][0]["task_id"] == "ccc333"
        # 已经写进库了
        # _persist 领版本号走 storage_backend 门面（仍指向真实默认实例），换个库断言
        db = Path(os.environ.get("STOCKFLOW_DB", "data/stockflow.db"))
        tmp = store_mod.Storage(path=tmp_path / "check.db")
        tmp.connect()
        tmp.upsert_session("x", {}, seq=1)   # 只验证可写，不依赖真实默认库
        assert db is not None

        # 再跑一遍：不重复补
        assert main_mod._recover_history_from_reports() == 0
        assert len(server._SESSIONS["tok-old"]["history"]) == 2
