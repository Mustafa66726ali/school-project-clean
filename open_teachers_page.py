import webbrowser
import subprocess
import sys
import os
from time import sleep

def open_teachers_page():
    """فتح صفحة المدرسين في المتصفح"""
    
    print("Starting Flask server...")
    
    # تشغيل الخادم
    try:
        # تشغيل run.py
        process = subprocess.Popen([sys.executable, "run.py"], 
                                 cwd=os.path.dirname(os.path.abspath(__file__)))
        
        # انتظار تشغيل الخادم
        sleep(5)
        
        # فتح صفحة المدرسين
        teachers_url = "http://localhost:5000/teachers"
        print(f"Opening teachers page: {teachers_url}")
        webbrowser.open(teachers_url)
        
        print("Teachers page opened in browser")
        print("Test the following features:")
        print("- Teacher name search")
        print("- Filter by class")
        print("- Filter by academic degree")
        print("- Filter by contract type")
        print("- Teachers distribution chart")
        print("- View, edit, delete buttons")
        print("- Responsive design")
        
        input("\nPress Enter to stop server...")
        process.terminate()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    open_teachers_page()
