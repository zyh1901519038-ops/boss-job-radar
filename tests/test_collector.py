import asyncio

import pytest

from backend.collector import (
    CARDS,
    SALARY_DIGIT_BASE,
    decode_salary,
    load_more_cards,
    read_cards,
)
from backend.config import Settings


def _encode_pua(digits: str, base: int = SALARY_DIGIT_BASE) -> str:
    return "".join(chr(base + int(ch)) if ch.isdigit() else ch for ch in digits)


class _FakeMouse:
    def __init__(self, on_wheel):
        self.calls: list[tuple[int, int]] = []
        self._on_wheel = on_wheel

    async def wheel(self, dx: int, dy: int) -> None:
        self.calls.append((dx, dy))
        self._on_wheel()


class _FakeElement:
    def __init__(self, text: str = "", href: str = "", list_texts: list[str] | None = None):
        self._text = text
        self._href = href
        self._list_texts = list_texts or []

    @property
    def first(self):
        return self

    async def count(self) -> int:
        return 1 if (self._text or self._href) else 0

    async def inner_text(self, timeout: int = 2000) -> str:
        return self._text

    async def get_attribute(self, name: str, timeout: int = 2000) -> str:
        return self._href if name == "href" else ""

    async def all_inner_texts(self) -> list[str]:
        return list(self._list_texts)


class _FakeCard:
    def __init__(self, index: int):
        self.index = index

    def locator(self, selector: str) -> _FakeElement:
        if "job-name" in selector:
            return _FakeElement(
                text=f"AI 工程师 {self.index}",
                href=f"/job_detail/fake_{self.index}.html",
            )
        if "boss-name" in selector or "company-name" in selector:
            return _FakeElement(text=f"示例科技 {self.index}")
        if "salary" in selector:
            return _FakeElement(text=_encode_pua("15-25K·14薪"))
        if "area" in selector or "location" in selector:
            return _FakeElement(text="成都·高新区")
        if "job_detail" in selector:
            return _FakeElement(href=f"/job_detail/fake_{self.index}.html")
        if "active-time" in selector:
            return _FakeElement(text="刚刚活跃")
        if ".job-info .tag-list li" in selector:
            return _FakeElement(list_texts=["3-5年", "本科"])
        if ".job-card-footer .tag-list li" in selector:
            return _FakeElement(list_texts=["Python", "RAG"])
        if ".company-tag-list li" in selector:
            return _FakeElement(list_texts=["互联网", "100-499人"])
        return _FakeElement()


class _FakeCardsLocator:
    def __init__(self, get_count):
        self._get_count = get_count

    async def count(self) -> int:
        return self._get_count()

    def nth(self, index: int) -> _FakeCard:
        return _FakeCard(index)


class _FakeScrollPage:
    def __init__(self, counts: list[int]):
        self._counts = counts
        self._step = 0
        self.mouse = _FakeMouse(self._advance)

    def _advance(self) -> None:
        if self._step < len(self._counts) - 1:
            self._step += 1

    def locator(self, selector: str) -> _FakeCardsLocator:
        assert selector == CARDS
        return _FakeCardsLocator(lambda: self._counts[self._step])


def test_load_more_cards_scrolls_until_target_reached():
    page = _FakeScrollPage([15, 22, 30, 38])
    count = asyncio.run(load_more_cards(page, target=30, max_scrolls=4, wait_seconds=0))
    assert count == 30
    assert len(page.mouse.calls) == 2
    assert all(dy > 0 for _, dy in page.mouse.calls)


def test_load_more_cards_stops_early_when_no_new_cards():
    page = _FakeScrollPage([15, 20, 20, 25])
    count = asyncio.run(load_more_cards(page, target=30, max_scrolls=4, wait_seconds=0))
    assert count == 20
    # 第 1 次滚 15->20，第 2 次滚 20->20 连续无新增即提前停止，不会滚满 4 次
    assert len(page.mouse.calls) == 2


def test_load_more_cards_respects_max_scrolls_and_skips_when_sufficient():
    page_cap = _FakeScrollPage([5, 10, 15, 20, 25, 30])
    count_cap = asyncio.run(load_more_cards(page_cap, target=30, max_scrolls=3, wait_seconds=0))
    assert count_cap == 20
    assert len(page_cap.mouse.calls) == 3

    page_enough = _FakeScrollPage([30, 40])
    count_enough = asyncio.run(load_more_cards(page_enough, target=30, max_scrolls=4, wait_seconds=0))
    assert count_enough == 30
    assert len(page_enough.mouse.calls) == 0

    page_empty = _FakeScrollPage([0, 10])
    count_empty = asyncio.run(load_more_cards(page_empty, target=30, max_scrolls=4, wait_seconds=0))
    assert count_empty == 0
    assert len(page_empty.mouse.calls) == 0


def test_read_cards_triggers_scroll_pagination(monkeypatch):
    monkeypatch.setattr("backend.collector.SCROLL_WAIT_SECONDS", 0)
    page = _FakeScrollPage([15, 25, 30])
    settings = Settings(city="成都", keyword="AI 应用", max_items=28)
    jobs = asyncio.run(read_cards(page, settings))
    assert len(jobs) == 28
    assert len(page.mouse.calls) == 2
    assert jobs[0].raw_salary == "15-25K·14薪"
    assert jobs[0].district == "高新区"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (_encode_pua("15-25K"), "15-25K"),
        (_encode_pua("15-25K·14薪"), "15-25K·14薪"),
        (_encode_pua("350-450元/天"), "350-450元/天"),
        (_encode_pua("5000-8000元/月"), "5000-8000元/月"),
        (_encode_pua("30-50元/时"), "30-50元/时"),
        (_encode_pua("24-36万/年"), "24-36万/年"),
        ("18-30k", "18-30k"),
        ("15.5-25.5K", "15.5-25.5K"),
        ("300/天", "300/天"),
        ("面议", "面议"),
        ("薪资面议", "薪资面议"),
    ],
)
def test_decode_salary_valid_cases(raw, expected):
    assert decode_salary(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        # BOSS 轮换图标字体基准（偏移到 U+E100），数字全部被过滤后残留 "-K" / "-元/天"
        _encode_pua("15-25K", base=0xE100),
        _encode_pua("350-450元/天", base=0xE100),
        _encode_pua("15-25K·14薪", base=0xE200),
        # 缺少合法单位/周期
        _encode_pua("15-25"),
        # 倒挂区间（如字体基准小幅偏移导致解码错位）
        _encode_pua("50-10K"),
        # 纯乱码或无关文案
        "急招高薪五险一金",
        "-K",
        "·14薪",
        "K",
    ],
)
def test_decode_salary_rejects_garbled_or_invalid(raw):
    assert decode_salary(raw) == ""
