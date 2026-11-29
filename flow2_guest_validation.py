import csv
import time
import traceback
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
    SessionNotCreatedException,
)

# ==========================================
# CONFIGURATION
# ==========================================
BASE_URL = "https://phptravels.net/"
ROOT = Path(__file__).resolve().parent
CSV_FILE = ROOT / "hotel_search_data.csv"

SCREENSHOTS = ROOT / "screenshots"
SCREENSHOTS.mkdir(exist_ok=True)

FORM = "form[action$='/hotels']"
CALENDAR = ".datepicker:not(.hidden) .datepicker-days"
HOTEL_CARDS = 'div[x-html="renderHotelCard(hotel)"] article.card'

WAIT_TIME = 15
RESULT_WAIT_TIME = 25


# ==========================================
# DRIVER SETUP (BYPASSES SELENIUM MANAGER)
# ==========================================
def make_driver():
    """Starts Chrome using local chromedriver.exe in ROOT or its subfolders."""
    direct_driver = ROOT / "chromedriver.exe"
    driver_path = direct_driver if direct_driver.is_file() else next(ROOT.rglob("chromedriver.exe"), None)

    if not driver_path:
        raise FileNotFoundError(
            f"chromedriver.exe not found in {ROOT}. Place a matching chromedriver.exe in your project folder."
        )

    print(f"  -> Using local ChromeDriver: {driver_path}")
    service = Service(executable_path=str(driver_path))
    try:
        driver = webdriver.Chrome(service=service)
    except SessionNotCreatedException as exc:
        raise RuntimeError(
            "ChromeDriver version does not match your installed Google Chrome. "
            "Download ChromeDriver matching your Chrome major version and replace chromedriver.exe."
        ) from exc

    driver.maximize_window()
    return driver


# ==========================================
# HELPER FUNCTIONS
# ==========================================
def visible(driver, css, text=None):
    for element in driver.find_elements(By.CSS_SELECTOR, css):
        try:
            if not element.is_displayed():
                continue
            if text is not None and element.text.strip() != text:
                continue
            return element
        except StaleElementReferenceException:
            continue
    return False


def click(driver, css, text=None, timeout=WAIT_TIME):
    def attempt(d):
        element = visible(d, css, text)
        if not element:
            return False
        try:
            element.click()
            return True
        except (StaleElementReferenceException, ElementClickInterceptedException):
            return False

    WebDriverWait(driver, timeout).until(attempt, f"Unable to click: {css}")


def safe_capture(driver, filename):
    try:
        driver.save_screenshot(str(SCREENSHOTS / f"{filename}.png"))
    except Exception:
        pass


def close_calendar(driver):
    heading_selector = CALENDAR + " th.switch"
    if visible(driver, heading_selector):
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()


def select_date(driver, field, target_date_str):
    target_date = datetime.strptime(target_date_str.strip(), "%Y-%m-%d").date()
    wait = WebDriverWait(driver, WAIT_TIME)
    input_selector = f'{FORM} input[name="{field}"]'
    heading_selector = CALENDAR + " th.switch"

    if not visible(driver, heading_selector):
        click(driver, input_selector)

    wait.until(lambda d: visible(d, heading_selector), f"Calendar did not open for {field}")

    for _ in range(24):
        heading_element = wait.until(lambda d: visible(d, heading_selector))
        heading = heading_element.text.strip()
        current_month = datetime.strptime(heading, "%B %Y").date().replace(day=1)
        target_month = target_date.replace(day=1)

        if current_month == target_month:
            break

        direction = "next" if current_month < target_month else "prev"
        click(driver, CALENDAR + f" th.{direction}")
        wait.until(lambda d: visible(d, heading_selector) and visible(d, heading_selector).text.strip() != heading)

    day_selector = CALENDAR + " .day:not(.disabled):not(.old):not(.new)"
    click(driver, day_selector, str(target_date.day))
    print(f"  -> Selected {field}: {target_date_str}")

    if field == "checkout_date":
        close_calendar(driver)


def select_destination(driver, destination):
    wait = WebDriverWait(driver, WAIT_TIME)

    def attempt(d):
        for option in d.find_elements(By.CSS_SELECTOR, r"div[\@click='selectDestination(d)']"):
            try:
                if not option.is_displayed():
                    continue
                names = option.find_elements(By.CSS_SELECTOR, "[x-text='d.airportname || d.name']")
                if not names:
                    continue
                if names[0].text.strip().casefold() == destination.casefold():
                    option.click()
                    return True
            except StaleElementReferenceException:
                continue
        return False

    wait.until(attempt, f"Destination not found in dropdown: {destination}")


def filter_and_open_target_hotel(driver, target_hotel, fallback_index=0):
    """Filters results and opens the matching hotel card (or fallback card by index)."""
    if target_hotel:
        filter_applied = driver.execute_script("""
            const target = arguments[0];
            const inputs = Array.from(document.querySelectorAll('input[type="text"], input[type="search"], input:not([type])'))
                .filter(el => el.offsetParent !== null && !el.closest('header'));
            const nameFilter = inputs.find(el => {
                const meta = (
                    (el.getAttribute('placeholder') || '') + ' ' +
                    (el.getAttribute('name') || '') + ' ' +
                    (el.getAttribute('x-model') || '') + ' ' +
                    (el.id || '')
                ).toLowerCase();
                return meta.includes('hotel') || meta.includes('name') || meta.includes('filter') || meta.includes('search');
            });
            if (!nameFilter) return false;
            nameFilter.scrollIntoView({block: 'center'});
            nameFilter.focus();
            nameFilter.value = target;
            nameFilter.dispatchEvent(new Event('input', { bubbles: true }));
            nameFilter.dispatchEvent(new Event('change', { bubbles: true }));
            return true;
        """, target_hotel)

        if filter_applied:
            time.sleep(2)

    for _page in range(5):
        opened_title = driver.execute_script("""
            const target = (arguments[0] || '').toLowerCase().trim();
            const fallbackIndex = arguments[1] || 0;
            const keywords = target.split(/\\s+/).filter(w => w.length > 1 && w !== 'hotel' && w !== 'by');
            const cards = Array.from(document.querySelectorAll('div[x-html="renderHotelCard(hotel)"] article.card'))
                .filter(c => c.offsetParent !== null);

            let match = null;
            if (target) {
                match = cards.find(c => {
                    const title = (c.querySelector('h3')?.innerText || '').toLowerCase().trim();
                    return title.includes(target);
                }) || cards.find(c => {
                    const title = (c.querySelector('h3')?.innerText || '').toLowerCase().trim();
                    const hasAllKeywords = keywords.every(k => title.includes(k));
                    const avoidsAcMismatch = !target.includes('ac') && !title.includes('ac hotel');
                    return hasAllKeywords && avoidsAcMismatch;
                }) || cards.find(c => {
                    const title = (c.querySelector('h3')?.innerText || '').toLowerCase().trim();
                    return keywords.every(k => title.includes(k));
                });
            }

            if (!match && cards.length > 0 && fallbackIndex >= 0) {
                match = cards[fallbackIndex % cards.length];
            }

            if (match) {
                const titleText = (match.querySelector('h3')?.innerText || 'Hotel').trim();
                const link = match.querySelector('a[href*="/stay"]') || match.querySelector('a[href]');
                if (link) {
                    link.scrollIntoView({block: 'center'});
                    link.click();
                    return titleText;
                }
            }
            return null;
        """, target_hotel, fallback_index)

        if opened_title:
            return opened_title

        clicked_next = driver.execute_script("""
            const btns = Array.from(document.querySelectorAll('button, a')).filter(el => el.offsetParent !== null);
            const nextBtn = btns.find(b =>
                /next/i.test(b.innerText || '') ||
                (b.getAttribute('@click') || '').includes('nextPage') ||
                (b.getAttribute('x-on:click') || '').includes('nextPage')
            );
            if (nextBtn && !nextBtn.disabled) {
                nextBtn.scrollIntoView({block: 'center'});
                nextBtn.click();
                return true;
            }
            return false;
        """)
        if not clicked_next:
            break
        time.sleep(1.5)

    return None


def handle_nationality_modal(driver):
    """Handles the 'Select Nationality' modal if triggered."""
    try:
        WebDriverWait(driver, 4).until(
            EC.visibility_of_element_located((By.XPATH, "//*[contains(text(), 'Select Nationality')]"))
        )
        print("  -> 'Select Nationality' modal detected. Selecting country...")

        driver.execute_script("""
            const modal = Array.from(document.querySelectorAll('div'))
                .find(el => el.innerText && el.innerText.includes('Select Nationality') && el.offsetParent !== null);
            if (!modal) return;
            const trigger = Array.from(modal.querySelectorAll('button, div[role="button"], [tabindex]'))
                .find(el => el.offsetParent !== null && /select country/i.test(el.innerText || ''));
            if (trigger) trigger.click();
        """)
        time.sleep(0.8)

        for inp in driver.find_elements(By.CSS_SELECTOR, "input"):
            if inp.is_displayed() and inp.get_attribute("type") in ("text", "search", None):
                placeholder = (inp.get_attribute("placeholder") or "").lower()
                if "country" in placeholder or "search" in placeholder or inp == driver.switch_to.active_element:
                    inp.send_keys("Canada")
                    time.sleep(0.8)
                    break

        driver.execute_script("""
            const modal = Array.from(document.querySelectorAll('div'))
                .find(el => el.innerText && el.innerText.includes('Select Nationality') && el.offsetParent !== null);
            if (!modal) return;
            const items = Array.from(modal.querySelectorAll('li, div[role="option"], div[class*="cursor-pointer"], button'))
                .filter(el => {
                    const t = (el.innerText || '').trim();
                    return el.offsetParent !== null &&
                           t.length >= 3 && t.length <= 40 &&
                           !/select nationality|select country|please select|continue|proceed/i.test(t);
                });
            if (items.length > 0) items[0].click();
        """)
        time.sleep(0.6)

        driver.execute_script("""
            const btns = Array.from(document.querySelectorAll('button'));
            const btn = btns.find(b => b.offsetParent !== null && /continue|proceed|confirm|save/i.test(b.innerText || ''));
            if (btn) btn.click();
        """)
        time.sleep(2)
    except TimeoutException:
        pass


def dump_page_controls_for_debug(driver):
    """Logs visible non-header/non-footer buttons and inputs when guest form is not reached."""
    info = driver.execute_script("""
        const btns = Array.from(document.querySelectorAll('button, a, [role="button"], input[type="submit"]'))
            .filter(el => el.offsetParent !== null && !el.closest('header') && !el.closest('nav') && !el.closest('footer'))
            .map(el => (el.innerText || el.value || '').trim().replace(/\\s+/g, ' '))
            .filter(Boolean)
            .slice(0, 20);

        const inputs = Array.from(document.querySelectorAll('input, select, textarea'))
            .filter(el => el.offsetParent !== null && !el.closest('header') && !el.closest('nav') && !el.closest('footer'))
            .map(el => ({
                tag: el.tagName.toLowerCase(),
                type: el.getAttribute('type') || '',
                name: el.getAttribute('name') || '',
                id: el.getAttribute('id') || '',
                placeholder: el.getAttribute('placeholder') || ''
            }))
            .slice(0, 15);

        return { btns, inputs };
    """)
    print(f"  -> [DEBUG] Visible controls on {driver.current_url}: buttons={info['btns']} | inputs={info['inputs']}")


def click_continue_booking_native(driver):
    """Finds 'Continue Booking' and clicks it natively via WebElement/ActionChains/JS."""
    candidates = driver.find_elements(By.CSS_SELECTOR, "button, a, [role='button'], input[type='submit']")
    for el in candidates:
        try:
            if not el.is_displayed() or not el.is_enabled():
                continue
            label = " ".join((el.text or el.get_attribute("value") or "").split()).strip().lower()
            if not label or "how to book" in label:
                continue
            if "continue booking" in label or "proceed to booking" in label or "book now" in label:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                time.sleep(0.3)
                try:
                    el.click()
                except Exception:
                    try:
                        ActionChains(driver).move_to_element(el).click().perform()
                    except Exception:
                        driver.execute_script("arguments[0].click();", el)
                return label
        except StaleElementReferenceException:
            continue
    return None


def select_room_and_proceed_to_booking(driver):
    """
    Progresses from the hotel detail page to the guest booking form:
    1) Sets room quantity if a room <select> is at 0/empty, then clicks 'Select Room' or 'Select'.
    2) Clicks 'Continue Booking' natively to open the guest booking form.
    """
    url_before = driver.current_url

    for pos in (0.3, 0.6, 0.85):
        driver.execute_script(f"window.scrollTo(0, document.body.scrollHeight * {pos});")
        time.sleep(0.5)

    clicked_direct = click_continue_booking_native(driver)
    if clicked_direct:
        print(f"  -> Clicked '{clicked_direct}' directly.")
        time.sleep(2.5)
        return "continue_booking_direct"

    step_a = driver.execute_script("""
        const isSafeControl = (el) => {
            if (!el || el.offsetParent === null || el.disabled) return false;
            if (el.closest('header') || el.closest('nav') || el.closest('footer')) return false;
            const href = (el.getAttribute('href') || '').trim().toLowerCase();
            if (href.includes('/page/') || href.startsWith('javascript:')) return false;
            const txt = (el.innerText || el.value || '').trim().toLowerCase();
            if (!txt || /^update$/i.test(txt) || /search|filter|clear|reset/i.test(txt)) return false;
            return true;
        };

        // Set first room quantity <select> with a positive option if currently 0/empty
        const roomSelects = Array.from(document.querySelectorAll('select'))
            .filter(s => s.offsetParent !== null && !s.closest('header') && !s.closest('nav') && !s.closest('footer'));
        for (const sel of roomSelects) {
            const optOne = Array.from(sel.options).find(o => !o.disabled && Number(o.value) === 1)
                || Array.from(sel.options).find(o => !o.disabled && Number(o.value) > 0);
            if (optOne && Number(sel.value) <= 0) {
                sel.value = optOne.value;
                sel.dispatchEvent(new Event('change', { bubbles: true }));
                sel.dispatchEvent(new Event('input', { bubbles: true }));
                break;
            }
        }

        const clickables = Array.from(document.querySelectorAll('button, a, [role="button"]')).filter(isSafeControl);

        const roomSelectBtn = clickables.find(el => {
            const txt = (el.innerText || '').trim().toLowerCase();
            return txt === 'select room' || txt.startsWith('select room');
        }) || clickables.find(el => {
            const txt = (el.innerText || '').trim().toLowerCase();
            return txt === 'select';
        });

        if (roomSelectBtn) {
            roomSelectBtn.scrollIntoView({block: 'center'});
            roomSelectBtn.click();
            return 'clicked:' + (roomSelectBtn.innerText || '').trim();
        }

        const plusBtn = clickables.find(el => {
            const txt = (el.innerText || '').trim();
            const aria = (el.getAttribute('aria-label') || '').toLowerCase();
            return txt === '+' || aria.includes('increase') || aria.includes('add');
        });
        if (plusBtn) {
            plusBtn.scrollIntoView({block: 'center'});
            plusBtn.click();
            return 'plus_clicked';
        }

        return null;
    """)

    if not step_a:
        return None

    print(f"  -> Step A result: {step_a}")
    time.sleep(2)

    if driver.current_url != url_before or find_guest_input(driver, ["firstname", "first_name", "first name", "fname"]):
        return "navigated_or_form_ready"

    clicked_after_a = click_continue_booking_native(driver)
    if clicked_after_a:
        print(f"  -> Clicked '{clicked_after_a}' after Step A.")
        time.sleep(2.5)
        return "continue_booking_after_a"

    step_b = driver.execute_script("""
        const isRoomSelect = (el) => {
            if (!el || el.offsetParent === null || el.disabled) return false;
            if (el.closest('header') || el.closest('nav') || el.closest('footer')) return false;
            const txt = (el.innerText || '').trim().toLowerCase();
            return txt === 'select' || txt === 'select room';
        };
        const selectBtns = Array.from(document.querySelectorAll('button, a, [role="button"]')).filter(isRoomSelect);
        if (selectBtns.length > 0) {
            const btn = selectBtns[selectBtns.length - 1];
            btn.scrollIntoView({block: 'center'});
            btn.click();
            return 'proceed:' + (btn.innerText || '').trim();
        }
        return null;
    """)

    if step_b:
        print(f"  -> Step B result: {step_b}")
        time.sleep(2)

    clicked_after_b = click_continue_booking_native(driver)
    if clicked_after_b:
        print(f"  -> Clicked '{clicked_after_b}' after Step B.")
        time.sleep(2.5)
        return "continue_booking_after_b"

    return step_b or step_a


def find_guest_input(driver, keywords):
    """Finds a visible text/email/tel input matching name, id, placeholder, or x-model."""
    for inp in driver.find_elements(By.CSS_SELECTOR, "input"):
        try:
            if not inp.is_displayed():
                continue
            inp_type = (inp.get_attribute("type") or "text").lower()
            if inp_type in ("hidden", "checkbox", "radio", "submit", "button", "file"):
                continue
            attrs = " ".join([
                inp.get_attribute("name") or "",
                inp.get_attribute("id") or "",
                inp.get_attribute("placeholder") or "",
                inp.get_attribute("x-model") or "",
            ]).lower()
            if any(k in attrs for k in keywords):
                return inp
        except StaleElementReferenceException:
            continue
    return None


def get_validation_feedback(driver, inputs_to_check):
    """Checks for visible error text or HTML5/invalid input states after invalid submission."""
    return driver.execute_script("""
        const fields = arguments[0];
        const invalidFields = fields.filter(el => {
            if (!el) return false;
            const cls = (el.className || '').toLowerCase();
            const ariaInvalid = el.getAttribute('aria-invalid') === 'true';
            const html5Invalid = typeof el.checkValidity === 'function' && !el.checkValidity();
            return cls.includes('invalid') || cls.includes('error') || ariaInvalid || html5Invalid;
        }).length;

        const errorEls = Array.from(document.querySelectorAll(
            '[class*="error"], [class*="alert"], [class*="invalid"], [role="alert"], .text-danger, .text-red-500, .text-red-600'
        )).filter(el => {
            if (el.offsetParent === null || el.closest('header') || el.closest('nav') || el.closest('footer')) return false;
            const t = (el.innerText || '').trim().toLowerCase();
            return t.length > 0 && t.length < 250 && /required|invalid|error|enter|valid|email|name|field|please|must/i.test(t);
        });

        const messages = errorEls.map(el => (el.innerText || '').trim());
        return {
            invalidFields: invalidFields,
            messages: Array.from(new Set(messages))
        };
    """, inputs_to_check)


def load_positive_rows_from_csv():
    """Loads positive test rows from hotel_search_data.csv."""
    rows = []
    if CSV_FILE.exists():
        with open(CSV_FILE, mode="r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("expected", "").strip().lower() == "success" and row.get("target_hotel", "").strip():
                    rows.append(row)
    return rows or [
        {
            "test_id": "TC_002",
            "destination": "Ottawa",
            "target_hotel": "Ottawa Marriott Hotel",
            "checkin_date": "2027-01-15",
            "checkout_date": "2027-01-17",
        }
    ]


# ==========================================
# MAIN TEST EXECUTION (FLOW 2)
# ==========================================
def main():
    positive_rows = load_positive_rows_from_csv()
    driver = make_driver()
    wait = WebDriverWait(driver, WAIT_TIME)

    print("=" * 60)
    print("STARTING FLOW 2: GUEST INFORMATION VALIDATION")
    print("=" * 60)

    try:
        first_name_input = None

        attempts = list(positive_rows) + [
            {
                "test_id": "FALLBACK_1",
                "destination": "Ottawa",
                "target_hotel": "",
                "checkin_date": "2027-01-15",
                "checkout_date": "2027-01-17",
                "fallback_index": 0,
            },
            {
                "test_id": "FALLBACK_2",
                "destination": "Ottawa",
                "target_hotel": "",
                "checkin_date": "2027-01-15",
                "checkout_date": "2027-01-17",
                "fallback_index": 1,
            },
            {
                "test_id": "FALLBACK_3",
                "destination": "Ottawa",
                "target_hotel": "",
                "checkin_date": "2027-01-15",
                "checkout_date": "2027-01-17",
                "fallback_index": 2,
            },
        ]

        for row in attempts:
            destination = row["destination"].strip()
            target_hotel = (row.get("target_hotel") or "").strip()
            checkin_date = row["checkin_date"].strip()
            checkout_date = row["checkout_date"].strip()
            fallback_index = int(row.get("fallback_index", -1))

            print(f"\n  -> Attempting booking setup with {row['test_id']}: {target_hotel or 'Any Ottawa Hotel'} ({checkin_date} to {checkout_date})")

            driver.get(BASE_URL)
            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

            try:
                click(driver, "#acknowledgeDemoWarning", timeout=5)
                print("  -> Dismissed demo notice.")
            except TimeoutException:
                pass

            click(driver, "button[data-tab='stays']")
            wait.until(lambda d: visible(d, FORM))

            click(driver, "#st_dest_trigger")
            dest_input = wait.until(lambda d: visible(d, "#st_dest_q"))
            dest_input.send_keys(Keys.CONTROL, "a")
            dest_input.send_keys(Keys.BACKSPACE)
            dest_input.send_keys(destination)
            select_destination(driver, destination)

            select_date(driver, "checkin_date", checkin_date)
            select_date(driver, "checkout_date", checkout_date)

            search_btn = wait.until(lambda d: visible(d, FORM + " button[title='Search Hotels']"))
            driver.execute_script("arguments[0].click();", search_btn)

            WebDriverWait(driver, RESULT_WAIT_TIME).until(
                lambda d: len([c for c in d.find_elements(By.CSS_SELECTOR, HOTEL_CARDS) if c.is_displayed()]) > 0,
                "No hotel cards loaded."
            )

            opened_hotel = filter_and_open_target_hotel(driver, target_hotel, fallback_index=fallback_index)
            if not opened_hotel:
                print(f"  -> Target hotel '{target_hotel}' not found in search results; trying next option...")
                continue
            print(f"  -> Opened hotel: '{opened_hotel}'")
            time.sleep(3)

            if len(driver.window_handles) > 1:
                driver.switch_to.window(driver.window_handles[-1])

            handle_nationality_modal(driver)

            proceed_result = select_room_and_proceed_to_booking(driver)
            if not proceed_result:
                print(f"  -> No bookable room action completed for '{opened_hotel}' on {checkin_date}; trying next option...")
                continue

            time.sleep(3)
            if len(driver.window_handles) > 1:
                driver.switch_to.window(driver.window_handles[-1])

            handle_nationality_modal(driver)

            try:
                first_name_input = WebDriverWait(driver, 12).until(
                    lambda d: find_guest_input(d, ["firstname", "first_name", "first name", "fname"])
                )
                if first_name_input:
                    break
            except TimeoutException:
                dump_page_controls_for_debug(driver)
                print(f"  -> Booking form did not open from {driver.current_url}; trying next option...")

        assert first_name_input is not None, f"Guest booking form did not load. Last URL: {driver.current_url}"
        print(f"  -> Guest booking form loaded at: {driver.current_url}")
        safe_capture(driver, "flow2_01_guest_form_loaded")

        # ------------------------------------------
        # NEGATIVE TEST (Empty Mandatory Field & Invalid Email)
        # ------------------------------------------
        print("\n[NEGATIVE TEST] Leaving First Name blank & entering invalid email...")

        last_name_input = find_guest_input(driver, ["lastname", "last_name", "last name", "lname"])
        email_input = find_guest_input(driver, ["email"])
        phone_input = find_guest_input(driver, ["phone", "mobile", "tel"])

        first_name_input.clear()
        if last_name_input:
            last_name_input.clear()
            last_name_input.send_keys("Kumar")
        if email_input:
            email_input.clear()
            email_input.send_keys("invalid-email-format")
        if phone_input:
            phone_input.clear()
            phone_input.send_keys("6135550199")

        url_before_submit = driver.current_url

        driver.execute_script("""
            const btns = Array.from(document.querySelectorAll('button[type="submit"], button'));
            const btn = btns.find(b =>
                b.offsetParent !== null &&
                !b.closest('header') &&
                !b.closest('footer') &&
                /confirm|complete|continue|proceed|book/i.test(b.innerText || '')
            );
            if (btn) {
                btn.scrollIntoView({block: 'center'});
                btn.click();
            }
        """)
        time.sleep(2)

        feedback = get_validation_feedback(driver, [first_name_input, last_name_input, email_input])
        has_error_indicator = (feedback["invalidFields"] > 0) or (len(feedback["messages"]) > 0)

        # ASSERTION 1: Empty mandatory field / invalid email blocks submission & shows error feedback
        assert driver.current_url == url_before_submit, "Assertion 1 Failed: Form navigated away despite invalid/empty guest input."
        assert first_name_input.get_attribute("value").strip() == "", "Assertion 1 Failed: First Name was not empty."
        assert has_error_indicator, "Assertion 1 Failed: No validation error message or invalid field state detected."
        print(f"  [PASS] Assertion 1: Negative validation blocked submission. Feedback: {feedback}")
        safe_capture(driver, "flow2_02_negative_validation_error")

        # ------------------------------------------
        # POSITIVE TEST (Valid Guest Information -> Confirmation / Summary Stage)
        # ------------------------------------------
        print("\n[POSITIVE TEST] Entering valid guest details...")

        first_name_input.clear()
        first_name_input.send_keys("Deepak")
        if last_name_input:
            last_name_input.clear()
            last_name_input.send_keys("Kumar")
        if email_input:
            email_input.clear()
            email_input.send_keys("deepak.qa.test@example.com")
        if phone_input:
            phone_input.clear()
            phone_input.send_keys("6135550199")

        driver.execute_script("""
            document.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                if (cb.offsetParent !== null && !cb.checked) cb.click();
            });
        """)
        time.sleep(1)

        # ASSERTION 2: Verify mandatory fields contain valid values
        assert first_name_input.get_attribute("value") == "Deepak", "Assertion 2 Failed: First Name not populated."
        print("  [PASS] Assertion 2: Valid guest information populated in mandatory fields.")
        safe_capture(driver, "flow2_03_positive_form_filled")

        # Advance to confirmation/summary stage without clicking final payment/reservation completion
        driver.execute_script("""
            const btns = Array.from(document.querySelectorAll('button[type="submit"], button'));
            const btn = btns.find(b => {
                if (b.offsetParent === null || b.closest('header') || b.closest('footer')) return false;
                const label = (b.innerText || '').trim().toLowerCase();
                if (/pay now|complete booking|complete reservation|make payment/i.test(label)) return false;
                return /confirm|continue|proceed|book/i.test(label);
            });
            if (btn) {
                btn.scrollIntoView({block: 'center'});
                btn.click();
            }
        """)

        # ASSERTION 3: Verify navigation to booking confirmation/summary stage (stopping before payment)
        WebDriverWait(driver, RESULT_WAIT_TIME).until(
            lambda d: d.current_url != url_before_submit
            or any(
                kw in d.find_element(By.TAG_NAME, "body").text.lower()
                for kw in ["invoice", "booking summary", "reservation", "confirmation", "deepak"]
            ),
            "Assertion 3 Failed: Did not reach booking confirmation/summary stage."
        )
        print(f"  [PASS] Assertion 3: Reached confirmation/summary stage ({driver.current_url}) before payment.")
        safe_capture(driver, "flow2_04_confirmation_page")

        print("\n" + "=" * 60)
        print("FLOW 2 COMPLETED SUCCESSFULLY (ALL 3 ASSERTIONS PASSED)")
        print("=" * 60)

    except Exception as e:
        print(f"\n[FAIL] Flow 2 error: {e}")
        safe_capture(driver, "flow2_error")
        traceback.print_exc()

    finally:
        driver.quit()


if __name__ == "__main__":
    main()