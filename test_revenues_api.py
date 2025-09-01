#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import requests
import json

def test_revenues_api():
    """اختبار API الإيرادات الأسبوعية"""
    
    # URL الخادم المحلي
    base_url = "http://127.0.0.1:5000"
    
    try:
        # اختبار API الإيرادات الأسبوعية
        print("Testing revenues API...")
        response = requests.get(f"{base_url}/accounting/api/dashboard/revenues-weekly")
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ API Response Success!")
            print(f"Labels: {data.get('labels', [])}")
            print(f"Data: {data.get('data', [])}")
            
            # حساب الإجمالي
            total = sum(data.get('data', []))
            print(f"Total Weekly Revenues: {total:,.0f} EGP")
            
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"Response: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error: Make sure the server is running on http://127.0.0.1:5000")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    test_revenues_api()
