"""scale employee_salaries amounts by 1000

Revision ID: scale_emp_salaries_x1000
Revises: merge_heads_fix
Create Date: 2025-09-04 10:58:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'scale_emp_salaries_x1000'
down_revision = 'merge_heads_fix'
branch_labels = None
depends_on = None


def upgrade():
    # ضرب القيم القديمة في 1000 لتتوافق مع سياسة التخزين الجديدة
    conn = op.get_bind()
    # نستخدم COALESCE لتفادي NULL
    conn.execute(sa.text(
        """
        UPDATE employee_salaries
        SET 
            base_salary = COALESCE(base_salary, 0) * 1000,
            net_salary = COALESCE(net_salary, 0) * 1000,
            advances_deducted = COALESCE(advances_deducted, 0) * 1000
        """
    ))


def downgrade():
    # إعادة القيم إلى ما كانت عليه بالقسمة على 1000
    conn = op.get_bind()
    conn.execute(sa.text(
        """
        UPDATE employee_salaries
        SET 
            base_salary = COALESCE(base_salary, 0) / 1000,
            net_salary = COALESCE(net_salary, 0) / 1000,
            advances_deducted = COALESCE(advances_deducted, 0) / 1000
        """
    ))
