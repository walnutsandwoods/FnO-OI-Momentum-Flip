# -*- coding: utf-8 -*-
"""
Database Handler for the OI Momentum Scanner.

This module manages all interactions with the SQLite database,
including storing, retrieving, and cleaning up OI data.
"""
import sqlite3
import logging
from datetime import datetime, timedelta
import pandas as pd

# --- Constants ---
DB_NAME = "oi_scanner_data.db"
logger = logging.getLogger(__name__)

def get_db_connection():
    """Establishes and returns a database connection."""
    conn = sqlite3.connect(DB_NAME, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    return conn

def initialize_db():
    """
    Initializes the database and creates the 'oi_history' table if it doesn't exist.
    Adds indexes for faster queries.
    """
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Create table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS oi_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    stock_symbol TEXT NOT NULL,
                    expiry TEXT NOT NULL,
                    strike INTEGER NOT NULL,
                    oi_ce INTEGER NOT NULL,
                    oi_pe INTEGER NOT NULL
                )
            """)
            # Create indexes for faster lookups
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_oi_history_timestamp ON oi_history (timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_oi_history_lookup ON oi_history (stock_symbol, strike, timestamp)")
            conn.commit()
            logger.info(f"Database '{DB_NAME}' initialized successfully.")
    except sqlite3.Error as e:
        logger.error(f"Database error during initialization: {e}", exc_info=True)
        raise

def save_oi_data(stock_symbol: str, chain_df: pd.DataFrame):
    """
    Saves the provided option chain DataFrame to the database.

    Args:
        stock_symbol (str): The symbol of the stock (e.g., 'RELIANCE').
        chain_df (pd.DataFrame): The option chain data.
    """
    if chain_df is None or chain_df.empty:
        return

    now = datetime.now()
    records_to_insert = []
    for strike, row in chain_df.iterrows():
        records_to_insert.append((
            now,
            stock_symbol,
            row['expiry'],
            strike,
            row['oi_ce'],
            row['oi_pe']
        ))

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "INSERT INTO oi_history (timestamp, stock_symbol, expiry, strike, oi_ce, oi_pe) VALUES (?, ?, ?, ?, ?, ?)",
                records_to_insert
            )
            conn.commit()
            logger.info(f"Saved {len(records_to_insert)} OI records for {stock_symbol}.")
    except sqlite3.Error as e:
        logger.error(f"Failed to save OI data for {stock_symbol}: {e}", exc_info=True)

def get_oi_history(stock_symbol: str, strike: int, start_time: datetime) -> list[sqlite3.Row]:
    """
    Retrieves historical OI data for a specific stock and strike from a given start time.

    Args:
        stock_symbol (str): The stock symbol.
        strike (int): The strike price.
        start_time (datetime): The start of the lookback window.

    Returns:
        A list of database rows (like dictionaries) with historical data.
    """
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT timestamp, oi_ce, oi_pe FROM oi_history
                WHERE stock_symbol = ? AND strike = ? AND timestamp >= ?
                ORDER BY timestamp ASC
                """,
                (stock_symbol, strike, start_time)
            )
            return cursor.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Failed to get OI history for {stock_symbol} {strike}: {e}", exc_info=True)
        return []

def cleanup_old_data(days_to_keep: int = 2):
    """
    Removes records from the database older than a specified number of days.
    """
    cutoff_date = datetime.now() - timedelta(days=days_to_keep)
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM oi_history WHERE timestamp < ?", (cutoff_date,))
            count_before = cursor.fetchone()[0]

            if count_before > 0:
                cursor.execute("DELETE FROM oi_history WHERE timestamp < ?", (cutoff_date,))
                conn.commit()
                logger.info(f"Database cleanup: Removed {cursor.rowcount} records older than {cutoff_date.strftime('%Y-%m-%d')}.")
            else:
                logger.info("Database cleanup: No old records to remove.")
    except sqlite3.Error as e:
        logger.error(f"Failed to clean up old database records: {e}", exc_info=True)

if __name__ == '__main__':
    # Example Usage
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("Testing Database Handler...")
    initialize_db()

    # Create dummy data
    dummy_data = {
        'strike': [2400, 2500],
        'expiry': ['2023-10-26', '2023-10-26'],
        'oi_ce': [10000, 5000],
        'oi_pe': [8000, 12000]
    }
    dummy_df = pd.DataFrame(dummy_data).set_index('strike')

    # Test save
    save_oi_data("RELIANCE", dummy_df)

    # Test retrieve
    four_hours_ago = datetime.now() - timedelta(hours=4)
    history = get_oi_history("RELIANCE", 2400, four_hours_ago)
    print(f"\nRetrieved history for RELIANCE 2400: {len(history)} records")
    if history:
        for row in history:
            print(dict(row))

    # Test cleanup
    print("\nTesting cleanup (will only work if you run this 2+ days after first run)...")
    cleanup_old_data(days_to_keep=2)

    logger.info("Database handler test finished.")
