CREATE DATABASE IF NOT EXISTS momentum_db;
USE momentum_db;

-- The tables will be created by SQLAlchemy's `db.create_all()`
-- but this file is useful for reference and for setting up the DB user.

CREATE USER IF NOT EXISTS 'user'@'%' IDENTIFIED BY 'password';
GRANT ALL PRIVILEGES ON momentum_db.* TO 'user'@'%';
FLUSH PRIVILEGES;