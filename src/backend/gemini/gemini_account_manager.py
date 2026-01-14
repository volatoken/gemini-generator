"""
Gemini Account Manager
Manages multiple Gemini Student Pro accounts with encrypted credentials,
session storage, and rotation logic for rate limiting.
"""

import json
import sqlite3
import base64
import hashlib
import os
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional, List
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import logging

logger = logging.getLogger(__name__)


@dataclass
class GeminiAccount:
    """Represents a Gemini account with session data"""
    id: str
    email: str
    encrypted_cookies: str = ""
    session_data: Dict[str, Any] = field(default_factory=dict)
    daily_usage: int = 0
    daily_limit: int = 100  # Default limit, adjustable per account
    last_used: Optional[str] = None
    last_reset: Optional[str] = None
    status: str = "active"  # active, rate_limited, error, needs_login
    error_message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def is_available(self) -> bool:
        """Check if account is available for use"""
        if self.status != "active":
            return False
        
        # Check daily limit
        if self.daily_usage >= self.daily_limit:
            return False
        
        # Check if daily reset needed (new day)
        if self.last_reset:
            last_reset_date = datetime.fromisoformat(self.last_reset).date()
            if last_reset_date < datetime.now().date():
                return True  # Will reset on next use
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GeminiAccount":
        return cls(**data)


class EncryptionHelper:
    """Helper class for encrypting/decrypting sensitive data"""
    
    def __init__(self, master_password: str = None):
        # Use environment variable or default key derivation
        self.master_password = master_password or os.getenv("GEMINI_MASTER_KEY", "gemini-generator-default-key")
        self._fernet = self._create_fernet()
    
    def _create_fernet(self) -> Fernet:
        """Create Fernet instance from master password"""
        salt = b"gemini-generator-salt-v1"  # Static salt for consistent key derivation
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(self.master_password.encode()))
        return Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt string data"""
        return self._fernet.encrypt(data.encode()).decode()
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt string data"""
        return self._fernet.decrypt(encrypted_data.encode()).decode()


class AccountManager:
    """
    Manages Gemini accounts with:
    - Encrypted credential storage
    - Session/cookie persistence
    - Account rotation with rate limiting
    - Usage tracking
    """
    
    def __init__(self, db_path: str = None, master_password: str = None):
        self.db_path = db_path or str(Path.home() / ".gemini-generator" / "accounts.db")
        self.encryption = EncryptionHelper(master_password)
        self._ensure_db()
        self._accounts_cache: Dict[str, GeminiAccount] = {}
        self._rotation_lock = asyncio.Lock()
        self._current_index = 0
    
    def _ensure_db(self):
        """Initialize SQLite database"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                encrypted_cookies TEXT,
                session_data TEXT,
                daily_usage INTEGER DEFAULT 0,
                daily_limit INTEGER DEFAULT 100,
                last_used TEXT,
                last_reset TEXT,
                status TEXT DEFAULT 'active',
                error_message TEXT,
                created_at TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT,
                action TEXT,
                prompt TEXT,
                result TEXT,
                timestamp TEXT,
                FOREIGN KEY (account_id) REFERENCES accounts(id)
            )
        """)
        
        conn.commit()
        conn.close()
        logger.info(f"Database initialized at {self.db_path}")
    
    def add_account(self, email: str, cookies: List[Dict] = None) -> GeminiAccount:
        """Add a new Gemini account"""
        account_id = hashlib.md5(email.encode()).hexdigest()[:12]
        
        encrypted_cookies = ""
        if cookies:
            encrypted_cookies = self.encryption.encrypt(json.dumps(cookies))
        
        account = GeminiAccount(
            id=account_id,
            email=email,
            encrypted_cookies=encrypted_cookies,
            status="needs_login" if not cookies else "active"
        )
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO accounts 
                (id, email, encrypted_cookies, session_data, daily_usage, daily_limit,
                 last_used, last_reset, status, error_message, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                account.id, account.email, account.encrypted_cookies,
                json.dumps(account.session_data), account.daily_usage, account.daily_limit,
                account.last_used, account.last_reset, account.status,
                account.error_message, account.created_at
            ))
            conn.commit()
            logger.info(f"Added account: {email}")
        finally:
            conn.close()
        
        self._accounts_cache[account_id] = account
        return account
    
    def get_account(self, account_id: str) -> Optional[GeminiAccount]:
        """Get account by ID"""
        if account_id in self._accounts_cache:
            return self._accounts_cache[account_id]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            account = self._row_to_account(row)
            self._accounts_cache[account_id] = account
            return account
        return None
    
    def get_all_accounts(self) -> List[GeminiAccount]:
        """Get all accounts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM accounts ORDER BY email")
        rows = cursor.fetchall()
        conn.close()
        
        accounts = [self._row_to_account(row) for row in rows]
        for acc in accounts:
            self._accounts_cache[acc.id] = acc
        return accounts
    
    def _row_to_account(self, row) -> GeminiAccount:
        """Convert database row to GeminiAccount"""
        return GeminiAccount(
            id=row[0],
            email=row[1],
            encrypted_cookies=row[2] or "",
            session_data=json.loads(row[3]) if row[3] else {},
            daily_usage=row[4] or 0,
            daily_limit=row[5] or 100,
            last_used=row[6],
            last_reset=row[7],
            status=row[8] or "active",
            error_message=row[9] or "",
            created_at=row[10] or datetime.now().isoformat()
        )
    
    async def get_available_account(self) -> Optional[GeminiAccount]:
        """
        Get next available account using round-robin rotation.
        Skips rate-limited or errored accounts.
        """
        async with self._rotation_lock:
            accounts = self.get_all_accounts()
            if not accounts:
                logger.warning("No accounts available")
                return None
            
            # Try each account in rotation
            for _ in range(len(accounts)):
                account = accounts[self._current_index % len(accounts)]
                self._current_index += 1
                
                # Reset daily usage if new day
                self._check_daily_reset(account)
                
                if account.is_available():
                    logger.info(f"Selected account: {account.email} (usage: {account.daily_usage}/{account.daily_limit})")
                    return account
            
            logger.warning("All accounts are rate-limited or unavailable")
            return None
    
    def _check_daily_reset(self, account: GeminiAccount):
        """Reset daily usage if it's a new day"""
        today = datetime.now().date().isoformat()
        
        if account.last_reset != today:
            account.daily_usage = 0
            account.last_reset = today
            if account.status == "rate_limited":
                account.status = "active"
            self.update_account(account)
    
    def update_account(self, account: GeminiAccount):
        """Update account in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE accounts SET
                encrypted_cookies = ?, session_data = ?, daily_usage = ?,
                daily_limit = ?, last_used = ?, last_reset = ?,
                status = ?, error_message = ?
            WHERE id = ?
        """, (
            account.encrypted_cookies,
            json.dumps(account.session_data),
            account.daily_usage,
            account.daily_limit,
            account.last_used,
            account.last_reset,
            account.status,
            account.error_message,
            account.id
        ))
        
        conn.commit()
        conn.close()
        self._accounts_cache[account.id] = account
    
    def update_usage(self, account_id: str, prompt: str = "", result: str = "success"):
        """Update usage after generating an image"""
        account = self.get_account(account_id)
        if account:
            account.daily_usage += 1
            account.last_used = datetime.now().isoformat()
            
            # Check if rate limited
            if account.daily_usage >= account.daily_limit:
                account.status = "rate_limited"
                logger.warning(f"Account {account.email} reached daily limit")
            
            self.update_account(account)
            
            # Log usage
            self._log_usage(account_id, "generate", prompt, result)
    
    def _log_usage(self, account_id: str, action: str, prompt: str, result: str):
        """Log usage to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO usage_logs (account_id, action, prompt, result, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (account_id, action, prompt[:500], result, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def update_cookies(self, account_id: str, cookies: List[Dict]):
        """Update session cookies for an account"""
        account = self.get_account(account_id)
        if account:
            account.encrypted_cookies = self.encryption.encrypt(json.dumps(cookies))
            account.status = "active"
            self.update_account(account)
            logger.info(f"Updated cookies for {account.email}")
    
    def get_decrypted_cookies(self, account_id: str) -> List[Dict]:
        """Get decrypted cookies for browser session"""
        account = self.get_account(account_id)
        if account and account.encrypted_cookies:
            try:
                return json.loads(self.encryption.decrypt(account.encrypted_cookies))
            except Exception as e:
                logger.error(f"Failed to decrypt cookies: {e}")
        return []
    
    def delete_account(self, account_id: str) -> bool:
        """Delete an account"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        deleted = cursor.rowcount > 0
        
        conn.commit()
        conn.close()
        
        if account_id in self._accounts_cache:
            del self._accounts_cache[account_id]
        
        logger.info(f"Deleted account: {account_id}")
        return deleted
    
    def set_account_error(self, account_id: str, error_message: str):
        """Mark account as errored"""
        account = self.get_account(account_id)
        if account:
            account.status = "error"
            account.error_message = error_message
            self.update_account(account)
            logger.error(f"Account {account.email} error: {error_message}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get overall account statistics"""
        accounts = self.get_all_accounts()
        
        return {
            "total_accounts": len(accounts),
            "active": sum(1 for a in accounts if a.status == "active"),
            "rate_limited": sum(1 for a in accounts if a.status == "rate_limited"),
            "needs_login": sum(1 for a in accounts if a.status == "needs_login"),
            "errored": sum(1 for a in accounts if a.status == "error"),
            "total_usage_today": sum(a.daily_usage for a in accounts),
            "total_capacity_today": sum(a.daily_limit for a in accounts),
        }
