# -*- coding: utf-8 -*-
"""
Configuration file for the OI Momentum Scanner.

This file contains all the necessary credentials and parameters
for the scanner to operate.
"""

# --- ZERODHA KITE CONNECT API CREDENTIALS ---
# Replace with your actual Kite Connect API key and access token.
# Note: Access token needs to be generated daily.
api_key = "YOUR_API_KEY"
access_token = "YOUR_ACCESS_TOKEN"


# --- TELEGRAM BOT CREDENTIALS ---
# Replace with your Telegram bot token and chat ID.
bot_token = "YOUR_TELEGRAM_BOT_TOKEN"
chat_id = "YOUR_TELEGRAM_CHAT_ID"


# --- SCANNER PARAMETERS ---
# Number of the most liquid F&O stocks to scan, based on OI.
# The pre-scan routine will select the top N stocks for the day.
TOP_N_STOCKS = 80

# Lookback window in minutes for calculating OI change.
lookback_minutes = 30

# OI change percentage threshold to trigger an alert.
threshold_pct = 10.0


# --- MARKET HOURS (IST) ---
# The script will only run within this time window on weekdays.
market_start_hour = 9
market_start_minute = 15
market_end_hour = 15
market_end_minute = 30
