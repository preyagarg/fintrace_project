USE fintrace;

DELIMITER //

CREATE PROCEDURE AddTransaction(
    IN p_account_id       INT,
    IN p_category_id      INT,
    IN p_amount           DECIMAL(12,2),
    IN p_type             ENUM('credit','debit'),
    IN p_description      VARCHAR(255)
)
BEGIN
    DECLARE current_balance DECIMAL(12,2);

    -- Get current balance of the account
    SELECT balance INTO current_balance
    FROM Accounts
    WHERE account_id = p_account_id;

    -- If debit, check sufficient balance exists
    IF p_type = 'debit' AND current_balance < p_amount THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Insufficient balance in account';

    ELSE
        -- Insert the transaction
        INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description)
        VALUES (p_account_id, p_category_id, p_amount, p_type, p_description);

        -- Update account balance accordingly
        IF p_type = 'credit' THEN
            UPDATE Accounts SET balance = balance + p_amount WHERE account_id = p_account_id;
        ELSE
            UPDATE Accounts SET balance = balance - p_amount WHERE account_id = p_account_id;
        END IF;

    END IF;

END //

DELIMITER ;


USE fintrace;

DELIMITER //

CREATE PROCEDURE GetAccountSummary(IN p_account_id INT)
BEGIN
    DECLARE v_done          INT DEFAULT 0;
    DECLARE v_amount        DECIMAL(12,2);
    DECLARE v_type          VARCHAR(10);
    DECLARE v_desc          VARCHAR(255);
    DECLARE v_date          DATETIME;
    DECLARE total_credit    DECIMAL(12,2) DEFAULT 0;
    DECLARE total_debit     DECIMAL(12,2) DEFAULT 0;

    -- Cursor to loop through all transactions of this account
    DECLARE cur_transactions CURSOR FOR
        SELECT amount, transaction_type, description, transaction_date
        FROM Transactions
        WHERE account_id = p_account_id;

    -- Handler: when no more rows, set done = 1
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    OPEN cur_transactions;

    read_loop: LOOP
        FETCH cur_transactions INTO v_amount, v_type, v_desc, v_date;

        IF v_done = 1 THEN
            LEAVE read_loop;
        END IF;

        -- Accumulate totals
        IF v_type = 'credit' THEN
            SET total_credit = total_credit + v_amount;
        ELSE
            SET total_debit = total_debit + v_amount;
        END IF;

    END LOOP;

    CLOSE cur_transactions;

    -- Return the summary
    SELECT
        p_account_id                        AS account_id,
        total_credit                        AS total_income,
        total_debit                         AS total_expense,
        (total_credit - total_debit)        AS net_balance;

END //

DELIMITER ;


USE fintrace;

DELIMITER //

CREATE FUNCTION CalculateTotalByType(
    p_account_id INT,
    p_type       VARCHAR(10)
)
RETURNS DECIMAL(12,2)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total DECIMAL(12,2) DEFAULT 0;

    SELECT COALESCE(SUM(amount), 0)
    INTO v_total
    FROM Transactions
    WHERE account_id = p_account_id
    AND transaction_type = p_type;

    RETURN v_total;
END //

DELIMITER ;

USE fintrace;

DELIMITER //

CREATE TRIGGER trg_update_balance_on_insert
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    IF NEW.transaction_type = 'credit' THEN
        UPDATE Accounts SET balance = balance + NEW.amount
        WHERE account_id = NEW.account_id;
    ELSE
        UPDATE Accounts SET balance = balance - NEW.amount
        WHERE account_id = NEW.account_id;
    END IF;
END //

DELIMITER ;

USE fintrace;

-- View 1: Full transaction report with user and category details
CREATE VIEW vw_transaction_report AS
SELECT
    t.transaction_id,
    u.full_name          AS user_name,
    u.role               AS user_role,
    a.account_name,
    a.balance            AS current_balance,
    c.category_name,
    c.category_type,
    t.amount,
    t.transaction_type,
    t.description,
    t.transaction_date
FROM Transactions t
JOIN Accounts a      ON t.account_id  = a.account_id
JOIN Users u         ON a.user_id     = u.user_id
JOIN Categories c    ON t.category_id = c.category_id;


-- View 2: Audit log report with readable format
CREATE VIEW vw_audit_report AS
SELECT
    log_id,
    table_name,
    action_type,
    record_id,
    old_value,
    new_value,
    action_time
FROM Audit_Log
ORDER BY action_time DESC;


-- View 3: Account balance summary per user
CREATE VIEW vw_account_summary AS
SELECT
    u.user_id,
    u.full_name,
    u.role,
    a.account_id,
    a.account_name,
    a.balance,
    COUNT(t.transaction_id)  AS total_transactions
FROM Users u
JOIN Accounts a         ON u.user_id    = a.user_id
LEFT JOIN Transactions t ON a.account_id = t.account_id
GROUP BY u.user_id, u.full_name, u.role, a.account_id, a.account_name, a.balance;


USE fintrace;

-- Users
INSERT INTO Users (full_name, email, role) VALUES
('Rahul Sharma',  'rahul@gmail.com',  'admin'),
('Priya Mehta',   'priya@gmail.com',  'user'),
('Arjun Singh',   'arjun@gmail.com',  'user');

-- Categories
INSERT INTO Categories (category_name, category_type) VALUES
('Salary',        'income'),
('Freelance',     'income'),
('Rent',          'expense'),
('Groceries',     'expense'),
('Electricity',   'expense'),
('Investment',    'income');

-- Accounts (one per user)
INSERT INTO Accounts (user_id, account_name, balance) VALUES
(1, 'Rahul Main Wallet',  100000.00),
(2, 'Priya Savings',       50000.00),
(3, 'Arjun Current',       75000.00);

-- Transactions (these will auto-fire audit log triggers)
INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description) VALUES
(1, 1, 50000.00, 'credit', 'Monthly salary'),
(1, 3,  15000.00, 'debit',  'House rent payment'),
(1, 4,   3500.00, 'debit',  'Monthly groceries'),
(2, 1,  40000.00, 'credit', 'Salary credited'),
(2, 5,   1200.00, 'debit',  'Electricity bill'),
(3, 2,  20000.00, 'credit', 'Freelance project payment'),
(3, 3,  12000.00, 'debit',  'Rent paid'),
(3, 6,  10000.00, 'credit', 'Investment returns');


USE fintrace;

-- Check all tables
SHOW TABLES;

-- Check all triggers
SHOW TRIGGERS;

-- Check all views
SHOW FULL TABLES WHERE Table_type = 'VIEW';

-- Check audit log was auto-filled by triggers
SELECT * FROM Audit_Log;

-- Test the view
SELECT * FROM vw_transaction_report;

-- Test the function
SELECT CalculateTotalByType(1, 'credit') AS total_income_account1;
SELECT CalculateTotalByType(1, 'debit')  AS total_expense_account1;

-- Test the cursor procedure
CALL GetAccountSummary(1);

-- Test the add transaction procedure
CALL AddTransaction(2, 4, 800.00, 'debit', 'Bought vegetables');