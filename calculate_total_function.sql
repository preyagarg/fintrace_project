DELIMITER //

CREATE FUNCTION IF NOT EXISTS CalculateTotalByType(
    p_account_id INT,
    p_type VARCHAR(10)
) 
RETURNS DECIMAL(10,2)
DETERMINISTIC
BEGIN
    DECLARE total DECIMAL(10,2);
    SELECT COALESCE(SUM(amount), 0) INTO total
    FROM Transactions
    WHERE account_id = p_account_id AND transaction_type = p_type;
    RETURN total;
END //

DELIMITER ;
