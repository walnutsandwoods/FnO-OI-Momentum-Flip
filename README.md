# FnO-OI-Momentum-Flip Scanner

This is a Python-based tool designed to scan the Indian F&O (Futures and Options) market in near real-time. It identifies potential momentum trading opportunities based on significant changes in Open Interest (OI) for a curated list of liquid stocks. The scanner fetches data from the Zerodha Kite Connect API, analyzes it, and sends alerts via Telegram.

## Features

-   **Dynamic Stock Selection**: Automatically performs a pre-scan at the start of the market to identify the most liquid F&O stocks for the day.
-   **Momentum-Based Triggers**: Monitors the option chain of selected stocks and triggers alerts when the OI change percentage crosses a defined threshold.
-   **Contextual Alerts**: Provides detailed and well-formatted alerts on Telegram, including information about what the other side (Call/Put) is doing to give a better market context.
-   **Persistent Storage**: Uses a local SQLite database to store historical OI data, allowing for analysis over a lookback period.
-   **Scheduled Scans**: Runs scans at regular 30-minute intervals during market hours.
-   **Robust Configuration and Error Handling**: Clear separation of configuration, with detailed startup checks to ensure credentials are set up correctly.

## Requirements

-   Python 3.8+
-   A Zerodha Kite Connect developer account with an API key.
-   A Telegram account and a Telegram Bot.

## Setup and Configuration

Follow these steps to set up and run the scanner:

**1. Clone the Repository**

```bash
git clone <repository_url>
cd FnO-OI-Momentum-Flip
```

**2. Install Dependencies**

It is highly recommended to use a virtual environment.

```bash
python -m venv venv
source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
pip install -r requirements.txt
```

**3. Configure Your Credentials (`config.py`)**

This is the most important step. The scanner will not work without valid credentials. Open the `config.py` file and update the following variables:

-   **Kite Connect Credentials**:
    -   `api_key`: Your Zerodha Kite Connect API key.
    -   `access_token`: A valid, daily-generated access token.

    **How to get your `access_token`**:
    The access token must be generated each day you wish to run the scanner. You can automate this process or generate it manually. For manual generation, you can use the official Kite Connect Python library or follow tutorials available online. A common method involves creating a small script to log in and get the token.
    *Official Documentation*: [https://kite.trade/docs/connect/v3/user/](https://kite.trade/docs/connect/v3/user/)

-   **Telegram Bot Credentials**:
    -   `bot_token`: The token for your Telegram bot. You can get this by talking to `@BotFather` on Telegram.
    -   `chat_id`: The ID of the chat where you want to receive alerts. You can get this by talking to `@userinfobot` on Telegram.

**Example `config.py`:**
```python
# --- ZERODHA KITE CONNECT API CREDENTIALS ---
api_key = "your_actual_api_key"
access_token = "your_generated_access_token_for_the_day"

# --- TELEGRAM BOT CREDENTIALS ---
bot_token = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
chat_id = "123456789"
```

## Running the Scanner

Once the configuration is complete, you can run the main scanner script:

```bash
python main_scanner.py
```

The script will perform the following actions:
1.  **Check Credentials**: It will first check if the placeholder credentials have been changed.
2.  **Test API Connection**: It will test the connection to the Kite API. If it fails, it will exit with an error.
3.  **Wait for Pre-Scan Time**: It will wait until 9:20 AM IST to run the pre-scan and identify liquid stocks for the day.
4.  **Schedule Jobs**: It will schedule the main scanning job to run every 30 minutes, starting from 9:30 AM IST.
5.  **Run Main Loop**: It will enter a loop, waiting for scheduled jobs to run. The scanner will automatically shut down after market hours.

Logs are printed to the console and also saved to a file named `scanner.log`.

## Troubleshooting

-   **ERROR: Kite API credentials are not configured...**: You have not updated the `config.py` file with your API key and access token. Please follow step 3 of the setup instructions.

-   **ERROR: Could not connect to Kite API...**: Your `access_token` is likely invalid, expired, or incorrect. Remember that the access token needs to be generated fresh every day. The error message in the log will provide more details from the Kite API.

-   **WARNING: Telegram credentials are not configured...**: Your Telegram bot token or chat ID are missing from `config.py`. The scanner will run, but you will not receive any alerts.

-   **No data is being updated**: This is almost always due to an issue with the Kite API connection. Check the `scanner.log` file for any errors related to API connections, data fetching, or invalid credentials. Ensure you are running the script during market hours (9:15 AM - 3:30 PM IST on weekdays).
