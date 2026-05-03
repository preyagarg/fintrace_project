# FinTrace - Financial Audit System

FinTrace is a full-stack DBMS project with Flask, MySQL, and Bootstrap featuring ACID transactions, automated triggers, stored procedures with cursors, and role-based access control.

## 🗺️ Entity-Relationship Diagram

```mermaid
erDiagram
    Users ||--o{ Accounts : "has (1:N)"
    Users ||--o{ Notifications : "receives (1:N)"
    Users ||--o{ Budgets : "sets (1:N)"
    Users ||--o{ Fraud_Flags : "flagged (1:N)"
    Users ||--o{ Monthly_Reports : "via account"
    Users {
        int user_id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        enum role "admin/user"
        datetime last_login
        datetime created_at
    }

    Accounts ||--o{ Transactions : "has (1:N)"
    Accounts ||--o{ Transfers : "from (1:N)"
    Accounts ||--o{ Transfers : "to (1:N)"
    Accounts ||--o{ Monthly_Reports : "generates (1:N)"
    Accounts {
        int account_id PK
        int user_id FK
        varchar account_name
        decimal balance
        datetime created_at
    }

    Categories ||--o{ Transactions : "categorizes (1:N)"
    Categories ||--o{ Budgets : "applies to (1:N)"
    Categories {
        int category_id PK
        varchar category_name UK
        enum category_type "income/expense"
    }

    Transactions ||--o{ Flagged_Transactions : "flagged (1:0..1)"
    Transactions ||--o{ Fraud_Flags : "triggers (1:N)"
    Transactions ||--o{ Audit_Log : "logged (1:N)"
    Transactions {
        int transaction_id PK
        int account_id FK
        int category_id FK
        decimal amount
        enum transaction_type "credit/debit"
        varchar description
        datetime transaction_date
    }

    Transfers {
        int transfer_id PK
        int from_account_id FK
        int to_account_id FK
        decimal amount
        varchar description
        enum status "success/failed"
        datetime transfer_date
    }

    Notifications {
        int notification_id PK
        int user_id FK
        text message
        enum type "low_balance/high_value/budget_exceeded/transfer/system"
        boolean is_read
        datetime created_at
    }

    Budgets {
        int budget_id PK
        int user_id FK
        int category_id FK
        decimal monthly_limit
        datetime created_at
        UK (user_id, category_id)
    }

    Monthly_Reports {
        int report_id PK
        int account_id FK
        int report_month
        int report_year
        decimal total_income
        decimal total_expense
        decimal net_savings
        datetime generated_at
    }

    Flagged_Transactions {
        int flag_id PK
        int transaction_id FK
        varchar reason
        datetime flagged_at
        boolean reviewed
    }

    Fraud_Flags {
        int fraud_id PK
        int user_id FK
        int transaction_id FK
        varchar reason
        enum severity "low/medium/high"
        boolean reviewed
        datetime flagged_at
    }

    Audit_Log {
        int audit_id PK
        varchar table_name
        enum action_type "INSERT/UPDATE/DELETE"
        int record_id
        text old_value
        text new_value
        varchar changed_by
        datetime action_time
    }

    %% Relationships with cardinality
    Users ||--o{ Accounts : "1:N"
    Accounts ||--o{ Transactions : "1:N"
    Accounts ||--o{ Transfers : "from (1:N)"
    Accounts ||--o{ Transfers : "to (1:N)"
    Categories ||--o{ Transactions : "1:N"
    Users ||--o{ Notifications : "1:N"
    Users ||--o{ Budgets : "1:N"
    Transactions ||--o{ Flagged_Transactions : "1:0..1"
    Transactions ||--o{ Audit_Log : "logged"
    Accounts ||--o{ Monthly_Reports : "1:N"
    Users ||--o{ Fraud_Flags : "1:N"
```

## 📊 Database Schema Explanation

### Core Entities (1st Normal Form)
1. **Users** - Central entity storing all system users (admin/user roles)
2. **Accounts** - Financial accounts linked to users (1:1 relationship)
3. **Categories** - Transaction categories (income/expense types)

### Transaction Processing (2nd-3rd Normal Form)
4. **Transactions** - All money movements with foreign keys to Accounts and Categories
5. **Transfers** - ACID-compliant fund transfers between accounts

### Automated Systems (Triggers & Events)
6. **Notifications** - Auto-generated alerts (low balance, budget exceeded, etc.)
7. **Flagged_Transactions** - Auto-flagged high-value transactions (>₹50,000)
8. **Fraud_Flags** - Advanced fraud detection (midnight transactions, multiple large txns)
9. **Audit_Log** - Complete audit trail of all INSERT/UPDATE/DELETE operations

### Analytical Layer (Stored Procedures & Functions)
10. **Budgets** - Monthly spending limits per category per user
11. **Monthly_Reports** - Cursor-based monthly financial reports
12. **Views** - `vw_transaction_report`, `vw_audit_report` for simplified queries

---

## ✨ Key DBMS Features

### 🔒 ACID Compliance
- **TransferFunds** stored procedure with `START TRANSACTION`, `ROLLBACK` on error, `COMMIT` on success
- Automatic transaction logging for both source and destination accounts

### 🔔 Triggers (4 Active)
1. **trg_low_balance_warning** - Alerts when balance drops below ₹1,000
2. **trg_flag_high_value** - Auto-flags transactions > ₹50,000
3. **trg_budget_check** - Notifies when monthly budget is exceeded
4. **trg_after_transfer_insert** - Logs all transfers to Audit_Log

### 📋 Stored Procedures (3)
1. **TransferFunds** - ACID-compliant money transfers with cursor logic
2. **GenerateMonthlyReport** - Cursor-based iteration through all accounts
3. **SetBudget** - Upsert operation for user budgets
4. **CalculateCreditScore** - Simulates credit scoring based on transaction history

### 🎯 Functions (2)
1. **CalculateTotalByType** - Returns total income/expense for an account
2. **GetMonthlySpending** - Calculates current month's spending by category

### 🛡️ Fraud Detection (NEW)
- **Midnight Transaction Flag** - Auto-detects transactions between 12AM-4AM > ₹50,000
- **Multiple Large Transactions** - Flags 3+ transactions > ₹25,000 within 1 hour
- **Inactive User Detection** - Auto-flags users with no activity for 30+ days
- **Credit Score Simulation** - Dynamic scoring based on payment history, balance trends

---

## 🚀 API Endpoints

### Authentication
- `POST /api/login` - User login
- `POST /api/register` - New user registration (with validations)
- `POST /api/logout` - Logout
- `GET /api/session` - Check current session

### Dashboard
- `GET /api/dashboard/<user_id>/<role>` - Get dashboard stats (admin/user)
- `GET /api/my-transactions/<account_id>` - User's transactions only

### Transactions
- `GET /api/transactions` - All transactions (admin) or user's (user)
- `POST /api/add-transaction` - Add new transaction
- `DELETE /api/delete-transaction/<id>` - Delete transaction
- `GET /api/total/<account_id>/<type>` - Get total by type (credit/debit)

### Fund Transfers
- `POST /api/transfer` - ACID-compliant transfer
- `GET /api/transfers/<account_id>` - Transfer history

### Admin Features
- `GET /api/admin/users-summary` - All users with LEFT JOIN (includes users without accounts)
- `DELETE /api/admin/delete-user/<user_id>` - Delete user (not admin)
- `GET /api/audit-logs` - Complete audit trail
- `GET /api/flagged-transactions` - Flagged transactions
- `POST /api/review-flag/<flag_id>` - Mark flag as reviewed
- `GET /api/fraud-flags` - Fraud detection flags
- `POST /api/review-fraud/<fraud_id>` - Review fraud flag
- `GET /api/credit-score/<user_id>` - Get simulated credit score

### Reports & Budgets
- `POST /api/generate-report` - Generate monthly reports (all users or specific)
- `GET /api/monthly-reports` - View all generated reports
- `GET /api/download-report/<report_id>` - Download report as CSV
- `POST /api/set-budget` - Set/update budget
- `GET /api/budgets/<user_id>` - Get user's budgets

### Delete Requests
- `POST /api/request-account-deletion` - User requests account deletion
- `GET /api/delete-requests` - View all deletion requests (admin)
- `POST /api/handle-delete-request/<request_id>` - Approve/reject deletion

---

## 🎨 Frontend Features

### Role-Based Access
- **Admin Sidebar**: Dashboard, All Transactions, Fund Transfers, Audit Log, Flagged, Reports, Delete Requests, All Users
- **User Sidebar**: Dashboard, My Transactions, Transfer Money, My Budget, Notifications
- **Protected Routes**: Admin pages redirect non-admins to user dashboard

### UI Components
- Gradient stat cards with icon overlays
- Filter bar (user/type/search) for transactions
- Real-time form validation
- Toast notifications for actions
- Responsive design with collapsible sidebar
- Dark theme with #1a1a2e color scheme

---

## 🛠️ Setup Instructions

### 1. Database Setup
```sql
-- Run in MySQL Workbench:
SOURCE C:\Users\Preya Garg\Desktop\dbms_project\database.sql;
SOURCE C:\Users\Preya Garg\Desktop\dbms_project\additions.sql;
SOURCE C:\Users\Preya Garg\Desktop\dbms_project\fix_audit_and_reports.sql;
```

### 2. Python Setup
```bash
cd C:\Users\Preya Garg\Desktop\dbms_project\fintrace
pip install -r requirements.txt
python app.py
```

### 3. Access
- **Login**: http://localhost:5000/login-page
- **Demo Credentials**: 
  - Admin: `rahul@gmail.com` / `password123`
  - User: `priya@gmail.com` / `password123`

---

## 📂 Project Structure

```
fintrace/
├── app.py                    # Flask backend (30+ API endpoints)
├── database.py               # MySQL connection manager
├── templates/
│   ├── layout.html              # Base template with sidebar
│   ├── login.html              # Login page
│   ├── register.html           # Registration with validations
│   ├── admin_dashboard.html    # Admin overview with stat cards
│   ├── user_dashboard.html     # User dashboard
│   ├── my_transactions.html    # Transaction history
│   ├── transfers.html          # ACID transfers
│   ├── budget.html             # Budget management
│   ├── reports.html           # Monthly reports (cursor-based)
│   ├── flagged.html           # Flagged transactions
│   ├── fraud_flags.html       # Fraud detection (NEW)
│   ├── audit.html             # Audit trail
│   ├── notifications.html     # User notifications
│   └── delete_requests.html   # Account deletion requests
├── static/
│   └── js/
│       └── main.js               # Shared helper functions
└── database.sql             # Core schema (11 tables)
├── additions.sql            # Additional tables + triggers + procedures
└── fix_audit_and_reports.sql  # Audit & report fixes
```

---

## 🎯 What Makes This Project Unique

1. **Real ACID Transactions** - Not just "fake" transfers, actual rollback on failure
2. **11 Tables with Proper Normalization** - 1NF, 2NF, 3NF compliant
3. **4 Active Triggers** - Database auto-reacts to data changes
4. **3 Stored Procedures with Cursors** - Server-side logic, not Python
5. **Advanced Fraud Detection** - Midnight flags, multiple large txns
6. **Credit Score Simulation** - Dynamic scoring algorithm
7. **Complete Audit Trail** - Every INSERT/UPDATE/DELETE is logged
8. **Role-Based Security** - Admin vs User with protected routes
9. **LEFT JOIN Queries** - Shows all users even without accounts
10. **Cursor-Based Reports** - Iterates through all accounts automatically

---

## 🧪 Testing Checklist

- [ ] Register new user with validations (email, password, balance)
- [ ] Login as admin and user
- [ ] Add transaction and verify balance update
- [ ] Perform ACID transfer (verify rollback on insufficient funds)
- [ ] Trigger low balance notification (< ₹1,000)
- [ ] Trigger high-value flag (> ₹50,000)
- [ ] Generate monthly report (cursor-based)
- [ ] View audit trail for all changes
- [ ] Test fraud detection (midnight transaction)
- [ ] Check credit score calculation
- [ ] Admin delete user (verify CASCADE deletes account + transactions)
- [ ] Filter transactions by user/type/search
- [ ] Download report as CSV

---

**Built as a comprehensive DBMS project showcasing MySQL triggers, stored procedures, functions, cursors, ACID compliance, and role-based access control.**
