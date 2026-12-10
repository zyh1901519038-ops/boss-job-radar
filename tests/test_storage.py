from dataclasses import dataclass

import pytest

from backend.models import CleanedJob, JobFilters
from backend.storage import Storage


@pytest.fixture
def storage(tmp_path, monkeypatch):
    db = Storage(tmp_path / "radar.db")
    db.initialize()
    monkeypatch.setattr("backend.storage.now_text", lambda: "2026-12-10 12:00:00")
    return db


@dataclass
class Sample:
    key: str
    title: str = "算法工程师"
    salary: float | None = 12
    city: str = "成都"
    today: bool = True


def store(storage, sample):
    job = CleanedJob(
        job_key=sample.key,
        title=sample.title,
        company="天府智造",
        city=sample.city,
        district="高新区",
        raw_tags=["检索增强"],
        ai_skills=["Python", "知识库", "模型评估"],
        ai_summary="开发知识库应用",
        clean_mode="rule_fallback",
        source_mode="demo",
        salary_min_k=sample.salary,
        salary_max_k=sample.salary,
    )
    timestamp = "2026-12-10 10:00:00" if sample.today else "2026-12-09 10:00:00"
    with storage.write() as transaction:
        counts = storage.classify(transaction, [job.job_key, job.job_key])
        storage.upsert_jobs(transaction, [(job, '{"说明":"完整原始数据"}')], timestamp)
    return counts


def test_wal(storage):
    with storage.connect() as db:
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_preserves_first_seen_and_updates_last_seen(storage):
    assert store(storage, Sample("岗位甲", today=False)) == (1, 0)
    assert store(storage, Sample("岗位甲", title="高级算法工程师")) == (0, 1)
    job = storage.get_job("岗位甲")
    assert job.title == "高级算法工程师"
    assert job.first_seen_at == "2026-12-09 10:00:00"
    assert job.last_seen_at == "2026-12-10 10:00:00"
    assert job.is_new_today is False
    assert job.raw_payload == {"说明": "完整原始数据"}
    assert storage.counts() == (1, 0)


def test_today_flag_rolls_over(storage, monkeypatch):
    store(storage, Sample("岗位甲"))
    assert storage.get_job("岗位甲").is_new_today
    monkeypatch.setattr("backend.storage.now_text", lambda: "2026-12-11 00:00:00")
    assert not storage.get_job("岗位甲").is_new_today


@pytest.mark.parametrize("query", ["算法", "天府", "高新区", "python", "检索增强"])
def test_fuzzy_search(storage, query):
    store(storage, Sample("岗位甲"))
    assert storage.jobs(JobFilters(q=query)).total == 1


def test_combined_filters_and_facets(storage):
    store(storage, Sample("甲", salary=8))
    store(storage, Sample("乙", salary=20, today=False))
    store(storage, Sample("丙", salary=25, city="武汉"))
    store(storage, Sample("丁", salary=15))
    filters = JobFilters(
        city="成都", new_only=True, min_salary=12, skill="python", clean_mode="rule_fallback"
    )
    response = storage.jobs(filters)
    assert [job.job_key for job in response.items] == ["丁"]
    assert response.available_cities == ["成都", "武汉"]
    assert "Python" in response.available_skills
    assert storage.jobs(JobFilters(clean_mode="llm")).total == 0


@pytest.mark.parametrize(
    ("sort", "expected"),
    [
        ("salary_asc", ["乙", "甲", "丙"]),
        ("salary_desc", ["甲", "乙", "丙"]),
        ("newest", ["丙", "甲", "乙"]),
    ],
)
def test_sorting(storage, sort, expected):
    store(storage, Sample("甲", salary=25))
    store(storage, Sample("乙", salary=12, today=False))
    store(storage, Sample("丙", salary=None))
    assert [job.job_key for job in storage.jobs(JobFilters(sort=sort)).items] == expected


def test_rollback(storage):
    with pytest.raises(RuntimeError), storage.write() as db:
        db.execute("INSERT INTO jobs VALUES ('甲', '{}', '{}', '', '')")
        raise RuntimeError("模拟事务失败")
    assert storage.counts() == (0, 0)
