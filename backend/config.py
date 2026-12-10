import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, Field

from .models import ClockTime, ConfigUpdate, ConfigView

ROOT = Path(__file__).resolve().parent.parent
CITIES = {
    "成都": "101270100",
    "武汉": "101200100",
    "北京": "101010100",
    "上海": "101020100",
    "杭州": "101210100",
    "深圳": "101280600",
    "广州": "101280100",
    "重庆": "101040100",
}
DEFAULT_LLM_URL = "https://api.openai.com/v1"


class Settings(BaseModel):
    city: str = "成都"
    city_code: str = CITIES["成都"]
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
            supported_cities=list(CITIES),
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
        if city not in CITIES or (code is not None and CITIES[city] != code):
            raise ValueError("请选择有效且相互匹配的城市与城市代码。")
        changes["city_code"] = CITIES[city]
    elif code is not None:
        cities_by_code = {value: name for name, value in CITIES.items()}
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
