from db.extensions import db

# 🔹 User model (table = app_users)
class User(db.Model):
    __tablename__ = "app_users"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)