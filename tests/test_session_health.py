import asyncio
import shutil
import time

from fastapi.testclient import TestClient

from backend import boss_api
from backend.config import ROOT
from backend.main import create_app
from backend.models import SessionCheck
from backend.scheduler import session_check_schedule
from backend.session_health import probe_session
from backend.storage import Storage

PROFILE = ROOT / "data" / "browser_profile"


def _session() -> boss_api.Session:
    return boss_api.Session(user_agent="UA", cookies={"__zp_stoken__": "t"}, captured_at=time.time())


def _expired() -> SessionCheck:
    return SessionCheck(
        checked_at="2026-12-11 09:00:00",
        ok=False,
        stage="expired",
        code=37,
        message="BOSS 登录态已失效（业务码 37）。",
    )


def test_probe_reuses_cached_session(monkeypatch):
    monkeypatch.setattr(boss_api, "load_cached_session", lambda profile: _session())
    calls: list[str] = []

    async def fake_search(params, session, *, limit, page_size=30):
        calls.append(params["query"])
        return [{"jobName": "x"}]

    monkeypatch.setattr(boss_api, "search_jobs", fake_search)

    check = asyncio.run(probe_session(PROFILE))
    assert check.ok is True
    assert check.stage == "cached"
    assert calls == ["运营"]


def test_probe_refreshes_then_succeeds(monkeypatch):
    monkeypatch.setattr(boss_api, "load_cached_session", lambda profile: _session())
    state = {"calls": 0}

    async def fake_search(params, session, *, limit, page_size=30):
        state["calls"] += 1
        if state["calls"] == 1:
            raise boss_api.ApiError("joblist 业务码 37：风控", code=37)
        return [{"jobName": "x"}]

    async def fake_capture(profile):
        return _session()

    monkeypatch.setattr(boss_api, "search_jobs", fake_search)
    monkeypatch.setattr(boss_api, "capture_session", fake_capture)

    check = asyncio.run(probe_session(PROFILE))
    assert (check.ok, check.stage) == (True, "refreshed")
    assert state["calls"] == 2


def test_probe_reports_expired_with_code(monkeypatch):
    monkeypatch.setattr(boss_api, "load_cached_session", lambda profile: _session())

    async def always_fail(params, session, *, limit, page_size=30):
        raise boss_api.ApiError("joblist 业务码 37：风控", code=37)

    async def fake_capture(profile):
        return _session()

    monkeypatch.setattr(boss_api, "search_jobs", always_fail)
    monkeypatch.setattr(boss_api, "capture_session", fake_capture)

    check = asyncio.run(probe_session(PROFILE))
    assert check.ok is False
    assert check.stage == "expired"
    assert check.code == 37
    assert "login_once.py" in check.message


def test_probe_without_refresh_is_skipped_when_no_cache(monkeypatch):
    monkeypatch.setattr(boss_api, "load_cached_session", lambda profile: None)

    async def boom(*args, **kwargs):
        raise AssertionError("allow_refresh=False 时不应启动浏览器")

    monkeypatch.setattr(boss_api, "capture_session", boom)

    check = asyncio.run(probe_session(PROFILE, allow_refresh=False))
    assert check.stage == "skipped"
    assert check.ok is True


def test_storage_round_trips_session_check(tmp_path):
    store = Storage(tmp_path / "radar.db")
    store.initialize()
    assert store.session_check() is None

    store.save_session_check(_expired())
    saved = store.session_check()
    assert saved is not None
    assert (saved.ok, saved.stage, saved.code) == (False, "expired", 37)

    store.save_session_check(_expired().model_copy(update={"ok": True, "stage": "cached", "code": None}))
    latest = store.session_check()
    assert latest is not None and latest.ok is True


def test_scheduler_schedule_defaults(monkeypatch):
    monkeypatch.delenv("BOSS_SESSION_CHECK_WEEKDAY", raising=False)
    monkeypatch.delenv("BOSS_SESSION_CHECK_TIME", raising=False)
    assert session_check_schedule() == ("mon", 9, 0)

    monkeypatch.setenv("BOSS_SESSION_CHECK_WEEKDAY", "fri")
    monkeypatch.setenv("BOSS_SESSION_CHECK_TIME", "07:30")
    assert session_check_schedule() == ("fri", 7, 30)

    monkeypatch.setenv("BOSS_SESSION_CHECK_TIME", "99:99")
    assert session_check_schedule()[1:] == (9, 0)


def test_overview_surfaces_session_expired(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(ROOT / "data" / "demo_raw.json", data)
    store = Storage(data / "radar.db")
    store.initialize()
    store.save_session_check(_expired())

    with TestClient(create_app(root=tmp_path, public_demo=True)) as client:
        overview = client.get("/api/overview").json()
        assert overview["active_warning"]["code"] == "session_expired"
        assert "登录态" in overview["active_warning"]["message"]
        assert overview["total_jobs"] == 12


def test_session_endpoints_in_public_mode(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(ROOT / "data" / "demo_raw.json", data)

    with TestClient(create_app(root=tmp_path, public_demo=True)) as client:
        status = client.get("/api/session/status").json()
        assert status["auto_check_enabled"] is False
        assert status["next_check"] is None
        assert status["last_check"] is None
        assert client.post("/api/session/check").status_code == 409


def test_weekly_session_check_is_scheduled_locally(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(ROOT / "data" / "demo_raw.json", data)
    monkeypatch.delenv("BOSS_SESSION_CHECK_WEEKDAY", raising=False)
    monkeypatch.delenv("BOSS_SESSION_CHECK_TIME", raising=False)

    with TestClient(create_app(root=tmp_path, public_demo=False)) as client:
        status = client.get("/api/session/status").json()
        assert status["auto_check_enabled"] is True
        assert status["next_check"].endswith("09:00:00")
