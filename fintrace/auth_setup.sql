-- =======================================
-- FinTrace Demo Login Setup
-- NO password_hash column needed!
-- Just use password: "password123" for ALL users
-- =======================================

-- The login endpoint now checks:
-- 1. Does the email exist in Users table?
-- 2. Is the password == "password123"?
-- That's it! Simplest possible for demo.

-- No SQL changes needed - login is hardcoded in app.py
-- Just make sure these users exist (they should from your original SQL):

SELECT user_id, full_name, email, role FROM Users;

-- That's all! Just start Flask and login with:
-- Email: rahul@gmail.com (or any email in Users table)
-- Password: password123