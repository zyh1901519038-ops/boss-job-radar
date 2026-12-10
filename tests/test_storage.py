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
    salary_max: float | None = None
    city: str = "成都"
    today: bool = True
    raw_salary: str = ""
    experience: str = ""
    education: str = ""
    company_scale: str = ""
    active_status: str = ""
    raw_tags: list[str] | None = None
    ai_skills: list[str] | None = None


def store(storage, sample):
    job = CleanedJob(
        job_key=sample.key,
        title=sample.title,
        company="天府智造",
        city=sample.city,
        district="高新区",
        raw_salary=sample.raw_salary,
        experience=sample.experience,
        education=sample.education,
        company_scale=sample.company_scale,
        active_status=sample.active_status,
        raw_tags=sample.raw_tags if sample.raw_tags is not None else ["检索增强"],
        ai_skills=sample.ai_skills
        if sample.ai_skills is not None
        else ["Python", "知识库", "模型评估"],
        ai_summary="开发知识库应用",
        clean_mode="rule_fallback",
        source_mode="demo",
        salary_min_k=sample.salary,
        salary_max_k=sample.salary if sample.salary_max is None else sample.salary_max,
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


def test_boss_filters_custom_salary_range_and_custom_skill(storage):
    store(
        storage,
        Sample(
            "全职高薪",
            title="大模型工程师",
            salary=15,
            salary_max=25,
            raw_salary="15-25K",
            experience="3-5年",
            education="硕士",
            company_scale="1000-9999人",
            active_status="刚刚活跃",
            raw_tags=["FastAPI", "RAG"],
            ai_skills=["Python", "大模型", "向量检索"],
        ),
    )
    store(
        storage,
        Sample(
            "全职中薪",
            title="后端研发",
            salary=10,
            salary_max=14,
            raw_salary="10-14K",
            experience="1-3年",
            education="本科",
            company_scale="100-499人",
            active_status="今日活跃",
            raw_tags=["MySQL", "Go"],
            ai_skills=["Go", "数据库", "微服务"],
        ),
    )
    store(
        storage,
        Sample(
            "实习岗位",
            title="AI 算法实习生",
            salary=4.4,
            salary_max=6.6,
            raw_salary="200-300元/天",
            experience="在校生",
            education="本科",
            company_scale="20-99人",
            active_status="3日内活跃",
            raw_tags=["PyTorch", "数据分析"],
            ai_skills=["PyTorch", "算法", "数据清洗"],
        ),
    )
    store(
        storage,
        Sample(
            "面议岗位",
            title="架构师",
            salary=None,
            raw_salary="面议",
            experience="5-10年",
            education="博士",
            company_scale="500-999人",
            active_status="本周活跃",
        ),
    )

    # 自定义月薪区间：6K - 15K
    ranged = storage.jobs(JobFilters(min_salary=6, max_salary=15))
    assert {job.job_key for job in ranged.items} == {"全职高薪", "全职中薪"}

    # 仅上限过滤
    capped = storage.jobs(JobFilters(max_salary=10))
    assert {job.job_key for job in capped.items} == {"全职中薪", "实习岗位"}

    # 大小写不敏感自定义技能匹配（覆盖 ai_skills 与 raw_tags 及子串）
    assert [j.job_key for j in storage.jobs(JobFilters(skill="fastapi")).items] == ["全职高薪"]
    assert [j.job_key for j in storage.jobs(JobFilters(skill="rag")).items] == ["全职高薪"]
    assert [j.job_key for j in storage.jobs(JobFilters(skill="sql")).items] == ["全职中薪"]

    # 求职类型：实习 vs 全职
    assert [j.job_key for j in storage.jobs(JobFilters(job_type="实习")).items] == ["实习岗位"]
    assert {j.job_key for j in storage.jobs(JobFilters(job_type="全职")).items} == {
        "全职高薪",
        "全职中薪",
        "面议岗位",
    }

    # BOSS 多维筛选：经验、学历、规模、活跃度
    assert [j.job_key for j in storage.jobs(JobFilters(experience="在校·应届")).items] == [
        "实习岗位"
    ]
    assert [j.job_key for j in storage.jobs(JobFilters(experience="3-5年")).items] == ["全职高薪"]
    assert [j.job_key for j in storage.jobs(JobFilters(education="硕士")).items] == ["全职高薪"]
    assert [j.job_key for j in storage.jobs(JobFilters(company_scale="1000人以上")).items] == [
        "全职高薪"
    ]
    assert [j.job_key for j in storage.jobs(JobFilters(active_status="今日活跃")).items] == [
        "全职中薪"
    ]

    # 可用筛选选项 facets
    all_res = storage.jobs(JobFilters())
    assert all_res.available_experiences == ["1-3年", "3-5年", "5-10年", "在校生"]
    assert all_res.available_educations == ["博士", "本科", "硕士"]
    assert all_res.available_scales == ["100-499人", "1000-9999人", "20-99人", "500-999人"]
    assert all_res.available_active_statuses == ["3日内活跃", "今日活跃", "刚刚活跃", "本周活跃"]
