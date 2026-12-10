import asyncio
import json

import httpx
import pytest

from backend.cleaner import clean_job, job_key, parse_salary
from backend.config import Settings, resolve_job_url
from backend.models import RawJob


@pytest.mark.parametrize(
    ("text", "lo", "hi", "months", "note"),
    [
        ("15-25K·14薪", 17.5, 29.2, 14, "含14薪折算"),
        ("8-12K", 8, 12, 12, ""),
        ("200-300元/天", 4.4, 6.6, 12, "按22天日薪折算"),
        ("6000-9000元/月", 6, 9, 12, ""),
        ("20-35W/年", 16.7, 29.2, 12, "年薪折算月薪"),
        ("面议", None, None, None, "薪资面议"),
        ("150-220元/天", 3.3, 4.8, 12, "按22天日薪折算"),
        ("25-40K·16薪", 33.3, 53.3, 16, "含16薪折算"),
        ("18-30K·15薪", 22.5, 37.5, 15, "含15薪折算"),
        ("１２．５Ｋ ～ １６Ｋ", 12.5, 16, 12, ""),
        ("300元/日", 6.6, 6.6, 12, "按22天日薪折算"),
        ("24万/年", 20, 20, 12, "年薪折算月薪"),
        ("12-8K", None, None, None, "暂无可折算薪资"),
        ("8-12K·0薪", None, None, None, "暂无可折算薪资"),
        ("薪资待定", None, None, None, "暂无可折算薪资"),
        ("", None, None, None, "暂无可折算薪资"),
    ],
)
def test_parse_salary(text, lo, hi, months, note):
    salary = parse_salary(text)
    assert (salary.salary_min_k, salary.salary_max_k, salary.salary_months, salary.salary_note) == (
        lo,
        hi,
        months,
        note,
    )


@pytest.fixture
def raw_job():
    return RawJob(
        title="智能应用工程师",
        company="天府智能",
        city="成都",
        district="高新区",
        raw_salary="15-25K·14薪",
        raw_tags=["Python", "python", "知识库"],
    )


def clean_with_mock(raw, handler, *, key="sk-test-key-1234"):
    async def run():
        settings = Settings(llm_base_url="https://llm.example/v1", llm_api_key=key)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await clean_job(raw, settings, "demo", client)

    return asyncio.run(run())


@pytest.mark.parametrize("fenced", [True, False])
def test_llm_cleaning(raw_job, fenced):
    def handler(request):
        assert str(request.url) == "https://llm.example/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer sk-test-key-1234"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4o-mini"
        assert json.loads(body["messages"][1]["content"])["title"] == raw_job.title
        content = json.dumps(
            {
                "ai_skills": ["模型服务", "工作流", "知识库"],
                "ai_summary": "建设智能知识库",
                "salary_min_k": 999,
            }
        )
        if fenced:
            content = "```json\n" + content + "\n```"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    result = clean_with_mock(raw_job, handler)
    assert result.clean_mode == "llm"
    assert result.ai_skills == ["模型服务", "工作流", "知识库"]
    assert result.ai_summary == "建设智能知识库"
    assert result.salary_min_k == 17.5


@pytest.mark.parametrize("case", ["timeout", "status", "bad_json", "wrong_shape", "bad_skills"])
def test_llm_failures_use_rules(raw_job, case):
    def handler(request):
        if case == "timeout":
            raise httpx.ReadTimeout("模拟超时", request=request)
        if case == "status":
            return httpx.Response(503)
        if case == "bad_json":
            return httpx.Response(200, content=b"{")
        if case == "wrong_shape":
            return httpx.Response(200, json={"choices": []})
        content = json.dumps({"ai_skills": ["模型", "模型", "知识库"], "ai_summary": "模型清洗"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    result = clean_with_mock(raw_job, handler)
    assert result.clean_mode == "rule_fallback"
    assert result.ai_skills == ["Python", "知识库", "业务分析"]
    assert len(result.ai_summary) <= 25


def test_no_api_key_uses_rules_without_network(raw_job):
    def unexpected(_):
        pytest.fail("缺少 Key 时不应发起网络请求。")

    assert clean_with_mock(raw_job, unexpected, key="").clean_mode == "rule_fallback"


def test_live_key_ignores_tracking_query(raw_job):
    first = raw_job.model_copy(
        update={"source_url": "https://www.zhipin.com/job_detail/abc.html?a=1"}
    )
    second = first.model_copy(update={"source_url": first.source_url.replace("a=1", "a=2")})
    assert job_key(first, "live") == job_key(second, "live")
    assert job_key(first, "live") != job_key(first, "demo")


def test_resolve_job_url_detail_and_search_fallback(raw_job):
    assert (
        resolve_job_url("/job_detail/xyz123.html?ka=list", "大模型工程师", "成都")
        == "https://www.zhipin.com/job_detail/xyz123.html?ka=list"
    )
    assert (
        resolve_job_url("https://www.zhipin.com/job_detail/xyz123.html", "大模型工程师", "成都")
        == "https://www.zhipin.com/job_detail/xyz123.html"
    )
    yibin_url = resolve_job_url("https://www.zhipin.com/chengdu/", "AI 工程师", "宜宾")
    assert yibin_url == "https://www.zhipin.com/web/geek/job?query=AI+%E5%B7%A5%E7%A8%8B%E5%B8%88&city=101271101"
    county_url = resolve_job_url("", "AI 应用", "长宁县")
    assert "city=100010000" in county_url
    assert "%E9%95%BF%E5%AE%81%E5%8E%BF" in county_url

    cleaned = clean_with_mock(
        raw_job.model_copy(update={"source_url": "https://www.zhipin.com/chengdu/"}),
        lambda _: pytest.fail("无 Key 时不应请求 LLM"),
        key="",
    )
    assert cleaned.source_url.startswith("https://www.zhipin.com/web/geek/job?")
    assert "city=101270100" in cleaned.source_url
