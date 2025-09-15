from app import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import enum
from datetime import datetime

class UserRole(enum.Enum):
    CUSTOMER = 'customer'
    ADMIN = 'admin'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255))
    role = db.Column(db.Enum(UserRole), default=UserRole.CUSTOMER, nullable=False)
    balance = db.Column(db.Float, default=10000.0) # Starting balance for MVP

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Market(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    question = db.Column(db.String(500), nullable=False)
    resolution_source = db.Column(db.String(200))
    is_resolved = db.Column(db.Boolean, default=False)
    outcome = db.Column(db.String(10)) # 'YES' or 'NO'
    yes_price = db.Column(db.Float, default=0.50)

class Contract(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    market_id = db.Column(db.Integer, db.ForeignKey('market.id'), nullable=False)
    contract_type = db.Column(db.String(10)) # 'YES' or 'NO'
    quantity = db.Column(db.Integer, nullable=False)
    avg_price = db.Column(db.Float, nullable=False)

    user = db.relationship('User', backref=db.backref('contracts', lazy=True))
    market = db.relationship('Market', backref=db.backref('contracts', lazy=True))

class PriceHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    market_id = db.Column(db.Integer, db.ForeignKey('market.id'), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    yes_price = db.Column(db.Float, nullable=False)

    market = db.relationship('Market', backref=db.backref('price_history', lazy=True))