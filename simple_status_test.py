#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import requests
import time

# اختبار التحديث الفوري عبر API
def test_status_update():
    base_url = "http://127.0.0.1:5000"
    
    print("Testing real-time status update...")
    
    # تغيير حالة الامتحان رقم 2 إلى ملغي
    print("1. Changing exam 2 status to 'ملغي'...")
    response = requests.post(f"{base_url}/exam/update_status", 
                           json={"exam_id": 2, "status": "ملغي"})
    if response.status_code == 200:
        print("✅ Status changed successfully!")
        print("Check calendar - should show RED color!")
    else:
        print(f"❌ Error: {response.status_code}")
    
    time.sleep(3)
    
    # تغيير إلى منتهي
    print("\n2. Changing exam 2 status to 'منتهي'...")
    response = requests.post(f"{base_url}/exam/update_status", 
                           json={"exam_id": 2, "status": "منتهي"})
    if response.status_code == 200:
        print("✅ Status changed successfully!")
        print("Check calendar - should show GREEN color!")
    else:
        print(f"❌ Error: {response.status_code}")
    
    time.sleep(3)
    
    # إعادة إلى جاري
    print("\n3. Changing exam 2 status to 'جاري'...")
    response = requests.post(f"{base_url}/exam/update_status", 
                           json={"exam_id": 2, "status": "جاري"})
    if response.status_code == 200:
        print("✅ Status changed successfully!")
        print("Check calendar - should show ORANGE color!")
    else:
        print(f"❌ Error: {response.status_code}")

if __name__ == '__main__':
    try:
        test_status_update()
    except Exception as e:
        print(f"Error: {e}")
