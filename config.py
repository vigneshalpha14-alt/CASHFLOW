import os


class Config:
    """Application configuration for CashFlow Digital Wallet."""

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SECRET_KEY = os.environ.get("CASHFLOW_SECRET_KEY", "cashflow-dev-secret-key-change-in-prod")
    DATABASE_PATH = os.environ.get(
        "CASHFLOW_DB_PATH", os.path.join(BASE_DIR, "cashflow.db")
    )

    # Wallet & security thresholds (stored in paise: 100 paise = ₹1.00)
    MIN_TRANSACTION_PAISE = 100              # ₹1.00 minimum
    MAX_SINGLE_TRANSACTION_PAISE = 10000000  # ₹1,00,000.00 maximum per tx
    SUSPICIOUS_AMOUNT_THRESHOLD_PAISE = 2500000  # ₹25,000.00 triggers suspicious flag
    FAILED_ATTEMPT_THRESHOLD = 3             # 3 failed attempts in recent window triggers alert
    DEFAULT_LOW_BALANCE_THRESHOLD_PAISE = 50000  # ₹500.00 default low balance alert

    # Undo eligibility window / rules
    MAX_UNDO_STACK_SIZE = 50
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
