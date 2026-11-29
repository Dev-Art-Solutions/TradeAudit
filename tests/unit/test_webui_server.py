"""
Smoke tests for the FastAPI web UI backend - covers the empty-account /
no-MT5 paths every real first-run hits, plus basic strategy CRUD.
"""
from pathlib import Path
import base64

import pytest
from fastapi.testclient import TestClient

from tradeaudit.webui.context import AppContext
from tradeaudit.webui.server import create_app


API_TOKEN = "test-token-fixed-for-assertions"


@pytest.fixture
def client(test_settings, test_db_manager):
    ctx = AppContext(settings=test_settings, db_manager=test_db_manager)
    app = create_app(ctx, api_token=API_TOKEN)
    return TestClient(app, headers={"X-TradeAudit-Token": API_TOKEN})


def test_index_serves_spa_shell(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "TradeAudit" in res.text


def test_index_embeds_the_api_token_for_the_frontend_to_read(client):
    res = client.get("/")
    assert f'window.__TA_TOKEN__="{API_TOKEN}"' in res.text


def test_api_rejects_requests_without_the_token(test_settings, test_db_manager):
    ctx = AppContext(settings=test_settings, db_manager=test_db_manager)
    app = create_app(ctx, api_token=API_TOKEN)
    unauthenticated_client = TestClient(app)  # no token header at all

    assert unauthenticated_client.get("/api/state").status_code == 401
    assert unauthenticated_client.post("/api/sync", json={}).status_code == 401

    wrong_token_client = TestClient(app, headers={"X-TradeAudit-Token": "wrong"})
    assert wrong_token_client.get("/api/state").status_code == 401

    # The page itself and its static assets must stay reachable without the
    # token - the frontend has to be able to load the page to obtain it.
    assert unauthenticated_client.get("/").status_code == 200
    assert unauthenticated_client.get("/assets/app.js").status_code == 200


def test_security_headers_and_origin_validation(client):
    res = client.get("/api/state")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "no-referrer"
    assert res.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]
    assert len(res.headers["x-request-id"]) == 32

    rejected = client.post(
        "/api/settings",
        headers={"Origin": "https://malicious.example"},
        json={"login": 1},
    )
    assert rejected.status_code == 403


def test_health_reports_runtime_dependencies(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ok",
        "version": "0.1.0-test",
        "database": "ok",
        "mt5": "DISCONNECTED",
    }


def test_unhandled_error_is_redacted_and_correlated(test_settings, test_db_manager):
    ctx = AppContext(settings=test_settings, db_manager=test_db_manager)
    app = create_app(ctx, api_token=API_TOKEN)

    @app.get("/api/test-crash")
    def test_crash():
        raise RuntimeError("sensitive implementation detail")

    crash_client = TestClient(app, headers={"X-TradeAudit-Token": API_TOKEN})
    res = crash_client.get("/api/test-crash")
    assert res.status_code == 500
    assert res.json()["detail"] == "Unexpected application error."
    assert "sensitive implementation detail" not in res.text
    assert res.json()["request_id"] == res.headers["x-request-id"]


def test_payload_validation_and_log_bounds(client):
    assert client.post("/api/settings", json={"login": -1}).status_code == 422
    assert client.post("/api/settings", json={"timeout_ms": 10}).status_code == 422
    assert client.post("/api/strategies", json={"name": ""}).status_code == 422
    assert client.get("/api/logs/recent?lines=0").status_code == 422
    assert client.get("/api/logs/recent?lines=2001").status_code == 422


def test_state_with_no_account_configured(client):
    res = client.get("/api/state")
    assert res.status_code == 200
    body = res.json()
    assert body["connection_state"] == "DISCONNECTED"
    assert body["account"] is None
    assert body["settings"] is None


def test_trades_and_dashboard_empty_before_any_sync(client):
    trades = client.get("/api/trades")
    assert trades.status_code == 200
    assert trades.json() == []

    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["metrics"]["total_trades"] == 0
    assert dashboard.json()["data_quality"]["grade"] == "N/A"
    assert len(dashboard.json()["audit_snapshot"]["dataset_sha256"]) == 64


def test_audit_snapshot_is_privacy_safe_and_versioned(client):
    res = client.get("/api/audit-snapshot")
    assert res.status_code == 200
    body = res.json()
    assert body["schema_version"] == 1
    assert len(body["dataset_sha256"]) == 64
    assert "account_id" not in res.text.lower()
    assert "position_id" not in res.text.lower()


def test_sync_without_saved_settings_returns_400(client):
    res = client.post("/api/sync", json={})
    assert res.status_code == 400


def test_sync_establishes_safety_backup_before_mutating_history(client):
    from tradeaudit.domain.models import SyncResult

    client.post("/api/settings", json={"login": 777, "server": "Test-Server"})
    ctx = client.app.state.tradeaudit_context
    events = []
    original_protection = ctx.backup_service.ensure_recent_backup

    def protect(**kwargs):
        events.append("backup")
        return original_protection(**kwargs)

    def synchronize(**kwargs):
        events.append("sync")
        return SyncResult(account_id=777, success=True, message="Done")

    ctx.backup_service.ensure_recent_backup = protect
    ctx.sync_service.sync_account_history = synchronize

    res = client.post("/api/sync", json={})

    assert res.status_code == 200
    assert events == ["backup", "sync"]
    assert "pre_sync" in res.json()["backup_protection"]["filename"]
    assert ctx.backup_service.list_backups()


def test_sync_is_canceled_when_safety_backup_fails(client):
    client.post("/api/settings", json={"login": 777, "server": "Test-Server"})
    ctx = client.app.state.tradeaudit_context
    ctx.backup_service.ensure_recent_backup = lambda **kwargs: (_ for _ in ()).throw(OSError("disk full"))

    res = client.post("/api/sync", json={})

    assert res.status_code == 503
    assert "synchronization was canceled" in res.json()["detail"]


def test_connect_with_unreachable_account_returns_400(client):
    # Whether MetaTrader5 is installed in the test environment or not, a bogus
    # account/server must surface as a clean 400 with a message, never a crash.
    res = client.post("/api/connect", json={
        "mt5_path": "", "login": 12345, "server": "Demo-Server",
        "timeout_ms": 5000, "password": "x"
    })
    assert res.status_code == 400
    assert res.json()["detail"]


def test_settings_round_trip(client):
    save = client.post("/api/settings", json={
        "mt5_path": r"C:\MT5\terminal64.exe", "login": 999, "server": "Test-Server", "timeout_ms": 30000
    })
    assert save.status_code == 200

    state = client.get("/api/state").json()
    assert state["settings"]["login"] == 999
    assert state["settings"]["server"] == "Test-Server"


def test_strategy_crud(client):
    create = client.post("/api/strategies", json={"name": "Breakout", "description": "A strategy"})
    assert create.status_code == 200
    strategy_id = create.json()["id"]

    listed = client.get("/api/strategies").json()
    assert any(s["id"] == strategy_id for s in listed)

    updated = client.put(f"/api/strategies/{strategy_id}", json={"name": "Breakout v2", "description": "Updated"})
    assert updated.json()["name"] == "Breakout v2"

    deleted = client.delete(f"/api/strategies/{strategy_id}")
    assert deleted.json()["ok"] is True


def test_breakdown_and_strategy_vs_trader_empty(client):
    assert client.get("/api/breakdown").status_code == 200
    svt = client.get("/api/strategy-vs-trader").json()
    assert svt["quality_verdict"] == "NO_TRADES"


def test_recent_logs_endpoint_returns_a_list(client):
    # Whether or not a log file exists yet for this settings instance, the
    # endpoint must always respond with a path and a list, never error.
    res = client.get("/api/logs/recent")
    assert res.status_code == 200
    body = res.json()
    assert "path" in body
    assert isinstance(body["lines"], list)


def test_diagnostics_are_operational_and_privacy_safe(client):
    res = client.get("/api/diagnostics")
    assert res.status_code == 200
    body = res.json()
    assert body["overall"] in {"ready", "degraded", "attention"}
    assert {check["key"] for check in body["checks"]} == {"database", "storage", "disk", "backup", "mt5"}
    serialized = res.text.lower()
    assert "password" not in serialized
    assert "account_id" not in serialized


@pytest.fixture
def existing_trade_id(test_settings, test_db_manager):
    """Journal notes/annotations have a real FK to trades - seed one to reference."""
    from datetime import datetime, timezone
    from tradeaudit.domain.models import Trade
    from tradeaudit.infrastructure.repositories.trade_repository import TradeRepository

    repo = TradeRepository(test_db_manager)
    saved = repo.save_trades(1, [Trade(
        account_id=1, position_id=1, symbol="EURUSD", direction="BUY",
        open_time=datetime(2026, 1, 1, tzinfo=timezone.utc), status="CLOSED",
    )])
    return saved[0].id


def test_journal_note_round_trip(client, existing_trade_id):
    default_note = client.get(f"/api/trades/{existing_trade_id}/journal").json()
    assert default_note["trade_id"] == existing_trade_id
    assert default_note["rating"] == "A"

    saved = client.post(f"/api/trades/{existing_trade_id}/journal", json={
        "setup_name": "Breakout retest",
        "rating": "B",
        "pre_trade_thesis": "Expecting continuation above resistance.",
        "post_trade_review": "Entered late.",
        "lessons_learned": "Wait for confirmation candle.",
        "mistakes_identified": ["FOMO_ENTRY"],
        "checklist_data": {"Checked HTF trend": True},
    }).json()
    assert saved["rating"] == "B"
    assert saved["mistakes_identified"] == ["FOMO_ENTRY"]

    reloaded = client.get(f"/api/trades/{existing_trade_id}/journal").json()
    assert reloaded["pre_trade_thesis"] == "Expecting continuation above resistance."


def test_annotation_crud(client, existing_trade_id):
    created = client.post(f"/api/trades/{existing_trade_id}/annotations", json={
        "timeframe": "M15",
        "annotation_type": "TREND_LINE",
        "p1_time": "2026-01-01T10:00:00+00:00",
        "p1_price": 1.1000,
        "p2_time": "2026-01-01T11:00:00+00:00",
        "p2_price": 1.1050,
        "color": "#58a6ff",
    }).json()
    assert created["id"] is not None

    listed = client.get(f"/api/trades/{existing_trade_id}/annotations").json()
    assert any(a["id"] == created["id"] for a in listed)

    deleted = client.delete(f"/api/annotations/{created['id']}").json()
    assert deleted["ok"] is True


def test_annotation_rejects_unknown_type(client, existing_trade_id):
    res = client.post(f"/api/trades/{existing_trade_id}/annotations", json={"annotation_type": "NOT_A_REAL_TYPE"})
    assert res.status_code == 400


def test_screenshot_upload_saves_file_and_attaches_to_journal(client, existing_trade_id):
    tiny_png_base64 = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    res = client.post(f"/api/trades/{existing_trade_id}/screenshot", json={"image_base64": "data:image/png;base64," + tiny_png_base64})
    assert res.status_code == 200
    body = res.json()
    assert Path(body["path"]).exists()
    assert body["path"] in body["note"]["screenshot_paths"]
    Path(body["path"]).unlink(missing_ok=True)


def test_screenshot_upload_rejects_non_png_content(client, existing_trade_id):
    payload = base64.b64encode(b"not a png").decode("ascii")
    res = client.post(
        f"/api/trades/{existing_trade_id}/screenshot",
        json={"image_base64": "data:image/png;base64," + payload},
    )
    assert res.status_code == 400


def test_screenshot_endpoints_serve_and_delete_with_security(client, existing_trade_id):
    tiny_png_base64 = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    # 1. Upload screenshot
    res = client.post(
        f"/api/trades/{existing_trade_id}/screenshot",
        json={"image_base64": "data:image/png;base64," + tiny_png_base64},
    )
    assert res.status_code == 200
    body = res.json()
    filename = body["filename"]
    out_path = Path(body["path"])
    assert out_path.exists()

    # 2. Fetch screenshot via header token
    get_res = client.get(f"/api/screenshots/{filename}")
    assert get_res.status_code == 200
    assert get_res.headers["content-type"] == "image/png"
    assert get_res.content == base64.b64decode(tiny_png_base64)

    # 3. Fetch screenshot via query param token without header
    token = client.headers.get("X-TradeAudit-Token")
    client_no_header = client.app
    from starlette.testclient import TestClient
    unauth_client = TestClient(client_no_header)
    query_res = unauth_client.get(f"/api/screenshots/{filename}?token={token}")
    assert query_res.status_code == 200
    assert query_res.headers["content-type"] == "image/png"

    # 4. Reject directory traversal attempts
    traversal_res1 = client.get("/api/screenshots/../secret.png")
    assert traversal_res1.status_code in (400, 404)
    traversal_res2 = client.get("/api/screenshots/sub/image.png")
    assert traversal_res2.status_code in (400, 404)

    # 5. Delete screenshot
    del_res = client.delete(f"/api/trades/{existing_trade_id}/screenshots/{filename}")
    assert del_res.status_code == 200
    assert del_res.json()["ok"] is True
    assert not out_path.exists()

    # Note should no longer contain this screenshot
    note_res = client.get(f"/api/trades/{existing_trade_id}/journal").json()
    assert filename not in [Path(p).name for p in note_res["screenshot_paths"]]

    # 6. Delete invalid filename rejects
    del_bad = client.delete(f"/api/trades/{existing_trade_id}/screenshots/..bad.png")
    assert del_bad.status_code == 400


def test_live_journal_without_account(client):
    res = client.get("/api/live-journal/positions").json()
    assert res["status"] == "Configure MT5 settings first"
    assert res["positions"] == []


def test_assign_strategy_and_emotion_and_csv_export(client, existing_trade_id):
    strat = client.post("/api/strategies", json={"name": "TrendFollowing"}).json()
    strat_id = strat["id"]

    assign_res = client.post(f"/api/trades/{existing_trade_id}/assign-strategy", json={"strategy_id": strat_id})
    assert assign_res.status_code == 200
    assert assign_res.json()["ok"] is True
    assert assign_res.json()["trade"]["strategy_id"] == strat_id

    emotion_res = client.post(f"/api/trades/{existing_trade_id}/emotion", json={
        "emotion_tag": "CALM",
        "behavior_notes": "Well planned trade."
    })
    assert emotion_res.status_code == 200
    assert emotion_res.json()["ok"] is True

    behavior_res = client.post("/api/behavior/analyze")
    assert behavior_res.status_code == 200
    assert "flags" in behavior_res.json()

    csv_res = client.get("/api/trades/export-csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    assert "EURUSD" in csv_res.text
    assert "TrendFollowing" in csv_res.text
    assert "Net Profit" in csv_res.text

    # Test filtered CSV export
    filtered_csv_res = client.get("/api/trades/export-csv?symbol=EURUSD&direction=BUY")
    assert filtered_csv_res.status_code == 200
    assert "EURUSD" in filtered_csv_res.text

    # Test JSON export endpoint
    json_res = client.get("/api/trades/export-json")
    assert json_res.status_code == 200
    assert "application/json" in json_res.headers.get("content-type", "")
    export_data = json_res.json()
    assert isinstance(export_data, list)
    assert len(export_data) >= 1
    trade_item = next((item for item in export_data if item["symbol"] == "EURUSD"), None)
    assert trade_item is not None
    assert trade_item["strategy_name"] == "TrendFollowing"
    assert "net_profit" in trade_item

    # Test filtered JSON export with non-matching filter
    empty_json_res = client.get("/api/trades/export-json?symbol=NONEXISTENT")
    assert empty_json_res.status_code == 200
    assert empty_json_res.json() == []


def test_report_endpoint_returns_markdown_with_evidence_and_data_quality(client, existing_trade_id):
    res = client.get("/api/report")
    assert res.status_code == 200
    body = res.json()
    assert "markdown" in body
    assert body["export_type"] == "Standard"
    markdown = body["markdown"]
    assert "dataset_sha256:" in markdown
    assert "data_quality_score:" in markdown
    assert "Audit Data Quality" in markdown
    assert "Evidence Fingerprint" in markdown


def test_report_endpoint_supports_export_types(client, existing_trade_id):
    summary_res = client.get("/api/report?export_type=Summary")
    assert summary_res.status_code == 200
    summary_body = summary_res.json()
    assert summary_body["export_type"] == "Summary"
    assert "export_type: Summary" in summary_body["markdown"]
    assert "Multi-Dimensional Performance Breakdowns" not in summary_body["markdown"]

    full_res = client.get("/api/report?export_type=Full")
    assert full_res.status_code == 200
    full_body = full_res.json()
    assert full_body["export_type"] == "Full"
    assert "export_type: Full" in full_body["markdown"]
    assert "## 9. Complete Trade Ledger" in full_body["markdown"]

    fallback_res = client.get("/api/report?export_type=invalid_type")
    assert fallback_res.status_code == 200
    assert fallback_res.json()["export_type"] == "Standard"


def test_report_endpoint_supports_filters_privacy_and_ai_prompt(client, existing_trade_id):
    res = client.get("/api/report?symbol=EURUSD&period=ALL_TIME&mask_account=false&hide_broker=false")
    assert res.status_code == 200
    data = res.json()
    assert "ai_prompt" in data
    assert "Targeted AI Audit Questions" in data["ai_prompt"]
    assert "You are an elite quantitative trading coach" in data["ai_prompt"]
    assert data["filters"]["symbol"] == "EURUSD"
    assert data["privacy"]["mask_account"] is False
    assert "symbols: 'EURUSD'" in data["markdown"]


def test_manual_backup_and_backups_list(client):
    initial = client.get("/api/backups")
    assert initial.status_code == 200
    assert isinstance(initial.json(), list)

    created = client.post("/api/backup")
    assert created.status_code == 200
    data = created.json()
    assert "filename" in data
    assert "path" in data

    after = client.get("/api/backups")
    assert after.status_code == 200
    backups = after.json()
    assert len(backups) >= 1
    assert backups[0]["filename"] == data["filename"]
    assert "size_bytes" in backups[0]
    assert "created_at" in backups[0]


def test_to_jsonable_path_serialization():
    from tradeaudit.webui.serialization import to_jsonable
    p = Path("some/arbitrary/path.sqlite")
    assert to_jsonable(p) == str(p)

def test_quant_endpoint_returns_monte_carlo_and_confidence_intervals(client, existing_trade_id):
    from tradeaudit.infrastructure.database.models import TradeModel
    ctx = client.app.state.tradeaudit_context
    with ctx.db_manager.session_scope() as session:
        trade = session.query(TradeModel).filter(TradeModel.id == existing_trade_id).first()
        trade.realized_r = 1.8
        trade.profit = 180.0
        session.commit()

    res = client.get("/api/quant")
    assert res.status_code == 200
    data = res.json()

    assert "monte_carlo" in data
    assert "risk_of_ruin" in data
    assert "confidence_intervals" in data
    assert "ulcer_index_r" in data
    assert "martin_ratio_r" in data
    assert "gain_to_pain_ratio" in data
    assert data["trades_with_r_count"] >= 1

    mc = data["monte_carlo"]
    assert "percentile_5th_r" in mc
    assert "percentile_50th_r" in mc
    assert "percentile_95th_r" in mc
    assert len(mc["percentile_50th_r"]) > 1
    assert "worst_consecutive_losses_95th" in mc

    ci = data["confidence_intervals"]
    assert "win_rate_ci" in ci
    assert "expectancy_ci" in ci
    assert "is_statistically_significant" in ci

def test_breakdown_endpoint_returns_all_eight_dimensions_with_seeded_trades(client, existing_trade_id):
    from tradeaudit.infrastructure.database.models import TradeModel
    ctx = client.app.state.tradeaudit_context
    with ctx.db_manager.session_scope() as session:
        trade = session.query(TradeModel).filter(TradeModel.id == existing_trade_id).first()
        trade.symbol = "EURUSD"
        trade.direction = "BUY"
        trade.status = "CLOSED"
        trade.profit = 120.0
        trade.realized_r = 2.4
        trade.emotion_tag = "CALM"
        session.commit()

    res = client.get("/api/breakdown")
    assert res.status_code == 200
    b = res.json()

    assert "by_symbol" in b
    assert "by_direction" in b
    assert "by_session" in b
    assert "by_weekday" in b
    assert "by_hour" in b
    assert "by_context" in b
    assert "by_streak" in b
    assert "by_emotion" in b
    assert "by_compliance" in b

    assert "EURUSD" in b["by_symbol"]
    assert b["by_symbol"]["EURUSD"]["total_trades"] >= 1
    assert "BUY" in b["by_direction"]
    assert "CALM" in b["by_emotion"]
    assert "POST_WIN" in b["by_context"]
    assert "STREAK_0" in b["by_streak"]


def test_strategy_vs_trader_endpoint_with_seeded_trades(client, existing_trade_id):
    from datetime import datetime, timezone
    from tradeaudit.infrastructure.database.models import TradeModel
    from tradeaudit.domain.models import Trade
    ctx = client.app.state.tradeaudit_context

    # Update existing trade as Good Win (Compliant + Win)
    account_id = 1
    with ctx.db_manager.session_scope() as session:
        t1 = session.query(TradeModel).filter(TradeModel.id == existing_trade_id).first()
        account_id = t1.account_id
        t1.status = "CLOSED"
        t1.profit = 150.0
        t1.realized_r = 1.5
        t1.compliance_status = "COMPLIANT"
        t1.emotion_tag = "CALM"
        session.commit()

    # Add second trade as Bad Loss (Deviation + Loss) under same account
    t2 = Trade(
        account_id=account_id,
        position_id=999,
        symbol="GBPUSD",
        direction="SELL",
        status="CLOSED",
        open_time=datetime(2026, 1, 1, 14, 0, tzinfo=timezone.utc),
        close_time=datetime(2026, 1, 1, 15, 0, tzinfo=timezone.utc),
        profit=-100.0,
        realized_r=-1.0,
        compliance_status="DEVIATION",
        emotion_tag="REVENGE"
    )
    ctx.trade_repo.save_trades(account_id, [t2])

    res = client.get("/api/strategy-vs-trader")
    assert res.status_code == 200
    data = res.json()

    assert data["total_performance"]["total_trades"] == 2
    assert "four_quadrants" in data
    q = data["four_quadrants"]
    assert q["good_wins_count"] == 1
    assert q["good_wins_net_r"] == 1.5
    assert q["bad_losses_count"] == 1
    assert q["bad_losses_net_r"] == -1.0

    assert data["compliant_performance"]["total_trades"] == 1
    assert data["deviation_performance"]["total_trades"] == 1
    assert data["emotional_performance"]["total_trades"] == 1
    assert "quality_verdict" in data
    assert data["quality_verdict"] in (
        "HIGH_DISCIPLINE", "EXECUTION_BREAKDOWN", "FLAWED_STRATEGY_LUCKY_DEVIATIONS",
        "FLAWED_STRATEGY_AND_EXECUTION", "BALANCED", "ALL_TRADES_DEVIATIONS"
    )
    assert "actual_cumulative_r_series" in data
    assert "compliant_cumulative_r_series" in data
    assert "no_bad_losses_cumulative_r_series" in data
    assert data["discipline_alpha_r"] == 1.0
    assert data["discipline_alpha_monetary"] == 100.0
    assert "rule_adherence_rate" in data
    assert "bad_loss_drag_pct" in data



def test_live_journal_endpoint_returns_events_when_present(client):
    from datetime import datetime, timezone
    from tradeaudit.domain.models import TradeEventRecord, TradeEventType

    ctx = client.app.state.tradeaudit_context
    rec = TradeEventRecord(
        position_id=5005,
        event_type=TradeEventType.SL_MODIFIED.value,
        timestamp=datetime.now(timezone.utc),
        details={"old_sl": 1.0850, "new_sl": 1.0800, "reason": "SL_MOVED_AWAY"}
    )
    ctx.trade_event_repo.save_trade_event(rec)

    res = client.get("/api/live-journal/positions")
    assert res.status_code == 200
    data = res.json()
    assert "positions" in data
    assert "events" in data
    assert any(e["position_id"] == 5005 for e in data["events"])
    ev = next(e for e in data["events"] if e["position_id"] == 5005)
    assert ev["event_type"] == "SL_MODIFIED"
    assert ev["details"]["reason"] == "SL_MOVED_AWAY"


def test_strategy_with_symbols_and_sessions(client):
    payload = {
        "name": "London Breakout",
        "description": "Momentum strategy during London session",
        "allowed_symbols": ["EURUSD", "GBPUSD"],
        "allowed_sessions": ["LONDON"],
        "min_rr": 2.0,
        "max_risk_pct": 1.0,
        "max_trades_per_day": 3,
        "requires_sl": True,
        "requires_tp": False,
        "allowed_direction": "BUY",
        "is_active": True
    }
    res = client.post("/api/strategies", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "London Breakout"
    assert data["allowed_symbols"] == ["EURUSD", "GBPUSD"]
    assert data["allowed_sessions"] == ["LONDON"]
    assert data["requires_sl"] is True
    assert data["allowed_direction"] == "BUY"

    strat_id = data["id"]
    get_res = client.get("/api/strategies")
    assert get_res.status_code == 200
    strat = next(s for s in get_res.json() if s["id"] == strat_id)
    assert strat["allowed_symbols"] == ["EURUSD", "GBPUSD"]
    assert strat["allowed_sessions"] == ["LONDON"]


def test_dashboard_daily_summary_and_underwater_series(client):
    # Verify empty state first
    empty_res = client.get("/api/dashboard")
    assert empty_res.status_code == 200
    assert empty_res.json()["daily_summary"] == []

    # Configure account and save trades on multiple days
    client.post("/api/settings", json={"login": 8888, "server": "Test-Broker", "password": "pass"})
    from datetime import datetime, timezone
    from tradeaudit.domain.models import Trade

    ctx = client.app.state.tradeaudit_context
    t1 = Trade(
        account_id=8888, position_id=1, symbol="EURUSD", direction="BUY",
        open_time=datetime(2026, 3, 10, 8, 30, tzinfo=timezone.utc),
        close_time=datetime(2026, 3, 10, 10, 15, tzinfo=timezone.utc),
        status="CLOSED", profit=120.0, realized_r=2.4
    )
    t2 = Trade(
        account_id=8888, position_id=2, symbol="GBPUSD", direction="SELL",
        open_time=datetime(2026, 3, 10, 13, 0, tzinfo=timezone.utc),
        close_time=datetime(2026, 3, 10, 14, 0, tzinfo=timezone.utc),
        status="CLOSED", profit=-40.0, realized_r=-0.8
    )
    t3 = Trade(
        account_id=8888, position_id=3, symbol="USDJPY", direction="BUY",
        open_time=datetime(2026, 3, 11, 9, 0, tzinfo=timezone.utc),
        close_time=datetime(2026, 3, 11, 11, 0, tzinfo=timezone.utc),
        status="CLOSED", profit=75.0, realized_r=1.5
    )
    ctx.trade_repo.save_trades(8888, [t1, t2, t3])

    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["metrics"]["total_trades"] == 3
    assert len(data["metrics"]["drawdown_r_series"]) == 3

    daily = data["daily_summary"]
    assert len(daily) == 2
    day1 = daily[0]
    assert day1["date"] == "2026-03-10"
    assert day1["trades_count"] == 2
    assert day1["wins"] == 1
    assert day1["losses"] == 1
    assert day1["net_profit"] == 80.0
    assert day1["net_r"] == 1.6
    assert day1["win_rate"] == 0.5

    day2 = daily[1]
    assert day2["date"] == "2026-03-11"
    assert day2["trades_count"] == 1
    assert day2["wins"] == 1
    assert day2["losses"] == 0
    assert day2["net_profit"] == 75.0
    assert day2["net_r"] == 1.5
    assert day2["win_rate"] == 1.0

    # Test Symbol Filtering
    sym_res = client.get("/api/dashboard?symbol=USDJPY")
    assert sym_res.status_code == 200
    sym_data = sym_res.json()
    assert sym_data["metrics"]["total_trades"] == 1
    assert sym_data["filter"]["symbol"] == "USDJPY"
    assert sym_data["filter"]["total_unfiltered_trades"] == 3
    assert sym_data["filter"]["filtered_trades"] == 1
    assert sym_data["daily_summary"][0]["date"] == "2026-03-11"

    # Test Advanced Risk metrics on all trades
    all_res = client.get("/api/dashboard")
    adv = all_res.json()["advanced_risk"]
    assert adv["largest_win"] == 120.0
    assert adv["largest_loss"] == -40.0
    assert adv["long_trades_count"] == 2
    assert adv["short_trades_count"] == 1
    assert adv["win_loss_payout_ratio"] is not None
    assert all_res.json()["available_symbols"] == ["EURUSD", "GBPUSD", "USDJPY"]



def test_get_trade_detail_with_lifecycle_and_deals(client):
    from datetime import datetime, timezone
    from tradeaudit.domain.models import Trade, TradeDeal
    from tradeaudit.infrastructure.database.models import SLHistoryModel, TradeEventModel

    ctx = client.app.state.tradeaudit_context
    deal_in = TradeDeal(
        ticket=9001, account_id=8888, order_ticket=8001, position_id=555, symbol="EURUSD",
        type="BUY", entry="ENTRY_IN", time=datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc),
        volume=1.0, price=1.0850, profit=0.0, commission=-3.5
    )
    deal_out = TradeDeal(
        ticket=9002, account_id=8888, order_ticket=8002, position_id=555, symbol="EURUSD",
        type="SELL", entry="ENTRY_OUT", time=datetime(2026, 4, 1, 12, 0, tzinfo=timezone.utc),
        volume=1.0, price=1.0890, profit=400.0, commission=-3.5
    )
    trade = Trade(
        account_id=8888, position_id=555, symbol="EURUSD", direction="BUY",
        open_time=datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc),
        close_time=datetime(2026, 4, 1, 12, 0, tzinfo=timezone.utc),
        open_price=1.0850, close_price=1.0890, initial_sl=1.0820, initial_tp=1.0910,
        volume=1.0, status="CLOSED", profit=400.0, commission=-7.0, realized_r=2.0,
        planned_rr=2.0, monetary_risk=200.0, risk_percentage=1.0,
        compliance_status="COMPLIANT", deals=[deal_in, deal_out]
    )
    ctx.trade_repo.save_deals([deal_in, deal_out])
    saved = ctx.trade_repo.save_trades(8888, [trade])
    saved_id = saved[0].id

    # Record an SL modification and lifecycle event for position 555
    with ctx.db_manager.session_scope() as session:
        session.add(SLHistoryModel(
            trade_id=saved_id, position_id=555, old_sl=1.0820, new_sl=1.0850,
            timestamp=datetime(2026, 4, 1, 11, 0, tzinfo=timezone.utc),
            change_reason="Trailing SL to breakeven"
        ))
        session.add(TradeEventModel(
            trade_id=saved_id, position_id=555, event_type="SL_MODIFIED",
            timestamp=datetime(2026, 4, 1, 11, 0, tzinfo=timezone.utc),
            details="SL moved closer to price"
        ))

    # Fetch trade details via GET /api/trades/{trade_id}
    res = client.get(f"/api/trades/{saved_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == saved_id
    assert data["symbol"] == "EURUSD"
    assert data["direction"] == "BUY"
    assert data["realized_r"] == 2.0
    assert len(data["deals"]) == 2
    assert len(data["sl_history"]) == 1
    assert data["sl_history"][0]["new_sl"] == 1.0850
    assert "Trailing SL" in data["sl_history"][0]["change_reason"]
    assert len(data["events"]) == 1
    assert data["events"][0]["event_type"] == "SL_MODIFIED"

    # Test non-existent trade returns 404
    bad_res = client.get("/api/trades/9999999")
    assert bad_res.status_code == 404


def test_report_endpoint_supports_ai_personas(client, existing_trade_id):
    # Quant persona (default)
    quant_res = client.get("/api/report?persona=quant")
    assert quant_res.status_code == 200
    quant_data = quant_res.json()
    assert quant_data.get("persona") == "quant"
    assert "Quantitative Edge & Risk Officer" in quant_data["ai_prompt"]

    # Prop Firm persona
    prop_res = client.get("/api/report?persona=prop_firm")
    assert prop_res.status_code == 200
    prop_data = prop_res.json()
    assert prop_data.get("persona") == "prop_firm"
    assert "Prop Firm Challenge & Evaluation Auditor" in prop_data["ai_prompt"]
    assert "5% daily / 10% maximum" in prop_data["ai_prompt"]

    # Psychology persona
    psych_res = client.get("/api/report?persona=psychology")
    assert psych_res.status_code == 200
    psych_data = psych_res.json()
    assert psych_data.get("persona") == "psychology"
    assert "Trading Psychologist & Discipline Mentor" in psych_data["ai_prompt"]
    assert "psychological circuit breaker" in psych_data["ai_prompt"]
    assert "tilt" in psych_data["ai_prompt"]


def test_report_export_html_endpoint(client, existing_trade_id):
    # Standalone HTML export
    res = client.get("/api/report/export-html?persona=prop_firm&export_type=Standard")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert 'tradeaudit-dossier-prop_firm-standard' in res.headers.get("content-disposition", "")
    html_text = res.text
    assert "<!DOCTYPE html>" in html_text
    assert "TradeAudit Standard Audit Dossier" in html_text
    assert "@media print" in html_text
    assert "Executive Summary" in html_text
    assert "Prop Firm" in html_text


def test_bulk_update_trades_endpoint(client, existing_trade_id):
    from datetime import datetime, timezone
    from tradeaudit.domain.models import Trade
    # Create a second trade so we have at least 2 trades to bulk update
    ctx = client.app.state.tradeaudit_context
    account_id = 9999
    trade2 = Trade(
        account_id=account_id,
        position_id=9998,
        symbol="GBPUSD",
        direction="BUY",
        volume=0.1,
        open_time=datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc),
        open_price=1.2500,
        initial_sl=1.2450,
        planned_rr=2.0,
        status="CLOSED",
        profit=50.0,
    )
    saved = ctx.trade_repo.save_trades(account_id, [trade2])
    trade2_id = saved[0].id

    # 1. Validation error: empty trade_ids
    bad_res = client.post("/api/trades/bulk-update", json={"trade_ids": []})
    assert bad_res.status_code == 422

    # 2. Create strategy to assign
    strat_res = client.post("/api/strategies", json={
        "name": "Bulk Scalp",
        "description": "Test",
        "min_rr": 1.0,
        "requires_sl": True,
        "requires_tp": False,
        "allowed_direction": "ALL",
        "is_active": True
    })
    assert strat_res.status_code == 200
    strat_id = strat_res.json()["id"]

    # 3. Bulk assign strategy
    res_strat = client.post("/api/trades/bulk-update", json={
        "trade_ids": [existing_trade_id, trade2_id],
        "strategy_id": strat_id,
        "update_strategy": True,
    })
    assert res_strat.status_code == 200
    data_strat = res_strat.json()
    assert data_strat["ok"] is True
    assert data_strat["strategy_updated_count"] >= 1

    # 4. Bulk update emotion
    res_emo = client.post("/api/trades/bulk-update", json={
        "trade_ids": [existing_trade_id, trade2_id],
        "emotion_tag": "CALM",
        "update_emotion": True,
    })
    assert res_emo.status_code == 200
    data_emo = res_emo.json()
    assert data_emo["ok"] is True
    assert data_emo["emotion_updated_count"] >= 1

    # 5. Verify through GET /api/trades
    trades_res = client.get("/api/trades")
    assert trades_res.status_code == 200
    all_trades = {t["id"]: t for t in trades_res.json()}
    if existing_trade_id in all_trades:
        assert all_trades[existing_trade_id]["emotion_tag"] == "CALM"


def test_quant_endpoint_with_custom_scenarios(client, existing_trade_id):
    from datetime import datetime, timezone
    from tradeaudit.domain.models import Trade

    ctx = client.app.state.tradeaudit_context
    trade_with_r = Trade(
        account_id=1,
        position_id=202,
        symbol="EURUSD",
        direction="BUY",
        volume=0.1,
        open_time=datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc),
        close_time=datetime(2026, 4, 1, 11, 0, tzinfo=timezone.utc),
        open_price=1.1000,
        close_price=1.1050,
        initial_sl=1.0950,
        planned_rr=2.0,
        realized_r=2.0,
        profit=50.0,
        status="CLOSED"
    )
    ctx.trade_repo.save_trades(1, [trade_with_r])

    # Test GET /api/quant with query parameters
    res = client.get("/api/quant?simulations=100&horizon=50&ruin_threshold_r=5.0&target_r=15.0&sampling_method=shuffle")
    assert res.status_code == 200
    data = res.json()
    assert "monte_carlo" in data
    mc = data["monte_carlo"]
    assert mc["horizon_trades"] == 50
    assert mc["ruin_threshold_r"] == 5.0
    assert mc["target_r"] == 15.0
    assert mc["sampling_method"] == "shuffle_without_replacement"
    assert mc["simulations_count"] == 100

    # VaR and CVaR fields should be present
    assert "var_95_r" in data
    assert "cvar_95_r" in data
    assert "var_99_r" in data
    assert "cvar_99_r" in data


def test_live_journal_summary_metrics(client):
    res = client.get("/api/live-journal/positions")
    assert res.status_code == 200
    data = res.json()
    assert "summary" in data
    summary = data["summary"]
    assert "count" in summary
    assert "total_profit" in summary
    assert "total_swap" in summary
    assert "total_volume" in summary
    assert "unprotected_count" in summary
    assert summary["count"] == 0
    assert summary["unprotected_count"] == 0
