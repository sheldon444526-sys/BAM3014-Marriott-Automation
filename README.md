BAM-3014 Final Group Project - Automation Testing
Course: BAM-3014 – Basics of Software Testing
Group: 2
Industry: Hotel Booking

Introduction:
This Software Test Plan Project defines the black box functional, usability, and automated end to end testing strategy for Group 2's hotel booking QA engagement. Manual test cases and usability evaluations are executed on Marriott.com, while automated browser tests are executed on the approved mirror platform PHPTravels.net.
•	Design and execute 10 manual test cases across positive, negative, search, filtering, rate review, and pre payment summary flows on Marriott.com.
•	Construct and evaluate a Decision Table covering destination validity and date selection combinations.
•	Log at least 5 reproducible defects or usability findings with severity, priority, evidence, and source, and nominate a Bug of the Project.
•	Conduct moderated usability sessions with two eligible external participants completing three identical scenario tasks on MS Teams.
•	Automate two user flows in Selenium WebDriver, Python with explicit waits, at least three meaningful assertions per flow, 5 row CSV data driven testing, and negative validation with error assertions.

👥 Team Members & Roles
Bibidh Khatri - QA Project Lead & Coordinator

Deepak Kumar - Manual QA & Test Design Lead

Augusta Onyekwere - Automation Engineer

Chekube Njoku - Usability Study & Defect Analyst

🎯 Project Overview
Our group was assigned the Hotel Booking industry, and we selected Marriott.com for our manual testing, defect logging, and usability study.

During the initial phase of automated testing on Marriott.com, the website’s Akamai Bot Manager identified our Selenium scripts as automated activity. This resulted in 403 Forbidden errors and CAPTCHA challenges, preventing access to the hotel search and booking pages.

In accordance with the project guidelines, we obtained approval from our professor to conduct automated testing on an alternative platform. PHPTravels.net was selected because it provides a hotel booking workflow similar to Marriott.com, allowing us to execute our automation scripts without encountering the same bot detection restrictions.

⚙️ Automation Flows
We successfully implemented automation for two user workflows corresponding to our manual test cases (TC_002, TC_003, TC_007, TC_009, and TC_010). Both workflows incorporate explicit waits using WebDriverWait and JavaScript injection to overcome interface interaction challenges associated with modern React and Alpine.js frameworks.

Flow 1: Data-Driven Hotel Search & Selection (flow1_hotel_search.py)
Type: Data-Driven Testing.

Data Source: Reads 5 rows of test data from hotel_search_data.csv (3 positive Ottawa searches, 2 negative invalid/blank searches).

Assertions: Includes at least 3 meaningful assertions per test case (verifying URL routing, page content, and hotel card rendering).

Negative Test: Asserts that invalid destinations (XYZINVALID123) and empty destinations are correctly rejected by the system.

 Flow 2: Guest Information Validation (flow2_guest_validation.py)

Type: Negative Testing

Description:

This test focuses on verifying that the hotel booking system correctly handles missing guest information. It checks whether the system prevents users from proceeding with a booking when a required field is left empty.

Testing Process:
- Navigates to the hotel booking form.
- Locates the mandatory "First Name" field.
- Intentionally leaves the First Name field blank while attempting to proceed with the booking.
- Submits the form to trigger the system's validation process.

Expected Result:
The test verifies that the system displays an appropriate validation error message indicating that the First Name field is required. It also checks that the user cannot proceed to the next step until the missing information is provided.


📂 Repository Structure
flow1_hotel_search.py - Selenium automation script designed to perform data-driven hotel searches.
flow2_guest_validation.py - Selenium automation script used to test guest information form validation by checking how the system handles missing required fields.
hotel_search_data.csv - CSV file containing the test data used to execute Flow 1.
screenshots – Folder containing screenshots captured during test execution, showing both successful and failed test scenarios.

README.md - Project documentation.

🚀 How to Run the Scripts
Ensure you have Python installed.

Install Selenium: pip install selenium

Run Flow 1: python flow1_hotel_search.py

Run Flow 2: python flow2_guest_validation.py

🤖 AI Use Statement
ChatGPT (OpenAI) was used to assist with structuring the automation scripts, specifically for handling dynamic React/Alpine.js elements on the PHPTravels website via JavaScript injection. All AI-generated code was reviewed, tested, and explicitly annotated with # AI-ASSISTED comments in the Python scripts.
Bibidh Khatri
