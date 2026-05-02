USE fintrace;

-- Add a test user
INSERT INTO Users (full_name, email, role)
VALUES ('Rahul Sharma', 'rahul@gmail.com', 'admin');

-- Add a test category
INSERT INTO Categories (category_name, category_type)
VALUES ('Salary', 'income');

-- Add a test account
INSERT INTO Accounts (user_id, account_name, balance)
VALUES (1, 'Main Wallet', 50000.00);

-- Add a test transaction (THIS SHOULD FIRE TRIGGER 1)
INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description)
VALUES (1, 1, 25000.00, 'credit', 'Monthly salary received');

-- Now check the audit log — it should have 1 row automatically
SELECT * FROM Audit_Log;