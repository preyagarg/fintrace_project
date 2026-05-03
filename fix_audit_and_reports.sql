-- Create Audit_Log table if not exists
CREATE TABLE IF NOT EXISTS Audit_Log (
    audit_id INT AUTO_INCREMENT PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    action_type ENUM('INSERT', 'UPDATE', 'DELETE') NOT NULL,
    record_id INT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    changed_by VARCHAR(100),
    action_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create view for audit report
CREATE OR REPLACE VIEW vw_audit_report AS
SELECT 
    audit_id,
    action_time,
    table_name,
    action_type,
    record_id,
    old_value,
    new_value,
    changed_by
FROM Audit_Log
ORDER BY action_time DESC;

-- Drop existing triggers if any
DROP TRIGGER IF EXISTS trg_transaction_insert;
DROP TRIGGER IF EXISTS trg_transaction_update;
DROP TRIGGER IF EXISTS trg_transaction_delete;

DELIMITER //

-- Transaction INSERT trigger
CREATE TRIGGER trg_transaction_insert
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, new_value, changed_by)
    VALUES ('Transactions', 'INSERT', NEW.transaction_id, 
            CONCAT('Amount: ', NEW.amount, ', Type: ', NEW.transaction_type, ', Account: ', NEW.account_id),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = NEW.account_id)));
END //

-- Transaction UPDATE trigger
CREATE TRIGGER trg_transaction_update
AFTER UPDATE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, old_value, new_value, changed_by)
    VALUES ('Transactions', 'UPDATE', NEW.transaction_id,
            CONCAT('Amount: ', OLD.amount, ', Type: ', OLD.transaction_type),
            CONCAT('Amount: ', NEW.amount, ', Type: ', NEW.transaction_type),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = NEW.account_id)));
END //

-- Transaction DELETE trigger
CREATE TRIGGER trg_transaction_delete
AFTER DELETE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, old_value, changed_by)
    VALUES ('Transactions', 'DELETE', OLD.transaction_id,
            CONCAT('Amount: ', OLD.amount, ', Type: ', OLD.transaction_type),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = OLD.account_id)));
END //

DELIMITER ;

-- Create simple GenerateMonthlyReport procedure (cursor-based)
DROP PROCEDURE IF EXISTS GenerateMonthlyReport;

DELIMITER //

CREATE PROCEDURE GenerateMonthlyReport(IN p_month INT, IN p_year INT)
BEGIN
    DECLARE done INT DEFAULT 0;
    DECLARE v_account_id INT;
    DECLARE v_user_id INT;
    DECLARE v_total_income DECIMAL(10,2);
    DECLARE v_total_expense DECIMAL(10,2);
    DECLARE v_net_savings DECIMAL(10,2);
    
    -- Cursor for all accounts
    DECLARE account_cursor CURSOR FOR 
        SELECT a.account_id, a.user_id FROM Accounts a;
    
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = 1;
    
    -- Clear previous reports for this month/year
    DELETE FROM Monthly_Reports WHERE report_month = p_month AND report_year = p_year;
    
    OPEN account_cursor;
    
    read_loop: LOOP
        FETCH account_cursor INTO v_account_id, v_user_id;
        
        IF done THEN
            LEAVE read_loop;
        END IF;
        
        -- Calculate income
        SELECT COALESCE(SUM(amount), 0) INTO v_total_income
        FROM Transactions
        WHERE account_id = v_account_id 
            AND transaction_type = 'credit'
            AND MONTH(transaction_date) = p_month 
            AND YEAR(transaction_date) = p_year;
        
        -- Calculate expense
        SELECT COALESCE(SUM(amount), 0) INTO v_total_expense
        FROM Transactions
        WHERE account_id = v_account_id 
            AND transaction_type = 'debit'
            AND MONTH(transaction_date) = p_month 
            AND YEAR(transaction_date) = p_year;
        
        SET v_net_savings = v_total_income - v_total_expense;
        
        -- Insert report
        INSERT INTO Monthly_Reports (account_id, report_month, report_year, total_income, total_expense, net_savings)
        VALUES (v_account_id, p_month, p_year, v_total_income, v_total_expense, v_net_savings);
    END LOOP;
    
    CLOSE account_cursor;
END //

DELIMITER ;
