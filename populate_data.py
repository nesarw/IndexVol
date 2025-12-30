import requests
import time
import sys

BASE_URL = "http://localhost:8000"

def check_health():
    try:
        r = requests.get(f"{BASE_URL}/health")
        return r.status_code == 200
    except:
        return False

def run_step(name, url, method="POST", json=None, params=None):
    print(f"⏳ {name}...", end=" ", flush=True)
    try:
        if method == "POST":
            r = requests.post(url, json=json, params=params)
        else:
            r = requests.get(url, params=params)
            
        if r.status_code == 200:
            if method == "POST" and "success" in r.json():
                if r.json()["success"]:
                    print("✅ Done")
                    return True
                else:
                    print(f"❌ Failed (Logic Error): {r.json().get('error')}")
                    return False
            print("✅ Done")
            return True
        else:
            print(f"❌ Failed ({r.status_code})")
            print(r.text)
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    print("Checking API connectivity...")
    if not check_health():
        print("❌ Could not connect to backend at http://localhost:8000")
        print("Please ensure the backend server is running!")
        sys.exit(1)
        
    print("🚀 Starting data population sequence")
    
    # 1. Ingest
    run_step("Ingesting NIFTY", f"{BASE_URL}/ingest", json={"symbol": "NIFTY"})
    run_step("Ingesting BANKNIFTY", f"{BASE_URL}/ingest", json={"symbol": "BANKNIFTY"})
    
    # 2. Clean
    run_step("Cleaning NIFTY Data", f"{BASE_URL}/process/clean", params={"symbol": "NIFTY"})
    run_step("Cleaning BANKNIFTY Data", f"{BASE_URL}/process/clean", params={"symbol": "BANKNIFTY"})
    
    # 3. IV & Greeks
    run_step("Calculating IV & Greeks", f"{BASE_URL}/process/iv")
    
    # 4. Surface
    run_step("Building NIFTY Surface", f"{BASE_URL}/process/surface", params={"symbol": "NIFTY"})
    run_step("Building BANKNIFTY Surface", f"{BASE_URL}/process/surface", params={"symbol": "BANKNIFTY"})
    
    print("\n✨ All steps completed! Please refresh your dashboard.")

if __name__ == "__main__":
    main()
