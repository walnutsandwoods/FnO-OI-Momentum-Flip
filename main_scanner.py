# -*- coding: utf-8 -*-
"""
Main Orchestrator for the OI Momentum Scanner.

This script schedules and runs the stock scanning process,
coordinates data fetching, analysis, and alerting. It uses a persistent
database to analyze trends over a longer lookback period.
"""
import schedule
import time
import logging
from datetime import datetime, timedelta, time as dt_time
import sys

# --- Local Imports ---
import config
from kite_data_fetcher import KiteDataFetcher
import telegram_alerter
import database_handler

# --- Global State ---
# This list will be populated by the pre-scan routine at the start of the day.
daily_scan_list = []

# Dictionary to track the timestamp of the last alert for a specific trigger
# to prevent spamming alerts.
# Format: { 'RELIANCE_2400_CE_BULL': datetime_obj, ... }
last_alert_timestamps = {}

# --- Logging Configuration ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("scanner.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def is_market_hours() -> bool:
    """Checks if the current time is within Indian market hours on a weekday."""
    now = datetime.now()
    if now.weekday() > 4:  # Monday is 0, Sunday is 6
        return False
    market_start = dt_time(config.market_start_hour, config.market_start_minute)
    market_end = dt_time(config.market_end_hour, config.market_end_minute)
    return market_start <= now.time() <= market_end

def format_alert_message(stock, strike, expiry, option_type, pct_change, hist_time, other_side_info) -> str:
    """Formats a detailed alert message for Telegram."""
    interpretation = "Fresh Buildup" if pct_change > 0 else "Short Covering"
    time_diff_minutes = round((datetime.now() - hist_time).total_seconds() / 60)

    message = (
        f"🚨 *OI Momentum Alert* 🚨\n\n"
        f"*{stock}* | Expiry: {expiry}\n"
        f"--------------------------------------\n"
        f"🔥 *Strike: {strike} {option_type.upper()}*\n"
        f"*{interpretation}: {pct_change:+.2f}%* in the last {time_diff_minutes} mins.\n"
        f"--------------------------------------\n"
        f"_{other_side_info}_"
    )
    return message

def check_triggers_and_alert(fetcher, stock, atm_strike, current_chain):
    """
    Analyzes historical data for the ATM strike and sends alerts if triggers are met.
    """
    lookback_start_time = datetime.now() - timedelta(minutes=240)
    history = database_handler.get_oi_history(stock, atm_strike, lookback_start_time)

    if not history:
        logger.info(f"No historical data for {stock} {atm_strike} in the last 240 mins to compare against.")
        return

    atm_row = current_chain.loc[atm_strike]
    current_oi_ce = atm_row['oi_ce']
    current_oi_pe = atm_row['oi_pe']

    for option_type in ['CE', 'PE']:
        current_oi = current_oi_ce if option_type == 'CE' else current_oi_pe

        for record in history:
            hist_oi = record[f'oi_{option_type.lower()}']
            hist_time = record['timestamp']

            if hist_oi == 0:
                continue

            pct_change = ((current_oi - hist_oi) / hist_oi) * 100

            if abs(pct_change) > config.threshold_pct:
                direction = "BULL" if pct_change > 0 else "BEAR"
                alert_key = f"{stock}_{atm_strike}_{option_type}_{direction}"

                now = datetime.now()
                if alert_key in last_alert_timestamps:
                    last_alert_time = last_alert_timestamps[alert_key]
                    if (now - last_alert_time).total_seconds() < (config.lookback_minutes * 60):
                        continue

                logger.info(f"TRIGGER: {alert_key} | Change: {pct_change:.2f}% since {hist_time}")

                other_type = 'PE' if option_type == 'CE' else 'CE'
                other_current_oi = current_oi_pe if option_type == 'CE' else current_oi_ce
                other_hist_oi = record[f'oi_{other_type.lower()}']
                other_pct_change = ((other_current_oi - other_hist_oi) / other_hist_oi) * 100 if other_hist_oi > 0 else 0.0
                other_interpretation = "Fresh Buildup" if other_pct_change > 0 else "Short Covering"
                if abs(other_pct_change) < 1: other_interpretation = "OI Unchanged"
                other_side_info = f"(while {atm_strike} {other_type} saw {other_interpretation} of {other_pct_change:+.2f}%)"

                alert_msg = format_alert_message(
                    stock, atm_strike, atm_row['expiry'], option_type,
                    pct_change, hist_time, other_side_info
                )
                telegram_alerter.send_alert(alert_msg)

                last_alert_timestamps[alert_key] = now
                break

def scan_stocks(fetcher: KiteDataFetcher):
    """The main scanning job that runs at each interval."""
    if not is_market_hours():
        logger.warning("Attempted to scan outside market hours. Skipping.")
        return

    logger.info("="*50)
    logger.info(f"Starting new scan cycle at {datetime.now().strftime('%H:%M:%S')}.")
    logger.info("="*50)

    database_handler.cleanup_old_data(days_to_keep=2)

    for stock in daily_scan_list: # Use the dynamically generated list
        logger.info(f"--- Processing: {stock} ---")
        try:
            atm_strike, current_chain = fetcher.fetch_option_chain(stock)

            if atm_strike is None or current_chain is None or current_chain.empty:
                logger.warning(f"Could not fetch data for {stock}. Skipping.")
                continue

            database_handler.save_oi_data(stock, current_chain)
            check_triggers_and_alert(fetcher, stock, atm_strike, current_chain)

            logger.info(f"Successfully processed {stock}.")
        except Exception as e:
            logger.error(f"An unexpected error occurred while processing {stock}: {e}", exc_info=True)

    logger.info("Scan cycle finished.")

def main():
    """Main function to initialize and run the scanner."""
    global daily_scan_list
    logger.info("🚀 Starting OI Momentum Scanner 🚀")

    if config.api_key == "YOUR_API_KEY" or config.access_token == "YOUR_ACCESS_TOKEN":
        error_message = """
        ================================================================================
        ERROR: Kite API credentials are not configured in config.py.

        Please do the following:
        1.  Open the 'config.py' file.
        2.  Replace "YOUR_API_KEY" with your actual Zerodha Kite Connect API key.
        3.  Replace "YOUR_ACCESS_TOKEN" with a valid, freshly generated access token.

        NOTE: The access token must be generated daily after you log in to Kite.
        You can find more information on how to generate it here:
        https://kite.trade/docs/connect/v3/user/
        ================================================================================
        """
        logger.error(error_message)
        sys.exit(1)

    try:
        database_handler.initialize_db()
        fetcher = KiteDataFetcher(api_key=config.api_key, access_token=config.access_token)

        # --- Test API Connection ---
        logger.info("Testing Kite API connection...")
        if not fetcher.test_connection():
            logger.error("Could not connect to Kite API. Please check your API key and access token.")
            sys.exit(1)

    except Exception as e:
        logger.error(f"Failed to initialize critical components (DB or Kite). Exiting. Error: {e}")
        sys.exit(1)

    # --- Daily Pre-Scan to determine liquid stocks ---
    # Only run on weekdays
    if datetime.now().weekday() <= 4:
        pre_scan_time = dt_time(9, 20)
        logger.info(f"Waiting until {pre_scan_time.strftime('%H:%M')} to run the daily pre-scan...")

        while datetime.now().time() < pre_scan_time:
            time.sleep(5)

        logger.info("Running daily pre-scan to find liquid stocks...")
        daily_scan_list = fetcher.get_top_n_liquid_fno_stocks(top_n=config.TOP_N_STOCKS)

        if not daily_scan_list:
            logger.error("Could not generate dynamic stock list from pre-scan. Exiting.")
            sys.exit(1)

        logger.info(f"Pre-scan complete. Monitoring the following {len(daily_scan_list)} stocks today: {daily_scan_list}")

    # --- Scheduler Setup ---
    # Run the first scan immediately if within market hours, then schedule every 20 minutes.
    if is_market_hours():
        logger.info("Market is open. Performing initial scan before scheduling.")
        scan_stocks(fetcher=fetcher)

    schedule.every(20).minutes.do(scan_stocks, fetcher=fetcher)
    logger.info("Scheduler setup: Main analysis job is scheduled to run every 20 minutes.")

    # --- Main Loop ---
    logger.info("Entering main loop. Waiting for scheduled jobs...")
    while True:
        now = datetime.now()
        if now.weekday() <= 4 and now.time() > dt_time(15, 31):
             logger.info("Market has closed for the day. Shutting down scanner.")
             break
        if now.weekday() > 4:
            logger.info("It's the weekend. The scanner will not run. Shutting down.")
            break

        schedule.run_pending()
        time.sleep(1)

    logger.info("Scanner has been shut down. Goodbye!")

if __name__ == "__main__":
    main()
