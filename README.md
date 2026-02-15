# Telegram Naver Fortune Bot (Personal / Colima)

개인용 텔레그램 운세 알림 봇입니다.

- Selenium + headless Chromium으로 네이버 운세 페이지 자동 입력/조회
- 고정 입력값: `1985-06-01`, `남성`, `진시`
- 매일 09:00(Asia/Seoul) 1회 실행 후 종료(run-to-completion)
- 실패 시 1회 재시도(지수 백오프 시작 30초, 최대 120초), 이후 실패 알림 전송 + 로그 저장
- 텔레그램 메시지 4096자 제한 자동 분할 전송

## 1) Colima 시작

```bash
colima start --cpu 2 --memory 4 --disk 20
# 확인
colima status
docker version
```

## 2) 프로젝트 준비

```bash
cp .env.example .env
```

`.env`에서 아래를 채우세요.

```env
TG_BOT_TOKEN=...
TG_CHAT_ID=...
NAVER_FORTUNE_URL=...  # TODO(여기 수정): 네이버 운세 입력 폼 정확한 URL
TIMEZONE=Asia/Seoul
```

## 3) 네이버 선택자 수정 (필수)

파일: `/Users/kyg/Documents/Telegram fortune bot/app/naver_fortune.py`

- `NAVER_SELECTORS` 딕셔너리 값을 실제 페이지 DOM에 맞게 수정
- 특히 `birth_year`, `birth_month`, `birth_day`, `gender_male`, `birth_time`, `submit_button`, `result_text` 확인

```python
NAVER_SELECTORS = {
    "birth_year": "select#year",          # TODO(여기 수정)
    "birth_month": "select#month",        # TODO(여기 수정)
    "birth_day": "select#day",            # TODO(여기 수정)
    "gender_male": "input[name='gender'][value='male']",  # TODO(여기 수정)
    "birth_time": "select#birthTime",     # TODO(여기 수정)
    "submit_button": "button[type='submit']",  # TODO(여기 수정)
    "result_text": "div.fortune_result",  # TODO(여기 수정)
}
```

## 4) Docker 빌드/1회 실행

```bash
docker compose build
docker compose run --rm fortune-bot
```

또는 스크립트 사용:

```bash
bash '/Users/kyg/Documents/Telegram fortune bot/scripts/run_once.sh'
```

## 5) 스케줄링 (macOS host cron)

09:00(Asia/Seoul)에 1회 실행되도록 cron 등록:

```bash
bash '/Users/kyg/Documents/Telegram fortune bot/scripts/install_cron.sh'
```

등록 확인:

```bash
crontab -l
```

생성되는 cron 예시:

```cron
CRON_TZ=Asia/Seoul
0 9 * * * /bin/bash '/Users/kyg/Documents/Telegram fortune bot/scripts/run_once.sh' >> '/Users/kyg/Documents/Telegram fortune bot/logs/cron.log' 2>&1
```

## 로컬 Python 실행 (디버깅)

호스트에 Chromium/Chromedriver가 설치되어 있다면:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.fortune_bot
```

## 로그/스냅샷

- 실행 로그 파일: `/Users/kyg/Documents/Telegram fortune bot/logs/fortune_bot.log`
- cron 로그: `/Users/kyg/Documents/Telegram fortune bot/logs/cron.log`
- 실패 시 HTML 스냅샷: `/Users/kyg/Documents/Telegram fortune bot/logs/naver_snapshot_*.html`

## 트러블슈팅

1. 운세 텍스트가 비어 있음
- 원인: 선택자 불일치 가능성 큼
- 조치: `app/naver_fortune.py`의 `NAVER_SELECTORS`를 브라우저 개발자 도구로 재확인

2. TimeoutException 발생
- 원인: 페이지 로딩 지연/동적 렌더링/차단
- 조치: `webdriver_timeout` 상향, 선택자 재검증, URL 재확인

3. 텔레그램 전송 실패
- 원인: `TG_BOT_TOKEN`/`TG_CHAT_ID` 오류
- 조치: BotFather 토큰 및 chat id 재확인

4. M1 환경에서 브라우저 구동 문제
- 조치: Colima 상태 확인 후 재시작, `docker compose build --no-cache` 재빌드

## 파일 구조

```text
app/
  config.py
  fortune_bot.py
  naver_fortune.py
  telegram_client.py
scripts/
  install_cron.sh
  run_once.sh
requirements.txt
Dockerfile
docker-compose.yml
README.md
.env.example
logs/
```
