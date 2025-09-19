# OI Momentum Scanner - User Guide

Welcome to your Open Interest (OI) Momentum Scanner! This guide will help you configure, run, and understand the scanner.

---

## 1. How to Run the Scanner

Getting the scanner running is a simple 3-step process:

1.  **Configure the Scanner**: Open the `config.py` file and fill in your details. This is the most important step. See the "Configuration" section below for details on each parameter.

2.  **Install Dependencies**: Open your terminal or command prompt, navigate to the scanner's directory, and run the following command:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run the Main Script**: Once configured, start the scanner with this command:
    ```bash
    python main_scanner.py
    ```
    The scanner will start, wait for the appropriate time, and begin its daily cycle automatically. You can leave this script running in a terminal window (e.g., using `tmux` or `screen` on a server).

---

## 2. Configuration (`config.py`)

This is the central file for all your settings. Open `config.py` in a text editor to make changes.

| Parameter          | File to Edit | Description                                                                                             |
| ------------------ | ------------ | ------------------------------------------------------------------------------------------------------- |
| `api_key`          | `config.py`  | Your Zerodha Kite Connect API key.                                                                      |
| `access_token`     | `config.py`  | Your daily Zerodha access token. **This needs to be updated every day.**                                  |
| `bot_token`        | `config.py`  | Your Telegram Bot Token for sending alerts.                                                             |
| `chat_id`          | `config.py`  | Your Telegram Chat ID where alerts will be sent.                                                        |
| `TOP_N_STOCKS`     | `config.py`  | **Liquidity Filter**: The number of top liquid F&O stocks to scan for the day (e.g., 80).                 |
| `lookback_minutes` | `config.py`  | **Alert Cooldown**: The cooldown period (in minutes) to prevent spamming the same alert. Default is 30. |
| `threshold_pct`    | `config.py`  | **Trigger Sensitivity**: The OI change percentage (e.g., 10.0 for 10%) required to trigger an alert.    |

---

## 3. The Daily Workflow

The scanner is fully automated. Here is what it does every market day:

-   **On Startup**: The script initializes and patiently waits.
-   **At 9:20 AM**: A **"Pre-Scan"** runs once. It analyzes all F&O stocks and dynamically selects the `TOP_N_STOCKS` most liquid ones based on their Open Interest. This becomes the watchlist for the day.
-   **At 9:30, 10:00, 10:30... (every 30 mins)**: The **Main Analysis Scan** runs. It fetches fresh data for the stocks on the watchlist, saves it, and compares it against data from the last 4 hours (240 minutes) to find significant OI changes.
-   **On Trigger**: If an OI change greater than `threshold_pct` is found, a detailed alert is sent to your Telegram.
-   **At 3:31 PM**: After the last scan, the script automatically shuts down for the day.

---

## 4. Project File Structure

If you're curious about how the code works, here is a quick breakdown of the files:

| File                    | Purpose                                                                                                 |
| ----------------------- | ------------------------------------------------------------------------------------------------------- |
| `main_scanner.py`       | **The Orchestrator**: This is the main script you run. It manages the schedule and coordinates all other modules. |
| `config.py`             | **Your Settings**: The central configuration file where you set all your parameters and credentials.      |
| `kite_data_fetcher.py`  | **The Data Engine**: Handles all communication with the Zerodha Kite API, including the daily pre-scan.     |
| `database_handler.py`   | **The Memory**: Manages the SQLite database (`oi_scanner_data.db`) where historical OI data is stored.      |
| `telegram_alerter.py`   | **The Messenger**: A simple utility responsible for sending the formatted alert messages to Telegram.       |
| `requirements.txt`      | **The Shopping List**: Lists all the Python libraries the scanner needs to function.                        |
| `oi_scanner_data.db`    | **The Database**: This file will be created automatically to store OI history. You can safely delete it if you want to start fresh. |
| `scanner.log`           | **The Logbook**: A log file is created to record the scanner's activities, successes, and any errors. Check this file if something isn't working. |
