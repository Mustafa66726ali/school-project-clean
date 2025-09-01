@echo off
chcp 65001 >nul
echo ========================================
echo       تحديث حالات الامتحانات
echo ========================================
echo.

cd /d "%~dp0"
python update_exam_statuses.py

echo.
echo اضغط أي مفتاح للإغلاق...
pause >nul
