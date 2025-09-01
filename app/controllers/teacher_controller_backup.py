from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.models.teacher import Teacher
from app.models.user import User
from app.models.salary_payment import SalaryPayment
from app.models.teacher_bonus import TeacherBonus
from app.models.teacher_advance import TeacherAdvance
from app import db
from datetime import datetime

teacher_bp = Blueprint('teacher', __name__, url_prefix='/teachers')

# قيم افتراضية للدرجة العلمية ونوع العقد
ACADEMIC_DEGREES = [
    'الثانية عشرة', 'الحادية عشرة', 'العاشرة', 'التاسعة', 'الثامنة',
    'السابعة', 'السادسة', 'الخامسة', 'الرابعة', 'الثالثة', 'الثانية', 'الأولى'
]

CONTRACT_TYPES = ['عام', 'عامين', 'ثلاثة أعوام', 'مفتوح']

@teacher_bp.route('')
@login_required
def index():
    # تحقق من صلاحيات المدير
    if current_user.role != 'admin':
        flash('غير مصرح لك بالوصول إلى هذه الصفحة', 'danger')
        return redirect(url_for('auth.login'))
    
    # معالجة البحث والتصفية
    search_query = request.args.get('search', '')
    degree_filter = request.args.get('degree', '')
    contract_filter = request.args.get('contract', '')
    
    # بناء الاستعلام
    query = Teacher.query
    
    if search_query:
        query = query.filter(
            (Teacher.full_name.ilike(f'%{search_query}%')) | 
            (Teacher.teacher_number.ilike(f'%{search_query}%'))
        )
    
    if degree_filter:
        query = query.filter_by(academic_degree=degree_filter)
    
    if contract_filter:
        query = query.filter_by(contract_type=contract_filter)
    
    # جلب النتائج
    teachers = query.order_by(Teacher.full_name).all()
    
    return render_template('teachers/index.html',
                         teachers=teachers,
                         degrees=ACADEMIC_DEGREES,
                         contract_types=CONTRACT_TYPES,
                         current_degree=degree_filter,
                         current_contract=contract_filter,
                         search_query=search_query)

@teacher_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    # تحقق من صلاحيات المدير
    if current_user.role != 'admin':
        flash('غير مصرح لك بإضافة مدرسين', 'danger')
        return redirect(url_for('teacher.index'))
    
    if request.method == 'POST':
        # معالجة إضافة مدرس جديد
        teacher = Teacher(
            teacher_number=request.form.get('teacher_number'),
            full_name=request.form.get('full_name'),
            academic_degree=request.form.get('academic_degree'),
            contract_type=request.form.get('contract_type'),
            monthly_salary=float(request.form.get('monthly_salary')) if request.form.get('monthly_salary') else None,
            phone=request.form.get('phone'),
            email=request.form.get('email'),
            address=request.form.get('address'),
            hire_date=datetime.strptime(request.form.get('hire_date'), '%Y-%m-%d') if request.form.get('hire_date') else None
        )
        
        try:
            db.session.add(teacher)
            db.session.commit()
            flash('تمت إضافة المدرس بنجاح', 'success')
            return redirect(url_for('teacher.index'))
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ أثناء إضافة المدرس: {str(e)}', 'danger')
    
    return render_template('teachers/add_edit.html', 
                         teacher=None,
                         degrees=ACADEMIC_DEGREES,
                         contract_types=CONTRACT_TYPES,
                         page_title='إضافة مدرس جديد')

@teacher_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    # تحقق من صلاحيات المدير
    if current_user.role != 'admin':
        flash('غير مصرح لك بتعديل بيانات المدرسين', 'danger')
        return redirect(url_for('teacher.index'))
    
    teacher = Teacher.query.get_or_404(id)
    
    if request.method == 'POST':
        # تحديث بيانات المدرس
        teacher.teacher_number = request.form.get('teacher_number')
        teacher.full_name = request.form.get('full_name')
        teacher.academic_degree = request.form.get('academic_degree')
        teacher.contract_type = request.form.get('contract_type')
        teacher.monthly_salary = float(request.form.get('monthly_salary')) if request.form.get('monthly_salary') else None
        teacher.phone = request.form.get('phone')
        teacher.email = request.form.get('email')
        teacher.address = request.form.get('address')
        if request.form.get('hire_date'):
            teacher.hire_date = datetime.strptime(request.form.get('hire_date'), '%Y-%m-%d')
        
        try:
            db.session.commit()
            flash('تم تحديث بيانات المدرس بنجاح', 'success')
            return redirect(url_for('teacher.index'))
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ أثناء تحديث بيانات المدرس: {str(e)}', 'danger')
    
    return render_template('teachers/add_edit.html', 
                         teacher=teacher,
                         degrees=ACADEMIC_DEGREES,
                         contract_types=CONTRACT_TYPES,
                         page_title='تعديل بيانات المدرس')

@teacher_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بحذف المدرسين', 'danger')
        return redirect(url_for('teacher.index'))
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        db.session.delete(teacher)
        db.session.commit()
        flash('تم حذف المدرس بنجاح', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء حذف المدرس: {str(e)}', 'danger')
    
    return redirect(url_for('teacher.index'))

@teacher_bp.route('/view/<int:id>')
@login_required
def view(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بالوصول إلى هذه الصفحة', 'danger')
        return redirect(url_for('auth.login'))
    
    teacher = Teacher.query.get_or_404(id)
    
    user_account = None
    if teacher.email:
        user_account = User.query.filter_by(email=teacher.email, username=teacher.teacher_number).first()
    
    return render_template('teachers/view.html', 
                         teacher=teacher,
                         user_account=user_account,
                         page_title=f'تفاصيل المدرس - {teacher.full_name}')

@teacher_bp.route('/pay_salary/<int:id>', methods=['POST'])
@login_required
def pay_salary(id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بصرف المرتبات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        amount = float(request.json.get('amount', 0))
        notes = request.json.get('notes', '')
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون المبلغ أكبر من صفر'})
        
        # تحقق من الرصيد المتاح
        available_balance = teacher.get_available_balance_with_bonuses()
        if amount > available_balance:
            return jsonify({
                'success': False, 
                'message': f'المبلغ المطلوب أكبر من الرصيد المتاح ({available_balance:,.0f} ألف ج.س)'
            })
        
        # إنشاء سجل الدفع
        payment = SalaryPayment(
            teacher_id=teacher.id,
            amount=amount,
            notes=notes,
            created_by=current_user.id
        )
        
        db.session.add(payment)
        db.session.commit()
        
        # حساب الرصيد الجديد
        new_balance = teacher.get_available_balance()
        
        return jsonify({
            'success': True,
            'message': f'تم صرف {amount:,.0f} ألف ج.س بنجاح',
            'new_balance': new_balance,
            'payment_date': payment.payment_date.strftime('%Y-%m-%d %H:%M')
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/add_bonus/<int:id>', methods=['POST'])
@login_required
def add_bonus(id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بإضافة الحوافز'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        amount = float(request.json.get('amount', 0))
        reason = request.json.get('reason', '')
        notes = request.json.get('notes', '')
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون مبلغ الحافز أكبر من صفر'})
        
        # إنشاء سجل الحافز
        bonus = TeacherBonus(
            teacher_id=teacher.id,
            amount=amount,
            reason=reason,
            notes=notes,
            created_by=current_user.id
        )
        
        db.session.add(bonus)
        db.session.commit()
        
        # حساب الرصيد الجديد مع الحوافز
        new_balance = teacher.get_available_balance_with_bonuses()
        total_bonuses = teacher.get_total_bonuses()
        
        return jsonify({
            'success': True,
            'message': f'تم إضافة حافز {amount:,.0f} ألف ج.س بنجاح',
            'new_balance': new_balance,
            'total_bonuses': total_bonuses,
            'bonus_date': bonus.bonus_date.strftime('%Y-%m-%d %H:%M')
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})
 
 @ t e a c h e r _ b p . r o u t e ( ' / g i v e _ a d v a n c e / < i n t : i d > ' ,   m e t h o d s = [ ' P O S T ' ] )  
 @ l o g i n _ r e q u i r e d  
 d e f   g i v e _ a d v a n c e ( i d ) :  
         i f   c u r r e n t _ u s e r . r o l e   ! =   ' a d m i n ' :  
                 r e t u r n   j s o n i f y ( { ' s u c c e s s ' :   F a l s e ,   ' m e s s a g e ' :   ' � � � `� �   � & � � � � � �   �  � �  � � � � � � � � � � � �   � � �  � � �  � � � `� � � � ' } ) ,   4 0 3  
          
         t e a c h e r   =   T e a c h e r . q u e r y . g e t _ o r _ 4 0 4 ( i d )  
          
         t r y :  
                 a m o u n t   =   f l o a t ( r e q u e s t . j s o n . g e t ( ' a m o u n t ' ,   0 ) )  
                 n o t e s   =   r e q u e s t . j s o n . g e t ( ' n o t e s ' ,   ' ' )  
                  
                 i f   a m o u n t   < =   0 :  
                         r e t u r n   j s o n i f y ( { ' s u c c e s s ' :   F a l s e ,   ' m e s s a g e ' :   ' � `� � � �   � � �     � `� �� ��     � & � � �  � �   � � �  � � �  � � � �   � � � �� � � �   � & �     � � � � � � ' } )  
                  
                 #   � � �  � � � � �  �    � & �     � � � & � �� � �   � `� �   � � � � � �   � � �  � � �  � � � �  
                 c a n _ t a k e ,   m e s s a g e   =   t e a c h e r . c a n _ t a k e _ a d v a n c e ( a m o u n t )  
                 i f   n o t   c a n _ t a k e :  
                         r e t u r n   j s o n i f y ( { ' s u c c e s s ' :   F a l s e ,   ' m e s s a g e ' :   m e s s a g e } )  
                  
                 #   � � �   � � � � � �   � � � � �    � � �  � � �  � � � �  
                 a d v a n c e   =   T e a c h e r A d v a n c e (  
                         t e a c h e r _ i d = t e a c h e r . i d ,  
                         a m o u n t = a m o u n t ,  
                         r e m a i n i n g _ a m o u n t = a m o u n t ,     #   � � � `  � � �  � � � � � � � `� �   � � �  � & � � �  � �   � � �  � & � � � � �  � `  =   � � �  � & � � �  � �   � � �  � �� � � & �   
                         n o t e s = n o t e s ,  
                         c r e a t e d _ b y = c u r r e n t _ u s e r . i d  
                 )  
                  
                 d b . s e s s i o n . a d d ( a d v a n c e )  
                 d b . s e s s i o n . c o m m i t ( )  
                  
                 #   � � � � � � � �   � � �  � � � � � � � � � �   � � �  � � � � � `� � � �  
                 n e w _ b a l a n c e   =   t e a c h e r . g e t _ a v a i l a b l e _ b a l a n c e _ a f t e r _ a d v a n c e s ( )  
                 t o t a l _ a d v a n c e s   =   t e a c h e r . g e t _ t o t a l _ a d v a n c e s ( )  
                 r e m a i n i n g _ a d v a n c e s   =   t e a c h e r . g e t _ r e m a i n i n g _ a d v a n c e s ( )  
                  
                 r e t u r n   j s o n i f y ( {  
                         ' s u c c e s s ' :   T r u e ,  
                         ' m e s s a g e ' :   f ' � � � &   � � � � � � � � � �   � � �  � � � �   { a m o u n t : , . 0 f }   � � �  � �   � � . � �   � � �   � � � � � � ' ,  
                         ' n e w _ b a l a n c e ' :   n e w _ b a l a n c e ,  
                         ' t o t a l _ a d v a n c e s ' :   t o t a l _ a d v a n c e s ,  
                         ' r e m a i n i n g _ a d v a n c e s ' :   r e m a i n i n g _ a d v a n c e s ,  
                         ' a d v a n c e _ d a t e ' :   a d v a n c e . a d v a n c e _ d a t e . s t r f t i m e ( ' % Y - % m - % d   % H : % M ' )  
                 } )  
                  
         e x c e p t   V a l u e E r r o r :  
                 r e t u r n   j s o n i f y ( { ' s u c c e s s ' :   F a l s e ,   ' m e s s a g e ' :   ' � & � � �  � �   � � � `� �   � � � � � `� � ' } )  
         e x c e p t   E x c e p t i o n   a s   e :  
                 d b . s e s s i o n . r o l l b a c k ( )  
                 r e t u r n   j s o n i f y ( { ' s u c c e s s ' :   F a l s e ,   ' m e s s a g e ' :   f ' � � � � � �   � � � � � � :   { s t r ( e ) } ' } )  
 