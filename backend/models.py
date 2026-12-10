from typing import Annotated, Literal

from pydantic import BaseModel, Field

CleanMode = Literal["llm", "rule_fallback"]
SourceMode = Literal["demo", "live"]
TriggerType = Literal["manual_demo", "manual_live", "scheduled"]
RunStatus = Literal[
    "running", "waiting_human_verify", "success", "degraded", "warning_captcha", "failed"
]
StepStatus = Literal["pending", "running", "success", "degraded", "warning", "failed", "skipped"]
JobSort = Literal["newest", "salary_desc", "salary_asc"]
Skills = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=30)]], Field(min_length=3, max_length=3)
]
ClockTime = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
RequiredText = Annotated[str, Field(min_length=1, max_length=200)]


class ConfigUpdate(BaseModel):
    city: RequiredText | None = None
    city_code: RequiredText | None = None
    keyword: RequiredText | None = None
    schedule_time: ClockTime | None = None
    schedule_enabled: bool | None = None
    llm_base_url: Annotated[str, Field(max_length=500)] | None = None
    llm_api_key: str | None = Field(default=None, max_length=1000, repr=False)
    clear_api_key: bool = False
    llm_model: RequiredText | None = None
    max_items: Annotated[int, Field(ge=1, le=100)] | None = None


class ConfigView(BaseModel):
    city: str
    city_code: str
    keyword: str
    schedule_time: ClockTime
    schedule_enabled: bool
    llm_base_url: str
    llm_api_key_masked: str
    has_api_key: bool
    llm_model: str
    max_items: int
    supported_cities: list[str]


class RawJob(BaseModel):
    title: str
    company: str
    city: str
    district: str = ""
    raw_salary: str = ""
    active_status: str = ""
    experience: str = ""
    education: str = ""
    company_scale: str = ""
    raw_tags: list[str] = Field(default_factory=list)
    source_url: str = ""


class Salary(BaseModel):
    salary_min_k: float | None = None
    salary_max_k: float | None = None
    salary_months: int | None = None
    salary_note: str = ""


class JobEnrichment(BaseModel):
    ai_skills: Skills
    ai_summary: str = Field(min_length=1, max_length=25)


class CleanedJob(RawJob, Salary, JobEnrichment):
    job_key: str
    clean_mode: CleanMode
    source_mode: SourceMode


class JobItem(CleanedJob):
    first_seen_at: str
    last_seen_at: str
    is_new_today: bool


class JobDetail(JobItem):
    raw_payload: dict


class JobFilters(BaseModel):
    q: str | None = None
    city: str | None = None
    new_only: bool = False
    min_salary: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    max_salary: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    job_type: str | None = None
    experience: str | None = None
    education: str | None = None
    company_scale: str | None = None
    active_status: str | None = None
    skill: str | None = None
    clean_mode: CleanMode | None = None
    sort: JobSort = "newest"


class JobList(BaseModel):
    total: int
    items: list[JobItem]
    available_skills: list[str]
    available_cities: list[str]
    available_experiences: list[str] = Field(default_factory=list)
    available_educations: list[str] = Field(default_factory=list)
    available_scales: list[str] = Field(default_factory=list)
    available_active_statuses: list[str] = Field(default_factory=list)


class RunStep(BaseModel):
    step_id: int
    name: str
    status: StepStatus = "pending"
    duration_ms: int = 0
    detail: str = ""


class WorkflowRun(BaseModel):
    run_id: str
    trigger_type: TriggerType
    status: RunStatus = "running"
    city: str
    keyword: str
    started_at: str
    finished_at: str | None = None
    duration_ms: int = 0
    fetched_count: int = 0
    new_count: int = 0
    updated_count: int = 0
    cleaned_llm_count: int = 0
    cleaned_rule_count: int = 0
    warning_message: str | None = None
    steps: list[RunStep]


class DemoOptions(BaseModel):
    simulate_new_batch: bool = False
    simulate_captcha: bool = False


class ActiveWarning(BaseModel):
    level: Literal["warning"] = "warning"
    code: Literal["captcha_required", "session_expired"] = "captcha_required"
    message: str


SessionStage = Literal["cached", "refreshed", "expired", "skipped"]


class SessionCheck(BaseModel):
    """一次登录态自检的结果，用于周检与告警展示。"""

    checked_at: str
    ok: bool
    stage: SessionStage
    code: int | None = None
    message: str = ""


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: Literal["1.0.0"] = "1.0.0"
    public_demo_mode: bool
    city: str
    job_count: int
    run_count: int
    scheduler_running: bool
    next_run_time: str | None


class Overview(BaseModel):
    public_demo_mode: bool
    city: str
    keyword: str
    total_jobs: int
    new_today_count: int
    avg_salary_min_k: float | None
    avg_salary_max_k: float | None
    llm_cleaned_count: int
    rule_cleaned_count: int
    schedule_enabled: bool
    schedule_time: ClockTime
    next_run_time: str | None
    last_run: WorkflowRun | None
    active_warning: ActiveWarning | None


class LiveAccepted(BaseModel):
    run_id: str
    status: Literal["running"] = "running"


class CloudNotice(BaseModel):
    mode: Literal["cloud_demo_notice"] = "cloud_demo_notice"
    message: str


class PrdDocument(BaseModel):
    title: str
    content: str


class ExportFilters(JobFilters):
    format: Literal["csv", "json"] = "csv"
