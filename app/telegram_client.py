import logging
import time
from typing import List

import requests


class TelegramClient:
    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        timeout: int = 30,
        send_retries: int = 2,
        retry_backoff_seconds: int = 5,
    ) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout
        self.send_retries = send_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.logger = logging.getLogger(__name__)
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"

    @staticmethod
    def _split_message(message: str, max_len: int = 4096) -> List[str]:
        if len(message) <= max_len:
            return [message]

        chunks = []
        current = []
        current_len = 0

        for line in message.splitlines(keepends=True):
            if len(line) > max_len:
                # Hard split for unusually long single lines.
                for i in range(0, len(line), max_len):
                    segment = line[i : i + max_len]
                    if current:
                        chunks.append("".join(current))
                        current = []
                        current_len = 0
                    chunks.append(segment)
                continue

            if current_len + len(line) > max_len:
                chunks.append("".join(current))
                current = [line]
                current_len = len(line)
            else:
                current.append(line)
                current_len += len(line)

        if current:
            chunks.append("".join(current))

        return chunks

    def _post_with_retry(self, payload: dict) -> None:
        last_exc: Exception | None = None

        for attempt in range(1, self.send_retries + 2):
            try:
                response = requests.post(self.api_url, json=payload, timeout=self.timeout)
                if response.status_code != 200:
                    self.logger.error("Telegram API error: %s %s", response.status_code, response.text)
                    response.raise_for_status()
                return
            except requests.RequestException as exc:
                last_exc = exc
                if attempt <= self.send_retries:
                    delay = self.retry_backoff_seconds * attempt
                    self.logger.warning(
                        "Telegram send failed (attempt %s/%s): %s. retry in %ss",
                        attempt,
                        self.send_retries + 1,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                else:
                    break

        if last_exc:
            raise last_exc

    def send_text(self, message: str, max_len: int = 4096) -> None:
        chunks = self._split_message(message, max_len=max_len)
        total = len(chunks)

        for idx, chunk in enumerate(chunks, start=1):
            body = chunk
            if total > 1:
                body = f"[{idx}/{total}]\n{chunk}"

            payload = {
                "chat_id": self.chat_id,
                "text": body,
                "disable_web_page_preview": True,
            }
            self._post_with_retry(payload)
