import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .models import CleanedJob, JobDetail, JobFilters, JobList, WorkflowRun

CHINA = ZoneInfo("Asia/Shanghai")


def now_text() -> str:
    return datetime.now(CHINA).strftime("%Y-%m-%d %H:%M:%S")


class Storage:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_key TEXT PRIMARY KEY,
                    item TEXT NOT NULL,
                    raw_payload TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workflow_runs (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS workflow_runs_started
                    ON workflow_runs(started_at DESC);
            """)

    def counts(self) -> tuple[int, int]:
        with self.connect() as db:
            return tuple(
                db.execute("""
                SELECT (SELECT count(*) FROM jobs), (SELECT count(*) FROM workflow_runs)
            """).fetchone()
            )

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def classify(db: sqlite3.Connection, keys: list[str]) -> tuple[int, int]:
        distinct = set(keys)
        existing = sum(
            db.execute("SELECT 1 FROM jobs WHERE job_key = ?", (key,)).fetchone() is not None
            for key in distinct
        )
        return len(distinct) - existing, existing

    @staticmethod
    def upsert_jobs(
        db: sqlite3.Connection, jobs: list[tuple[CleanedJob, str]], timestamp: str
    ) -> None:
        db.executemany(
            """
            INSERT INTO jobs VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(job_key) DO UPDATE SET
                item = excluded.item, raw_payload = excluded.raw_payload,
                last_seen_at = max(jobs.last_seen_at, excluded.last_seen_at)
        """,
            [
                (job.job_key, job.model_dump_json(), raw_payload, timestamp, timestamp)
                for job, raw_payload in jobs
            ],
        )

    @staticmethod
    def _job(row: sqlite3.Row, today: str) -> JobDetail:
        return JobDetail(
            **json.loads(row["item"]),
            raw_payload=json.loads(row["raw_payload"]),
            first_seen_at=row["first_seen_at"],
            last_seen_at=row["last_seen_at"],
            is_new_today=row["first_seen_at"][:10] == today,
        )

    def get_job(self, key: str) -> JobDetail | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE job_key = ?", (key,)).fetchone()
        return self._job(row, now_text()[:10]) if row is not None else None

    def jobs(self, filters: JobFilters) -> JobList:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM jobs ORDER BY first_seen_at DESC, rowid DESC"
            ).fetchall()
        today = now_text()[:10]
        all_jobs = [self._job(row, today) for row in rows]
        items = [job for job in all_jobs if self._matches(job, filters)]
        if filters.sort == "salary_desc":
            items.sort(
                key=lambda job: (
                    -(job.salary_max_k or 0) if job.salary_max_k is not None else float("inf")
                )
            )
        elif filters.sort == "salary_asc":
            items.sort(
                key=lambda job: job.salary_min_k if job.salary_min_k is not None else float("inf")
            )
        return JobList(
            total=len(items),
            items=items,
            available_skills=sorted({skill for job in all_jobs for skill in job.ai_skills}),
            available_cities=sorted({job.city for job in all_jobs}),
        )

    @staticmethod
    def _matches(job: JobDetail, filters: JobFilters) -> bool:
        query_fields = [job.title, job.company, job.district, *job.raw_tags, *job.ai_skills]
        return (
            (
                not filters.q
                or any(filters.q.strip().casefold() in field.casefold() for field in query_fields)
            )
            and (not filters.city or filters.city == job.city)
            and (not filters.new_only or job.is_new_today)
            and (
                filters.min_salary is None
                or (job.salary_min_k is not None and job.salary_min_k >= filters.min_salary)
            )
            and (
                not filters.skill
                or filters.skill.casefold() in {skill.casefold() for skill in job.ai_skills}
            )
            and (not filters.clean_mode or filters.clean_mode == job.clean_mode)
        )

    @staticmethod
    def write_run(db: sqlite3.Connection, run: WorkflowRun) -> None:
        db.execute(
            """
            INSERT INTO workflow_runs VALUES (?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET payload = excluded.payload
        """,
            (run.run_id, run.started_at, run.model_dump_json()),
        )

    def save_run(self, run: WorkflowRun) -> None:
        with self.connect() as db:
            self.write_run(db, run)

    def runs(self) -> list[WorkflowRun]:
        with self.connect() as db:
            rows = db.execute("""
                SELECT payload FROM workflow_runs ORDER BY started_at DESC, rowid DESC LIMIT 30
            """).fetchall()
        return [WorkflowRun.model_validate_json(row["payload"]) for row in rows]

    def get_run(self, run_id: str) -> WorkflowRun | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT payload FROM workflow_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return WorkflowRun.model_validate_json(row["payload"]) if row is not None else None
