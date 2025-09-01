from app import create_app

app = create_app()

if __name__ == '__main__':
    # مهم لـ SSE: تشغيل عملية واحدة بدون reloader لتجنّب مضاعفة العمليات
    app.run(debug=True, use_reloader=False, threaded=True)



