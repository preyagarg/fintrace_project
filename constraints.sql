USE fintrace;

ALTER TABLE Accounts
ADD CONSTRAINT chk_balance_non_negative
CHECK (balance >= 0);

DELIMITER //

CREATE TRIGGER trg_check_transaction_year
BEFORE INSERT ON Transactions
FOR EACH ROW
BEGIN
    IF YEAR(NEW.transaction_date) != YEAR(CURDATE()) THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Transaction year must be current year';
    END IF;
END //

DELIMITER ;