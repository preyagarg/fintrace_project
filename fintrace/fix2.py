from werkzeug.security import generate_password_hash
from database import mysql, init_db
from flask import Flask
import MySQLdb

app = Flask(__name__)
init_db(app)

with app.app_context():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Generate hash for "password123"
    password_hash = generate_password_hash('password123')
    print("Generated hash, updating users...")
    
    # Update all existing users
    cur.execute("UPDATE Users SET password_hash = %s", (password_hash,))
    mysql.connection.commit()
    
    # Verify
    cur.execute("SELECT user_id, full_name, email, password_hash FROM Users")
    users = cur.fetchall()
    
    print("\nUpdated users:")
    for u in users:
        status = "OK" if u['password_hash'] else "MISSING"
        print("  " + u['email'] + " - " + status)
    
    cur.close()
    print("\nDone! You can now login with password: password123")
