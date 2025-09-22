# -*- coding: utf-8 -*-
"""
Telegram Alerter for the OI Momentum Scanner.

This module handles sending formatted messages to a specified
Telegram chat via the Telegram Bot API.
"""
import requests
import logging
import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def send_alert(message: str):
    """
    Sends a message to the Telegram chat specified in the config.

    Args:
        message (str): The text message to be sent.

    Returns:
        bool: True if the message was sent successfully, False otherwise.
    """
    bot_token = config.bot_token
    chat_id = config.chat_id

    if not bot_token or bot_token == "YOUR_TELEGRAM_BOT_TOKEN" or not chat_id or chat_id == "YOUR_TELEGRAM_CHAT_ID":
        warning_message = """
        ================================================================================
        WARNING: Telegram credentials are not configured in config.py.

        Alerts will not be sent. To enable Telegram alerts, please do the following:
        1.  Open the 'config.py' file.
        2.  Replace "YOUR_TELEGRAM_BOT_TOKEN" with your bot's token.
        3.  Replace "YOUR_TELEGRAM_CHAT_ID" with the target chat ID.

        You can get a bot token by talking to @BotFather on Telegram.
        You can get your chat ID by talking to @userinfobot.
        ================================================================================
        """
        # Log this warning only once to avoid spamming the logs.
        # A simple way to do this is to use a global flag or check logger handlers.
        # For now, we will log it every time it's detected.
        logging.warning(warning_message)
        return False

    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': message,
        'parse_mode': 'Markdown'  # Using Markdown for better formatting
    }

    try:
        response = requests.post(api_url, data=payload, timeout=10)
        response.raise_for_status()  # Raises an HTTPError for bad responses (4xx or 5xx)
        logging.info(f"Successfully sent Telegram alert to chat_id {chat_id}.")
        return True
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to send Telegram alert: {e}")
        return False
    except Exception as e:
        logging.error(f"An unexpected error occurred while sending Telegram alert: {e}")
        return False

if __name__ == '__main__':
    # Example usage for testing the alerter directly
    logging.info("Testing Telegram Alerter...")
    test_message = (
        "*OI Momentum Alert*\n\n"
        "*RELIANCE* | Expiry: 2023-10-26\n"
        "--------------------------------------\n"
        "*Strike: 2400 CE*\n"
        " Fresh Buildup: *+15.5%*\n"
        "--------------------------------------\n"
        "_(while 2400 PE saw Short Covering of -8.2%)_"
    )
    # To test, fill in your credentials in config.py and run this file.
    # send_alert(test_message)
    print("Telegram alerter script finished. Uncomment the send_alert call to test.")
