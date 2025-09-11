from app import db
from datetime import datetime

class SchoolBudget(db.Model):
    __tablename__ = 'school_budget'
    id = db.Column(db.Integer, primary_key=True)
    available_amount = db.Column(db.Numeric(12,2), nullable=False, default=0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @staticmethod
    def get_single():
        row = SchoolBudget.query.first()
        if not row:
            row = SchoolBudget(available_amount=0)
            db.session.add(row)
            db.session.commit()
        return row

class BudgetLedger(db.Model):
    __tablename__ = 'budget_ledger'
    id = db.Column(db.Integer, primary_key=True)
    ref_type = db.Column(db.String(50), nullable=False)  # salary|advance|bonus|adjustment
    ref_id = db.Column(db.Integer, nullable=True)
    amount = db.Column(db.Numeric(12,2), nullable=False)  # negative for payouts
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class WorkerAdvance(db.Model):
    __tablename__ = 'worker_advances'
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    given_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    settled = db.Column(db.Boolean, nullable=False, default=False)
    note = db.Column(db.String(255))

class WorkerBonus(db.Model):
    __tablename__ = 'worker_bonuses'
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    reason = db.Column(db.String(255))
    given_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

class WorkerSalaryPayment(db.Model):
    __tablename__ = 'worker_salary_payments'
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False)
    base_salary = db.Column(db.Numeric(12,2), nullable=False)
    advances_deducted = db.Column(db.Numeric(12,2), nullable=False, default=0)
    bonuses_added = db.Column(db.Numeric(12,2), nullable=False, default=0)
    net_paid = db.Column(db.Numeric(12,2), nullable=False)
    paid_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    note = db.Column(db.String(255))
