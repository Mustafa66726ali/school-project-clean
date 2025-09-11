#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app import db
from app.models.financial import Revenue, FinancialSummary, StudentFee, Expense
from app.models.worker_finance import SchoolBudget, BudgetLedger
from app.models.classroom import Classroom
from sqlalchemy import func, extract
from datetime import datetime, timedelta

accounting_bp = Blueprint('accounting', __name__, url_prefix='/accounting')

@accounting_bp.route('/')
@login_required
def dashboard():
    """لوحة تحكم المحاسبة الرئيسية"""
    try:
        # حساب الأرقام الأساسية بالجنيه
        _total_income = float(FinancialSummary.get_total_revenues() or 0.0)
        _total_expenses = float(FinancialSummary.get_total_expenses() or 0.0)
        _available_balance = float(FinancialSummary.get_available_balance() or 0.0)
        _added_salaries = float(FinancialSummary.get_total_added_salaries() or 0.0)
        _teacher_bonuses = float(FinancialSummary.get_teacher_bonuses() or 0.0)

        # نمرر كل القيم بالجنيه (لتعرض كـ "ألف جنيه" بدون منازل)
        total_income = _total_income
        total_expenses = _total_expenses
        available_balance = _available_balance
        added_salaries = _added_salaries
        teacher_bonuses = _teacher_bonuses
        
    except Exception as e:
        print(f"Error calculating financial data: {e}")
        # قيم افتراضية في حالة الخطأ
        total_income = 0.0
        total_expenses = 0.0
        available_balance = 0.0
        added_salaries = 0.0
        teacher_bonuses = 0.0
    
    return render_template('accounting/dashboard.html',
                         total_income=total_income,
                         total_expenses=total_expenses,
                         available_balance=available_balance,
                         added_salaries=added_salaries,
                         teacher_bonuses=teacher_bonuses)

@accounting_bp.route('/api/summary')
@login_required
def api_summary():
    """ملخص المحاسبة للوحة: أرقام حقيقية مباشرة"""
    try:
        # احسب بالجنيه
        total_income = float(FinancialSummary.get_total_revenues() or 0.0)
        total_expenses = float(FinancialSummary.get_total_expenses() or 0.0)
        added_salaries = float(FinancialSummary.get_total_added_salaries() or 0.0)
        teacher_bonuses = float(FinancialSummary.get_teacher_bonuses() or 0.0)
        available_balance = float(FinancialSummary.get_available_balance() or 0.0)

        # أعِد القيم مع الحقول بالجنيه (pounds) وللتوافق نُبقي الحقول القديمة بالألف جنيه
        return jsonify({
            'success': True,
            # الحقول بالجنيه
            'total_income_pounds': total_income,
            'total_expenses_pounds': total_expenses,
            'added_salaries_pounds': added_salaries,
            'teacher_bonuses_pounds': teacher_bonuses,
            'available_balance_pounds': available_balance,
            # الحقول القديمة بالألف جنيه (للتوافق مع الرسوم البيانية القديمة وغيرها)
            'total_income': total_income / 1000.0,
            'total_expenses': total_expenses / 1000.0,
            'teacher_salaries': added_salaries / 1000.0,
            'added_salaries': added_salaries / 1000.0,
            'teacher_bonuses': teacher_bonuses / 1000.0,
            'available_balance': available_balance / 1000.0
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@accounting_bp.route('/revenues')
@login_required
def revenues():
    """إدارة الإيرادات (رسوم الطلاب المدفوعة)"""
    try:
        # جلب جميع الفصول للفلترة
        classes = db.session.query(Classroom.id, Classroom.name).distinct().all()
        
        # جلب رسوم الطلاب المدفوعة مع بيانات الطلاب وحساب المتبقي
        from app.models.student import Student
        from sqlalchemy import func
        
        revenues_query = db.session.query(
            StudentFee.id,
            Student.id.label('student_id'),
            Student.name.label('student_name'),
            StudentFee.amount,
            StudentFee.payment_date,
            Classroom.name.label('classroom_name'),
            Classroom.fee.label('classroom_fee')
        ).join(Student, StudentFee.student_id == Student.id)\
         .join(Classroom, Student.classroom_id == Classroom.id)\
         .filter(StudentFee.is_paid == True)\
         .order_by(StudentFee.payment_date.desc()).all()
        
        # حساب المتبقي لكل إيراد
        revenues = []
        for revenue in revenues_query:
            # حساب إجمالي المدفوعات للطالب حتى تاريخ هذا الإيراد (شاملاً هذا الإيراد)
            total_paid = db.session.query(func.sum(StudentFee.amount)).filter(
                StudentFee.student_id == revenue.student_id,
                StudentFee.is_paid == True,
                StudentFee.payment_date <= revenue.payment_date
            ).scalar() or 0.0
            
            # حساب المتبقي = رسوم الفصل - إجمالي المدفوع حتى هذا التاريخ
            remaining_amount = max(0, revenue.classroom_fee - total_paid)
            
            # تحديد حالة السداد
            payment_status = 'مسدد' if remaining_amount == 0 else 'جزئي'
            payment_status_color = 'success' if remaining_amount == 0 else 'warning'
            
            revenues.append({
                'id': revenue.id,
                'student_id': revenue.student_id,
                'student_name': revenue.student_name,
                'amount': revenue.amount,
                'payment_date': revenue.payment_date,
                'classroom_name': revenue.classroom_name,
                'classroom_fee': revenue.classroom_fee,
                'remaining_amount': remaining_amount,
                'payment_status': payment_status,
                'payment_status_color': payment_status_color
            })
        
    except Exception as e:
        print(f"Error fetching data: {e}")
        classes = []
        revenues = []
    
    return render_template('accounting/revenues.html', 
                         classes=classes, 
                         revenues=revenues)

@accounting_bp.route('/api/revenues/weekly')
@login_required
def weekly_revenues_api():
    """إيرادات الأسبوع الحالي"""
    try:
        # حساب تواريخ الأسبوع
        today = datetime.now()
        week_start = today - timedelta(days=today.weekday())
        
        weekly_data = []
        for i in range(7):
            day = week_start + timedelta(days=i)
            day_revenues = db.session.query(func.sum(StudentFee.amount)).filter(
                StudentFee.is_paid == True,
                func.date(StudentFee.payment_date) == day.date()
            ).scalar() or 0
            weekly_data.append(float(day_revenues))
        
        return jsonify({
            'labels': ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'],
            'data': weekly_data
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/api/revenues/monthly')
@login_required
def monthly_revenues_api():
    """إيرادات شهور السنة"""
    try:
        current_year = datetime.now().year
        monthly_data = []
        
        for month in range(1, 13):
            month_revenues = db.session.query(func.sum(StudentFee.amount)).filter(
                StudentFee.is_paid == True,
                extract('year', StudentFee.payment_date) == current_year,
                extract('month', StudentFee.payment_date) == month
            ).scalar() or 0
            monthly_data.append(float(month_revenues))
        
        return jsonify({
            'labels': ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'],
            'data': monthly_data
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/api/revenues/by-classroom')
@login_required
def classroom_revenues_api():
    """إيرادات حسب الفصل"""
    try:
        from app.models.student import Student
        # جلب جميع الفصول مع إيراداتها (حتى لو كانت صفر)
        classroom_data = db.session.query(
            Classroom.name,
            func.coalesce(func.sum(StudentFee.amount), 0).label('total')
        ).outerjoin(Student, Classroom.id == Student.classroom_id)\
         .outerjoin(StudentFee, db.and_(Student.id == StudentFee.student_id, StudentFee.is_paid == True))\
         .group_by(Classroom.id, Classroom.name)\
         .order_by(Classroom.name).all()
        
        labels = [item[0] for item in classroom_data]
        data = [float(item[1]) for item in classroom_data]
        
        return jsonify({
            'labels': labels,
            'data': data
        })
    except Exception as e:
        print(f"Error in classroom_revenues_api: {e}")
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/expenses')
@login_required
def expenses():
    """إدارة المصروفات"""
    try:
        # أنواع المصروفات
        expense_types = [
            'وجبات', 'قرطاسية', 'فعاليات', 'تشغيلية', 'زكاة', 
            'ضرائب', 'صيانة', 'تبرعات', 'جوائز'
        ]
        
        # جلب المصروفات من قاعدة البيانات
        expenses_query = db.session.query(Expense).order_by(Expense.expense_date.desc()).all()
        
        expenses = []
        for expense in expenses_query:
            expenses.append({
                'id': expense.id,
                'name': expense.name,
                'category': expense.category,
                'amount': expense.amount,
                'recipient_name': expense.recipient_name,
                'reason': expense.reason,
                'notes': expense.notes,
                'expense_date': expense.expense_date,
                'created_at': expense.created_at
            })
        
    except Exception as e:
        print(f"Error fetching expenses data: {e}")
        expense_types = [
            'رواتب', 'قرطاسية', 'فعاليات', 'تشغيلية', 'زكاة', 
            'ضرائب', 'صيانة', 'تبرعات', 'جوائز'
        ]
        expenses = []
    
    return render_template('accounting/expenses.html', 
                         expense_types=expense_types, 
                         expenses=expenses)

@accounting_bp.route('/api/expenses/weekly')
@login_required
def weekly_expenses_api():
    """مصروفات الأسبوع الحالي"""
    try:
        # حساب تواريخ الأسبوع الحالي
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        # جلب المصروفات لكل يوم في الأسبوع
        weekly_data = []
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            day_expenses = db.session.query(func.sum(Expense.amount)).filter(
                func.date(Expense.expense_date) == day.date()
            ).scalar() or 0.0
            weekly_data.append(float(day_expenses))
        
        # عرض البيانات الحقيقية فقط (حتى لو كانت صفر)
        
        return jsonify({
            'labels': ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'],
            'data': weekly_data
        })
    except Exception as e:
        print(f"Error in weekly_expenses_api: {e}")
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/api/expenses/monthly')
@login_required
def monthly_expenses_api():
    """مصروفات الشهور"""
    try:
        # جلب المصروفات لكل شهر في العام الحالي
        current_year = datetime.now().year
        monthly_data = []
        
        for month in range(1, 13):
            month_expenses = db.session.query(func.sum(Expense.amount)).filter(
                extract('year', Expense.expense_date) == current_year,
                extract('month', Expense.expense_date) == month
            ).scalar() or 0.0
            monthly_data.append(float(month_expenses))
        
        # عرض البيانات الحقيقية فقط (حتى لو كانت صفر)
        
        return jsonify({
            'labels': ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'],
            'data': monthly_data
        })
    except Exception as e:
        print(f"Error in monthly_expenses_api: {e}")
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/api/expenses/by-type')
@login_required
def expenses_by_type_api():
    """مصروفات حسب النوع"""
    try:
        # جلب المصروفات حسب النوع من قاعدة البيانات
        expense_data = db.session.query(
            Expense.category,
            func.sum(Expense.amount).label('total')
        ).group_by(Expense.category).all()
        
        # عرض البيانات الحقيقية فقط
        if expense_data:
            expense_types = [item[0] for item in expense_data]
            type_data = [float(item[1]) for item in expense_data]
        else:
            # إذا لم توجد بيانات، عرض قوائم فارغة
            expense_types = []
            type_data = []
        
        return jsonify({
            'labels': expense_types,
            'data': type_data
        })
    except Exception as e:
        print(f"Error in expenses_by_type_api: {e}")
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/add-expense')
@login_required
def add_expense():
    """صفحة إضافة مصروف جديد"""
    return render_template('accounting/add_expense.html')

@accounting_bp.route('/api/expenses/add', methods=['POST'])
@login_required
def add_expense_api():
    """حفظ مصروف جديد"""
    try:
        data = request.get_json()
        
        # التحقق من وجود البيانات المطلوبة
        required_fields = ['name', 'type', 'amount', 'recipient', 'reason']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'message': f'حقل {field} مطلوب'
                }), 400
        
        # التحقق من صحة المبلغ
        try:
            amount = float(data['amount'])
            if amount <= 0:
                return jsonify({
                    'success': False,
                    'message': 'يجب أن يكون المبلغ أكبر من الصفر'
                }), 400
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'message': 'مبلغ غير صحيح'
            }), 400
        
        # إنشاء مصروف جديد
        new_expense = Expense(
            name=data['name'].strip(),
            category=data['type'].strip(),
            amount=amount,
            recipient_name=data['recipient'].strip(),
            reason=data['reason'].strip(),
            notes=data.get('notes', '').strip(),
            description=f"{data['name']} - {data['reason']}",  # للتوافق مع النظام القديم
            created_by=current_user.id,
            expense_date=datetime.utcnow()
        )
        
        # حفظ في قاعدة البيانات + خصم من الميزانية وتسجيل قيد
        db.session.add(new_expense)
        db.session.flush()  # للحصول على ID المصروف
        budget = SchoolBudget.get_single()
        budget.available_amount = (budget.available_amount or 0) - amount
        db.session.add(BudgetLedger(ref_type='expense', ref_id=new_expense.id, amount=-amount, note=f"Expense: {new_expense.name}"))
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'تم حفظ المصروف بنجاح',
            'expense_id': new_expense.id
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error adding expense: {e}")
        return jsonify({
            'success': False,
            'message': 'حدث خطأ أثناء حفظ المصروف'
        }), 500

@accounting_bp.route('/api/expenses/delete/<int:expense_id>', methods=['DELETE'])
@login_required
def delete_expense_api(expense_id):
    """حذف مصروف"""
    try:
        # البحث عن المصروف
        expense = Expense.query.get_or_404(expense_id)
        # إعادة المبلغ إلى الميزانية وعمل قيد عكسي ثم حذف
        budget = SchoolBudget.get_single()
        budget.available_amount = (budget.available_amount or 0) + float(expense.amount or 0)
        db.session.add(BudgetLedger(ref_type='expense_reversal', ref_id=expense.id, amount=float(expense.amount or 0), note=f"Reversal: {expense.name}"))
        db.session.delete(expense)
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'تم حذف المصروف بنجاح'
        })
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting expense: {e}")
        return jsonify({
            'success': False,
            'message': 'حدث خطأ أثناء حذف المصروف'
        }), 500

@accounting_bp.route('/api/expenses/<int:expense_id>', methods=['GET'])
@login_required
def get_expense_api(expense_id):
    """إرجاع بيانات مصروف واحد بصيغة JSON"""
    try:
        expense = Expense.query.get(expense_id)
        if not expense:
            return jsonify({'success': False, 'message': 'لم يتم العثور على المصروف'}), 404
        return jsonify({
            'success': True,
            'expense': {
                'id': expense.id,
                'name': expense.name,
                'type': expense.category,
                'amount': expense.amount,
                'recipient': expense.recipient_name,
                'reason': expense.reason,
                'notes': expense.notes,
                'date': expense.expense_date.strftime('%Y-%m-%d') if expense.expense_date else None
            }
        })
    except Exception as e:
        print(f"Error fetching expense: {e}")
        return jsonify({'success': False, 'message': 'حدث خطأ أثناء جلب بيانات المصروف'}), 500

    """إرجاع بيانات مصروف واحد بصيغة JSON"""
    try:
        expense = Expense.query.get(expense_id)
        if not expense:
            return jsonify({'success': False, 'message': 'لم يتم العثور على المصروف'}), 404
        return jsonify({
            'success': True,
            'expense': {
                'id': expense.id,
                'name': expense.name,
                'type': expense.category,
                'amount': expense.amount,
                'recipient': expense.recipient_name,
                'reason': expense.reason,
                'notes': expense.notes,
                'date': expense.expense_date.strftime('%Y-%m-%d') if expense.expense_date else None
            }
        })
    except Exception as e:
        print(f"Error fetching expense: {e}")
        return jsonify({'success': False, 'message': 'حدث خطأ أثناء جلب بيانات المصروف'}), 500

    """حذف مصروف"""
    try:
        # البحث عن المصروف
        expense = Expense.query.get_or_404(expense_id)
        
        # حذف المصروف
        db.session.delete(expense)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'تم حذف المصروف بنجاح'
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting expense: {e}")
        return jsonify({
            'success': False,
            'message': 'حدث خطأ أثناء حذف المصروف'
        }), 500

@accounting_bp.route('/edit-expense/<int:expense_id>')
@login_required
def edit_expense(expense_id):
    """صفحة تعديل مصروف"""
    try:
        # البحث عن المصروف
        expense = Expense.query.get_or_404(expense_id)
        
        # أنواع المصروفات
        expense_types = [
            'وجبات', 'قرطاسية', 'فعاليات', 'تشغيلية', 'زكاة', 
            'ضرائب', 'صيانة', 'تبرعات', 'جوائز'
        ]
        
        return render_template('accounting/edit_expense.html', 
                             expense=expense, 
                             expense_types=expense_types)
        
    except Exception as e:
        print(f"Error loading expense for edit: {e}")
        flash('حدث خطأ أثناء تحميل بيانات المصروف', 'error')
        return redirect(url_for('accounting.expenses'))

@accounting_bp.route('/api/expenses/update/<int:expense_id>', methods=['PUT'])
@login_required
def update_expense_api(expense_id):
    """تحديث مصروف"""
    try:
        # البحث عن المصروف
        expense = Expense.query.get_or_404(expense_id)
        
        data = request.get_json()
        
        # التحقق من وجود البيانات المطلوبة
        required_fields = ['name', 'type', 'amount', 'recipient', 'reason']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'message': f'حقل {field} مطلوب'
                }), 400
        
        # التحقق من صحة المبلغ
        try:
            amount = float(data['amount'])
            if amount <= 0:
                return jsonify({
                    'success': False,
                    'message': 'يجب أن يكون المبلغ أكبر من الصفر'
                }), 400
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'message': 'مبلغ غير صحيح'
            }), 400
        
        # احسب فرق المبلغ لتعديل الميزانية
        old_amount = float(expense.amount or 0.0)
        
        # تحديث بيانات المصروف
        expense.name = data['name'].strip()
        expense.category = data['type'].strip()
        expense.amount = amount
        expense.recipient_name = data['recipient'].strip()
        expense.reason = data['reason'].strip()
        expense.notes = data.get('notes', '').strip()
        expense.description = f"{data['name']} - {data['reason']}"
        
        # تعديل الميزانية حسب الفارق وتسجيل قيد
        delta = float(amount) - old_amount
        if abs(delta) > 1e-9:
            budget = SchoolBudget.get_single()
            budget.available_amount = (budget.available_amount or 0) - delta
            note = 'Expense edit increase' if delta > 0 else 'Expense edit decrease'
            db.session.add(BudgetLedger(ref_type='expense_edit', ref_id=expense.id, amount=-delta, note=note))
        
        # حفظ في قاعدة البيانات
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'تم تحديث المصروف بنجاح'
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error updating expense: {e}")
        return jsonify({
            'success': False,
            'message': 'حدث خطأ أثناء تحديث المصروف'
        }), 500

@accounting_bp.route('/api/dashboard/expenses-weekly')
@login_required
def dashboard_expenses_weekly_api():
    """مصروفات الأسبوع للوحة الرئيسية"""
    try:
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        weekly_data = []
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            day_expenses = db.session.query(func.sum(Expense.amount)).filter(
                func.date(Expense.expense_date) == day.date()
            ).scalar() or 0.0
            weekly_data.append(float(day_expenses))
        
        return jsonify({
            'labels': ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'],
            'data': weekly_data
        })
    except Exception as e:
        print(f"Error in dashboard_expenses_weekly_api: {e}")
        return jsonify({'error': str(e)}), 500

@accounting_bp.route('/api/dashboard/revenues-weekly')
@login_required
def dashboard_revenues_weekly_api():
    """إيرادات الأسبوع للوحة الرئيسية"""
    try:
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        weekly_data = []
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            # حساب إيرادات اليوم (رسوم الطلاب المدفوعة فقط)
            day_student_fees = db.session.query(func.sum(StudentFee.amount)).filter(
                func.date(StudentFee.payment_date) == day.date(),
                StudentFee.payment_date.isnot(None),
                StudentFee.is_paid == True
            ).scalar() or 0.0
            
            # تم إزالة نموذج Revenue - استخدام رسوم الطلاب فقط
            day_other_revenues = 0.0
            
            total_day_revenue = float(day_student_fees) + float(day_other_revenues)
            weekly_data.append(total_day_revenue)
        
        return jsonify({
            'labels': ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'],
            'data': weekly_data
        })
    except Exception as e:
        print(f"Error in dashboard_revenues_weekly_api: {e}")
        return jsonify({'error': str(e)}), 500

 
