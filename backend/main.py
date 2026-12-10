import asyncio
import csv
import io
import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from statistics import mean
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import (
    DEFAULT_LLM_URL,
    NATIONWIDE_CITY_CODE,
    ROOT,
    Settings,
    apply_update,
    load_config,
    public_demo_enabled,
    save_config,
)
from .models import (
    ActiveWarning,
    CloudNotice,
    ConfigUpdate,
    ConfigView,
    DemoOptions,
    ExportFilters,
    Health,
    JobDetail,
    JobFilters,
    JobItem,
    JobList,
    LiveAccepted,
    Overview,
    PrdDocument,
    SessionCheck,
    TriggerType,
    WorkflowRun,
)
from .open_browser import start_browser_opener
from .scheduler import DailyScheduler
from .session_health import probe_session
from .storage import Storage
from .workflow import Workflow

CLOUD_NOTICE = (
    "当前为公网云端演示环境，受无头云主机反爬限制不支持直连抓 BOSS；"
    "请点击【运行演示工作流】体验完整 AI 清洗链路，"
    "或在本地双击启动脚本体验真实浏览器低频采集。"
)
SESSION_COOKIE = "boss_radar_session"
CSV_COLUMNS = {
    "job_key": "岗位标识",
    "title": "岗位",
    "company": "公司",
    "city": "城市",
    "district": "区域",
    "raw_salary": "原始薪资",
    "salary_min_k": "最低月薪（K）",
    "salary_max_k": "最高月薪（K）",
    "salary_months": "薪资月数",
    "salary_note": "薪资说明",
    "active_status": "招聘者活跃状态",
    "experience": "经验",
    "education": "学历",
    "company_scale": "公司规模",
    "raw_tags": "原始标签",
    "ai_skills": "技能",
    "ai_summary": "岗位摘要",
    "clean_mode": "清洗方式",
    "source_mode": "数据来源",
    "source_url": "来源链接",
    "first_seen_at": "首次发现",
    "last_seen_at": "最近发现",
    "is_new_today": "今日新增",
}


def csv_value(value):
    if isinstance(value, list):
        value = "、".join(value)
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def create_app(
    *,
    root: Path = ROOT,
    data_dir: Path | None = None,
    config_path: Path | None = None,
    public_demo: bool | None = None,
) -> FastAPI:
    data_dir = data_dir or Path(os.getenv("BOSS_RADAR_DATA_DIR", str(root / "data")))
    config_path = config_path or Path(
        os.getenv("BOSS_RADAR_CONFIG_PATH", str(root / "config.json"))
    )
    public = public_demo_enabled() if public_demo is None else public_demo
    storage = Storage(data_dir / "radar.db")
    workflow = Workflow(storage, data_dir, root / "data" / "demo_raw.json")
    config: Settings
    sessions: OrderedDict[str, tuple[str, str, str]] = OrderedDict()
    live_task: asyncio.Task | None = None
    active_tasks: set[asyncio.Task] = set()
    session_state: SessionCheck | None = None
    profile_dir = data_dir / "browser_profile"
    allowed_urls = {
        DEFAULT_LLM_URL,
        *(
            url.strip().rstrip("/")
            for url in os.getenv("PUBLIC_LLM_BASE_URLS", "").split(",")
            if url.strip()
        ),
    }

    def request_settings(request: Request) -> Settings:
        session = request.cookies.get(SESSION_COOKIE)
        if public and session in sessions:
            sessions.move_to_end(session)
            url, model, key = sessions[session]
            return config.model_copy(
                update={
                    "llm_base_url": url,
                    "llm_model": model,
                    "llm_api_key": key,
                }
            )
        return config

    async def scheduled() -> None:
        # 定时任务使用服务配置，不使用访客会话中的密钥。
        if public:
            await workflow.execute(config, "scheduled")
        elif live_task is None or live_task.done():
            task, _ = start_live("scheduled")
            await task

    async def run_session_check() -> SessionCheck:
        """登录态自检：允许刷新会话（会短暂开一次浏览器首页）。"""
        nonlocal session_state
        check = await probe_session(profile_dir, allow_refresh=True)
        session_state = check
        storage.save_session_check(check)
        return check

    scheduler = DailyScheduler(scheduled, None if public else run_session_check)

    def start_live(trigger: TriggerType) -> tuple[asyncio.Task, WorkflowRun]:
        nonlocal live_task
        run = workflow.create_run(config, trigger)
        live_task = asyncio.create_task(workflow.execute(config, trigger, live=True, run=run))
        active_tasks.add(live_task)
        live_task.add_done_callback(active_tasks.discard)
        return live_task, run

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        nonlocal config, session_state
        config = load_config(config_path, public)
        storage.initialize()
        session_state = storage.session_check()
        if not public:
            # 启动只读缓存做一次快速探测，不弹浏览器、不误报失效。
            quick = await probe_session(profile_dir, allow_refresh=False)
            if quick.stage != "skipped":
                session_state = quick
                storage.save_session_check(quick)
        if storage.counts()[0] == 0:
            demo_settings = config.model_copy(
                update={
                    "city": "全国",
                    "city_code": NATIONWIDE_CITY_CODE,
                    "keyword": "AI 应用",
                    "llm_api_key": "",
                }
            )
            run = await workflow.execute(demo_settings, "manual_demo", preseed=True)
            if run.status == "failed":
                raise RuntimeError("基准演示样本初始化失败。")
        scheduler.start(config)
        if not public and os.getenv("AUTO_OPEN_BROWSER") == "1":
            start_browser_opener()
        try:
            yield
        finally:
            scheduler.shutdown()
            for task in tuple(active_tasks):
                task.cancel()
            await asyncio.gather(*active_tasks, return_exceptions=True)
            sessions.clear()

    app = FastAPI(title="BOSS 岗位智能监控雷达", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {"loc": error["loc"], "msg": "参数类型或取值无效。", "type": error["type"]}
                    for error in exc.errors()
                ]
            },
        )

    @app.get("/health", response_model=Health)
    @app.get("/api/health", response_model=Health)
    async def health():
        jobs_count, runs_count = storage.counts()
        return Health(
            public_demo_mode=public,
            city=config.city,
            job_count=jobs_count,
            run_count=runs_count,
            scheduler_running=scheduler.scheduler.running,
            next_run_time=scheduler.next_run_time(),
        )

    def active_warning(run: WorkflowRun | None) -> ActiveWarning | None:
        """告警优先级：等人验证 > 登录态失效 > 上一次采集的风控告警。"""
        if run and run.status == "waiting_human_verify" and run.warning_message:
            return ActiveWarning(message=run.warning_message)
        if session_state is not None and not session_state.ok:
            return ActiveWarning(code="session_expired", message=session_state.message)
        if run and run.status == "warning_captcha" and run.warning_message:
            return ActiveWarning(message=run.warning_message)
        return None

    @app.get("/api/overview", response_model=Overview)
    async def overview():
        jobs = storage.jobs(JobFilters()).items
        lower = [job.salary_min_k for job in jobs if job.salary_min_k is not None]
        upper = [job.salary_max_k for job in jobs if job.salary_max_k is not None]
        run = next(iter(storage.runs()), None)
        return Overview(
            public_demo_mode=public,
            city=config.city,
            keyword=config.keyword,
            total_jobs=len(jobs),
            new_today_count=sum(job.is_new_today for job in jobs),
            avg_salary_min_k=round(mean(lower), 1) if lower else None,
            avg_salary_max_k=round(mean(upper), 1) if upper else None,
            llm_cleaned_count=sum(job.clean_mode == "llm" for job in jobs),
            rule_cleaned_count=sum(job.clean_mode == "rule_fallback" for job in jobs),
            schedule_enabled=config.schedule_enabled,
            schedule_time=config.schedule_time,
            next_run_time=scheduler.next_run_time(),
            last_run=run,
            active_warning=active_warning(run),
        )

    @app.get("/api/jobs", response_model=JobList)
    async def jobs(filters: Annotated[JobFilters, Query()]):
        return storage.jobs(filters)

    @app.get("/api/jobs/diff", response_model=JobList)
    async def diff(filters: Annotated[JobFilters, Query()]):
        return storage.jobs(filters.model_copy(update={"new_only": True}))

    @app.get("/api/jobs/export")
    async def export(filters: Annotated[ExportFilters, Query()]):
        items = [
            JobItem.model_validate(job.model_dump()).model_dump()
            for job in storage.jobs(filters).items
        ]
        if filters.format == "json":
            return JSONResponse(
                content=items, headers={"Content-Disposition": 'attachment; filename="jobs.json"'}
            )
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(CSV_COLUMNS.values())
        writer.writerows([csv_value(item[field]) for field in CSV_COLUMNS] for item in items)
        return Response(
            output.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="jobs.csv"'},
        )

    @app.get("/api/jobs/{job_key}", response_model=JobDetail)
    async def job_detail(job_key: str):
        job = storage.get_job(job_key)
        if job is None:
            raise HTTPException(404, "未找到该岗位。")
        return job

    @app.get("/api/config", response_model=ConfigView)
    async def get_config(request: Request):
        return request_settings(request).view()

    @app.put("/api/config", response_model=ConfigView)
    async def put_config(update: ConfigUpdate, request: Request, response: Response):
        nonlocal config
        try:
            candidate = apply_update(request_settings(request), update)
            url = httpx.URL(candidate.llm_base_url)
            if candidate.llm_base_url and (
                url.scheme not in {"https", "http"}
                or not url.host
                or url.userinfo
                or url.query
                or url.fragment
            ):
                raise ValueError("LLM 地址须为有效的 HTTP 或 HTTPS 服务地址。")
        except httpx.InvalidURL:
            raise HTTPException(422, "LLM 服务地址格式无效。") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        if public:
            if candidate.llm_api_key and candidate.llm_base_url.rstrip("/") not in allowed_urls:
                raise HTTPException(422, "公网演示仅支持部署方已配置的 LLM 服务地址。")
            session = request.cookies.get(SESSION_COOKIE)
            if session not in sessions:
                session = uuid4().hex
            sessions[session] = (candidate.llm_base_url, candidate.llm_model, candidate.llm_api_key)
            sessions.move_to_end(session)
            if len(sessions) > 128:
                sessions.popitem(last=False)
            response.set_cookie(
                SESSION_COOKIE,
                session,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
            config = candidate.model_copy(
                update={
                    "llm_api_key": "",
                    "llm_base_url": config.llm_base_url,
                    "llm_model": config.llm_model,
                }
            )
        else:
            save_config(config_path, candidate)
            config = candidate
        scheduler.update(config)
        return candidate.view()

    @app.get("/api/runs", response_model=list[WorkflowRun])
    async def runs():
        return storage.runs()

    @app.get("/api/session/status")
    async def session_status():
        """登录态自检现状：最近一次结论 + 下次例行检查时间。"""
        return {
            "last_check": session_state.model_dump() if session_state else None,
            "next_check": scheduler.next_session_run_time(),
            "auto_check_enabled": not public,
        }

    @app.post("/api/session/check", response_model=SessionCheck)
    async def session_check_now():
        if public:
            raise HTTPException(409, "公网演示模式不支持登录态自检。")
        return await run_session_check()

    @app.post("/api/runs/demo", response_model=WorkflowRun)
    async def run_demo(request: Request, options: DemoOptions | None = None):
        return await workflow.execute(request_settings(request), "manual_demo", options=options)

    @app.post("/api/runs/live", response_model=LiveAccepted | CloudNotice)
    async def run_live():
        if public:
            return CloudNotice(message=CLOUD_NOTICE)
        if live_task is not None and not live_task.done():
            raise HTTPException(409, "已有真实采集正在进行，请稍后重试。")
        _, run = start_live("manual_live")
        return LiveAccepted(run_id=run.run_id)

    @app.get("/api/runs/{run_id}", response_model=WorkflowRun)
    async def run_detail(run_id: str):
        run = storage.get_run(run_id)
        if run is None:
            raise HTTPException(404, "未找到该工作流记录。")
        return run

    @app.get("/api/docs/prd", response_model=PrdDocument)
    async def prd():
        path = root / "README_PRD.md"
        if not path.is_file():
            return PrdDocument(title="产品需求文档", content="产品需求文档正在整理中。")
        return PrdDocument(title="产品需求文档", content=path.read_text(encoding="utf-8-sig"))

    dist = root / "frontend" / "dist"
    if (dist / "index.html").is_file():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def frontend(path: str):
            if path.split("/", 1)[0] in {"api", "health", "assets"}:
                raise HTTPException(404, "未找到该资源。")
            return FileResponse(dist / "index.html")

    return app


app = create_app()
