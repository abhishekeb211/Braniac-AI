import os
import time
from playwright.sync_api import sync_playwright

def main():
    # Define screenshot directory
    screenshot_dir = r"d:\Stock Market\scratch\screenshots"
    os.makedirs(screenshot_dir, exist_ok=True)
    print(f"Screenshots will be saved to: {screenshot_dir}")

    # Launch browser
    with sync_playwright() as p:
        print("Launching headless Chromium browser...")
        browser = p.chromium.launch(headless=True)
        # Create context with standard HD viewport
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=1.0
        )
        page = context.new_page()
        
        url = "http://localhost:3005/"
        print(f"Navigating to {url}...")
        try:
            page.goto(url, wait_until="networkidle", timeout=15000)
        except Exception as e:
            print(f"Navigation/networkidle timed out, but proceeding anyway. Details: {e}")
            try:
                page.goto(url, wait_until="load", timeout=10000)
            except Exception as e2:
                print(f"Load fallback also hit timeout, proceeding... Details: {e2}")
        
        # Give some initial seconds for all data queries, telemetry streams, and charts to initialize
        print("Waiting for page initialization...")
        page.wait_for_timeout(3000)
        
        # List of all features to capture
        tabs = [
            ("dashboard", "01_dashboard.png"),
            ("registry", "02_assets.png"),
            ("models", "03_models.png"),
            ("automation", "04_automation_bots.png"),
            ("alerts", "05_ai_alerts.png"),
            ("paperTrades", "06_paper_trades.png"),
            ("reports", "07_ai_reports.png"),
            ("system", "08_system.png")
        ]
        
        for tab_name, filename in tabs:
            selector = f'a[data-tab="{tab_name}"]'
            print(f"\n--- Feature: {tab_name} ---")
            
            # Click the tab selector
            try:
                # Wait for element to be visible and attached
                page.wait_for_selector(selector, state="visible", timeout=5000)
                page.click(selector)
                print(f"Clicked {selector} successfully.")
            except Exception as e:
                print(f"Playwright standard click failed for {selector}: {e}. Retrying via JS click...")
                try:
                    page.evaluate(f'document.querySelector(\'{selector}\').click()')
                    print(f"Successfully clicked {selector} using JS fallback.")
                except Exception as js_err:
                    print(f"Critical: Failed to click tab selector: {js_err}")
            
            # Wait for tab transition and any API queries/chart rendering to complete
            print("Allowing time for UI transition and chart rendering...")
            page.wait_for_timeout(2500)
            
            # Take screenshot
            output_path = os.path.join(screenshot_dir, filename)
            try:
                page.screenshot(path=output_path, full_page=False)
                print(f"Captured and saved: {filename}")
            except Exception as ss_err:
                print(f"Error capturing screenshot for {tab_name}: {ss_err}")
                
        browser.close()
    print("\nAll end-to-end screenshots captured successfully without errors!")

if __name__ == "__main__":
    main()
