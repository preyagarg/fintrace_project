# Generate password hashes for FinTrace users
# Run this script ONCE, then copy the hashes to auth_setup.sql

from werkzeug.security import generate_password_hash

password = "password123"  # Demo password for all users

hashes = generate_password_hash(password)
print("Password hash for database:")
print(hashes)
print("\nSQL to run:")
print(f"UPDATE Users SET password_hash = '{hashes}' WHERE email = 'rahul@gmail.com';")
print(f"UPDATE Users SET password_hash = '{hashes}' WHERE email = 'priya@gmail.com';")
print(f"UPDATE Users SET password_hash = '{hashes}' WHERE email = 'arjun@gmail.com';")