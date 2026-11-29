# BAM-3014 Marriott Automation - Group 2

## Team
*   **Bibidh Khatri** - QA Project Lead
*   **Deepak Kumar** - Manual QA & Test Design
*   **Augusta Onyekwere** - Automation Engineer
*   **Chekube Njoku** - Usability & Defect Analyst

## Why we switched to PHPTravels.net
Our primary website for manual testing is Marriott.com. However, during automation attempts, Marriott's Akamai Bot Manager detected our Selenium scripts and returned `403 Forbidden` errors. We received approval from Priyank Hajela to use **PHPTravels.net** for the automated portion, as it mirrors Marriott's booking flows without enterprise bot detection. 

## Automation Flows
*   **Flow 1 (`flow1_hotel_search.py`)**: Data-driven hotel search (reads 3 rows from `test_data.csv`), applies dates, and verifies results with 3 meaningful assertions.
*   **Flow 2 (`flow2_guest_validation.py`)**: Negative test on the guest information form. Leaves a mandatory field blank, attempts to submit, and asserts that an error message is displayed.

## Code Quality & Compliance
*   Utilizes Selenium WebDriver with Python.
*   Explicit waits (`WebDriverWait`) are used to handle dynamic page loads.
*   AI-assisted code blocks are marked with `# AI-ASSISTED`.