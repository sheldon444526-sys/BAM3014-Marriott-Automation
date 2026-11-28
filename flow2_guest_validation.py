import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 15)
driver.maximize_window()

print("\n=== STARTING FLOW 2: NEGATIVE VALIDATION (GUEST INFO) ===")

driver.get("https://phptravels.net/")

try:
    # --- (Quick Search to reach a hotel) ---
    location_box = wait.until(EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Search by Hotel or City Name')]")))
    location_box.click()
    city_input = wait.until(EC.visibility_of_element_located((By.XPATH, "//input[@type='search' and contains(@class, 'select2-search__field')]")))
    city_input.send_keys("Dubai") # Using a known city that PHPTravels supports for demo
    time.sleep(1)
    city_input.send_keys(Keys.ENTER)
    
    search_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Search')]")
    search_btn.click()
    
    # Click 'Details' or 'Book Now' on the first hotel
    first_hotel_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "(//button[contains(text(), 'Details') or contains(text(), 'Book Now')])[1]")))
    first_hotel_btn.click()
    
    # Click 'Book Now' on the room
    # Note: You may need to switch to a new window handle if the site opens a new tab
    book_now_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Book Now')]")))
    book_now_btn.click()
    
    # --- (Negative Validation Test) ---
    print("Filling out guest form but leaving First Name blank...")
    
    # Fill out some fields but SKIP the First Name field
    last_name_field = wait.until(EC.presence_of_element_located((By.NAME, "lastname")))
    last_name_field.send_keys("Tester")
    
    email_field = driver.find_element(By.NAME, "email")
    email_field.send_keys("tester@example.com")
    
    # Click Confirm
    confirm_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Confirm')]")
    confirm_btn.click()
    
    # --- ASSERTION (Negative Test) ---
    # Wait for the error message to appear next to the First Name field
    error_message = wait.until(EC.visibility_of_element_located((By.XPATH, "//div[contains(@class, 'alert') or contains(@class, 'error')] | //span[contains(text(), 'required')]")))
    
    # Assert that the error message contains the word 'required' or 'valid'
    assert "required" in error_message.text.lower() or "valid" in error_message.text.lower(), "Assertion Failed: Error message not displayed or text mismatch."
    
    print("Assertion Passed: Negative validation successfully caught the missing field error.")
    print("=== FLOW 2 COMPLETED SUCCESSFULLY ===")

except Exception as e:
    print(f"FAIL: Error occurred during Flow 2. Details: {e}")

driver.quit()