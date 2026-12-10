import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, Field

from .models import ClockTime, ConfigUpdate, ConfigView

ROOT = Path(__file__).resolve().parent.parent
NATIONWIDE_CITY_CODE = "100010000"
CITY_CODES = {
    "全国": NATIONWIDE_CITY_CODE,
    "成都": "101270100",
    "北京": "101010100",
    "上海": "101020100",
    "深圳": "101280600",
    "广州": "101280100",
    "杭州": "101210100",
    "武汉": "101200100",
    "南京": "101190100",
    "苏州": "101190400",
    "西安": "101110100",
    "重庆": "101040100",
    "天津": "101030100",
    "长沙": "101250100",
    "郑州": "101180100",
    "合肥": "101220100",
    "青岛": "101120200",
    "厦门": "101230200",
    "宁波": "101210400",
    "无锡": "101190200",
    "东莞": "101281600",
    "佛山": "101280800",
    "济南": "101120100",
    "大连": "101070200",
    "沈阳": "101070100",
    "哈尔滨": "101050100",
    "长春": "101060100",
    "福州": "101230100",
    "昆明": "101290100",
    "贵阳": "101260100",
    "南宁": "101300100",
    "石家庄": "101090100",
    "太原": "101100100",
    "南昌": "101240100",
    "海口": "101310100",
    "兰州": "101160100",
    "乌鲁木齐": "101130100",
    "呼和浩特": "101080100",
    "银川": "101170100",
    "西宁": "101150100",
    "拉萨": "101140100",
}
CITIES = CITY_CODES
SUPPORTED_CITIES = tuple(CITY_CODES)
DEFAULT_LLM_URL = "https://api.openai.com/v1"


class Settings(BaseModel):
    city: str = "成都"
    city_code: str = CITY_CODES["成都"]
    keyword: str = "AI 应用"
    schedule_time: ClockTime = "09:00"
    schedule_enabled: bool = True
    llm_base_url: str = DEFAULT_LLM_URL
    llm_api_key: str = Field(default="", repr=False)
    llm_model: str = "gpt-4o-mini"
    max_items: int = Field(default=20, ge=1, le=100)

    def view(self) -> ConfigView:
        visible = self.model_dump(exclude={"llm_api_key"})
        key = self.llm_api_key
        prefix = "sk-" if key.startswith("sk-") and len(key) >= 8 else ""
        suffix = key[-4:] if len(key) >= 8 else ""
        return ConfigView(
            **visible,
            llm_api_key_masked=f"{prefix}****{suffix}" if key else "",
            has_api_key=bool(key),
            supported_cities=list(SUPPORTED_CITIES),
        )


def public_demo_enabled() -> bool:
    return os.getenv("PUBLIC_DEMO_MODE", "").strip().lower() in {"true", "1", "yes", "on"}


def load_config(path: Path, public: bool) -> Settings:
    if not path.exists():
        return Settings()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if public:
        data["llm_api_key"] = ""
    return Settings.model_validate(data)


def apply_update(current: Settings, update: ConfigUpdate) -> Settings:
    changes = update.model_dump(exclude_none=True, exclude={"clear_api_key"})
    for key in ("city", "city_code", "keyword", "llm_api_key", "llm_base_url", "llm_model"):
        if key in changes:
            changes[key] = changes[key].strip()
    city = changes.get("city")
    code = changes.get("city_code")
    if city is not None:
        if not city:
            raise ValueError("目标城市不能为空。")
        if city in CITY_CODES:
            if code is not None and CITY_CODES[city] != code:
                raise ValueError("请选择有效且相互匹配的城市与城市代码。")
            changes["city_code"] = CITY_CODES[city]
        else:
            if code is not None and code != NATIONWIDE_CITY_CODE:
                raise ValueError("自定义城市仅支持回退全国城市代码 100010000。")
            changes["city_code"] = NATIONWIDE_CITY_CODE
    elif code is not None:
        cities_by_code = {value: name for name, value in CITY_CODES.items()}
        if code not in cities_by_code:
            raise ValueError("城市代码不在支持列表中。")
        changes["city"] = cities_by_code[code]
    if not changes.get("keyword", current.keyword) or not changes.get(
        "llm_model", current.llm_model
    ):
        raise ValueError("搜索关键词和模型名称不能为空。")
    if not changes.get("llm_api_key"):
        changes.pop("llm_api_key", None)
    if update.clear_api_key:
        changes["llm_api_key"] = ""
    elif any(not 33 <= ord(char) <= 126 for char in changes.get("llm_api_key", "")):
        raise ValueError("API Key 含有无效字符。")
    return Settings.model_validate({**current.model_dump(), **changes})


def save_config(path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as handle:
            temp_path = Path(handle.name)
            handle.write(settings.model_dump_json(indent=2).encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
