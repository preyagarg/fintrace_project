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

-- Create triggers to populate Audit_Log for Transactions
DELIMITER //

-- Transaction INSERT trigger
DROP TRIGGER IF EXISTS trg_transaction_insert//
CREATE TRIGGER trg_transaction_insert
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, new_value, changed_by)
    VALUES ('Transactions', 'INSERT', NEW.transaction_id, 
            CONCAT('Amount: ', NEW.amount, ', Type: ', NEW.transaction_type, ', Account: ', NEW.account_id),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = NEW.account_id)));
END//

-- Transaction UPDATE trigger
DROP TRIGGER IF EXISTS trg_transaction_update//
CREATE TRIGGER trg_transaction_update
AFTER UPDATE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, old_value, new_value, changed_by)
    VALUES ('Transactions', 'UPDATE', NEW.transaction_id,
            CONCAT('Amount: ', OLD.amount, ', Type: ', OLD.transaction_type),
            CONCAT('Amount: ', NEW.amount, ', Type: ', NEW.transaction_type),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = NEW.account_id)));
END//

-- Transaction DELETE trigger
DROP TRIGGER IF EXISTS trg_transaction_delete//
CREATE TRIGGER trg_transaction_delete
AFTER DELETE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (table_name, action_type, record_id, old_value, changed_by)
    VALUES ('Transactions', 'DELETE', OLD.transaction_id,
            CONCAT('Amount: ', OLD.amount, ', Type: ', OLD.transaction_type),
            (SELECT full_name FROM Users WHERE user_id = (SELECT user_id FROM Accounts WHERE account_id = OLD.account_id)));
END//

DELIMITER ;
