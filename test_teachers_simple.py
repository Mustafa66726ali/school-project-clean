import webbrowser

# فتح صفحة المدرسين في المتصفح
url = "http://127.0.0.1:5000/teachers"
webbrowser.open(url)
print(f"Opening: {url}")
print("Please login with admin/admin123 and check the teachers page")
