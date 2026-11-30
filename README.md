BAM-3014 Final Group Project - Automation Testing
Course: BAM-3014 – Basics of Software Testing
Group: 2
Industry: Hotel Booking

👥 Team Members & Roles
Bibidh Khatri - QA Project Lead & Coordinator

Deepak Kumar - Manual QA & Test Design Lead

Augusta Onyekwere - Automation Engineer

Chekube Njoku - Usability Study & Defect Analyst

🎯 Project Overview
Our group was assigned the Hotel Booking industry, and we selected Marriott.com for our manual testing, defect logging, and usability study.

Why we switched to PHPTravels.net for Automation
During our initial automation attempts on Marriott.com, the website's Akamai Bot Manager detected our Selenium scripts and returned 403 Forbidden errors, blocking the search and booking pages with CAPTCHAs.
As per the project instructions, we received explicit approval from the professor to run our automated scripts on a similar website. We chose PHPTravels.net because it mirrors Marriott's hotel booking flow without enterprise bot detection.

⚙️ Automation Flows
We successfully automated two user flows that directly map to our manual test cases (TC_002, TC_003, TC_007, TC_009, TC_010). Both flows use explicit waits (WebDriverWait) and JavaScript injection to bypass modern React/Alpine.js UI blocking.

Flow 1: Data-Driven Hotel Search & Selection (flow1_hotel_search.py)
Type: Data-Driven Testing.

Data Source: Reads 5 rows of test data from hotel_search_data.csv (3 positive Ottawa searches, 2 negative invalid/blank searches).

Assertions: Includes at least 3 meaningful assertions per test case (verifying URL routing, page content, and hotel card rendering).

Negative Test: Asserts that invalid destinations (XYZINVALID123) and empty destinations are correctly rejected by the system.

Flow 2: Guest Information Validation (flow2_guest_validation.py)
Type: Negative Testing.

Flow: Navigates to the hotel booking form and intentionally leaves the mandatory "First Name" field blank.

Assertion: Asserts that the system displays the appropriate validation error message before allowing the user to proceed.

📂 Repository Structure
flow1_hotel_search.py - Selenium script for the data-driven hotel search.

flow2_guest_validation.py - Selenium script for the negative guest form validation.

hotel_search_data.csv - Test data used for Flow 1.

screenshots/ - Evidence of test execution (successes and failures).

README.md - Project documentation.

🚀 How to Run the Scripts
Ensure you have Python installed.

Install Selenium: pip install selenium

Run Flow 1: python flow1_hotel_search.py

Run Flow 2: python flow2_guest_validation.py

🤖 AI Use Statement
ChatGPT (OpenAI) was used to assist with structuring the automation scripts, specifically for handling dynamic React/Alpine.js elements on the PHPTravels website via JavaScript injection. All AI-generated code was reviewed, tested, and explicitly annotated with # AI-ASSISTED comments in the Python scripts.
Bibidh Khatri
