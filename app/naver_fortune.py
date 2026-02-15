import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver import ChromeOptions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


# TODO(여기 수정): 실제 NAVER 운세 페이지에서 CSS 선택자를 확인해 아래 값을 변경하세요.
NAVER_SELECTORS: Dict[str, str] = {
    # 공통 루트
    "fortune_root": "section._fortune",
    # 성별
    "gender_trigger": "#fortune_birthCondition .gender .select_group._trigger > a.btn_select",
    "gender_option_template": "#fortune_birthCondition .gender li.group_item[data-kgs-option='{value}'] > a",
    # 양력/음력
    "calendar_trigger": "#fortune_birthCondition .year .select_group._trigger > a.btn_select",
    "calendar_option_template": "#fortune_birthCondition .year li.group_item[data-kgs-option='{value}'] > a",
    # 태어난 시
    "time_trigger": "#fortune_birthCondition .time .select_group._trigger > a.btn_select",
    "time_option_template": "#fortune_birthCondition .time li.group_item[data-kgs-option='{value}'] > a",
    # 생년월일 팝업
    "date_popup_trigger": "#fortune_birthCondition ._dateCustomSelect .select_pop._trigger",
    "date_year_column": "#fortune_birthCondition ._dateCustomSelect .group_select:nth-child(1) ul.lst_item._ul",
    "date_month_column": "#fortune_birthCondition ._dateCustomSelect .group_select:nth-child(2) ul.lst_item._ul",
    "date_day_column": "#fortune_birthCondition ._dateCustomSelect .group_select:nth-child(3) ul.lst_item._ul",
    # 조회 버튼
    "submit_button": "#fortune_birthCondition ._resultBtn",
    # 결과 영역
    "result_container": "#fortune_birthResult",
    "today_tab": "#fortune_birthResult #fortune_birthTab li._tab:nth-child(1) a",
    "tomorrow_tab": "#fortune_birthResult #fortune_birthTab li._tab:nth-child(2) a",
    "result_panels": "#fortune_birthResult ._resultPanel",
}


REMOVE_LINES = {
    "운세 종류",
    "총운",
    "애정운",
    "금전운",
    "직장운",
    "학업,성적운",
    "건강운",
}


@dataclass(frozen=True)
class FortuneInput:
    birth_year: str = "1985"
    birth_month: str = "6"
    birth_day: str = "1"
    gender_option: str = "m"  # 남성
    calendar_option: str = "solar"  # 양력
    birth_time_option: str = "4"  # 辰(진) 07:30 ~ 09:29


class NaverFortuneClient:
    def __init__(
        self,
        url: str,
        selectors: Optional[Dict[str, str]] = None,
        timeout: int = 25,
        page_load_timeout: int = 35,
        snapshot_dir: Optional[Path] = None,
        user_agent: str = (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
    ) -> None:
        self.url = url
        self.selectors = selectors or NAVER_SELECTORS
        self.timeout = timeout
        self.page_load_timeout = page_load_timeout
        self.snapshot_dir = snapshot_dir
        self.user_agent = user_agent
        self.logger = logging.getLogger(__name__)

    def _build_driver(self) -> webdriver.Chrome:
        options = ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1280,1696")
        options.add_argument(f"--user-agent={self.user_agent}")

        if Path("/usr/bin/chromium").exists():
            options.binary_location = "/usr/bin/chromium"

        service_path = "/usr/bin/chromedriver" if Path("/usr/bin/chromedriver").exists() else None
        service = Service(executable_path=service_path) if service_path else Service()
        driver = webdriver.Chrome(service=service, options=options)
        driver.set_page_load_timeout(self.page_load_timeout)
        return driver

    def _open_and_click_option(self, wait: WebDriverWait, trigger_css: str, option_css: str) -> None:
        trigger = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, trigger_css)))
        trigger.click()
        option = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, option_css)))
        option.click()

    def _select_date_value(self, wait: WebDriverWait, column_css: str, value: str) -> None:
        col = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, column_css)))
        item_xpath = f".//*[self::li or self::a][contains(normalize-space(text()), '{value}')]"
        items = col.find_elements(By.XPATH, item_xpath)

        for item in items:
            if not item.is_displayed():
                continue
            text = (item.text or "").strip()
            if not text:
                continue
            if value not in text:
                continue
            try:
                wait._driver.execute_script("arguments[0].scrollIntoView({block:'center'});", item)
                item.click()
            except Exception:
                wait._driver.execute_script("arguments[0].click();", item)
            return

        raise ValueError(f"Could not select date value '{value}' in {column_css}")

    def _save_snapshot(self, driver: webdriver.Chrome, reason: str) -> Optional[Path]:
        if not self.snapshot_dir:
            return None
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.snapshot_dir / f"naver_snapshot_{reason}_{ts}.html"
        path.write_text(driver.page_source, encoding="utf-8")
        self.logger.info("Saved failure snapshot: %s", path)
        return path

    def _get_visible_result_panel_text(self, driver: webdriver.Chrome) -> str:
        script = """
            const panels = Array.from(document.querySelectorAll(arguments[0]));
            for (const p of panels) {
                const style = window.getComputedStyle(p);
                if (style.display !== 'none' && style.visibility !== 'hidden' && p.offsetParent !== null) {
                    return (p.innerText || '').trim();
                }
            }
            return '';
        """
        text = driver.execute_script(script, self.selectors["result_panels"])
        return (text or "").strip()

    def _wait_tab_text(self, wait: WebDriverWait, tab_css: str) -> str:
        tab = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, tab_css)))
        tab.click()

        wait.until(
            lambda d: (
                (txt := self._get_visible_result_panel_text(d)) != ""
                and "운세정보를 로딩 중입니다." not in txt
                and len(txt) > 20
            )
        )
        return self._get_visible_result_panel_text(wait._driver)

    def _clean_fortune_text(self, raw: str) -> str:
        cleaned = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            if line in REMOVE_LINES:
                continue
            cleaned.append(line)
        return "\n".join(cleaned).strip()

    def fetch_today_fortune(self, payload: Optional[FortuneInput] = None) -> str:
        data = payload or FortuneInput()
        driver = self._build_driver()

        try:
            driver.get(self.url)
            wait = WebDriverWait(driver, self.timeout)

            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, self.selectors["fortune_root"])))

            self._open_and_click_option(
                wait,
                self.selectors["gender_trigger"],
                self.selectors["gender_option_template"].format(value=data.gender_option),
            )
            self._open_and_click_option(
                wait,
                self.selectors["calendar_trigger"],
                self.selectors["calendar_option_template"].format(value=data.calendar_option),
            )
            self._open_and_click_option(
                wait,
                self.selectors["time_trigger"],
                self.selectors["time_option_template"].format(value=data.birth_time_option),
            )

            date_trigger = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, self.selectors["date_popup_trigger"])))
            date_trigger.click()
            self._select_date_value(wait, self.selectors["date_year_column"], data.birth_year)
            self._select_date_value(wait, self.selectors["date_month_column"], str(int(data.birth_month)))
            self._select_date_value(wait, self.selectors["date_day_column"], str(int(data.birth_day)))
            date_trigger.send_keys(Keys.ESCAPE)

            submit_el = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, self.selectors["submit_button"])))
            submit_el.click()

            wait.until(
                lambda d: (
                    d.find_element(By.CSS_SELECTOR, self.selectors["result_container"]).is_displayed()
                    and d.find_element(By.CSS_SELECTOR, self.selectors["result_container"]).text.strip() != ""
                )
            )

            today_raw = self._wait_tab_text(wait, self.selectors["today_tab"])
            tomorrow_raw = self._wait_tab_text(wait, self.selectors["tomorrow_tab"])

            today_text = self._clean_fortune_text(today_raw)
            tomorrow_text = self._clean_fortune_text(tomorrow_raw)

            if not today_text:
                raise ValueError("Today fortune text is empty. Check selectors or page state.")

            if tomorrow_text:
                return f"오늘의 운세\n{today_text}\n\n내일의 운세\n{tomorrow_text}"
            return f"오늘의 운세\n{today_text}"

        except TimeoutException as exc:
            self._save_snapshot(driver, "timeout")
            raise RuntimeError("Timed out while crawling Naver fortune page.") from exc
        except Exception:
            self._save_snapshot(driver, "error")
            raise
        finally:
            driver.quit()
