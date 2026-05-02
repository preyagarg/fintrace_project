# app.py
# This is the heart of the FinTrace backend
# Every URL (API endpoint) is defined here
# Flask receives requests from the browser and talks to MySQL

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from database import mysql, init_db
import MySQLdb

# -----------------------------------------------------------
# CREATE THE FLASK APP
# -----------------------------------------------------------
app = Flask(__name__)

# Allow frontend HTML pages to call these APIs without browser errors
CORS(app)

# Connect the database to this app using our database.py file
init_db(app)


# -----------------------------------------------------------
# ROUTE 1: Home Page (Dashboard)
# When you visit http://localhost:5000 in browser
# -----------------------------------------------------------
@app.route('/')
def home():
    return render_template('dashboard.html')


# -----------------------------------------------------------
# ROUTE 2: View Transactions Page
# When you visit http://localhost:5000/transactions-page
# -----------------------------------------------------------
@app.route('/transactions-page')
def transactions_page():
    return render_template('transactions.html')


# -----------------------------------------------------------
# ROUTE 3: View Audit Log Page
# When you visit http://localhost:5000/audit-page
# -----------------------------------------------------------
@app.route('/audit-page')
def audit_page():
    return render_template('audit.html')


# -----------------------------------------------------------
# ROUTE 4: View Accounts Page
# When you visit http://localhost:5000/accounts-page
# -----------------------------------------------------------
@app.route('/accounts-page')
def accounts_page():
    return render_template('accounts.html')


# -----------------------------------------------------------
# ROUTE 5: View Categories Page
# When you visit http://localhost:5000/categories-page
# -----------------------------------------------------------
@app.route('/categories-page')
def categories_page():
    return render_template('categories.html')


# -----------------------------------------------------------
# ROUTE 6: View Users Page
# When you visit http://localhost:5000/users-page
# -----------------------------------------------------------
@app.route('/users-page')
def users_page():
    return render_template('users.html')


# -----------------------------------------------------------
# API 1: GET all transactions
# Frontend calls: GET http://localhost:5000/api/transactions
# Returns: all transactions as JSON data
# -----------------------------------------------------------
@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    try:
        # Open a cursor — this is like a pointer to run SQL
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # Use our view from the database — already has JOINs built in
        cursor.execute("SELECT * FROM vw_transaction_report ORDER BY transaction_date DESC")

        # Fetch every row returned
        transactions = cursor.fetchall()

        # Close the cursor after we are done
        cursor.close()

        # Send the data back to whoever called this API as JSON
        return jsonify({
            'success': True,
            'count': len(transactions),
            'data': transactions
        })

    except Exception as e:
        # If anything goes wrong, send back the error message
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 2: POST — Add a new transaction
# Frontend calls: POST http://localhost:5000/api/add-transaction
# Sends: account_id, category_id, amount, type, description
# This calls our stored PROCEDURE from the database
# -----------------------------------------------------------
@app.route('/api/add-transaction', methods=['POST'])
def add_transaction():
    try:
        # Read the data sent from the frontend form
        data = request.get_json()

        account_id   = data['account_id']
        category_id  = data['category_id']
        amount       = data['amount']
        trans_type   = data['transaction_type']
        description  = data.get('description', '')

        cursor = mysql.connection.cursor()

        # Call the stored procedure we created in MySQL Workbench
        # This procedure checks balance, inserts transaction, updates balance
        cursor.callproc('AddTransaction', [
            account_id,
            category_id,
            amount,
            trans_type,
            description
        ])

        # Save the changes permanently to the database
        mysql.connection.commit()
        cursor.close()

        return jsonify({
            'success': True,
            'message': 'Transaction added successfully. Audit log updated automatically.'
        })

    except Exception as e:
        # Rollback if something went wrong — undo any partial changes
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 3: GET all audit logs
# Frontend calls: GET http://localhost:5000/api/audit-logs
# Returns: everything in the Audit_Log table
# -----------------------------------------------------------
@app.route('/api/audit-logs', methods=['GET'])
def get_audit_logs():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # Use our audit view from the database
        cursor.execute("SELECT * FROM vw_audit_report")

        logs = cursor.fetchall()
        cursor.close()

        return jsonify({
            'success': True,
            'count': len(logs),
            'data': logs
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 4: GET all users
# Frontend needs this to populate the dropdown when adding transaction
# -----------------------------------------------------------
@app.route('/api/users', methods=['GET'])
def get_users():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT user_id, full_name, role FROM Users")
        users = cursor.fetchall()
        cursor.close()

        return jsonify({'success': True, 'data': users})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 5: GET all accounts
# Frontend needs this to populate account dropdown
# -----------------------------------------------------------
@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT a.account_id, a.account_name, a.balance, u.full_name
            FROM Accounts a
            JOIN Users u ON a.user_id = u.user_id
        """)
        accounts = cursor.fetchall()
        cursor.close()

        return jsonify({'success': True, 'data': accounts})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 6: GET all categories
# Frontend needs this to populate category dropdown
# -----------------------------------------------------------
@app.route('/api/categories', methods=['GET'])
def get_categories():
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM Categories")
        categories = cursor.fetchall()
        cursor.close()

        return jsonify({'success': True, 'data': categories})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 7: GET account summary using our stored PROCEDURE with CURSOR
# This calls GetAccountSummary procedure from MySQL
# -----------------------------------------------------------
@app.route('/api/account-summary/<int:account_id>', methods=['GET'])
def account_summary(account_id):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # Call the stored procedure that uses a cursor internally
        cursor.callproc('GetAccountSummary', [account_id])

        # Fetch the result that the procedure returns
        result = cursor.fetchall()
        cursor.close()

        return jsonify({'success': True, 'data': result})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 8: GET total income or expense using our FUNCTION
# Example: /api/total/1/credit  → total credit for account 1
# -----------------------------------------------------------
@app.route('/api/total/<int:account_id>/<string:trans_type>', methods=['GET'])
def get_total(account_id, trans_type):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # Call the stored function we created in MySQL
        cursor.execute(
            "SELECT CalculateTotalByType(%s, %s) AS total",
            (account_id, trans_type)
        )

        result = cursor.fetchone()
        cursor.close()

        return jsonify({
            'success': True,
            'account_id': account_id,
            'type': trans_type,
            'total': str(result['total'])
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# API 9: DELETE a transaction by ID
# Frontend calls: DELETE http://localhost:5000/api/delete-transaction/3
# The audit trigger fires automatically on delete
# -----------------------------------------------------------
@app.route('/api/delete-transaction/<int:transaction_id>', methods=['DELETE'])
def delete_transaction(transaction_id):
    try:
        cursor = mysql.connection.cursor()

        # Delete the transaction — audit trigger fires automatically
        cursor.execute(
            "DELETE FROM Transactions WHERE transaction_id = %s",
            (transaction_id,)
        )

        mysql.connection.commit()
        cursor.close()

        return jsonify({
            'success': True,
            'message': f'Transaction {transaction_id} deleted. Audit log updated automatically.'
        })

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# -----------------------------------------------------------
# START THE SERVER
# Run this file → server starts at http://localhost:5000
# -----------------------------------------------------------
if __name__ == '__main__':
    # debug=True means the server restarts automatically when you save changes
    app.run(debug=True, port=5000)