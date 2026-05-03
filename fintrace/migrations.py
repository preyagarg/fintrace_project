# migrations.py
# Run this script to set up/migrate the fintrace database schema

from database import mysql, init_db
from flask import Flask

def run_migrations():
    """Run database migrations for FinTrace"""

    # Create Flask app context
    app = Flask(__name__)
    init_db(app)

    with app.app_context():
        cursor = mysql.connection.cursor()

        print("Running FinTrace migrations...")

        # Migration 1: Create Users table (if not exists)
        print("  -> Creating Users table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                user_id     INT AUTO_INCREMENT PRIMARY KEY,
                full_name   VARCHAR(100) NOT NULL,
                email       VARCHAR(150) NOT NULL UNIQUE,
                role        ENUM('admin', 'user') NOT NULL DEFAULT 'user',
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migration 2: Create Categories table
        print("  → Creating Categories table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Categories (
                category_id     INT AUTO_INCREMENT PRIMARY KEY,
                category_name   VARCHAR(50) NOT NULL UNIQUE,
                category_type   ENUM('income', 'expense') NOT NULL
            )
        """)

        # Migration 3: Create Accounts table
        print("  → Creating Accounts table...")
        cursor.execute("""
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
            )
        """)

        # Migration 4: Create Transactions table
        print("  → Creating Transactions table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Transactions (
                transaction_id      INT AUTO_INCREMENT PRIMARY KEY,
                account_id         INT NOT NULL,
                category_id        INT NOT NULL,
                amount             DECIMAL(12, 2) NOT NULL,
                transaction_type    ENUM('credit', 'debit') NOT NULL,
                description        VARCHAR(255),
                transaction_date   DATETIME DEFAULT CURRENT_TIMESTAMP,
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
            )
        """)

        # Migration 5: Create Audit_Log table
        print("  → Creating Audit_Log table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Audit_Log (
                log_id          INT AUTO_INCREMENT PRIMARY KEY,
                table_name      VARCHAR(50) NOT NULL,
                action_type     ENUM('INSERT', 'UPDATE', 'DELETE') NOT NULL,
                record_id       INT,
                changed_by      VARCHAR(100),
                old_value       TEXT,
                new_value       TEXT,
                action_time     DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migration 6: Add constraints (safe to run multiple times)
        print("  → Adding constraints...")
        try:
            cursor.execute("ALTER TABLE Accounts ADD CONSTRAINT chk_balance_non_negative CHECK (balance >= 0)")
        except Exception as e:
            if "already exists" not in str(e).lower():
                print(f"    ⚠ Could not add balance constraint: {e}")

        # Migration 7: Create stored procedures
        print("  → Creating stored procedures...")

        # Drop existing procedures first (to avoid errors)
        try:
            cursor.execute("DROP PROCEDURE IF EXISTS AddTransaction")
            cursor.execute("DROP PROCEDURE IF EXISTS GetAccountSummary")
        except:
            pass

        # Create AddTransaction procedure
        cursor.execute("""
            CREATE PROCEDURE AddTransaction(
                IN p_account_id       INT,
                IN p_category_id      INT,
                IN p_amount           DECIMAL(12,2),
                IN p_type             ENUM('credit','debit'),
                IN p_description      VARCHAR(255)
            )
            BEGIN
                DECLARE current_balance DECIMAL(12,2);

                SELECT balance INTO current_balance
                FROM Accounts
                WHERE account_id = p_account_id;

                IF p_type = 'debit' AND current_balance < p_amount THEN
                    SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Insufficient balance in account';
                ELSE
                    INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description)
                    VALUES (p_account_id, p_category_id, p_amount, p_type, p_description);

                    IF p_type = 'credit' THEN
                        UPDATE Accounts SET balance = balance + p_amount WHERE account_id = p_account_id;
                    ELSE
                        UPDATE Accounts SET balance = balance - p_amount WHERE account_id = p_account_id;
                    END IF;
                END IF;
            END
        """)

        # Create GetAccountSummary procedure
        cursor.execute("""
            CREATE PROCEDURE GetAccountSummary(IN p_account_id INT)
            BEGIN
                DECLARE v_done          INT DEFAULT 0;
                DECLARE v_amount        DECIMAL(12,2);
                DECLARE v_type          VARCHAR(10);
                DECLARE v_desc          VARCHAR(255);
                DECLARE v_date          DATETIME;
                DECLARE total_credit    DECIMAL(12,2) DEFAULT 0;
                DECLARE total_debit     DECIMAL(12,2) DEFAULT 0;

                DECLARE cur_transactions CURSOR FOR
                    SELECT amount, transaction_type, description, transaction_date
                    FROM Transactions
                    WHERE account_id = p_account_id;

                DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

                OPEN cur_transactions;

                read_loop: LOOP
                    FETCH cur_transactions INTO v_amount, v_type, v_desc, v_date;

                    IF v_done = 1 THEN
                        LEAVE read_loop;
                    END IF;

                    IF v_type = 'credit' THEN
                        SET total_credit = total_credit + v_amount;
                    ELSE
                        SET total_debit = total_debit + v_amount;
                    END IF;
                END LOOP;

                CLOSE cur_transactions;

                SELECT
                    p_account_id                    AS account_id,
                    total_credit                    AS total_income,
                    total_debit                     AS total_expense,
                    (total_credit - total_debit)    AS net_balance;
            END
        """)

        # Migration 8: Create functions
        print("  → Creating functions...")
        try:
            cursor.execute("DROP FUNCTION IF EXISTS CalculateTotalByType")
        except:
            pass

        cursor.execute("""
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
            END
        """)

        # Migration 9: Create triggers
        print("  → Creating triggers...")
        try:
            cursor.execute("DROP TRIGGER IF EXISTS trg_after_transaction_insert")
            cursor.execute("DROP TRIGGER IF EXISTS trg_after_transaction_update")
            cursor.execute("DROP TRIGGER IF EXISTS trg_after_transaction_delete")
            cursor.execute("DROP TRIGGER IF EXISTS trg_update_balance_on_insert")
            cursor.execute("DROP TRIGGER IF EXISTS trg_check_transaction_year")
        except:
            pass

        # Insert trigger
        cursor.execute("""
            CREATE TRIGGER trg_after_transaction_insert
            AFTER INSERT ON Transactions
            FOR EACH ROW
            BEGIN
                INSERT INTO Audit_Log (
                    table_name, action_type, record_id, changed_by, old_value, new_value
                )
                VALUES (
                    'Transactions', 'INSERT', NEW.transaction_id, 'system', NULL,
                    CONCAT('Amount: ', NEW.amount, ' | Type: ', NEW.transaction_type, ' | Description: ', IFNULL(NEW.description, 'N/A'))
                );
            END
        """)

        # Update trigger
        cursor.execute("""
            CREATE TRIGGER trg_after_transaction_update
            AFTER UPDATE ON Transactions
            FOR EACH ROW
            BEGIN
                INSERT INTO Audit_Log (
                    table_name, action_type, record_id, changed_by, old_value, new_value
                )
                VALUES (
                    'Transactions', 'UPDATE', NEW.transaction_id, 'system',
                    CONCAT('Amount: ', OLD.amount, ' | Type: ', OLD.transaction_type, ' | Description: ', IFNULL(OLD.description, 'N/A')),
                    CONCAT('Amount: ', NEW.amount, ' | Type: ', NEW.transaction_type, ' | Description: ', IFNULL(NEW.description, 'N/A'))
                );
            END
        """)

        # Delete trigger
        cursor.execute("""
            CREATE TRIGGER trg_after_transaction_delete
            AFTER DELETE ON Transactions
            FOR EACH ROW
            BEGIN
                INSERT INTO Audit_Log (
                    table_name, action_type, record_id, changed_by, old_value, new_value
                )
                VALUES (
                    'Transactions', 'DELETE', OLD.transaction_id, 'system',
                    CONCAT('Amount: ', OLD.amount, ' | Type: ', OLD.transaction_type, ' | Description: ', IFNULL(OLD.description, 'N/A')),
                    NULL
                );
            END
        """)

        # Balance update trigger
        cursor.execute("""
            CREATE TRIGGER trg_update_balance_on_insert
            AFTER INSERT ON Transactions
            FOR EACH ROW
            BEGIN
                IF NEW.transaction_type = 'credit' THEN
                    UPDATE Accounts SET balance = balance + NEW.amount WHERE account_id = NEW.account_id;
                ELSE
                    UPDATE Accounts SET balance = balance - NEW.amount WHERE account_id = NEW.account_id;
                END IF;
            END
        """)

        # Year check trigger
        cursor.execute("""
            CREATE TRIGGER trg_check_transaction_year
            BEFORE INSERT ON Transactions
            FOR EACH ROW
            BEGIN
                IF YEAR(NEW.transaction_date) != YEAR(CURDATE()) THEN
                    SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'Transaction year must be current year';
                END IF;
            END
        """)

        # Migration 10: Create views
        print("  → Creating views...")
        try:
            cursor.execute("DROP VIEW IF EXISTS vw_transaction_report")
            cursor.execute("DROP VIEW IF EXISTS vw_audit_report")
            cursor.execute("DROP VIEW IF EXISTS vw_account_summary")
        except:
            pass

        cursor.execute("""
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
            JOIN Categories c    ON t.category_id = c.category_id
        """)

        cursor.execute("""
            CREATE VIEW vw_audit_report AS
            SELECT
                log_id, table_name, action_type, record_id,
                old_value, new_value, action_time
            FROM Audit_Log
            ORDER BY action_time DESC
        """)

        cursor.execute("""
            CREATE VIEW vw_account_summary AS
            SELECT
                u.user_id, u.full_name, u.role,
                a.account_id, a.account_name, a.balance,
                COUNT(t.transaction_id)  AS total_transactions
            FROM Users u
            JOIN Accounts a         ON u.user_id    = a.user_id
            LEFT JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY u.user_id, u.full_name, u.role, a.account_id, a.account_name, a.balance
        """)

        mysql.connection.commit()
        cursor.close()

        print("✓ All migrations completed successfully!")

if __name__ == '__main__':
    run_migrations()
