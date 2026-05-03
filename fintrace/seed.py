# seed.py
# Run this script to seed the fintrace database with initial data

from database import mysql, init_db
from flask import Flask
from datetime import datetime

def seed_database():
    """Seed database with initial data for demo"""

    app = Flask(__name__)
    init_db(app)

    with app.app_context():
        cursor = mysql.connection.cursor()

        print("🌱 Seeding FinTrace database...")

        # Seed 1: Users (password is "password123" for all)
        print("  → Adding users...")
        cursor.execute("""
            INSERT IGNORE INTO Users (full_name, email, role) VALUES
            ('Rahul Sharma', 'rahul@gmail.com', 'admin'),
            ('Priya Mehta', 'priya@gmail.com', 'user'),
            ('Arjun Singh', 'arjun@gmail.com', 'user')
        """)

        # Seed 2: Categories
        print("  → Adding categories...")
        cursor.execute("""
            INSERT IGNORE INTO Categories (category_name, category_type) VALUES
            ('Salary', 'income'),
            ('Freelance', 'income'),
            ('Investment', 'income'),
            ('Rent', 'expense'),
            ('Groceries', 'expense'),
            ('Electricity', 'expense'),
            ('Dining Out', 'expense'),
            ('Transport', 'expense'),
            ('Entertainment', 'expense')
        """)

        # Get user IDs
        cursor.execute("SELECT user_id, email FROM Users")
        users = {u[1]: u[0] for u in cursor.fetchall()}

        # Seed 3: Accounts
        print("  → Adding accounts...")
        cursor.execute("""
            INSERT IGNORE INTO Accounts (user_id, account_name, balance) VALUES
            (%s, 'Rahul Main Wallet', 100000.00),
            (%s, 'Priya Savings', 50000.00),
            (%s, 'Arjun Current', 75000.00)
        """, (users['rahul@gmail.com'], users['priya@gmail.com'], users['arjun@gmail.com']))

        # Get account IDs
        cursor.execute("SELECT account_id, user_id FROM Accounts")
        accounts = {a[1]: a[0] for a in cursor.fetchall()}

        # Get category IDs
        cursor.execute("SELECT category_id, category_name FROM Categories")
        categories = {c[1]: c[0] for c in cursor.fetchall()}

        # Seed 4: Transactions
        print("  → Adding sample transactions...")
        transactions = [
            (accounts[users['rahul@gmail.com']], categories['Salary'], 50000.00, 'credit', 'Monthly salary', '2026-01-01'),
            (accounts[users['rahul@gmail.com']], categories['Rent'], 15000.00, 'debit', 'House rent payment', '2026-01-05'),
            (accounts[users['rahul@gmail.com']], categories['Groceries'], 3500.00, 'debit', 'Monthly groceries', '2026-01-10'),
            (accounts[users['priya@gmail.com']], categories['Salary'], 40000.00, 'credit', 'Salary credited', '2026-01-01'),
            (accounts[users['priya@gmail.com']], categories['Electricity'], 1200.00, 'debit', 'Electricity bill', '2026-01-15'),
            (accounts[users['arjun@gmail.com']], categories['Freelance'], 20000.00, 'credit', 'Freelance project payment', '2026-01-08'),
            (accounts[users['arjun@gmail.com']], categories['Rent'], 12000.00, 'debit', 'Rent paid', '2026-01-05'),
            (accounts[users['arjun@gmail.com']], categories['Investment'], 10000.00, 'credit', 'Investment returns', '2026-01-20')
        ]

        for acc_id, cat_id, amount, trans_type, desc, date in transactions:
            try:
                cursor.execute("""
                    INSERT INTO Transactions (account_id, category_id, amount, transaction_type, description, transaction_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (acc_id, cat_id, amount, trans_type, desc, date))
            except Exception as e:
                print(f"    ⚠ Skipped transaction: {desc} ({e})")

        mysql.connection.commit()
        cursor.close()

        print("✓ Database seeded successfully!")
        print("\n📋 Login credentials (password: password123):")
        print("  - rahul@gmail.com (admin)")
        print("  - priya@gmail.com (user)")
        print("  - arjun@gmail.com (user)")

if __name__ == '__main__':
    seed_database()
