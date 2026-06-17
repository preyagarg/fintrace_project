from flask import Flask, request, jsonify, render_template, session, redirect
from flask_cors import CORS
from functools import wraps
from database import mysql, init_db
from werkzeug.security import generate_password_hash, check_password_hash
import MySQLdb
import re

app = Flask(__name__)
app.secret_key = 'fintrace-secret-2024'
CORS(app)
init_db(app)

# ─────────────────────────────────────────
# AUTH DECORATORS
# ─────────────────────────────────────────
def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'success': False, 'error': 'Not authenticated'}), 401
            return redirect('/login-page')
        return f(*args, **kwargs)
    return decorated

def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'success': False, 'error': 'Not authenticated'}), 401
            return redirect('/login-page')
        if session.get('role') != 'admin':
            if request.path.startswith('/api/'):
                return jsonify({'success': False, 'error': 'Admin only'}), 403
            return redirect('/user-dashboard')
        return f(*args, **kwargs)
    return decorated

# ─────────────────────────────────────────
# PAGE ROUTES
# ─────────────────────────────────────────
@app.route('/')
def root():
    if 'user_id' in session:
        return redirect('/admin-dashboard' if session.get('role') == 'admin' else '/user-dashboard')
    return redirect('/login-page')

@app.route('/login-page')
def login_page():
    return render_template('login.html')

@app.route('/register-page')
def register_page():
    return render_template('register.html')

@app.route('/admin-dashboard')
@require_admin
def admin_dashboard():
    return render_template('admin_dashboard.html')

@app.route('/user-dashboard')
@require_auth
def user_dashboard():
    return render_template('user_dashboard.html')

@app.route('/my-transactions')
@require_auth
def my_transactions():
    return render_template('my_transactions.html')

@app.route('/transfers-page')
@require_auth
def transfers_page():
    return render_template('transfers.html')

@app.route('/budget-page')
@require_auth
def budget_page():
    return render_template('budget.html')

@app.route('/reports-page')
@require_admin
def reports_page():
    return render_template('reports.html')

@app.route('/flagged-page')
@require_admin
def flagged_page():
    return render_template('flagged.html')

@app.route('/notifications-page')
@require_auth
def notifications_page():
    return render_template('notifications.html')

@app.route('/audit-page')
@require_admin
def audit_page():
    return render_template('audit.html')

@app.route('/delete-requests-page')
@require_admin
def delete_requests_page():
    return render_template('delete_requests.html')

# ─────────────────────────────────────────
# AUTH APIs
# ─────────────────────────────────────────
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    email    = data.get('email', '').strip()
    password = data.get('password', '').strip()

    if not email or not password:
        return jsonify({'success': False, 'error': 'Email and password required'}), 400

    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM Users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if not user:
            cursor.close()
            return jsonify({'success': False, 'error': 'No account found with this email'}), 401

        if not user.get('password_hash'):
            cursor.close()
            return jsonify({'success': False, 'error': 'Account not set up. Contact admin.'}), 401

        if not check_password_hash(user['password_hash'], password):
            cursor.close()
            return jsonify({'success': False, 'error': 'Incorrect password'}), 401

        # Get account
        cursor.execute(
            "SELECT account_id, account_name, balance FROM Accounts WHERE user_id = %s LIMIT 1",
            (user['user_id'],)
        )
        account = cursor.fetchone()

        # Update last login
        cursor.execute(
            "UPDATE Users SET last_login = NOW() WHERE user_id = %s",
            (user['user_id'],)
        )
        mysql.connection.commit()
        cursor.close()

        session['user_id']   = user['user_id']
        session['full_name'] = user['full_name']
        session['role']      = user['role']

        return jsonify({
            'success': True,
            'user': {
                'id':           user['user_id'],
                'name':         user['full_name'],
                'role':         user['role'],
                'email':        user['email'],
                'account_id':   account['account_id']   if account else None,
                'account_name': account['account_name'] if account else None,
                'balance':      float(account['balance']) if account else 0
            }
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/register', methods=['POST'])
def api_register():
    data            = request.get_json()
    full_name       = data.get('full_name', '').strip()
    email           = data.get('email', '').strip()
    password        = data.get('password', '').strip()
    account_name    = data.get('account_name', '').strip()
    opening_balance = float(data.get('opening_balance', 0))

    # ── Validations ──
    if not full_name or not email or not password or not account_name:
        return jsonify({'success': False, 'error': 'All fields are required'}), 400

    if '@' in full_name or '.com' in full_name.lower():
        return jsonify({'success': False,
                        'error': 'Full name should be your real name, not an email'}), 400

    if len(full_name) < 3:
        return jsonify({'success': False,
                        'error': 'Full name must be at least 3 characters'}), 400

    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return jsonify({'success': False, 'error': 'Enter a valid email address'}), 400

    if len(password) < 6:
        return jsonify({'success': False,
                        'error': 'Password must be at least 6 characters'}), 400

    if len(account_name) < 3:
        return jsonify({'success': False,
                        'error': 'Account name must be at least 3 characters'}), 400

    if opening_balance < 500:
        return jsonify({'success': False,
                        'error': 'Minimum opening balance is ₹500'}), 400

    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        cursor.execute("SELECT user_id FROM Users WHERE email = %s", (email,))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'success': False, 'error': 'Email already registered'}), 409

        password_hash = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO Users (full_name, email, password_hash, role) VALUES (%s,%s,%s,'user')",
            (full_name, email, password_hash)
        )
        new_user_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO Accounts (user_id, account_name, balance) VALUES (%s,%s,%s)",
            (new_user_id, account_name, opening_balance)
        )
        mysql.connection.commit()
        cursor.close()

        return jsonify({'success': True, 'message': 'Account created! You can now login.'})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/session', methods=['GET'])
def api_session():
    if 'user_id' in session:
        return jsonify({
            'success':   True,
            'logged_in': True,
            'user': {
                'id':   session['user_id'],
                'name': session['full_name'],
                'role': session['role']
            }
        })
    return jsonify({'success': False, 'logged_in': False})

# ─────────────────────────────────────────
# DASHBOARD API
# ─────────────────────────────────────────
@app.route('/api/dashboard/<int:user_id>/<string:role>', methods=['GET'])
@require_auth
def get_dashboard(user_id, role):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        if role == 'admin':
            cursor.execute("SELECT COUNT(*) as c FROM Users")
            total_users = cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) as c FROM Transactions")
            total_tx = cursor.fetchone()['c']

            cursor.execute("SELECT COALESCE(SUM(balance),0) as c FROM Accounts")
            total_bal = float(cursor.fetchone()['c'])

            cursor.execute("SELECT COUNT(*) as c FROM Audit_Log")
            total_audit = cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) as c FROM Flagged_Transactions WHERE reviewed=FALSE")
            total_flagged = cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) as c FROM Delete_Requests WHERE status='pending'")
            pending_deletes = cursor.fetchone()['c']

            cursor.execute(
                "SELECT * FROM vw_transaction_report ORDER BY transaction_date DESC LIMIT 10"
            )
            recent = cursor.fetchall()
            cursor.close()

            return jsonify({'success': True, 'data': {
                'total_users':         total_users,
                'total_transactions':  total_tx,
                'total_system_balance':total_bal,
                'total_audit_events':  total_audit,
                'total_flagged':       total_flagged,
                'pending_delete_requests': pending_deletes,
                'recent_transactions': recent
            }})

        else:
            # ── USER DASHBOARD ──
            # Always fetch account fresh from DB — never trust localStorage alone
            cursor.execute(
                "SELECT account_id, account_name, balance FROM Accounts WHERE user_id=%s LIMIT 1",
                (user_id,)
            )
            account = cursor.fetchone()
            if not account:
                cursor.close()
                return jsonify({'success': False, 'error': 'No account found'}), 404

            account_id = account['account_id']
            balance    = float(account['balance'])

            cursor.execute(
                "SELECT CalculateTotalByType(%s,'credit') AS total", (account_id,)
            )
            total_income = float(cursor.fetchone()['total'] or 0)

            cursor.execute(
                "SELECT CalculateTotalByType(%s,'debit') AS total", (account_id,)
            )
            total_expense = float(cursor.fetchone()['total'] or 0)

            cursor.execute("""
                SELECT t.transaction_id, t.amount, t.transaction_type,
                       t.description, t.transaction_date, c.category_name
                FROM Transactions t
                JOIN Categories c ON t.category_id = c.category_id
                WHERE t.account_id = %s
                ORDER BY t.transaction_date DESC LIMIT 10
            """, (account_id,))
            recent = cursor.fetchall()

            cursor.execute(
                "SELECT COUNT(*) as c FROM Notifications WHERE user_id=%s AND is_read=FALSE",
                (user_id,)
            )
            unread = cursor.fetchone()['c']

            cursor.close()
            return jsonify({'success': True, 'data': {
                'account_id':          account_id,
                'account_name':        account['account_name'],
                'balance':             balance,
                'total_income':        total_income,
                'total_expense':       total_expense,
                'recent_transactions': recent,
                'unread_notifications':unread
            }})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ─────────────────────────────────────────
# TRANSACTION APIs
# ─────────────────────────────────────────
@app.route('/api/transactions', methods=['GET'])
@require_auth
def get_transactions():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        if session.get('role') == 'admin':
            cursor.execute(
                "SELECT * FROM vw_transaction_report ORDER BY transaction_date DESC"
            )
        else:
            cursor.execute("""
                SELECT t.transaction_id, t.amount, t.transaction_type,
                       t.description, t.transaction_date,
                       c.category_name, c.category_type,
                       a.account_name
                FROM Transactions t
                JOIN Accounts a    ON t.account_id  = a.account_id
                JOIN Categories c  ON t.category_id = c.category_id
                WHERE a.user_id = %s
                ORDER BY t.transaction_date DESC
            """, (session['user_id'],))
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/my-transactions/<int:account_id>', methods=['GET'])
@require_auth
def get_my_transactions(account_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT t.transaction_id, t.amount, t.transaction_type,
                   t.description, t.transaction_date, c.category_name
            FROM Transactions t
            JOIN Categories c ON t.category_id = c.category_id
            WHERE t.account_id = %s
            ORDER BY t.transaction_date DESC
        """, (account_id,))
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/add-transaction', methods=['POST'])
@require_auth
def add_transaction():
    try:
        data        = request.get_json()
        account_id  = data['account_id']
        category_id = data['category_id']
        amount      = data['amount']
        trans_type  = data['transaction_type']
        description = data.get('description', '')

        cursor = mysql.connection.cursor()
        cursor.callproc('AddTransaction',
                        [account_id, category_id, amount, trans_type, description])
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True,
                        'message': 'Transaction added. Audit log updated automatically.'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/delete-transaction/<int:tid>', methods=['DELETE'])
@require_admin
def delete_transaction(tid):
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("DELETE FROM Transactions WHERE transaction_id=%s", (tid,))
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True,
                        'message': f'Transaction {tid} deleted. Audit log updated.'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ─────────────────────────────────────────
# USERS & ACCOUNTS APIs
# ─────────────────────────────────────────
@app.route('/api/users', methods=['GET'])
@require_auth
def get_users():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT user_id,full_name,email,role,created_at FROM Users ORDER BY created_at DESC"
        )
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/accounts', methods=['GET'])
@require_auth
def get_accounts():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        if session.get('role') == 'admin':
            cursor.execute("""
                SELECT a.account_id, a.account_name, a.balance,
                       u.full_name, u.email
                FROM Accounts a JOIN Users u ON a.user_id=u.user_id
                ORDER BY u.full_name
            """)
        else:
            cursor.execute("""
                SELECT account_id, account_name, balance
                FROM Accounts WHERE user_id=%s
            """, (session['user_id'],))
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/accounts/all', methods=['GET'])
@require_auth
def get_all_accounts():
    """Returns all accounts for transfer destination selection"""
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT a.account_id, a.account_name, u.full_name as user_name
            FROM Accounts a
            JOIN Users u ON a.user_id = u.user_id
            ORDER BY u.full_name, a.account_name
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/categories', methods=['GET'])
@require_auth
def get_categories():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM Categories ORDER BY category_type, category_name")
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/admin/users-summary', methods=['GET'])
@require_admin
def admin_users_summary():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT u.user_id, u.full_name, u.email, u.role, u.last_login,
                   COALESCE(a.account_id,  0)            AS account_id,
                   COALESCE(a.account_name,'No Account') AS account_name,
                   COALESCE(a.balance,     0.00)         AS balance,
                   COUNT(t.transaction_id)               AS transaction_count
            FROM Users u
            LEFT JOIN Accounts a     ON u.user_id    = a.user_id
            LEFT JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY u.user_id, u.full_name, u.email, u.role,
                     u.last_login, a.account_id, a.account_name, a.balance
            ORDER BY u.created_at DESC
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ─── Admin: Force-delete a user account ───────────────────────────────────────
@app.route('/api/admin/delete-user/<int:user_id>', methods=['DELETE'])
@require_admin
def admin_delete_user(user_id):
    # Prevent deleting yourself
    if user_id == session['user_id']:
        return jsonify({'success': False,
                        'error': 'You cannot delete your own account'}), 400
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT role FROM Users WHERE user_id=%s", (user_id,))
        user = cursor.fetchone()
        if not user:
            cursor.close()
            return jsonify({'success': False, 'error': 'User not found'}), 404
        if user['role'] == 'admin':
            cursor.close()
            return jsonify({'success': False,
                            'error': 'Cannot delete admin accounts'}), 403
        cursor.execute("DELETE FROM Users WHERE user_id=%s", (user_id,))
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True,
                        'message': 'User deleted. All their data removed.'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ─────────────────────────────────────────
# DELETE REQUESTS SYSTEM
# ─────────────────────────────────────────
@app.route('/api/request-account-deletion', methods=['POST'])
@require_auth
def request_account_deletion():
    """User requests their own account to be deleted."""
    user_id = session['user_id']
    data    = request.get_json()
    reason  = data.get('reason', 'No reason provided').strip()
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        # Check if request already pending
        cursor.execute("""
            SELECT request_id FROM Delete_Requests
            WHERE user_id=%s AND status='pending'
        """, (user_id,))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'success': False,
                            'error': 'You already have a pending deletion request'}), 409
        cursor.execute("""
            INSERT INTO Delete_Requests (user_id, reason) VALUES (%s, %s)
        """, (user_id, reason))
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True,
                        'message': 'Deletion request submitted. Admin will review it.'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/delete-requests', methods=['GET'])
@require_admin
def get_delete_requests():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT dr.request_id, dr.user_id, dr.reason,
                   dr.status, dr.requested_at,
                   u.full_name, u.email, u.role,
                   COALESCE(a.account_name,'No Account') AS account_name,
                   COALESCE(a.balance, 0)                AS balance
            FROM Delete_Requests dr
            JOIN Users u    ON dr.user_id    = u.user_id
            LEFT JOIN Accounts a ON u.user_id = a.user_id
            ORDER BY dr.requested_at DESC
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/handle-delete-request/<int:request_id>', methods=['POST'])
@require_admin
def handle_delete_request(request_id):
    """Admin approves or rejects a deletion request."""
    data   = request.get_json()
    action = data.get('action')  # 'approve' or 'reject'

    if action not in ('approve', 'reject'):
        return jsonify({'success': False, 'error': 'Invalid action'}), 400

    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT * FROM Delete_Requests WHERE request_id=%s AND status='pending'",
            (request_id,)
        )
        req = cursor.fetchone()
        if not req:
            cursor.close()
            return jsonify({'success': False,
                            'error': 'Request not found or already handled'}), 404

        if action == 'approve':
            # Delete the user — CASCADE removes accounts + transactions
            cursor.execute("DELETE FROM Users WHERE user_id=%s", (req['user_id'],))
            cursor.execute(
                "UPDATE Delete_Requests SET status='approved' WHERE request_id=%s",
                (request_id,)
            )
            msg = 'User account deleted successfully.'
        else:
            cursor.execute(
                "UPDATE Delete_Requests SET status='rejected' WHERE request_id=%s",
                (request_id,)
            )
            msg = 'Deletion request rejected.'

        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': msg})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ─────────────────────────────────────────
# REMAINING APIs (audit, notifications,
# transfers, budgets, reports, flagged)
# ─────────────────────────────────────────
@app.route('/api/audit-logs', methods=['GET'])
@require_admin
def get_audit_logs():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM vw_audit_report")
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/notifications/<int:user_id>', methods=['GET'])
@require_auth
def get_notifications(user_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT * FROM Notifications WHERE user_id=%s ORDER BY created_at DESC",
            (user_id,)
        )
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/mark-notification-read/<int:nid>', methods=['POST'])
@require_auth
def mark_notification_read(nid):
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE Notifications SET is_read=TRUE WHERE notification_id=%s", (nid,)
        )
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/transfer', methods=['POST'])
@require_auth
def transfer_funds():
    try:
        data         = request.get_json()
        from_account = data.get('from_account_id')
        to_account   = data.get('to_account_id')
        amount       = float(data.get('amount', 0))
        description  = data.get('description', 'Fund Transfer')
        if amount <= 0:
            return jsonify({'success': False, 'error': 'Amount must be positive'}), 400
        cursor = mysql.connection.cursor()
        cursor.callproc('TransferFunds', [from_account, to_account, amount, description])
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': 'Transfer completed successfully'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/transfers/<int:account_id>', methods=['GET'])
@require_auth
def get_transfers(account_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT t.*,
                   a1.account_name AS from_account_name,
                   a2.account_name AS to_account_name
            FROM Transfers t
            LEFT JOIN Accounts a1 ON t.from_account_id = a1.account_id
            LEFT JOIN Accounts a2 ON t.to_account_id   = a2.account_id
            WHERE t.from_account_id=%s OR t.to_account_id=%s
            ORDER BY t.transfer_date DESC
        """, (account_id, account_id))
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/set-budget', methods=['POST'])
@require_auth
def set_budget():
    try:
        data          = request.get_json()
        user_id       = data.get('user_id')
        category_id   = data.get('category_id')
        monthly_limit = float(data.get('monthly_limit', 0))
        if monthly_limit <= 0:
            return jsonify({'success': False, 'error': 'Limit must be positive'}), 400
        cursor = mysql.connection.cursor()
        cursor.callproc('SetBudget', [user_id, category_id, monthly_limit])
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': 'Budget set successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/budgets/<int:user_id>', methods=['GET'])
@require_auth
def get_budgets(user_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT b.*, c.category_name
            FROM Budgets b JOIN Categories c ON b.category_id=c.category_id
            WHERE b.user_id=%s
        """, (user_id,))
        budgets = cursor.fetchall()
        for b in budgets:
            cursor.execute(
                "SELECT GetMonthlySpending(%s,%s) AS spent",
                (b['user_id'], b['category_id'])
            )
            spent = float(cursor.fetchone()['spent'] or 0)
            b['amount_spent']     = spent
            b['amount_remaining'] = float(b['monthly_limit']) - spent
        cursor.close()
        return jsonify({'success': True, 'count': len(budgets), 'data': budgets})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/generate-report', methods=['POST'])
@require_admin
def generate_report():
    try:
        data  = request.get_json()
        month = int(data.get('month'))
        year  = int(data.get('year'))
        user_id = data.get('user_id')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        
        if user_id:
            # Generate report for specific user
            cursor.execute("""
                SELECT a.account_id, a.user_id 
                FROM Accounts a 
                WHERE a.user_id = %s
            """, (user_id,))
            accounts = cursor.fetchall()
        else:
            # Generate for all users
            cursor.execute("SELECT account_id, user_id FROM Accounts")
            accounts = cursor.fetchall()
        
        for acc in accounts:
            # Calculate totals for this account
            cursor.execute("""
                SELECT 
                    COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) as total_income,
                    COALESCE(SUM(CASE WHEN t.transaction_type = 'debit' THEN t.amount ELSE 0 END), 0) as total_expense
                FROM Transactions t
                WHERE t.account_id = %s 
                    AND MONTH(t.transaction_date) = %s 
                    AND YEAR(t.transaction_date) = %s
            """, (acc['account_id'], month, year))
            totals = cursor.fetchone()
            
            total_income = float(totals['total_income'] or 0)
            total_expense = float(totals['total_expense'] or 0)
            net_savings = total_income - total_expense
            
            # Insert or update report
            cursor.execute("""
                INSERT INTO Monthly_Reports (account_id, report_month, report_year, total_income, total_expense, net_savings)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                    total_income = VALUES(total_income),
                    total_expense = VALUES(total_expense),
                    net_savings = VALUES(net_savings)
            """, (acc['account_id'], month, year, total_income, total_expense, net_savings))
        
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': f'Report generated for {len(accounts)} account(s)'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/monthly-reports', methods=['GET'])
@require_admin
def get_monthly_reports():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT r.*, a.account_name, u.full_name
            FROM Monthly_Reports r
            JOIN Accounts a ON r.account_id = a.account_id
            JOIN Users u    ON a.user_id    = u.user_id
            ORDER BY r.report_year DESC, r.report_month DESC
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/download-report/<int:report_id>', methods=['GET'])
@require_admin
def download_report(report_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT r.*, a.account_name, u.full_name, u.email
            FROM Monthly_Reports r
            JOIN Accounts a ON r.account_id = a.account_id
            JOIN Users u ON a.user_id = u.user_id
            WHERE r.report_id = %s
        """, (report_id,))
        report = cursor.fetchone()
        cursor.close()
        
        if not report:
            return jsonify({'success': False, 'error': 'Report not found'}), 404
        
        # Generate CSV content
        csv_content = "Report ID,User Name,Email,Account Name,Month,Year,Total Income,Total Expense,Net Savings\n"
        csv_content += f"{report['report_id']},{report['full_name']},{report['email']},{report['account_name']},"
        csv_content += f"{report['report_month']},{report['report_year']},"
        csv_content += f"{report['total_income']},{report['total_expense']},{report['net_savings']}\n"
        
        # Return CSV response
        from flask import Response
        return Response(
            csv_content,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=report_{report_id}.csv'}
        )
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/flagged-transactions', methods=['GET'])
@require_admin
def get_flagged_transactions():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT ft.flag_id, ft.transaction_id, ft.reason,
                   ft.flagged_at, ft.reviewed,
                   t.amount, t.transaction_type, t.description,
                   u.full_name
            FROM Flagged_Transactions ft
            JOIN Transactions t ON ft.transaction_id = t.transaction_id
            JOIN Accounts a     ON t.account_id      = a.account_id
            JOIN Users u        ON a.user_id          = u.user_id
            ORDER BY ft.flagged_at DESC
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/review-flag/<int:flag_id>', methods=['POST'])
@require_admin
def review_flag(flag_id):
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE Flagged_Transactions SET reviewed=TRUE WHERE flag_id=%s", (flag_id,)
        )
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/total/<int:account_id>/<string:trans_type>', methods=['GET'])
@require_auth
def get_total(account_id, trans_type):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT CalculateTotalByType(%s,%s) AS total", (account_id, trans_type)
        )
        result = cursor.fetchone()
        cursor.close()
        return jsonify({
            'success':    True,
            'account_id': account_id,
            'type':       trans_type,
            'total':      str(result['total'])
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/account-summary/<int:account_id>', methods=['GET'])
@require_auth
def account_summary(account_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.callproc('GetAccountSummary', [account_id])
        result = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/fraud-flags', methods=['GET'])
@require_admin
def get_fraud_flags():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT ff.*, u.full_name, u.email
            FROM Fraud_Flags ff
            JOIN Users u ON ff.user_id = u.user_id
            ORDER BY ff.flagged_at DESC
        """)
        rows = cursor.fetchall()
        cursor.close()
        return jsonify({'success': True, 'count': len(rows), 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/review-fraud/<int:fraud_id>', methods=['POST'])
@require_admin
def review_fraud_flag(fraud_id):
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("UPDATE Fraud_Flags SET reviewed=TRUE WHERE fraud_id=%s", (fraud_id,))
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': 'Fraud flag reviewed'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/credit-score/<int:user_id>', methods=['GET'])
@require_auth
def get_credit_score(user_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        # Check permission
        if session['role'] != 'admin' and int(session['user_id']) != user_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        cursor.execute("SELECT CalculateCreditScore(%s) AS score", (user_id,))
        score = cursor.fetchone()['score']
        
        # Get user details
        cursor.execute("SELECT full_name FROM Users WHERE user_id=%s", (user_id,))
        user = cursor.fetchone()
        cursor.close()
        
        return jsonify({
            'success': True,
            'score': score,
            'user_name': user['full_name'] if user else 'Unknown',
            'rating': 'Excellent' if score >= 750 else 'Good' if score >= 650 else 'Fair' if score >= 500 else 'Poor'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)