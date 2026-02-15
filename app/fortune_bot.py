import logging
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import ConfigError, load_settings
from app.naver_fortune import FortuneInput, NaverFortuneClient
from app.telegram_client import TelegramClient


LOGGER_NAME = "fortune_bot"


def configure_logging(log_file_path: str) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s - %(message)s")

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Prevent duplicate logs via root logger propagation.
    logger.propagate = False

    return logger


def exponential_backoff_seconds(initial: int, cap: int, retry_index: int) -> int:
    # retry_index starts at 1 for the first retry.
    return min(initial * (2 ** (retry_index - 1)), cap)


def run() -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    logger = configure_logging(str(settings.log_dir / "fortune_bot.log"))
    tz = ZoneInfo(settings.timezone)
    now = datetime.now(tz)

    telegram = TelegramClient(
        settings.tg_bot_token,
        settings.tg_chat_id,
        timeout=settings.telegram_timeout_seconds,
        send_retries=settings.telegram_send_retries,
        retry_backoff_seconds=settings.telegram_retry_backoff_seconds,
    )
    crawler = NaverFortuneClient(
        url=settings.naver_fortune_url,
        timeout=settings.webdriver_timeout,
        page_load_timeout=settings.page_load_timeout,
        snapshot_dir=settings.screenshot_dir,
    )

    last_error = None
    for attempt in range(1, settings.max_retries + 2):
        try:
            logger.info("Starting fortune crawl attempt %s", attempt)
            fortune_text = crawler.fetch_today_fortune(FortuneInput())
            logger.info("Fortune crawl success. text_length=%s", len(fortune_text))

            message = (
                f"[{now.strftime('%Y-%m-%d')}] 오늘의 운세\n"
                f"(기준 시간대: {settings.timezone})\n\n"
                f"{fortune_text}"
            )
            telegram.send_text(message, max_len=settings.telegram_message_limit)
            logger.info("Fortune message sent successfully")
            return 0
        except Exception as exc:
            last_error = exc
            logger.exception("Attempt %s failed", attempt)

            if attempt <= settings.max_retries:
                sleep_s = exponential_backoff_seconds(
                    settings.initial_backoff_seconds,
                    settings.max_backoff_seconds,
                    retry_index=attempt,
                )
                logger.info("Retrying in %s seconds", sleep_s)
                time.sleep(sleep_s)

    fail_message = (
        f"[실패] 운세 조회/전송에 실패했습니다.\n"
        f"시간: {datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
        f"오류: {type(last_error).__name__}: {last_error}"
    )
    try:
        telegram.send_text(fail_message, max_len=settings.telegram_message_limit)
    except Exception:
        logger.exception("Failed to send Telegram failure notification")

    logger.error("Fortune bot failed after retries")
    return 1


if __name__ == "__main__":
    raise SystemExit(run())
