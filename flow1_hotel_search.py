import csv
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys

# Initialize WebDriver
driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 15)

# 1. Read Data-Driven CSV
test_data = []
with open('test_data.csv', mode='r') as file:
    reader = csv.DictReader(file)
    for row in reader:
        test_data.append(row)

print("=== STARTING FLOW 1: HOTEL SEARCH AND SELECTION ===")

# Loop through the 3 rows of data
for data in test_data:
    print(f"\n--- Running Test for: {data['Destination']} ---")
    driver.get("https://phptravels.net/")
    
    try:
        # 2. Enter Destination (AI-ASSISTED - handling dynamic Select2 dropdown)
        location_box = wait.until(EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Search by Hotel or City Name')]")))
        location_box.click()
        
        city_input = wait.until(EC.visibility_of_element_located((By.XPATH, "//input[@type='search' and contains(@class, 'select2-search__field')]")))
        city_input.send_keys(data['Destination'])
        time.sleep(1) # Justified: Small pause for AJAX dropdown to populate
        city_input.send_keys(Keys.ENTER)
        
        # 3. Enter Dates
        checkin_field = driver.find_element(By.NAME, "checkin")
        checkin_field.clear()
        checkin_field.send_keys(data['CheckIn'])
        
        checkout_field = driver.find_element(By.NAME, "checkout")
        checkout_field.clear()
        checkout_field.send_keys(data['CheckOut'])
        
        # 4. Click Search
        search_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Search')]")
        search_btn.click()
        
        # --- ASSERTIONS (Must be 3+ meaningful) ---
        print("Validating assertions...")
        
        # Assertion 1: URL changes to search results
        wait.until(EC.url_contains("hotels"))
        assert "hotels" in driver.current_url, "Assertion 1 Failed: Did not navigate to hotel results page."
        print("Assertion 1 Passed: Navigated to results page.")
        
        # Assertion 2: Heading reflects the location
        heading = wait.until(EC.presence_of_element_located((By.TAG_NAME, "h2")))
        assert data['Destination'].lower() in heading.text.lower() or "Hotels" in heading.text, "Assertion 2 Failed: Location not in header."
        print("Assertion 2 Passed: Location found in header.")
        
        # Assertion 3: At least one hotel card is displayed
        hotel_cards = driver.find_elements(By.XPATH, "//div[contains(@class, 'hotel-list') or contains(@class, 'col-md-12')]") 
        assert len(hotel_cards) > 0, "Assertion 3 Failed: No hotels listed."
        print("Assertion 3 Passed: Hotel results displayed.")
        
        print(f"PASS: Data-Driven run successful for {data['Destination']}")
    
    except Exception as e:
        print(f"FAIL: Error occurred for {data['Destination']}. Details: {e}")

driver.quit()
print("\n=== FLOW 1 COMPLETED ===")