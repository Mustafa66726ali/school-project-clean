#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess
import time
import webbrowser
import os
import sys
from threading import Thread

def run_flask_server():
    try:
        os.chdir(r'd:\خاصتي\School')
        subprocess.run([sys.executable, 'run.py'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Server error: {e}")
    except KeyboardInterrupt:
        print("\nServer stopped by user")

def open_add_teacher_page():
    time.sleep(3)
    url = "http://127.0.0.1:5000/teachers/add"
    print(f"Opening: {url}")
    
    try:
        webbrowser.open(url)
        print("Page opened in browser")
    except Exception as e:
        print(f"Browser error: {e}")
        print(f"Please open manually: {url}")

def main():
    print("=" * 60)
    print("Test Add Teacher Page")
    print("=" * 60)
    print()
    
    print("Starting Flask server...")
    
    server_thread = Thread(target=run_flask_server, daemon=True)
    server_thread.start()
    
    open_add_teacher_page()
    
    print()
    print("Test Instructions:")
    print("1. Check new form design")
    print("2. Test required fields: teacher_number, full_name, academic_degree, contract_type")
    print("3. Test optional fields: salary, phone, email, hire_date, address")
    print("4. Test validation and error messages")
    print("5. Test successful save and user account creation")
    print()
    print("Sample data:")
    print("- Teacher Number: T001")
    print("- Full Name: Ahmed Mohamed Ali")
    print("- Academic Degree: Bachelor")
    print("- Contract Type: Permanent")
    print("- Monthly Salary: 45.5")
    print("- Phone: 0123456789")
    print("- Email: ahmed@example.com")
    print()
    print("Press Ctrl+C to stop")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTest completed")

if __name__ == "__main__":
    main()
