import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load local .env first, then real environment overrides as usual.
load_dotenv(ENV_PATH)


@dataclass(frozen=True)
class Settings:
    tg_bot_token: str
    tg_chat_id: str
    naver_fortune_url: str
    timezone: str = "Asia/Seoul"
    log_dir: Path = BASE_DIR / "logs"
    screenshot_dir: Path = BASE_DIR / "logs"
    webdriver_timeout: int = 25
    page_load_timeout: int = 35
    max_retries: int = 1
    initial_backoff_seconds: int = 30
    max_backoff_seconds: int = 120
    telegram_message_limit: int = 4096
    telegram_timeout_seconds: int = 30
    telegram_send_retries: int = 2
    telegram_retry_backoff_seconds: int = 5


class ConfigError(ValueError):
    pass


def _to_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"Invalid integer for {name}: {raw}") from exc


def load_settings() -> Settings:
    settings = Settings(
        tg_bot_token=os.getenv("TG_BOT_TOKEN", "").strip(),
        tg_chat_id=os.getenv("TG_CHAT_ID", "").strip(),
        naver_fortune_url=os.getenv("NAVER_FORTUNE_URL", "").strip(),
        timezone=os.getenv("TIMEZONE", "Asia/Seoul").strip() or "Asia/Seoul",
        telegram_timeout_seconds=_to_int("TG_TIMEOUT_SECONDS", 30),
        telegram_send_retries=_to_int("TG_SEND_RETRIES", 2),
        telegram_retry_backoff_seconds=_to_int("TG_RETRY_BACKOFF_SECONDS", 5),
    )

    missing = []
    if not settings.tg_bot_token:
        missing.append("TG_BOT_TOKEN")
    if not settings.tg_chat_id:
        missing.append("TG_CHAT_ID")
    if not settings.naver_fortune_url:
        missing.append("NAVER_FORTUNE_URL")

    if missing:
        raise ConfigError(f"Missing required env vars: {', '.join(missing)}")

    settings.log_dir.mkdir(parents=True, exist_ok=True)
    settings.screenshot_dir.mkdir(parents=True, exist_ok=True)

    return settings
