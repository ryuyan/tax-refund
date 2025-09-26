from db.extensions import db
from datetime import datetime

# Tax Return Model (table = tax_return)
class TaxReturn(db.Model):
    __tablename__ = "tax_return"

    user_id = db.Column(db.Integer, primary_key=True)
    tax_year = db.Column(db.Integer, primary_key=True)

    is_eitc = db.Column(db.Integer)
    is_actc = db.Column(db.Integer)
    is_direct_deposit = db.Column(db.Integer)
    is_paper_check = db.Column(db.Integer)
    filed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime, nullable=True)
    refund_status = db.Column(db.Integer, default=0)  # 0=pending, 1=processing, 2=completed
    created_at = db.Column(db.DateTime, default=datetime.now)
    last_modified_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
