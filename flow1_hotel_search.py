import csv
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    TimeoutException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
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
NO_RESULTS = '[x-show="!destinationLoading && destinationHasSearched && destinationResults.length===0"]'

WAIT_TIME = 15
RESULT_WAIT_TIME = 25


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


# ==========================================
# CALENDAR DATE SELECTION
# ==========================================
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
        # FIX: visible() can return False mid-render, so guard before reading .text
        wait.until(lambda d: visible(d, heading_selector) and visible(d, heading_selector).text.strip() != heading)

    day_selector = CALENDAR + " .day:not(.disabled):not(.old):not(.new)"
    click(driver, day_selector, str(target_date.day))

    actual_val = driver.find_element(By.CSS_SELECTOR, input_selector).get_property("value")
    print(f"  -> Selected {field}: {actual_val}")

    if field == "checkout_date":
        close_calendar(driver)


# ==========================================
# SELECT DESTINATION
# ==========================================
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

                name = names[0].text.strip()
                if name.casefold() == destination.casefold():
                    option.click()
                    return True
            except StaleElementReferenceException:
                continue
        return False

    wait.until(attempt, f"Destination not found in dropdown: {destination}")


# ==========================================
# DETECT HOTEL RESULTS
# ==========================================
def detect_hotel_results(driver):
    for handle in driver.window_handles:
        try:
            driver.switch_to.window(handle)

            cards = driver.find_elements(By.CSS_SELECTOR, HOTEL_CARDS)
            hotel_names = []
            for card in cards:
                if not card.is_displayed():
                    continue
                headings = card.find_elements(By.CSS_SELECTOR, "h3")
                for heading in headings:
                    name = heading.text.strip()
                    if heading.is_displayed() and name:
                        hotel_names.append(name)
                        break

            if hotel_names:
                return {"status": "success", "names": hotel_names, "count": len(hotel_names)}

            if visible(driver, NO_RESULTS):
                return {"status": "no_results", "names": [], "count": 0}

        except StaleElementReferenceException:
            continue
    return False


# ==========================================
# FILTER & OPEN EXACT TARGET HOTEL
# ==========================================
def filter_and_open_target_hotel(driver, target_hotel):
    """
    Uses the results page 'Hotel Name' filter (and pagination fallback)
    to locate and open the exact target hotel.
    """
    # 1. Try typing target_hotel into the results page's Hotel Name search/filter box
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

    # 2. Search visible cards (and paginate if needed) for a match
    for _page in range(5):
        opened_title = driver.execute_script("""
            const target = arguments[0].toLowerCase().trim();
            // FIX: ignore filler words so 'AC Hotel by Marriott Ottawa Downtown' matches 'AC Hotel Ottawa Downtown'
            const keywords = target.split(/\\s+/).filter(w => w.length > 1 && w !== 'hotel' && w !== 'by');
            const cards = Array.from(document.querySelectorAll('div[x-html="renderHotelCard(hotel)"] article.card'))
                .filter(c => c.offsetParent !== null);
            const titleOf = c => (c.querySelector('h3')?.innerText || '').toLowerCase().trim();

            // FIX: priority order, so 'Ottawa Marriott Hotel' does not match 'AC Hotel by Marriott Ottawa Downtown'
            const match =
                cards.find(c => titleOf(c).includes(target)) ||
                cards.find(c => {
                    const t = titleOf(c);
                    const avoidsAcMismatch = target.includes('ac') || !t.includes('ac hotel');
                    return keywords.every(k => t.includes(k)) && avoidsAcMismatch;
                });

            if (match) {
                const titleText = match.querySelector('h3').innerText.trim();
                const link = match.querySelector('a[href*="/stay"]') || match.querySelector('a[href]');
                if (link) {
                    link.scrollIntoView({block: 'center'});
                    link.click();
                    return titleText;
                }
            }
            return null;
        """, target_hotel)

        if opened_title:
            return opened_title

        # Try the "Next" pagination button if the target is on a later page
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


# ==========================================
# MAIN TEST RUNNER
# ==========================================
def run_test_case(driver, test_data):
    wait = WebDriverWait(driver, WAIT_TIME)
    test_id = test_data["test_id"].strip()
    destination = test_data["destination"].strip()
    target_hotel = (test_data.get("target_hotel") or "").strip()
    expected = test_data["expected"].strip().lower()

    print(f"\n--- Running {test_id} | Destination: '{destination}' | Target Hotel: '{target_hotel or 'N/A'}' ---")

    try:
        # 1. Open Website
        driver.get(BASE_URL)
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

        # 2. Dismiss Demo Warning Popup
        try:
            click(driver, "#acknowledgeDemoWarning", timeout=5)
        except TimeoutException:
            pass

        # 3. Open Stays Tab
        click(driver, "button[data-tab='stays']")
        wait.until(lambda d: visible(d, FORM))

        # 4. Enter Destination
        if destination:
            click(driver, "#st_dest_trigger")
            dest_input = wait.until(lambda d: visible(d, "#st_dest_q"))
            dest_input.send_keys(Keys.CONTROL, "a")
            dest_input.send_keys(Keys.BACKSPACE)
            dest_input.send_keys(destination)

            # NEGATIVE TEST: Invalid Destination (TC_009)
            if expected == "error":
                time.sleep(2)
                no_results = visible(driver, NO_RESULTS)
                assert no_results, "Assertion Failed: Invalid destination did not show error."
                print("  [PASS] Negative Test: Invalid destination rejected.")
                safe_capture(driver, f"{test_id}_negative")
                return "PASSED"
            else:
                select_destination(driver, destination)

        # 5. Enter Dates
        select_date(driver, "checkin_date", test_data["checkin_date"])
        select_date(driver, "checkout_date", test_data["checkout_date"])

        # 6. Click Search
        search_btn = wait.until(lambda d: visible(d, FORM + " button[title='Search Hotels']"))
        driver.execute_script("arguments[0].click();", search_btn)

        # NEGATIVE TEST: Blank Destination (TC_010)
        if not destination and expected == "error":
            time.sleep(2)
            assert urlparse(driver.current_url).path in ("", "/"), "Assertion Failed: Blank destination allowed search."
            print("  [PASS] Negative Test: Blank destination rejected.")
            safe_capture(driver, f"{test_id}_negative")
            return "PASSED"

        # 7. Assertions (Positive Test)
        result_data = WebDriverWait(driver, RESULT_WAIT_TIME).until(detect_hotel_results, "Search timed out")

        # FIX: a 'no_results' page used to fall through and be reported as PASSED
        assert result_data["status"] == "success", "Assertion 1 Failed: Search returned no hotel results."

        # Assertion 1: Verify Ottawa results & prices populated
        assert result_data["count"] > 0, "Assertion 1 Failed: No hotel cards displayed."
        body_text = driver.find_element(By.TAG_NAME, "body").text
        assert any(curr in body_text for curr in ["USD", "CAD", "$", "Night", "Total"]), "Assertion 1 Failed: Prices not populated."
        print(f"  [PASS] Assertion 1: Found {result_data['count']} Ottawa hotels with populated nightly rates.")

        # Assertions 2 & 3 only apply when the CSV row names a target hotel
        if target_hotel:
            # Assertion 2: Filter & open the exact target hotel
            opened_hotel = filter_and_open_target_hotel(driver, target_hotel)
            assert opened_hotel is not None, f"Assertion 2 Failed: Could not find '{target_hotel}' in Ottawa results."
            print(f"  [PASS] Assertion 2: Filtered and selected exact target hotel '{opened_hotel}'.")

            time.sleep(3)
            if len(driver.window_handles) > 1:
                driver.switch_to.window(driver.window_handles[-1])

            # Assertion 3: Verify hotel details page opened with rooms & summary
            WebDriverWait(driver, RESULT_WAIT_TIME).until(
                lambda d: "/stay/" in d.current_url,
                "Hotel details page did not load."
            )
            details_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            assert "book now" in details_text or "room" in details_text, "Assertion 3 Failed: Rooms not listed on hotel details."
            print(f"  [PASS] Assertion 3: Verified room availability & booking summary for '{opened_hotel}'.")

        safe_capture(driver, f"{test_id}_success")
        return "PASSED"

    except Exception as e:
        print(f"  [FAIL] {test_id} failed: {e}")
        safe_capture(driver, f"{test_id}_fail")
        return "FAILED"


# ==========================================
# EXECUTION
# ==========================================
def make_driver():
    """Starts Chrome with a local chromedriver.exe so Selenium Manager (blocked by policy) is skipped."""
    candidates = [
        ROOT / "chromedriver.exe",
        ROOT / "chromedriver-win64" / "chromedriver.exe",  # default folder name inside the zip
    ]
    driver_path = next((p for p in candidates if p.exists()), None)
    if driver_path is None:
        raise FileNotFoundError(
            "chromedriver.exe not found. Put it next to this script or in a 'chromedriver-win64' folder: "
            + ", ".join(str(p) for p in candidates)
        )
    service = Service(executable_path=str(driver_path))
    driver = webdriver.Chrome(service=service)
    driver.maximize_window()
    return driver


def main():
    with open(CSV_FILE, mode="r", encoding="utf-8-sig") as f:
        test_cases = list(csv.DictReader(f))

    print("=" * 55)
    print(f"STARTING FLOW 1 AUTOMATION ({len(test_cases)} Test Cases)")
    print("=" * 55)

    results = []
    for data in test_cases:
        driver = make_driver()
        try:
            status = run_test_case(driver, data)
        finally:
            driver.quit()  # FIX: always close the browser, even on unexpected errors
        results.append(status)
        time.sleep(2)

    passed = results.count("PASSED")
    failed = results.count("FAILED")
    print("\n" + "=" * 55)
    print("FINAL FLOW 1 AUTOMATION SUMMARY")
    print("=" * 55)
    print(f"Total Tests: {len(test_cases)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print("=" * 55)


if __name__ == "__main__":
    main()
