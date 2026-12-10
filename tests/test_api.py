import asyncio
import csv
import io
import shutil
from pathlib import Path
from threading import Event

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.collector import VerificationRequired, build_search_params, wait_for_results
from backend.config import CITY_CODES, NATIONWIDE_CITY_CODE, ROOT, Settings
from backend.main import create_app


@pytest.fixture
def root(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(ROOT / "data" / "demo_raw.json", data)
    return tmp_path


@pytest.fixture
def client(root):
    with TestClient(create_app(root=root, public_demo=True)) as test_client:
        yield test_client


@pytest.mark.parametrize("route", ["/health", "/api/health"])
def test_health(client, route):
    response = client.get(route)
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ok",
        "version": "1.0.0",
        "public_demo_mode": True,
        "city": "全国",
        "job_count": 12,
        "run_count": 1,
        "scheduler_running": True,
        "next_run_time": body["next_run_time"],
    }
    assert body["next_run_time"].endswith("09:00:00")


def test_seed_is_idempotent(root):
    for _ in range(2):
        with TestClient(create_app(root=root, public_demo=True)) as client:
            body = client.get("/health").json()
            assert (body["job_count"], body["run_count"]) == (12, 1)


def test_overview(client):
    overview = client.get("/api/overview").json()
    assert overview["total_jobs"] == 12
    assert overview["rule_cleaned_count"] == 12
    assert overview["llm_cleaned_count"] == 0
    assert overview["avg_salary_min_k"] < overview["avg_salary_max_k"]
    assert overview["active_warning"] is None
    assert len(overview["last_run"]["steps"]) == 5


def test_jobs_filters_and_details(client):
    body = client.get("/api/jobs", params={"q": "大模型", "city": "成都"}).json()
    assert body["total"] == 1
    job = body["items"][0]
    assert len(job["ai_skills"]) == 3
    assert "raw_payload" not in job
    assert body["available_cities"] == ["成都"]
    assert job["source_url"].startswith("https://www.zhipin.com/web/geek/job?")
    assert "city=101270100" in job["source_url"]
    assert job["source_url"] != "https://www.zhipin.com/chengdu/"
    detail = client.get("/api/jobs/" + job["job_key"]).json()
    assert detail["raw_payload"]["description"].startswith("负责企业知识库")
    assert client.get("/api/jobs/不存在").status_code == 404
    assert client.get("/api/jobs?sort=无法排序").status_code == 422


def test_diff(client):
    response = client.get("/api/jobs/diff?city=成都")
    assert response.status_code == 200
    assert response.json()["items"]
    assert all(job["is_new_today"] for job in response.json()["items"])


def test_csv_export_applies_filters_and_has_bom(client):
    response = client.get("/api/jobs/export", params={"format": "csv", "q": "大模型"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="jobs.csv"'
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(rows) == 1
    assert rows[0]["岗位"] == "大模型应用工程师"
    assert rows[0]["最低月薪（K）"] == "17.5"


def test_json_export_applies_filters(client):
    response = client.get("/api/jobs/export?format=json&min_salary=16")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="jobs.json"'
    assert response.json()
    assert all(job["salary_min_k"] >= 16 for job in response.json())
    assert client.get("/api/jobs/export?format=其他").status_code == 422


def test_boss_multidim_filters_and_export_passthrough(client):
    full = client.get("/api/jobs").json()
    assert "3-5年" in full["available_experiences"]
    assert "本科" in full["available_educations"]
    assert "100-499人" in full["available_scales"]
    assert "刚刚活跃" in full["available_active_statuses"]

    # 自定义月薪区间
    ranged = client.get("/api/jobs", params={"min_salary": 6, "max_salary": 18}).json()
    assert ranged["total"] > 0
    assert all(6 <= job["salary_min_k"] <= 18 for job in ranged["items"])
    assert client.get("/api/jobs", params={"max_salary": -1}).status_code == 422

    # 大小写不敏感自定义技能
    rag_jobs = client.get("/api/jobs", params={"skill": "rag"}).json()
    assert rag_jobs["total"] >= 1
    assert any(job["title"] == "大模型应用工程师" for job in rag_jobs["items"])

    # 求职类型：实习 vs 全职
    interns = client.get("/api/jobs", params={"job_type": "实习"}).json()
    fulltime = client.get("/api/jobs", params={"job_type": "全职"}).json()
    assert interns["total"] >= 2
    assert fulltime["total"] >= 1
    assert interns["total"] + fulltime["total"] == full["total"]

    # 组合多维筛选 + JSON / CSV 导出透传
    params = {
        "job_type": "全职",
        "min_salary": 10,
        "max_salary": 20,
        "experience": "3-5年",
        "education": "本科",
        "company_scale": "100-499人",
        "active_status": "刚刚活跃",
        "skill": "python",
    }
    filtered = client.get("/api/jobs", params=params).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["title"] == "大模型应用工程师"

    json_export = client.get("/api/jobs/export", params={**params, "format": "json"})
    assert json_export.status_code == 200
    assert [item["title"] for item in json_export.json()] == ["大模型应用工程师"]

    csv_export = client.get("/api/jobs/export", params={**params, "format": "csv"})
    assert csv_export.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_export.content.decode("utf-8-sig"))))
    assert [row["岗位"] for row in rows] == ["大模型应用工程师"]


def test_local_config_key_mask_keep_clear_and_persist(root):
    key = "sk-0123456789abcd"
    with TestClient(create_app(root=root, public_demo=False)) as client:
        assert "武汉" in client.get("/api/config").json()["supported_cities"]
        response = client.put("/api/config", json={"llm_api_key": key, "city": "武汉"})
        assert response.status_code == 200
        assert key not in response.text
        assert response.json()["llm_api_key_masked"] == "sk-****abcd"
        assert response.json()["city_code"] == "101200100"
        assert client.put("/api/config", json={"llm_api_key": ""}).json()["has_api_key"]
    with TestClient(create_app(root=root, public_demo=False)) as client:
        assert client.get("/api/config").json()["has_api_key"]
        assert client.put("/api/config", json={"clear_api_key": True}).json()["llm_api_key_masked"] == ""
        assert key not in (root / "config.json").read_text(encoding="utf-8")


def test_city_switch_nationwide_major_and_custom_fallback(client):
    cfg = client.get("/api/config").json()
    assert cfg["city"] == "全国"
    assert cfg["city_code"] == NATIONWIDE_CITY_CODE == "100010000"
    assert "全国" in cfg["supported_cities"]
    assert len(cfg["supported_cities"]) >= 100
    for required in ("全国", "成都", "北京", "上海", "深圳", "广州", "杭州", "西安", "拉萨", "宜宾", "绵阳"):
        assert required in cfg["supported_cities"]

    nationwide = client.put("/api/config", json={"city": "全国"})
    assert nationwide.status_code == 200
    assert nationwide.json()["city"] == "全国"
    assert nationwide.json()["city_code"] == NATIONWIDE_CITY_CODE == "100010000"

    for city, expected_code in (
        ("上海", CITY_CODES["上海"]),
        ("北京", CITY_CODES["北京"]),
        ("深圳", CITY_CODES["深圳"]),
        ("拉萨", CITY_CODES["拉萨"]),
        ("宜宾", "101271101"),
        ("绵阳", "101270401"),
    ):
        resp = client.put("/api/config", json={"city": city})
        assert resp.status_code == 200
        assert resp.json()["city"] == city
        assert resp.json()["city_code"] == expected_code

    custom = client.put("/api/config", json={"city": "长宁县", "keyword": "AI 应用"})
    assert custom.status_code == 200
    assert custom.json()["city"] == "长宁县"
    assert custom.json()["city_code"] == "100010000"

    params = build_search_params(Settings(city="长宁县", city_code="100010000", keyword="AI 应用"))
    assert params == {"city": "100010000", "query": "长宁县 AI 应用"}

    dedup_params = build_search_params(
        Settings(city="长宁县", city_code="100010000", keyword="长宁县 Python")
    )
    assert dedup_params == {"city": "100010000", "query": "长宁县 Python"}

    nationwide_params = build_search_params(
        Settings(city="全国", city_code="100010000", keyword="AI 应用")
    )
    assert nationwide_params == {"city": "100010000", "query": "AI 应用"}

    invalid_pair = client.put("/api/config", json={"city": "上海", "city_code": "101010100"})
    assert invalid_pair.status_code == 422


def test_public_config_key_is_session_only(client, root):
    key = "sk-0123456789abcd"
    response = client.put("/api/config", json={"llm_api_key": key})
    assert response.status_code == 200
    assert response.json()["llm_api_key_masked"] == "sk-****abcd"
    assert key not in response.text
    assert key not in str(client.cookies)
    assert not (root / "config.json").exists()
    assert client.get("/api/config").json()["has_api_key"]
    client.cookies.clear()
    assert not client.get("/api/config").json()["has_api_key"]


def test_public_demo_uses_session_key(client, monkeypatch):
    requests = []
    client_class = httpx.AsyncClient

    def mock_llm(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"ai_skills":["模型服务","工作流","知识库"],"ai_summary":"建设智能知识库"}'
                            )
                        }
                    }
                ]
            },
        )

    def make_client(**options):
        return client_class(transport=httpx.MockTransport(mock_llm), **options)

    monkeypatch.setattr("backend.workflow.httpx.AsyncClient", make_client)
    assert client.put("/api/config", json={"llm_api_key": "sk-test-session"}).status_code == 200
    run = client.post("/api/runs/demo").json()
    assert run["status"] == "success"
    assert run["cleaned_llm_count"] == 12
    assert len(requests) == 12
    assert all(req.headers["Authorization"] == "Bearer sk-test-session" for req in requests)
    client.cookies.clear()
    assert client.post("/api/runs/demo").json()["cleaned_llm_count"] == 0
    assert len(requests) == 12


def test_public_rejects_untrusted_llm_endpoint(client):
    response = client.put(
        "/api/config",
        json={
            "llm_api_key": "sk-test-local-address",
            "llm_base_url": "http://127.0.0.1:8000/v1",
        },
    )
    assert response.status_code == 422
    assert "sk-" not in response.text


def test_invalid_config_does_not_echo_key(client):
    key = "sk-0123456789abcd"
    response = client.put("/api/config", json={"llm_api_key": key, "schedule_time": "25:10"})
    assert response.status_code == 422
    assert key not in response.text
    assert not client.get("/api/config").json()["has_api_key"]


def test_schedule_hot_reload(client):
    assert client.put("/api/config", json={"schedule_time": "18:37"}).status_code == 200
    assert client.get("/health").json()["next_run_time"].endswith("18:37:00")
    assert client.put("/api/config", json={"schedule_enabled": False}).status_code == 200
    assert client.get("/api/overview").json()["next_run_time"] is None
    assert client.put("/api/config", json={"schedule_enabled": True}).status_code == 200
    assert client.get("/api/overview").json()["next_run_time"].endswith("18:37:00")


def test_demo_and_run_history(client):
    response = client.post("/api/runs/demo")
    assert response.status_code == 200
    run = response.json()
    assert run["status"] == "degraded"
    assert run["updated_count"] == run["cleaned_rule_count"] == 12
    assert run["new_count"] == 0
    assert all(step["duration_ms"] >= 0 for step in run["steps"])
    assert client.get("/api/runs").json()[0] == run
    assert client.get("/api/runs/" + run["run_id"]).json() == run
    assert client.get("/api/runs/不存在").status_code == 404


def test_demo_incremental_batch(client):
    run = client.post("/api/runs/demo", json={"simulate_new_batch": True}).json()
    assert (run["fetched_count"], run["new_count"], run["updated_count"]) == (16, 4, 12)
    assert client.get("/api/jobs").json()["total"] == 16
    response = client.post("/api/runs/demo", json={"simulate_new_batch": True})
    assert response.json()["new_count"] == 0
    assert response.json()["updated_count"] == 16


def test_simulated_captcha_preserves_data(client):
    before = client.get("/api/jobs").json()
    run = client.post("/api/runs/demo", json={"simulate_captcha": True}).json()
    assert run["status"] == "warning_captcha"
    assert [step["status"] for step in run["steps"]] == [
        "success",
        "warning",
        "skipped",
        "skipped",
        "skipped",
    ]
    assert client.get("/api/jobs").json() == before
    warning = client.get("/api/overview").json()["active_warning"]
    assert (warning["level"], warning["code"]) == ("warning", "captcha_required")
    assert warning["message"] == run["warning_message"]
    client.post("/api/runs/demo")
    assert client.get("/api/overview").json()["active_warning"] is None


def test_cloud_live_returns_notice(client):
    response = client.post("/api/runs/live")
    assert response.status_code == 200
    assert response.json()["mode"] == "cloud_demo_notice"


def test_live_polling_and_captcha_timeout(root, monkeypatch):
    release, collecting, saved = Event(), Event(), Event()

    async def blocked(settings, profile, on_waiting, on_resumed, **_kwargs):
        assert settings.city == "全国"
        assert profile == root / "data" / "browser_profile"
        on_waiting("请手动完成验证。")
        collecting.set()
        await asyncio.to_thread(release.wait, 3)
        raise VerificationRequired("人工验证等待超时，已保留历史岗位。")

    from backend.storage import Storage

    save_run = Storage.save_run

    def observe_save(self, run):
        save_run(self, run)
        if run.status == "warning_captcha":
            saved.set()

    monkeypatch.setattr("backend.workflow.collect_live", blocked)
    monkeypatch.setattr(Storage, "save_run", observe_save)
    with TestClient(create_app(root=root, public_demo=False)) as client:
        live = client.post("/api/runs/live")
        assert live.status_code == 200
        assert live.json()["status"] == "running"
        try:
            assert collecting.wait(2)
            route = "/api/runs/" + live.json()["run_id"]
            assert client.get(route).json()["status"] == "waiting_human_verify"
            assert client.post("/api/runs/live").status_code == 409
        finally:
            release.set()
        assert saved.wait(2)
        assert client.get(route).json()["status"] == "warning_captcha"
        assert client.get("/health").json()["job_count"] == 12


@pytest.mark.parametrize("verified", [True, False])
def test_verification_wait_callbacks(monkeypatch, verified):
    state = {"loops": 0}

    async def ready(_page):
        state["loops"] += 1
        # 前两轮尚未渲染，第三轮列表出现（模拟人工验证后恢复）。
        return verified and state["loops"] > 2

    async def detect(_page):
        return None if state["loops"] > 2 else "请人工验证。"

    monkeypatch.setattr("backend.collector.cards_ready", ready)
    monkeypatch.setattr("backend.collector.detect_verification", detect)

    events = []

    async def wait():
        # Windows 的 asyncio 定时器粒度约 15ms，等待窗口要留足，否则会在
        # 第三轮渲染前就触发超时。
        await wait_for_results(
            object(),
            events.append,
            lambda: events.append("已恢复。"),
            verification_seconds=0.6,
            interval=0.02,
        )

    if verified:
        asyncio.run(wait())
        assert events == ["请人工验证。", "已恢复。"]
    else:
        with pytest.raises(VerificationRequired):
            asyncio.run(wait())
        assert events == ["请人工验证。"]


def test_cards_visible_wins_over_stale_login_dialog(monkeypatch):
    """列表已渲染时，即使页面上还有登录浮层也必须继续采集，不能卡住。"""

    async def ready(_page):
        return True

    async def detect(_page):
        raise AssertionError("列表已就绪时不应再判定登录/验证")

    monkeypatch.setattr("backend.collector.cards_ready", ready)
    monkeypatch.setattr("backend.collector.detect_verification", detect)

    events: list[str] = []
    asyncio.run(
        wait_for_results(
            object(),
            events.append,
            lambda: events.append("已恢复。"),
            verification_seconds=0.01,
            interval=0.001,
        )
    )
    assert events == []


def test_prd_placeholder_and_reading(client, root):
    assert "整理" in client.get("/api/docs/prd").json()["content"]
    (root / "README_PRD.md").write_text("# 成都岗位雷达", encoding="utf-8")
    assert client.get("/api/docs/prd").json()["content"] == "# 成都岗位雷达"


def test_static_frontend_and_reserved_routes(root: Path):
    dist = root / "frontend" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "assets" / "app.js").write_text("/* 已加载 */", encoding="utf-8")
    (dist / "index.html").write_text("<main>成都岗位雷达</main>", encoding="utf-8")
    with TestClient(create_app(root=root, public_demo=True)) as client:
        assert "成都岗位雷达" in client.get("/看板").text
        assert "已加载" in client.get("/assets/app.js").text
        assert client.get("/api/未知").status_code == 404
        assert client.get("/health/未知").status_code == 404
