#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import glob

def update_currency_in_files():
    """تحديث العملة من SAR إلى EGP في جميع الملفات"""
    
    # قائمة الملفات المراد تحديثها
    files_to_update = [
        'check_current_data.py',
        'check_expenses_data.py', 
        'check_student_fees.py',
        'create_sample_financial_data.py',
        'create_test_expenses.py',
        'final_data_summary.py',
        'create_student_fees_data.py',
        'simple_test_expenses.py',
        'verify_real_data_only.py',
        'test_revenues_api.py',
        'test_revenues_direct.py',
        'test_api_with_session.py',
        'show_paid_fees_console.py',
        'FINAL_VERIFICATION_REPORT.txt'
    ]
    
    # التحديثات المطلوبة
    replacements = [
        (r'\bSAR\b', 'EGP'),  # تغيير SAR إلى EGP
        (r'ريال', 'جنيه'),     # تغيير ريال إلى جنيه
        (r'ألف ريال', 'ألف جنيه'),  # تغيير ألف ريال إلى ألف جنيه
        (r'الريال', 'الجنيه'),   # تغيير الريال إلى الجنيه
        (r'الريالات', 'الجنيهات'), # تغيير الريالات إلى الجنيهات
    ]
    
    updated_files = []
    
    for filename in files_to_update:
        file_path = filename
        
        if os.path.exists(file_path):
            try:
                # قراءة الملف
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                original_content = content
                
                # تطبيق التحديثات
                for old_pattern, new_text in replacements:
                    content = re.sub(old_pattern, new_text, content)
                
                # كتابة الملف إذا تم تغييره
                if content != original_content:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    updated_files.append(filename)
                    print(f"[OK] Updated: {filename}")
                else:
                    print(f"[--] No changes needed: {filename}")
                    
            except Exception as e:
                print(f"[ERROR] Error updating {filename}: {e}")
        else:
            print(f"- File not found: {filename}")
    
    print(f"\n=== Updated {len(updated_files)} files ===")
    for file in updated_files:
        print(f"[OK] {file}")
    
    return updated_files

if __name__ == '__main__':
    print("=== Currency Update: SAR to EGP ===")
    print("Updating SAR to EGP")
    print("Updating riyal to gineh")
    print("=" * 50)
    
    updated = update_currency_in_files()
    
    print("\n" + "=" * 50)
    print("Currency update completed!")
    print(f"Updated {len(updated)} files successfully")
