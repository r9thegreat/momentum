import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'a-very-secret-key'
    SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://user:password@db/momentum_db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False