@echo off
chcp 65001 >nul
title مدير نظام الامتحانات

:MENU
cls
echo ========================================
echo       مدير نظام الامتحانات
echo ========================================
echo.
echo 1. لوحة التحكم الشاملة
echo 2. تحديث حالات الامتحانات
echo 3. عرض حالة النظام
echo 4. عرض الإشعارات
echo 5. تصدير التقويم (JSON)
echo 6. تصدير التقويم (CSV)
echo 7. تصدير التقويم (iCal)
echo 8. المساعدة
echo 9. الخروج
echo.
set /p choice="اختر رقم العملية (1-9): "

cd /d "%~dp0"

if "%choice%"=="1" goto DASHBOARD
if "%choice%"=="2" goto UPDATE
if "%choice%"=="3" goto STATUS
if "%choice%"=="4" goto NOTIFICATIONS
if "%choice%"=="5" goto EXPORT_JSON
if "%choice%"=="6" goto EXPORT_CSV
if "%choice%"=="7" goto EXPORT_ICAL
if "%choice%"=="8" goto HELP
if "%choice%"=="9" goto EXIT

echo خيار غير صحيح!
pause
goto MENU

:DASHBOARD
echo ========================================
echo       لوحة التحكم الشاملة
echo ========================================
python exam_manager.py dashboard
echo.
pause
goto MENU

:UPDATE
echo ========================================
echo       تحديث حالات الامتحانات
echo ========================================
python exam_manager.py update
echo.
pause
goto MENU

:STATUS
echo ========================================
echo         حالة النظام
echo ========================================
python exam_manager.py status
echo.
pause
goto MENU

:NOTIFICATIONS
echo ========================================
echo          الإشعارات
echo ========================================
python exam_manager.py notifications
echo.
pause
goto MENU

:EXPORT_JSON
echo ========================================
echo       تصدير التقويم (JSON)
echo ========================================
python exam_manager.py export --format json
echo.
pause
goto MENU

:EXPORT_CSV
echo ========================================
echo       تصدير التقويم (CSV)
echo ========================================
python exam_manager.py export --format csv
echo.
pause
goto MENU

:EXPORT_ICAL
echo ========================================
echo       تصدير التقويم (iCal)
echo ========================================
python exam_manager.py export --format ical
echo.
pause
goto MENU

:HELP
echo ========================================
echo          المساعدة
echo ========================================
python exam_manager.py help
echo.
pause
goto MENU

:EXIT
echo شكراً لاستخدام مدير نظام الامتحانات!
pause
