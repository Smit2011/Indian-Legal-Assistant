"""
Database Module for Indian Legal Assistant
Handles MySQL database operations for user authentication
"""
import mysql.connector
from mysql.connector import pooling
from typing import Optional, Dict, Any
import hashlib
import secrets
from datetime import datetime, timedelta
import os

# Database Configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),  # Default XAMPP has no password
    "database": os.getenv("DB_NAME", "legal_assistant"),
}

# Connection Pool
connection_pool = None


def init_database():
    """Initialize the database and create tables if they don't exist"""
    global connection_pool
    
    try:
        # First, create database if it doesn't exist
        temp_conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            port=DB_CONFIG["port"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"]
        )
        cursor = temp_conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.close()
        temp_conn.close()
        
        # Create connection pool
        connection_pool = pooling.MySQLConnectionPool(
            pool_name="legal_assistant_pool",
            pool_size=5,
            pool_reset_session=True,
            **DB_CONFIG
        )
        
        # Create tables
        create_tables()
        print("✅ Database initialized successfully")
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False


def get_connection():
    """Get a connection from the pool"""
    global connection_pool
    if connection_pool is None:
        init_database()
    return connection_pool.get_connection()


def create_tables():
    """Create necessary tables for authentication"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            full_name VARCHAR(255) NOT NULL,
            phone VARCHAR(20),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE,
            last_login TIMESTAMP NULL
        )
    """)
    
    # Sessions table for token management
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token VARCHAR(255) UNIQUE NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_valid BOOLEAN DEFAULT TRUE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    
    # Query history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS query_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT,
            language VARCHAR(20),
            act_filter VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # Password reset OTP table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_otp (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            otp_hash VARCHAR(255) NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            attempts INT DEFAULT 0,
            max_attempts INT DEFAULT 5,
            is_verified BOOLEAN DEFAULT FALSE,
            is_used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    cursor.close()
    conn.close()
    print("✅ Tables created successfully")


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with salt"""
    salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{password_hash}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against stored hash"""
    try:
        salt, password_hash = stored_hash.split(":")
        return hashlib.sha256((password + salt).encode()).hexdigest() == password_hash
    except:
        return False


def generate_session_token() -> str:
    """Generate a secure session token"""
    return secrets.token_urlsafe(32)


# ============ User Operations ============

def create_user(email: str, password: str, full_name: str, phone: str = None) -> Dict[str, Any]:
    """Create a new user"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check if email already exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return {"success": False, "error": "Email already registered"}
        
        # Create user
        password_hash = hash_password(password)
        cursor.execute("""
            INSERT INTO users (email, password_hash, full_name, phone)
            VALUES (%s, %s, %s, %s)
        """, (email, password_hash, full_name, phone))
        
        conn.commit()
        user_id = cursor.lastrowid
        
        return {
            "success": True,
            "user_id": user_id,
            "message": "User registered successfully"
        }
        
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        cursor.close()
        conn.close()


def reset_user_password(email: str, new_password: str) -> Dict[str, Any]:
    """Reset a user's password by email"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Check if user exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            return {"success": False, "error": "No account found with that email address"}

        # Update password
        password_hash = hash_password(new_password)
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE email = %s",
            (password_hash, email)
        )

        # Invalidate all existing sessions for this user (force re-login)
        cursor.execute("DELETE FROM sessions WHERE user_id = %s", (user["id"],))

        conn.commit()
        return {"success": True, "message": "Password reset successfully"}

    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        cursor.close()
        conn.close()


# ============ OTP Operations ============

def generate_otp(length: int = 6) -> str:
    """Generate a secure numeric OTP"""
    import random
    return ''.join([str(random.SystemRandom().randint(0, 9)) for _ in range(length)])


def hash_otp(otp: str) -> str:
    """Hash an OTP for secure storage"""
    return hashlib.sha256(otp.encode()).hexdigest()


def create_otp_record(email: str) -> Dict[str, Any]:
    """Create an OTP record for password reset. Returns OTP (plaintext) on success."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Find user by email (don't reveal if email exists to caller)
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            return {"success": False, "reason": "no_user"}

        user_id = user["id"]

        # Rate-limit: max 5 OTP requests per hour per user
        cursor.execute("""
            SELECT COUNT(*) AS cnt FROM password_reset_otp
            WHERE user_id = %s AND created_at > DATE_SUB(NOW(), INTERVAL 1 HOUR)
        """, (user_id,))
        row = cursor.fetchone()
        if row and row["cnt"] >= 5:
            return {"success": False, "reason": "rate_limited"}

        # Invalidate any previous un-used OTPs for this user
        cursor.execute("""
            UPDATE password_reset_otp SET is_used = TRUE
            WHERE user_id = %s AND is_used = FALSE
        """, (user_id,))

        # Generate new OTP
        otp = generate_otp(6)
        otp_hashed = hash_otp(otp)
        expires_at = datetime.now() + timedelta(minutes=10)

        cursor.execute("""
            INSERT INTO password_reset_otp (user_id, otp_hash, expires_at)
            VALUES (%s, %s, %s)
        """, (user_id, otp_hashed, expires_at))

        conn.commit()

        return {"success": True, "otp": otp, "email": email, "otp_id": cursor.lastrowid}

    except Exception as e:
        conn.rollback()
        return {"success": False, "reason": "error", "error": str(e)}
    finally:
        cursor.close()
        conn.close()


def verify_otp_record(email: str, otp: str) -> Dict[str, Any]:
    """Verify an OTP for the given email. Returns otp_id on success."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Find user
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            return {"success": False, "error": "Invalid OTP"}

        user_id = user["id"]

        # Get the latest active (unused, un-expired) OTP
        cursor.execute("""
            SELECT id, otp_hash, expires_at, attempts, max_attempts, is_verified, is_used
            FROM password_reset_otp
            WHERE user_id = %s AND is_used = FALSE
            ORDER BY created_at DESC LIMIT 1
        """, (user_id,))
        record = cursor.fetchone()

        if not record:
            return {"success": False, "error": "No active OTP found. Please request a new one."}

        otp_id = record["id"]

        # Check if already used or verified
        if record["is_used"]:
            return {"success": False, "error": "OTP has already been used. Please request a new one."}

        # Check expiry
        if datetime.now() > record["expires_at"]:
            cursor.execute("UPDATE password_reset_otp SET is_used = TRUE WHERE id = %s", (otp_id,))
            conn.commit()
            return {"success": False, "error": "OTP has expired. Please request a new one."}

        # Check attempt limit
        if record["attempts"] >= record["max_attempts"]:
            cursor.execute("UPDATE password_reset_otp SET is_used = TRUE WHERE id = %s", (otp_id,))
            conn.commit()
            return {"success": False, "error": "Too many failed attempts. Please request a new OTP."}

        # Verify OTP hash
        if hash_otp(otp) != record["otp_hash"]:
            cursor.execute(
                "UPDATE password_reset_otp SET attempts = attempts + 1 WHERE id = %s",
                (otp_id,)
            )
            conn.commit()
            remaining = record["max_attempts"] - record["attempts"] - 1
            return {"success": False, "error": f"Invalid OTP. {remaining} attempt(s) remaining."}

        # OTP is valid — mark as verified (but not yet used, until password is actually reset)
        cursor.execute(
            "UPDATE password_reset_otp SET is_verified = TRUE WHERE id = %s",
            (otp_id,)
        )
        conn.commit()

        return {"success": True, "otp_id": otp_id, "email": email}

    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        cursor.close()
        conn.close()


def reset_password_with_otp(email: str, new_password: str) -> Dict[str, Any]:
    """Reset password only if there's a verified OTP for this email."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            return {"success": False, "error": "Invalid request"}

        user_id = user["id"]

        # Check for a verified, unused OTP
        cursor.execute("""
            SELECT id FROM password_reset_otp
            WHERE user_id = %s AND is_verified = TRUE AND is_used = FALSE
            ORDER BY created_at DESC LIMIT 1
        """, (user_id,))
        otp_record = cursor.fetchone()

        if not otp_record:
            return {"success": False, "error": "No verified OTP session. Please verify your OTP first."}

        # Update password
        password_hash = hash_password(new_password)
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user_id))

        # Invalidate the OTP
        cursor.execute("UPDATE password_reset_otp SET is_used = TRUE WHERE id = %s", (otp_record["id"],))

        # Invalidate all existing sessions (force re-login)
        cursor.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))

        conn.commit()
        return {"success": True, "message": "Password reset successfully"}

    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        cursor.close()
        conn.close()


def authenticate_user(email: str, password: str) -> Dict[str, Any]:
    """Authenticate a user and create a session"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Find user
        cursor.execute("""
            SELECT id, email, password_hash, full_name, is_active
            FROM users WHERE email = %s
        """, (email,))
        user = cursor.fetchone()
        
        if not user:
            return {"success": False, "error": "Invalid email or password"}
        
        if not user["is_active"]:
            return {"success": False, "error": "Account is deactivated"}
        
        # Verify password
        if not verify_password(password, user["password_hash"]):
            return {"success": False, "error": "Invalid email or password"}
        
        # Create session token
        token = generate_session_token()
        expires_at = datetime.now() + timedelta(days=7)
        
        cursor.execute("""
            INSERT INTO sessions (user_id, token, expires_at)
            VALUES (%s, %s, %s)
        """, (user["id"], token, expires_at))
        
        # Update last login
        cursor.execute("""
            UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s
        """, (user["id"],))
        
        conn.commit()
        
        return {
            "success": True,
            "token": token,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "full_name": user["full_name"]
            },
            "expires_at": expires_at.isoformat()
        }
        
    except Exception as e:
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        cursor.close()
        conn.close()


def validate_session(token: str) -> Optional[Dict[str, Any]]:
    """Validate a session token and return user info"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT s.user_id, s.expires_at, s.is_valid,
                   u.email, u.full_name, u.is_active
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = %s
        """, (token,))
        session = cursor.fetchone()
        
        if not session:
            return None
        
        if not session["is_valid"] or not session["is_active"]:
            return None
        
        if session["expires_at"] < datetime.now():
            # Invalidate expired session
            cursor.execute("UPDATE sessions SET is_valid = FALSE WHERE token = %s", (token,))
            conn.commit()
            return None
        
        return {
            "user_id": session["user_id"],
            "email": session["email"],
            "full_name": session["full_name"]
        }
        
    except Exception as e:
        return None
    finally:
        cursor.close()
        conn.close()


def logout_user(token: str) -> bool:
    """Invalidate a session token"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("UPDATE sessions SET is_valid = FALSE WHERE token = %s", (token,))
        conn.commit()
        return True
    except:
        return False
    finally:
        cursor.close()
        conn.close()


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    """Get user details by ID"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT id, email, full_name, phone, created_at, last_login
            FROM users WHERE id = %s AND is_active = TRUE
        """, (user_id,))
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


# ============ Query History Operations ============

def save_query_history(user_id: int, question: str, answer: str, language: str = None, act_filter: str = None):
    """Save a query to user's history"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO query_history (user_id, question, answer, language, act_filter)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, question, answer, language, act_filter))
        conn.commit()
        return True
    except:
        return False
    finally:
        cursor.close()
        conn.close()


def get_query_history(user_id: int, limit: int = 20) -> list:
    """Get user's query history"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT question, answer, language, act_filter, created_at
            FROM query_history
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s
        """, (user_id, limit))
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    # Test database connection
    print("Testing database connection...")
    if init_database():
        print("✅ Database test successful!")
        
        # Test user creation
        result = create_user("test@example.com", "password123", "Test User", "9876543210")
        print(f"Create user: {result}")
        
        if result.get("success"):
            # Test authentication
            auth = authenticate_user("test@example.com", "password123")
            print(f"Authentication: {auth}")
