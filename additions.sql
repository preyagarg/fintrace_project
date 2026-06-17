-- =============================================
-- FinTrace: Additional Database Objects
-- Run this AFTER the main database.sql, functions.sql, and triggers.sql
-- =============================================

USE fintrace;

-- =============================================
-- PART 1: NEW TABLES
-- =============================================

-- 1. Notifications table
CREATE TABLE IF NOT EXISTS Notifications (
    notification_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT NOT NULL,
    message           TEXT NOT NULL,
    type              ENUM('low_balance','high_value','budget_exceeded','transfer','system') NOT NULL,
    is_read           BOOLEAN DEFAULT FALSE,
    created_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

-- 2. Transfers table
CREATE TABLE IF NOT EXISTS Transfers (
    transfer_id         INT AUTO_INCREMENT PRIMARY KEY,
    from_account_id     INT NOT NULL,
    to_account_id       INT NOT NULL,
    amount              DECIMAL(12,2) NOT NULL,
    description         VARCHAR(255),
    status              ENUM('success','failed') NOT NULL DEFAULT 'success',
    transfer_date       DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (from_account_id) REFERENCES Accounts(account_id),
    FOREIGN KEY (to_account_id)   REFERENCES Accounts(account_id),
    CONSTRAINT chk_transfer_amount CHECK (amount > 0)
);

-- 3. Budgets table
CREATE TABLE IF NOT EXISTS Budgets (
    budget_id       INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    category_id     INT NOT NULL,
    monthly_limit   DECIMAL(12,2) NOT NULL,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES Categories(category_id) ON DELETE CASCADE,
    CONSTRAINT chk_budget_positive CHECK (monthly_limit > 0),
    UNIQUE KEY unique_user_category (user_id, category_id)
);

-- 4. Monthly_Reports table
CREATE TABLE IF NOT EXISTS Monthly_Reports (
    report_id         INT AUTO_INCREMENT PRIMARY KEY,
    account_id        INT NOT NULL,
    report_month      INT NOT NULL,
    report_year       INT NOT NULL,
    total_income      DECIMAL(12,2) DEFAULT 0.00,
    total_expense     DECIMAL(12,2) DEFAULT 0.00,
    net_savings       DECIMAL(12,2) DEFAULT 0.00,
    generated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id) REFERENCES Accounts(account_id) ON DELETE CASCADE
);

-- 5. Flagged_Transactions table
CREATE TABLE IF NOT EXISTS Flagged_Transactions (
    flag_id           INT AUTO_INCREMENT PRIMARY KEY,
    transaction_id    INT NOT NULL,
    reason            VARCHAR(255),
    flagged_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
    reviewed          BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id) ON DELETE CASCADE
);

-- =============================================
-- PART 2: NEW TRIGGERS
-- =============================================

DELIMITER //

-- TRIGGER 1: Low Balance Warning
-- Fires AFTER any UPDATE on Accounts (balance changes)
CREATE TRIGGER trg_low_balance_warning
AFTER UPDATE ON Accounts
FOR EACH ROW
BEGIN
    DECLARE v_user_id INT;
    IF NEW.balance < 1000 AND OLD.balance >= 1000 THEN
        SELECT user_id INTO v_user_id FROM Accounts WHERE account_id = NEW.account_id;
        INSERT INTO Notifications (user_id, message, type)
        VALUES (
            v_user_id,
            CONCAT('Warning: Your account balance has dropped below ₹1000. Current balance: ₹', FORMAT(NEW.balance, 2)),
            'low_balance'
        );
    END IF;
END //

-- TRIGGER 2: High Value Transaction Flag
-- Fires AFTER INSERT on Transactions
CREATE TRIGGER trg_flag_high_value
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    IF NEW.amount > 50000 THEN
        INSERT INTO Flagged_Transactions (transaction_id, reason)
        VALUES (
            NEW.transaction_id,
            CONCAT('High value transaction detected: ₹', FORMAT(NEW.amount, 2))
        );
        INSERT INTO Audit_Log (table_name, action_type, record_id, changed_by, old_value, new_value)
        VALUES (
            'Flagged_Transactions', 'INSERT', NEW.transaction_id,
            'system_trigger',
            NULL,
            CONCAT('Auto-flagged: Amount ₹', FORMAT(NEW.amount, 2), ' exceeds ₹50000 threshold')
        );
    END IF;
END //

-- TRIGGER 3: Budget Exceeded Alert
-- Fires AFTER INSERT on Transactions for debit type
CREATE TRIGGER trg_budget_check
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    DECLARE v_limit       DECIMAL(12,2) DEFAULT 0;
    DECLARE v_spent       DECIMAL(12,2) DEFAULT 0;
    DECLARE v_user_id     INT;
    DECLARE v_cat_name    VARCHAR(50);

    IF NEW.transaction_type = 'debit' THEN
        SELECT a.user_id INTO v_user_id
        FROM Accounts a WHERE a.account_id = NEW.account_id;

        SELECT COALESCE(b.monthly_limit, 0) INTO v_limit
        FROM Budgets b
        WHERE b.user_id = v_user_id AND b.category_id = NEW.category_id;

        IF v_limit > 0 THEN
            SELECT COALESCE(SUM(t.amount), 0) INTO v_spent
            FROM Transactions t
            WHERE t.account_id = NEW.account_id
              AND t.category_id = NEW.category_id
              AND t.transaction_type = 'debit'
              AND MONTH(t.transaction_date) = MONTH(NOW())
              AND YEAR(t.transaction_date) = YEAR(NOW());

            SELECT category_name INTO v_cat_name
            FROM Categories WHERE category_id = NEW.category_id;

            IF v_spent > v_limit THEN
                INSERT INTO Notifications (user_id, message, type)
                VALUES (
                    v_user_id,
                    CONCAT('Budget exceeded for ', v_cat_name,
                           '! Monthly limit: ₹', FORMAT(v_limit, 2),
                           ' | Total spent: ₹', FORMAT(v_spent, 2)),
                    'budget_exceeded'
                );
            END IF;
        END IF;
    END IF;
END //

-- TRIGGER 4: Auto-log transfer into Audit_Log
CREATE TRIGGER trg_after_transfer_insert
AFTER INSERT ON Transfers
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, changed_by, old_value, new_value)
    VALUES (
        'Transfers', 'INSERT', NEW.transfer_id, 'system',
        NULL,
        CONCAT('Transfer of ₹', FORMAT(NEW.amount, 2),
               ' from account #', NEW.from_account_id,
               ' to account #', NEW.to_account_id,
               ' | Status: ', NEW.status)
    );
END //

DELIMITER ;

-- =============================================
-- PART 3: NEW STORED PROCEDURES
-- =============================================

DELIMITER //

-- PROCEDURE 1: TransferFunds (ACID compliant)
DROP PROCEDURE IF EXISTS TransferFunds;
CREATE PROCEDURE TransferFunds(
    IN p_from_account   INT,
    IN p_to_account     INT,
    IN p_amount         DECIMAL(12,2),
    IN p_description    VARCHAR(255)
)
BEGIN
    DECLARE v_from_balance DECIMAL(12,2);
    DECLARE v_category_id INT;
    
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        INSERT INTO Transfers (from_account_id, to_account_id, amount, description, status)
        VALUES (p_from_account, p_to_account, p_amount, p_description, 'failed');
        RESIGNAL;
    END;

    START TRANSACTION;

    -- Get category_id for 'Transfer'
    SELECT category_id INTO v_category_id FROM Categories WHERE category_name = 'Transfer' LIMIT 1;
    
    -- If Transfer category doesn't exist, create it
    IF v_category_id IS NULL THEN
        INSERT INTO Categories (category_name, category_type) VALUES ('Transfer', 'expense');
        SET v_category_id = LAST_INSERT_ID();
    END IF;

    -- Check balance of from_account
    SELECT balance INTO v_from_balance
    FROM Accounts WHERE account_id = p_from_account FOR UPDATE;

    IF v_from_balance < p_amount THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Insufficient balance for transfer';
    END IF;

    -- Deduct from source account
    UPDATE Accounts SET balance = balance - p_amount WHERE account_id = p_from_account;
    
    -- Add to destination account
    UPDATE Accounts SET balance = balance + p_amount WHERE account_id = p_to_account;

    -- Log debit transaction for source account
    INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description)
    VALUES (p_from_account, v_category_id, p_amount, 'debit',
           CONCAT('Transfer out: ', p_description));

    -- Log credit transaction for destination account
    INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description)
    VALUES (p_to_account, v_category_id, p_amount, 'credit',
           CONCAT('Transfer in: ', p_description));

    -- Log successful transfer
    INSERT INTO Transfers (from_account_id, to_account_id, amount, description, status)
    VALUES (p_from_account, p_to_account, p_amount, p_description, 'success');
    
    -- Flag high-value transfers (>= ₹1,00,000) for admin review
    IF p_amount >= 100000 THEN
        INSERT INTO Notifications (user_id, message, type)
        SELECT user_id, 
               CONCAT('High-value transfer #', LAST_INSERT_ID(), ': ₹', FORMAT(p_amount, 2), 
                      ' from account #', p_from_account, ' to #', p_to_account, ' requires manual review.') AS message,
               'high_value' AS type
        FROM Users WHERE role = 'admin';
    END IF;

    COMMIT;
END //

-- PROCEDURE 2: GenerateMonthlyReport
CREATE PROCEDURE GenerateMonthlyReport(IN p_month INT, IN p_year INT)
BEGIN
    DECLARE v_done          INT DEFAULT 0;
    DECLARE v_account_id    INT;
    DECLARE v_income        DECIMAL(12,2);
    DECLARE v_expense       DECIMAL(12,2);

    DECLARE cur_accounts CURSOR FOR
        SELECT account_id FROM Accounts;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    -- Clear existing reports for this month/year
    DELETE FROM Monthly_Reports
    WHERE report_month = p_month AND report_year = p_year;

    OPEN cur_accounts;

    report_loop: LOOP
        FETCH cur_accounts INTO v_account_id;
        IF v_done = 1 THEN LEAVE report_loop; END IF;

        -- Calculate income
        SELECT COALESCE(SUM(amount), 0) INTO v_income
        FROM Transactions
        WHERE account_id = v_account_id
          AND transaction_type = 'credit'
          AND MONTH(transaction_date) = p_month
          AND YEAR(transaction_date) = p_year;

        -- Calculate expense
        SELECT COALESCE(SUM(amount), 0) INTO v_expense
        FROM Transactions
        WHERE account_id = v_account_id
          AND transaction_type = 'debit'
          AND MONTH(transaction_date) = p_month
          AND YEAR(transaction_date) = p_year;

        -- Insert report
        INSERT INTO Monthly_Reports
            (account_id, report_month, report_year, total_income, total_expense, net_savings)
        VALUES
            (v_account_id, p_month, p_year, v_income, v_expense, (v_income - v_expense));

    END LOOP;
    CLOSE cur_accounts;

    -- Return the generated reports
    SELECT
        u.full_name,
        a.account_name,
        r.total_income,
        r.total_expense,
        r.net_savings
    FROM Monthly_Reports r
    JOIN Accounts a ON r.account_id = a.account_id
    JOIN Users u ON a.user_id = u.user_id
    WHERE r.report_month = p_month AND r.report_year = p_year;
END //

-- PROCEDURE 3: SetBudget
CREATE PROCEDURE SetBudget(
    IN p_user_id        INT,
    IN p_category_id    INT,
    IN p_monthly_limit  DECIMAL(12,2)
)
BEGIN
    INSERT INTO Budgets (user_id, category_id, monthly_limit)
    VALUES (p_user_id, p_category_id, p_monthly_limit)
    ON DUPLICATE KEY UPDATE monthly_limit = p_monthly_limit;
    SELECT 'Budget set successfully' AS result;
END //

DELIMITER ;

-- =============================================
-- PART 4: NEW FUNCTION
-- =============================================

DELIMITER //

CREATE FUNCTION GetMonthlySpending(
    p_account_id  INT,
    p_category_id INT
)
RETURNS DECIMAL(12,2)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total DECIMAL(12,2) DEFAULT 0;
    SELECT COALESCE(SUM(amount), 0) INTO v_total
    FROM Transactions
    WHERE account_id    = p_account_id
      AND category_id   = p_category_id
      AND transaction_type = 'debit'
      AND MONTH(transaction_date) = MONTH(NOW())
      AND YEAR(transaction_date) = YEAR(NOW());
    RETURN v_total;
END //

DELIMITER ;

-- =============================================
-- VERIFICATION QUERIES
-- =============================================

-- Show all tables
SHOW TABLES;

-- Show all triggers
SHOW TRIGGERS;

-- Show all stored procedures
SHOW PROCEDURE STATUS WHERE Db = 'fintrace';

-- Show all functions
SHOW FUNCTION STATUS WHERE Db = 'fintrace';
