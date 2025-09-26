from db.extensions import db
from datetime import datetime


# Tax Return Status Model (table = tax_return_status)
class TaxReturnStatus(db.Model):
    __tablename__ = "tax_return_status"

    user_id = db.Column(db.Integer, primary_key=True)
    tax_year = db.Column(db.Integer, primary_key=True)
    state = db.Column(db.String, primary_key=True)
    return_type = db.Column(db.Integer)
    filed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime, nullable=True)
    refund_status = db.Column(db.Integer, default=0)  # 0=Pending, 1=Processing, 2: Rejected, 3=Completed
    created_at = db.Column(db.DateTime, default=datetime.now)
    last_modified_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    processing_time = db.Column(db.Integer)