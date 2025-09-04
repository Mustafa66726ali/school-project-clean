#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Backup and delete all added salaries from employee_salaries table.

- Creates a JSON backup file under data/backups/ with timestamp
- Prints counts before/after
- Requires --confirm flag to actually delete

Usage:
  python -m scripts.delete_all_employee_salaries --confirm
  # or
  python scripts/delete_all_employee_salaries.py --confirm
"""
import argparse
import json
import os
from datetime import datetime

from app import create_app, db
from app.models.employee_salary import EmployeeSalary


def ensure_backup_dir() -> str:
    base = os.path.join('data', 'backups')
    os.makedirs(base, exist_ok=True)
    return base


def iso_now() -> str:
    return datetime.utcnow().strftime('%Y%m%d_%H%M%S')


def backup_salaries(filepath: str, rows) -> None:
    data = [row.to_dict() for row in rows]
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(
            {
                'meta': {
                    'created_at_utc': datetime.utcnow().isoformat(timespec='seconds') + 'Z',
                    'count': len(data),
                    'model': 'EmployeeSalary'
                },
                'rows': data
            },
            f,
            ensure_ascii=False,
            indent=2
        )


def main(confirm: bool) -> int:
    app = create_app()
    with app.app_context():
        before_count = db.session.query(EmployeeSalary).count()
        print(f"[INFO] employee_salaries rows before delete: {before_count}")
        # Fetch all before backing up
        rows = db.session.query(EmployeeSalary).order_by(EmployeeSalary.id.asc()).all()
        # Backup
        backup_dir = ensure_backup_dir()
        backup_path = os.path.join(backup_dir, f"employee_salaries_backup_{iso_now()}.json")
        backup_salaries(backup_path, rows)
        print(f"[OK] Backup saved to: {backup_path}")

        if not confirm:
            print("[DRY-RUN] Skipping delete (run with --confirm to actually delete).")
            return 0

        # Delete all
        deleted = db.session.query(EmployeeSalary).delete(synchronize_session=False)
        db.session.commit()
        after_count = db.session.query(EmployeeSalary).count()
        print(f"[DONE] Deleted rows: {deleted}")
        print(f"[INFO] employee_salaries rows after delete: {after_count}")
        return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Backup and delete all employee salaries.')
    parser.add_argument('--confirm', action='store_true', help='Actually perform the delete after backup')
    args = parser.parse_args()
    raise SystemExit(main(args.confirm))
