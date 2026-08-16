# ============================================================
# DATABASE
# ============================================================

import sqlite3
import pandas as pd

from config import DATABASE_FILE


def get_connection():
    """
    Create SQLite connection.
    """

    return sqlite3.connect(
        DATABASE_FILE,
        check_same_thread=False
    )


def initialize_database():
    """
    Create transaction table.
    """

    connection = get_connection()

    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            transaction_id TEXT,

            customer_id TEXT,

            name TEXT,

            card_last4 TEXT,

            phone TEXT,

            transaction_time TEXT,

            amount REAL,

            location TEXT,

            transaction_type TEXT,

            is_fraud INTEGER,

            rule_score REAL,

            ml_probability REAL,

            combined_score REAL,

            final_status TEXT,

            amount_ratio REAL,

            max_amount_ratio REAL,

            high_amount INTEGER,

            very_high_amount INTEGER,

            location_mismatch INTEGER,

            unusual_hour INTEGER,

            velocity_count INTEGER,

            rapid_transaction INTEGER,

            alert_sent INTEGER DEFAULT 0,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    connection.commit()

    connection.close()


def save_transaction(
    transaction,
    rule_result,
    ml_result,
    combined_score,
    final_status,
    alert_sent=False
):
    """
    Save complete transaction analysis.
    """

    connection = get_connection()

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO transactions (

            transaction_id,
            customer_id,
            name,
            card_last4,
            phone,
            transaction_time,
            amount,
            location,
            transaction_type,
            is_fraud,

            rule_score,
            ml_probability,
            combined_score,
            final_status,

            amount_ratio,
            max_amount_ratio,

            high_amount,
            very_high_amount,

            location_mismatch,
            unusual_hour,

            velocity_count,
            rapid_transaction,

            alert_sent
        )

        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?,
                ?, ?,
                ?, ?,
                ?, ?,
                ?)
        """,

        (
            transaction.get("transaction_id"),
            transaction.get("customer_id"),
            transaction.get("name"),
            transaction.get("card_last4"),
            transaction.get("phone"),

            str(transaction.get("transaction_time")),

            float(transaction.get("amount", 0)),

            transaction.get("location"),

            transaction.get("transaction_type"),

            int(transaction.get("is_fraud", 0)),

            float(rule_result["rule_score"]),

            float(ml_result["ml_probability"]),

            float(combined_score),

            final_status,

            float(rule_result["amount_ratio"]),

            float(rule_result["max_amount_ratio"]),

            int(rule_result["high_amount"]),

            int(rule_result["very_high_amount"]),

            int(rule_result["location_mismatch"]),

            int(rule_result["unusual_hour"]),

            int(rule_result["velocity_count"]),

            int(rule_result["rapid_transaction"]),

            int(alert_sent)
        )
    )

    connection.commit()

    connection.close()


def get_recent_transactions(limit=50):
    """
    Return recent transactions.
    """

    connection = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM transactions
        ORDER BY id DESC
        LIMIT ?
        """,
        connection,
        params=(limit,)
    )

    connection.close()

    return df


def get_statistics():
    """
    Dashboard statistics.
    """

    connection = get_connection()

    cursor = connection.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM transactions"
    )

    total = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE final_status = 'FRAUD'
        """
    )

    fraud = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE final_status = 'LEGITIMATE'
        """
    )

    legitimate = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE alert_sent = 1
        """
    )

    alerts = cursor.fetchone()[0]

    connection.close()

    return {
        "total": total,
        "fraud": fraud,
        "legitimate": legitimate,
        "alerts": alerts
    }