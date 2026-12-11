-- CashFlow Digital Wallet Transaction Management System
-- SQLite Database Schema (All monetary values stored in integer paise: 1 INR = 100 paise)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    low_balance_threshold_paise INTEGER NOT NULL DEFAULT 50000 CHECK (low_balance_threshold_paise >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS wallets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    wallet_code TEXT NOT NULL UNIQUE,
    balance_paise INTEGER NOT NULL DEFAULT 0 CHECK (balance_paise >= 0),
    currency TEXT NOT NULL DEFAULT 'INR',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_ref TEXT NOT NULL UNIQUE,
    sender_wallet_id INTEGER,
    receiver_wallet_id INTEGER,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    tx_type TEXT NOT NULL CHECK (tx_type IN ('Money Added', 'Money Sent', 'Money Received', 'Money Withdrawn')),
    category TEXT NOT NULL DEFAULT 'General',
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Successful' CHECK (status IN ('Successful', 'Pending', 'Failed')),
    idempotency_key TEXT UNIQUE,
    is_suspicious INTEGER NOT NULL DEFAULT 0 CHECK (is_suspicious IN (0, 1)),
    suspicious_reason TEXT DEFAULT '',
    reversed_tx_id INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (sender_wallet_id) REFERENCES wallets(id) ON DELETE SET NULL,
    FOREIGN KEY (receiver_wallet_id) REFERENCES wallets(id) ON DELETE SET NULL,
    FOREIGN KEY (reversed_tx_id) REFERENCES transactions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    tx_id INTEGER,
    notif_type TEXT NOT NULL DEFAULT 'system' CHECK (
        notif_type IN ('received', 'sent', 'success', 'failed', 'low_balance', 'security', 'system')
    ),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (tx_id) REFERENCES transactions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS pending_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_id INTEGER NOT NULL UNIQUE,
    sender_wallet_id INTEGER,
    receiver_wallet_id INTEGER,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    priority INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 10),
    category TEXT NOT NULL DEFAULT 'Transfer',
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Processed', 'Cancelled')),
    enqueued_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    processed_at TEXT,
    FOREIGN KEY (tx_id) REFERENCES transactions(id) ON DELETE CASCADE,
    FOREIGN KEY (sender_wallet_id) REFERENCES wallets(id) ON DELETE SET NULL,
    FOREIGN KEY (receiver_wallet_id) REFERENCES wallets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    admin_level TEXT NOT NULL DEFAULT 'superadmin' CHECK (admin_level IN ('superadmin', 'moderator')),
    department TEXT NOT NULL DEFAULT 'Operations & Risk',
    notes TEXT DEFAULT '',
    last_audit_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS undo_stack_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    tx_id INTEGER NOT NULL UNIQUE,
    operation_label TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    is_undone INTEGER NOT NULL DEFAULT 0 CHECK (is_undone IN (0, 1)),
    reversal_tx_id INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    undone_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (tx_id) REFERENCES transactions(id) ON DELETE CASCADE,
    FOREIGN KEY (reversal_tx_id) REFERENCES transactions(id) ON DELETE SET NULL
);

-- Indexes for fast lookups and analytics queries
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_wallets_code ON wallets(wallet_code);
CREATE INDEX IF NOT EXISTS idx_wallets_user ON wallets(user_id);
CREATE INDEX IF NOT EXISTS idx_tx_ref ON transactions(tx_ref);
CREATE INDEX IF NOT EXISTS idx_tx_sender ON transactions(sender_wallet_id);
CREATE INDEX IF NOT EXISTS idx_tx_receiver ON transactions(receiver_wallet_id);
CREATE INDEX IF NOT EXISTS idx_tx_status ON transactions(status);
CREATE INDEX IF NOT EXISTS idx_tx_created ON transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_tx_amount ON transactions(amount_paise);
CREATE INDEX IF NOT EXISTS idx_notif_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_pending_status ON pending_transactions(status, enqueued_at);
CREATE INDEX IF NOT EXISTS idx_undo_user ON undo_stack_entries(user_id, is_undone, id);
