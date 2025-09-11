from flask import Blueprint, render_template, abort, url_for, request, Response
from app.models.financial import Receipt
from app import db

receipt_bp = Blueprint('receipt', __name__)

@receipt_bp.route('/receipt/<int:receipt_id>/popup')
def show_receipt_popup(receipt_id):
    receipt = Receipt.query.get(receipt_id)
    if not receipt:
        abort(404)
    # رقم ولي الأمر من الطالب (إن توفر)
    guardian_phone = None
    try:
        student = receipt.student  # علاقة مُعرفة في نموذج Receipt
        guardian_phone = getattr(student, 'guardian_phone', None)
    except Exception:
        guardian_phone = None
    # تحضير رقم واتساب بصيغة أرقام فقط
    wa_number = None
    if guardian_phone:
        import re
        wa_number = re.sub(r'\D+', '', guardian_phone)
    # رابط معاينة الإيصال (HTML) للمشاركة والطباعة
    receipt_link = url_for('receipt.show_receipt_popup', receipt_id=receipt_id, _external=True)
    # بيانات حالة السداد
    total_paid_val = receipt.total_paid or 0
    total_fees_val = receipt.total_fees or 0
    remaining_val = receipt.remaining_amount or 0
    pay_status = 'مسدد بالكامل' if remaining_val == 0 else 'غير مسدد'
    # رسالة واتساب جاهزة (تفاصيل كاملة + رابط المعاينة)
    wa_message = (
        f"إشعار دفع رسوم\n"
        f"المدرسة: {receipt.school_name}\n"
        f"اسم الطالب: {receipt.student_name}\n"
        f"الفصل: {receipt.classroom_name}\n"
        f"المبلغ المدفوع الآن: {receipt.amount} جنيه\n"
        f"إجمالي المدفوع حتى الآن: {total_paid_val} جنيه\n"
        f"إجمالي الرسوم: {total_fees_val} جنيه\n"
        f"المتبقي: {remaining_val} جنيه\n"
        f"حالة السداد: {pay_status}\n"
        f"تاريخ الدفع: {receipt.payment_date.strftime('%Y-%m-%d')}\n"
        f"رقم الإيصال: {receipt.receipt_number}\n\n"
        f"رابط معاينة الإيصال والطباعة: {receipt_link}"
    )

    # استخدام البيانات المحفوظة في الإيصال
    total_paid = receipt.total_paid or 0
    total_fees = receipt.total_fees or 0
    remaining_amount = receipt.remaining_amount or 0
    
    return render_template('receipts/receipt_printable.html',
        school_name=receipt.school_name,
        student_name=receipt.student_name,
        classroom_name=receipt.classroom_name,
        amount=receipt.amount,
        total_paid=total_paid,
        receipt_number=receipt.receipt_number,
        payment_date=receipt.payment_date,
        signature=receipt.signature,
        total_fees=total_fees,
        remaining_amount=remaining_amount,
        wa_number=wa_number,
        wa_message=wa_message,
        receipt_id=receipt_id
    )

@receipt_bp.route('/receipt/<int:receipt_id>/pdf')
def receipt_pdf(receipt_id):
    """توليد ملف PDF للإيصال إن أمكن باستخدام wkhtmltopdf/pdfkit، وإلا يرجع HTML مع رسالة توضيحية."""
    receipt = Receipt.query.get(receipt_id)
    if not receipt:
        abort(404)
    # أولاً، حضّر HTML عبر نفس القالب
    html = render_template(
        'receipts/receipt_printable.html',
        school_name=receipt.school_name,
        student_name=receipt.student_name,
        classroom_name=receipt.classroom_name,
        amount=receipt.amount,
        total_paid=receipt.total_paid or 0,
        receipt_number=receipt.receipt_number,
        payment_date=receipt.payment_date,
        signature=receipt.signature,
        total_fees=receipt.total_fees or 0,
        remaining_amount=receipt.remaining_amount or 0,
        wa_number=None,
        wa_message=None
    )
    # حاول استخدام pdfkit + wkhtmltopdf إذا متاح
    pdf_bytes = None
    try:
        import os
        import shutil
        import pdfkit
        # مسارات محتملة لـ wkhtmltopdf على ويندوز + نسخة محلية
        env_path = os.environ.get('WKHTMLTOPDF_PATH')
        here = os.path.abspath(os.path.dirname(__file__))
        project_root = os.path.abspath(os.path.join(here, os.pardir, os.pardir))
        local_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'bin', 'wkhtmltopdf.exe')
        local_wkhtmltox_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'wkhtmltox', 'bin', 'wkhtmltopdf.exe')
        candidates = [
            env_path,
            shutil.which('wkhtmltopdf'),
            local_bin,
            local_wkhtmltox_bin,
            r"C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
            r"C:\\Program Files (x86)\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
        ]
        wkhtml_path = next((p for p in candidates if p and os.path.exists(p)), None)
        config = pdfkit.configuration(wkhtmltopdf=wkhtml_path) if wkhtml_path else None
        options = {
            'encoding': 'UTF-8',
            'dpi': 96,
            'page-size': 'A4',
            'margin-top': '6mm',
            'margin-right': '6mm',
            'margin-bottom': '6mm',
            'margin-left': '6mm',
            'print-media-type': None,
        }
        pdf_bytes = pdfkit.from_string(html, False, options=options, configuration=config)
    except Exception:
        pdf_bytes = None

    if pdf_bytes:
        filename = f"receipt_{receipt.receipt_number}.pdf"
        return Response(pdf_bytes, mimetype='application/pdf', headers={
            'Content-Disposition': f'inline; filename="{filename}"'
        })
    # فشل التوليد: أعد HTML مع تنبيه صغير
    fallback = (
        "<div style='padding:10px; background:#fff3cd; color:#8a6d3b; border:1px solid #faebcc; border-radius:8px; margin:10px;'>"
        "تعذّر توليد ملف PDF تلقائيًا على هذا الخادم. يمكنك طباعة الإيصال ثم حفظه كملف PDF من المتصفح."
        "</div>"
    )
    return fallback + html

@receipt_bp.route('/receipt/<int:receipt_id>/open')
def show_receipt_popup_opener(receipt_id):
    return render_template('receipts/receipt_popup_opener.html', receipt_id=receipt_id)

@receipt_bp.route('/api/student/<int:student_id>/latest-receipt')
def api_latest_receipt(student_id: int):
    """إرجاع أحدث إيصال لطالب وروابط المشاركة ورابط واتساب جاهز."""
    try:
        r = Receipt.query.filter_by(student_id=student_id).order_by(Receipt.payment_date.desc(), Receipt.id.desc()).first()
        if not r:
            return { 'success': False, 'error': 'no_receipt' }, 404
        # رقم ولي الأمر
        wa_number = None
        try:
            student = r.student
            gp = getattr(student, 'guardian_phone', None)
            if gp:
                import re
                wa_number = re.sub(r'\D+', '', gp)
        except Exception:
            wa_number = None
        receipt_link = url_for('receipt.show_receipt_popup', receipt_id=r.id, _external=True)
        total_paid_val = r.total_paid or 0
        total_fees_val = r.total_fees or 0
        remaining_val = r.remaining_amount or 0
        pay_status = 'مسدد بالكامل' if remaining_val == 0 else 'غير مسدد'
        wa_message = (
            f"إشعار دفع رسوم\n"
            f"المدرسة: {r.school_name}\n"
            f"اسم الطالب: {r.student_name}\n"
            f"الفصل: {r.classroom_name}\n"
            f"المبلغ المدفوع الآن: {r.amount} جنيه\n"
            f"إجمالي المدفوع حتى الآن: {total_paid_val} جنيه\n"
            f"إجمالي الرسوم: {total_fees_val} جنيه\n"
            f"المتبقي: {remaining_val} جنيه\n"
            f"حالة السداد: {pay_status}\n"
            f"تاريخ الدفع: {r.payment_date.strftime('%Y-%m-%d')}\n"
            f"رقم الإيصال: {r.receipt_number}\n\n"
            f"رابط معاينة الإيصال والطباعة: {receipt_link}"
        )
        wa_url = f"https://wa.me/{wa_number}?text=" + request.args.get('encode', '1') and ''
        # ابنِ URL مكتمل بأمان
        try:
            from urllib.parse import quote
            wa_url = f"https://wa.me/{wa_number}?text=" + quote(wa_message)
        except Exception:
            wa_url = None
        return {
            'success': True,
            'receipt_id': r.id,
            'receipt_number': r.receipt_number,
            'student_name': r.student_name,
            'amount': r.amount,
            'payment_date': (r.payment_date.strftime('%Y-%m-%d') if r.payment_date else None),
            'receipt_link': receipt_link,
            'receipt_pdf_link': receipt_pdf_link,
            'wa_number': wa_number,
            'wa_message': wa_message,
            'wa_url': wa_url,
        }
    except Exception as e:
        return { 'success': False, 'error': str(e) }, 500

@receipt_bp.route('/api/receipt/<int:receipt_id>/send_whatsapp', methods=['POST'])
def api_send_receipt_whatsapp(receipt_id: int):
    """توليد PDF وإرساله عبر WhatsApp Cloud API إلى رقم ولي الأمر. يتطلب ضبط مفاتيح واتساب."""
    r = Receipt.query.get(receipt_id)
    if not r:
        return { 'success': False, 'error': 'not_found' }, 404
    # احصل على رقم ولي الأمر بصيغة أرقام فقط
    try:
        student = r.student
        gp = getattr(student, 'guardian_phone', None)
        import re
        to_number = re.sub(r'\D+', '', gp or '') or None
    except Exception:
        to_number = None
    if not to_number:
        return { 'success': False, 'error': 'no_guardian_phone' }, 400
    # حضّر HTML من نفس القالب
    html = render_template(
        'receipts/receipt_printable.html',
        school_name=r.school_name,
        student_name=r.student_name,
        classroom_name=r.classroom_name,
        amount=r.amount,
        total_paid=r.total_paid or 0,
        receipt_number=r.receipt_number,
        payment_date=r.payment_date,
        signature=r.signature,
        total_fees=r.total_fees or 0,
        remaining_amount=r.remaining_amount or 0,
        wa_number=None,
        wa_message=None,
        receipt_id=receipt_id
    )
    # حول HTML إلى PDF (نفس منطق /pdf أعلاه)
    pdf_bytes = None
    try:
        import os, shutil, pdfkit
        env_path = os.environ.get('WKHTMLTOPDF_PATH')
        here = os.path.abspath(os.path.dirname(__file__))
        project_root = os.path.abspath(os.path.join(here, os.pardir, os.pardir))
        local_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'bin', 'wkhtmltopdf.exe')
        local_wkhtmltox_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'wkhtmltox', 'bin', 'wkhtmltopdf.exe')
        candidates = [
            env_path,
            shutil.which('wkhtmltopdf'),
            local_bin,
            local_wkhtmltox_bin,
            r"C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
            r"C:\\Program Files (x86)\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
        ]
        wkhtml_path = next((p for p in candidates if p and os.path.exists(p)), None)
        config = pdfkit.configuration(wkhtmltopdf=wkhtml_path) if wkhtml_path else None
        options = {
            'encoding': 'UTF-8',
            'dpi': 96,
            'page-size': 'A4',
            'margin-top': '6mm',
            'margin-right': '6mm',
            'margin-bottom': '6mm',
            'margin-left': '6mm',
            'print-media-type': None,
        }
        pdf_bytes = pdfkit.from_string(html, False, options=options, configuration=config)
    except Exception:
        pdf_bytes = None
    if not pdf_bytes:
        return { 'success': False, 'error': 'pdf_generation_failed' }, 500
    # ارفع PDF ثم أرسله عبر Cloud API
    try:
        from app.services.whatsapp_bot_service import upload_media, send_document
        filename = f"receipt_{r.receipt_number}_{r.student_name}.pdf"
        # قد تحتوي الأسماء العربية، Cloud API يقبل filename نصي
        media_id = upload_media(pdf_bytes, filename, 'application/pdf')
        if not media_id:
            return { 'success': False, 'error': 'upload_failed' }, 502
        caption = (
            f"إيصال دفع رسوم الطالب \"{r.student_name}\"\n"
            f"المبلغ: {r.amount} جنيه\n"
            f"تاريخ الدفع: {r.payment_date.strftime('%Y-%m-%d')}\n"
            f"رقم الإيصال: {r.receipt_number}"
        )
        ok = send_document(to_number, media_id, caption=caption, filename=filename)
        if not ok:
            return { 'success': False, 'error': 'send_failed' }, 502
        return { 'success': True }
    except Exception as e:
        return { 'success': False, 'error': str(e) }, 500
