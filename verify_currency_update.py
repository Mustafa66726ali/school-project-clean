#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re

def verify_currency_update():
    """التحقق من أن جميع المراجع للعملة تم تحديثها إلى الجنيه المصري"""
    
    # الملفات المراد فحصها
    files_to_check = [
        'app/templates/accounting/dashboard.html',
        'app/templates/accounting/expenses.html', 
        'app/templates/accounting/revenues.html',
        'app/templates/accounting/students_paid_fees.html',
        'app/templates/admin/student_edit.html',
        'app/templates/accounting/add_expense.html',
        'app/templates/accounting/edit_expense.html'
    ]
    
    # البحث عن المراجع القديمة
    old_currency_patterns = [
        r'\bريال\b',
        r'\bSAR\b', 
        r'ألف ريال',
        r'الريال',
        r'الريالات'
    ]
    
    # البحث عن المراجع الجديدة
    new_currency_patterns = [
        r'\bجنيه\b',
        r'\bEGP\b',
        r'ألف جنيه', 
        r'الجنيه',
        r'الجنيهات'
    ]
    
    print("=== Currency Update Verification ===")
    print("Checking for old currency references...")
    print("=" * 50)
    
    old_refs_found = 0
    new_refs_found = 0
    
    for file_path in files_to_check:
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                print(f"\nFile: {file_path}")
                print("-" * 30)
                
                # فحص المراجع القديمة
                old_found = False
                for pattern in old_currency_patterns:
                    matches = re.findall(pattern, content)
                    if matches:
                        old_found = True
                        old_refs_found += len(matches)
                        print(f"  [WARNING] Found old currency: {pattern} ({len(matches)} times)")
                
                # فحص المراجع الجديدة
                new_found = False
                for pattern in new_currency_patterns:
                    matches = re.findall(pattern, content)
                    if matches:
                        new_found = True
                        new_refs_found += len(matches)
                        print(f"  [OK] Found new currency: {pattern} ({len(matches)} times)")
                
                if not old_found and not new_found:
                    print("  [INFO] No currency references found")
                elif not old_found:
                    print("  [OK] All currency references updated")
                    
            except Exception as e:
                print(f"  [ERROR] Could not read file: {e}")
        else:
            print(f"\nFile: {file_path}")
            print("  [WARNING] File not found")
    
    print("\n" + "=" * 50)
    print("VERIFICATION SUMMARY:")
    print("=" * 50)
    
    if old_refs_found == 0:
        print("[SUCCESS] No old currency references found!")
        print(f"[SUCCESS] Found {new_refs_found} new currency references")
        print("[SUCCESS] Currency update completed successfully!")
        return True
    else:
        print(f"[WARNING] Found {old_refs_found} old currency references")
        print(f"[INFO] Found {new_refs_found} new currency references") 
        print("[WARNING] Currency update may be incomplete")
        return False

if __name__ == '__main__':
    success = verify_currency_update()
    exit(0 if success else 1)
