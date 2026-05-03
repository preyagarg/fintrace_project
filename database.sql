-- FinTrace Project: Step 1
-- Creating the main database

CREATE DATABASE IF NOT EXISTS fintrace;
USE fintrace;
SELECT DATABASE();

-- Step 2: Users Table
-- Stores all people who use the system (admin or regular user)

USE fintrace;

CREATE TABLE IF NOT EXISTS Users (
    user_id     INT AUTO_INCREMENT PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    role        ENUM('admin', 'user') NOT NULL DEFAULT 'user',
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Step 3: Categories Table
-- Types of transactions: Salary, Food, Rent, etc.

USE fintrace;

CREATE TABLE IF NOT EXISTS Categories (
    category_id     INT AUTO_INCREMENT PRIMARY KEY,
    category_name   VARCHAR(50) NOT NULL UNIQUE,
    category_type   ENUM('income', 'expense') NOT NULL
);

-- Step 4: Accounts Table
-- Every user has one financial account with a balance

USE fintrace;

CREATE TABLE IF NOT EXISTS Accounts (
    account_id      INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    account_name    VARCHAR(100) NOT NULL,
    balance         DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_account_user
        FOREIGN KEY (user_id)
        REFERENCES Users(user_id)
        ON DELETE CASCADE
);

-- Step 5: Transactions Table
-- The heart of the system — every money movement is recorded here

USE fintrace;

CREATE TABLE IF NOT EXISTS Transactions (
    transaction_id      INT AUTO_INCREMENT PRIMARY KEY,
    account_id          INT NOT NULL,
    category_id         INT NOT NULL,
    amount              DECIMAL(12, 2) NOT NULL,
    transaction_type    ENUM('credit', 'debit') NOT NULL,
    description         VARCHAR(255),
    transaction_date    DATETIME DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_trans_account
        FOREIGN KEY (account_id)
        REFERENCES Accounts(account_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_trans_category
        FOREIGN KEY (category_id)
        REFERENCES Categories(category_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_amount_positive
        CHECK (amount > 0)
);

-- Step 6: Audit_Log Table
-- This table is filled AUTOMATICALLY by triggers — never manually

USE fintrace;

CREATE TABLE IF NOT EXISTS Audit_Log (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    action_type ENUM('INSERT', 'UPDATE', 'DELETE') NOT NULL,
    record_id INT,
    changed_by VARCHAR(100),
    old_value TEXT,
    new_value TEXT,
    action_time DATETIME DEFAULT CURRENT_TIMESTAMP
);


USE fintrace;

CREATE TABLE IF NOT EXISTS Delete_Requests (
    request_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT NOT NULL,
    reason       TEXT,
    status       ENUM('pending','approved','rejected') DEFAULT 'pending',
    requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);