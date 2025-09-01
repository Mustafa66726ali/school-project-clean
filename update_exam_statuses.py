#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
سكريبت تحديث حالات الامتحانات
يمكن تشغيله بشكل مستقل أو جدولته كمهمة دورية
"""

import sys
import os
from datetime import datetime

# إعداد الترميز لحل مشاكل العربية
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    # للإصدارات الأقدم من Python
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer)

# إضافة مسار المشروع إلى sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.utils.exam_status_updater import update_with_app_context, get_summary_with_app_context

def main():
    """
    الدالة الرئيسية لتحديث حالات الامتحانات
    """
    print("=" * 50)
    print("تحديث حالات الامتحانات")
    print(f"التاريخ والوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)
    
    try:
        # تحديث حالات الامتحانات
        print("جاري تحديث حالات الامتحانات...")
        updated_count = update_with_app_context()
        
        if updated_count > 0:
            print(f"✅ تم تحديث {updated_count} امتحان بنجاح")
        else:
            print("ℹ️  لا توجد امتحانات تحتاج تحديث")
        
        # عرض ملخص الحالة الحالية
        print("\n" + "-" * 30)
        print("ملخص حالات الامتحانات:")
        print("-" * 30)
        
        summary = get_summary_with_app_context()
        
        if 'error' in summary:
            print(f"❌ خطأ في الحصول على الملخص: {summary['error']}")
        else:
            print(f"📊 إجمالي الامتحانات: {summary.get('total_exams', 0)}")
            print(f"📅 امتحانات هذا الأسبوع: {summary.get('upcoming_this_week', 0)}")
            
            print("\n📈 توزيع الحالات:")
            status_dist = summary.get('status_distribution', {})
            for status, count in status_dist.items():
                print(f"   {status}: {count}")
            
            print(f"\n🕐 آخر تحديث: {summary.get('last_updated', 'غير محدد')}")
        
        print("\n" + "=" * 50)
        print("انتهى التحديث بنجاح ✅")
        
    except Exception as e:
        print(f"❌ خطأ في تحديث حالات الامتحانات: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
