USE fintrace;

DELIMITER //

CREATE TRIGGER trg_after_transaction_insert
AFTER INSERT ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (
        table_name,
        action_type,
        record_id,
        changed_by,
        old_value,
        new_value
    )
    VALUES (
        'Transactions',
        'INSERT',
        NEW.transaction_id,
        'system',
        NULL,
        CONCAT(
            'Amount: ', NEW.amount,
            ' | Type: ', NEW.transaction_type,
            ' | Description: ', IFNULL(NEW.description, 'N/A')
        )
    );
END //

DELIMITER ;

USE fintrace;

DELIMITER //

CREATE TRIGGER trg_after_transaction_update
AFTER UPDATE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (
        table_name,
        action_type,
        record_id,
        changed_by,
        old_value,
        new_value
    )
    VALUES (
        'Transactions',
        'UPDATE',
        NEW.transaction_id,
        'system',
        CONCAT(
            'Amount: ', OLD.amount,
            ' | Type: ', OLD.transaction_type,
            ' | Description: ', IFNULL(OLD.description, 'N/A')
        ),
        CONCAT(
            'Amount: ', NEW.amount,
            ' | Type: ', NEW.transaction_type,
            ' | Description: ', IFNULL(NEW.description, 'N/A')
        )
    );
END //

DELIMITER ;

USE fintrace;

DELIMITER //

CREATE TRIGGER trg_after_transaction_delete
AFTER DELETE ON Transactions
FOR EACH ROW
BEGIN
    INSERT INTO Audit_Log (
        table_name,
        action_type,
        record_id,
        changed_by,
        old_value,
        new_value
    )
    VALUES (
        'Transactions',
        'DELETE',
        OLD.transaction_id,
        'system',
        CONCAT(
            'Amount: ', OLD.amount,
            ' | Type: ', OLD.transaction_type,
            ' | Description: ', IFNULL(OLD.description, 'N/A')
        ),
        NULL
    );
END //

DELIMITER ;

