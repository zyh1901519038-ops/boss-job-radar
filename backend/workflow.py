import asyncio
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx

from .cleaner import clean_job
from .collector import CollectionError, VerificationRequired, collect_live
from .config import Settings
from .models import DemoOptions, RawJob, RunStep, StepStatus, TriggerType, WorkflowRun
from .storage import Storage, now_text

STEP_NAMES = (
    "触发与参数校验",
    "采集或接入演示样本",
    "AI 结构化清洗与降级",
    "历史库去重与新增打标",
    "入库与看板刷新",
)
CAPTCHA_MESSAGE = "检测到 BOSS 直聘安全验证，已停止本次采集并保留历史岗位。"


class Workflow:
    def __init__(self, storage: Storage, data_dir: Path, demo_path: Path):
        self.storage = storage
        self.data_dir = data_dir
        self.demo_path = demo_path

    def create_run(
        self,
        settings: Settings,
        trigger: TriggerType,
        *,
        persist: bool = True,
    ) -> WorkflowRun:
        run = WorkflowRun(
            run_id=uuid4().hex,
            trigger_type=trigger,
            city=settings.city,
            keyword=settings.keyword,
            started_at=now_text(),
            steps=[RunStep(step_id=index, name=name) for index, name in enumerate(STEP_NAMES, 1)],
        )
        if persist:
            self.storage.save_run(run)
        return run

    def _demo(self, options: DemoOptions) -> list[dict]:
        data = json.loads(self.demo_path.read_text(encoding="utf-8"))
        return data["initial"] + (data["incremental"] if options.simulate_new_batch else [])

    async def execute(
        self,
        settings: Settings,
        trigger: TriggerType,
        *,
        live: bool = False,
        options: DemoOptions | None = None,
        run: WorkflowRun | None = None,
        preseed: bool = False,
    ) -> WorkflowRun:
        options = options or DemoOptions()
        run = run or self.create_run(settings, trigger, persist=not preseed)
        started = perf_counter()
        step_started = started
        step = run.steps[0]

        def elapsed(since: float) -> int:
            return round((perf_counter() - since) * 1000)

        def begin(index: int) -> None:
            nonlocal step, step_started
            step = run.steps[index]
            step_started = perf_counter()
            step.status = "running"
            if index < 3 and not preseed:
                self.storage.save_run(run)

        def complete(status: StepStatus, detail: str) -> None:
            step.status = status
            step.duration_ms = elapsed(step_started)
            step.detail = detail

        def waiting(message: str) -> None:
            run.status = "waiting_human_verify"
            run.warning_message = message
            step.detail = message
            step.duration_ms = elapsed(step_started)
            self.storage.save_run(run)

        def resumed() -> None:
            run.status = "running"
            run.warning_message = None
            step.detail = "人工验证已完成，继续读取职位。"
            self.storage.save_run(run)

        try:
            begin(0)
            if not settings.keyword.strip():
                raise ValueError("搜索关键词不能为空。")
            complete("success", f"已校验城市和关键词：{settings.city} · {settings.keyword}。")

            begin(1)
            if options.simulate_captcha:
                raise VerificationRequired(CAPTCHA_MESSAGE)
            path_note = {"text": ""}
            if live:

                def note(message: str) -> None:
                    step.detail = message
                    path_note["text"] = message

                raw_payloads = [
                    raw.model_dump()
                    for raw in await collect_live(
                        settings,
                        self.data_dir / "browser_profile",
                        waiting,
                        resumed,
                        on_note=note,
                    )
                ]
            else:
                raw_payloads = self._demo(options)
            run.fetched_count = len(raw_payloads)
            source = "live" if live else "demo"
            label = "公开职位卡片" if live else "基准演示样本"
            suffix = f"；{path_note['text'].rstrip('。')}" if path_note["text"] else ""
            complete("success", f"已接入 {len(raw_payloads)} 条{label}{suffix}。")

            begin(2)
            limit = asyncio.Semaphore(4)

            async def clean(payload: dict, client: httpx.AsyncClient):
                async with limit:
                    return await clean_job(RawJob.model_validate(payload), settings, source, client)

            async with (
                httpx.AsyncClient(timeout=8, follow_redirects=False) as client,
                asyncio.TaskGroup() as group,
            ):
                tasks = [group.create_task(clean(payload, client)) for payload in raw_payloads]
            cleaned = [task.result() for task in tasks]
            run.cleaned_llm_count = sum(job.clean_mode == "llm" for job in cleaned)
            run.cleaned_rule_count = len(cleaned) - run.cleaned_llm_count
            degraded = run.cleaned_rule_count > 0 and not preseed
            complete(
                "degraded" if degraded else "success",
                f"AI 清洗 {run.cleaned_llm_count} 条，规则清洗 {run.cleaned_rule_count} 条。",
            )

            with self.storage.write() as db:
                if preseed and db.execute("SELECT 1 FROM jobs LIMIT 1").fetchone():
                    run.status = "success"
                    return run
                begin(3)
                unique = {
                    job.job_key: (job, json.dumps(payload, ensure_ascii=False))
                    for job, payload in zip(cleaned, raw_payloads, strict=True)
                }
                run.new_count, run.updated_count = self.storage.classify(db, list(unique))
                complete("success", f"新增 {run.new_count} 条，已有 {run.updated_count} 条。")

                begin(4)
                self.storage.upsert_jobs(db, list(unique.values()), now_text())
                complete("success", "岗位与运行记录已更新。")
                run.status = "degraded" if degraded else "success"
                run.finished_at = now_text()
                run.duration_ms = elapsed(started)
                self.storage.write_run(db, run)
            return run
        except VerificationRequired as exc:
            run.status = "warning_captcha"
            run.warning_message = str(exc)
            complete("warning", str(exc))
        except asyncio.CancelledError:
            run.status = "failed"
            run.warning_message = "服务已关闭，本次运行已取消。"
            complete("failed", run.warning_message)
            raise
        # 即使依赖发生意外错误，也要保留运行记录并避免泄露请求数据。
        except Exception as exc:  # noqa: BLE001
            run.status = "failed"
            run.warning_message = (
                str(exc)
                if isinstance(exc, CollectionError)
                else ("工作流执行失败，请检查数据文件和本地运行环境。")
            )
            complete("failed", run.warning_message)
        finally:
            if run.status in {"warning_captcha", "failed"}:
                for pending in run.steps:
                    if pending.status == "pending":
                        pending.status = "skipped"
                        pending.detail = "本次运行提前结束。"
                run.finished_at = now_text()
                run.duration_ms = elapsed(started)
                self.storage.save_run(run)
        return run
