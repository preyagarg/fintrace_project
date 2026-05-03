"""
Run this script ONCE to update all existing users with password hash
This will allow login with password: password123
"""
from werkzeug.security import generate_password_hash
from database import mysql, init_db
from flask import Flask

app = Flask(__name__)
init_db(app)

with app.app_context():
    cur = mysql.connection.cursor()
    
    # Generate hash for "password123"
    password_hash = generate_password_hash('password123')
    print(f"Generated hash: {password_hash}\n")
    
    # Update all existing users
    cur.execute("UPDATE Users SET password_hash = %s", (password_hash,))
    mysql.connection.commit()
    
    # Verify
    cur.execute("SELECT user_id, full_name, email, password_hash FROM Users")
    users = cur.fetchall()
    
    print("Updated users:")
    for u in users:
        status = "OK" if u['password_hash'] else "MISSING"
        print(f"  {u['email']} - Hash: {status}")
    
    cur.close()
    print("\nDone! You can now login with password: password123")
