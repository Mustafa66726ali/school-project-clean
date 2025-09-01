from flask import Blueprint, render_template, abort
from app.models.financial import Receipt
from app import db

receipt_bp = Blueprint('receipt', __name__)

@receipt_bp.route('/receipt/<int:receipt_id>/popup')
def show_receipt_popup(receipt_id):
    receipt = Receipt.query.get(receipt_id)
    if not receipt:
        abort(404)
    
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
        remaining_amount=remaining_amount
    )

@receipt_bp.route('/receipt/<int:receipt_id>/open')
def show_receipt_popup_opener(receipt_id):
    return render_template('receipts/receipt_popup_opener.html', receipt_id=receipt_id)
