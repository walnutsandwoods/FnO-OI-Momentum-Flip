# -*- coding: utf-8 -*-
"""
Kite Data Fetcher for OI Momentum Scanner.

This module interacts with the Zerodha Kite Connect API to fetch
instrument lists, live prices, and option chain data.
"""
import logging
import pandas as pd
from kiteconnect import KiteConnect
from kiteconnect.exceptions import KiteException
import config
from datetime import datetime, date

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class KiteDataFetcher:
    """A class to fetch data from Zerodha Kite Connect API."""

    def __init__(self, api_key: str, access_token: str):
        """
        Initializes the KiteDataFetcher.

        Args:
            api_key (str): The Kite Connect API key.
            access_token (str): The Kite Connect access token for the session.
        """
        self.kite = KiteConnect(api_key=api_key)
        self.nfo_instruments = None
        self.instrument_cache = {}
        try:
            self.kite.set_access_token(access_token)
            logger.info("Kite Connect session initialized successfully.")
        except KiteException as e:
            logger.error(f"Kite API Error on initialization: {e.data['message']}", exc_info=True)
            raise
        self._fetch_and_cache_instruments()

    def test_connection(self) -> bool:
        """
        Tests the API connection by fetching the user's profile.

        Returns:
            bool: True if the connection is successful, False otherwise.
        """
        try:
            profile = self.kite.profile()
            logger.info(f"Kite API connection test successful. Welcome, {profile['user_name']}!")
            return True
        except KiteException as e:
            logger.error(f"Kite API connection test failed: {e.data['message']}", exc_info=True)
            return False
        except Exception as e:
            logger.error(f"An unexpected error occurred during connection test: {e}", exc_info=True)
            return False

    def _fetch_and_cache_instruments(self):
        """Fetches and caches all NFO and NSE instruments."""
        try:
            instruments = self.kite.instruments()
            self.instrument_cache['ALL'] = pd.DataFrame(instruments)
            self.nfo_instruments = self.instrument_cache['ALL'][self.instrument_cache['ALL']['exchange'] == 'NFO']
            logger.info(f"Successfully fetched and cached {len(self.instrument_cache['ALL'])} instruments.")
        except KiteException as e:
            logger.error(f"Could not fetch instruments: {e.data['message']}", exc_info=True)
            self.nfo_instruments = pd.DataFrame() # Ensure it's not None

    def get_instrument_token(self, symbol: str, exchange: str = 'NSE') -> int:
        """
        Retrieves the instrument token for a given stock symbol.

        Args:
            symbol (str): The stock symbol (e.g., 'RELIANCE').
            exchange (str): The exchange ('NSE' or 'NFO').

        Returns:
            int: The instrument token, or None if not found.
        """
        try:
            df = self.instrument_cache['ALL']
            token = df[(df['tradingsymbol'] == symbol) & (df['exchange'] == exchange)]['instrument_token'].iloc[0]
            return int(token)
        except (IndexError, KeyError):
            logger.warning(f"Instrument token not found for {symbol} on {exchange}.")
            return None

    def get_underlying_ltp(self, stock_symbol: str) -> float:
        """
        Fetches the Last Traded Price (LTP) for the underlying stock.

        Args:
            stock_symbol (str): The symbol of the stock (e.g., 'RELIANCE').

        Returns:
            float: The LTP, or None if an error occurs.
        """
        instrument = f"NSE:{stock_symbol}"
        try:
            quote = self.kite.ltp(instrument)
            ltp = quote[instrument]['last_price']
            logger.info(f"LTP for {stock_symbol} is {ltp}.")
            return ltp
        except KiteException as e:
            logger.error(f"Could not fetch LTP for {stock_symbol}: {e.data['message']}", exc_info=True)
            return None

    def fetch_option_chain(self, stock_symbol: str) -> tuple[int, pd.DataFrame]:
        """
        Fetches the option chain for a given stock, focusing on the ATM strike.

        Args:
            stock_symbol (str): The symbol of the stock (e.g., 'RELIANCE').

        Returns:
            A tuple containing:
            - atm_strike (int): The calculated At-The-Money strike price.
            - chain_df (pd.DataFrame): A DataFrame with option chain data,
              indexed by strike price. Columns: ['expiry', 'oi_ce', 'oi_pe',
              'token_ce', 'token_pe', 'symbol_ce', 'symbol_pe'].
              Returns (None, None) on failure.
        """
        if self.nfo_instruments.empty:
            logger.error("NFO instruments not loaded. Cannot fetch option chain.")
            return None, None

        # 1. Get LTP of the underlying stock
        ltp = self.get_underlying_ltp(stock_symbol)
        if ltp is None:
            return None, None

        # 2. Filter for the stock's options
        stock_options = self.nfo_instruments[self.nfo_instruments['name'] == stock_symbol].copy()
        if stock_options.empty:
            logger.warning(f"No options found for symbol: {stock_symbol}")
            return None, None

        # 3. Find the nearest month's expiry date
        stock_options['expiry_date'] = pd.to_datetime(stock_options['expiry']).dt.date
        future_expiries = sorted([d for d in stock_options['expiry_date'].unique() if d >= date.today()])
        if not future_expiries:
            logger.warning(f"No future expiries found for {stock_symbol}.")
            return None, None
        nearest_expiry = future_expiries[0]

        # 4. Filter for the nearest expiry
        target_options = stock_options[stock_options['expiry_date'] == nearest_expiry]

        # 5. Determine the ATM strike
        # A common way to find a "round figure" strike is to round the LTP
        # to the nearest strike price interval (e.g., 50 or 100).
        # We can find the actual interval from the strike prices available.
        strikes = sorted(target_options['strike'].unique())
        if len(strikes) < 2:
            logger.warning(f"Not enough strikes to determine interval for {stock_symbol}.")
            return None, None
        strike_diff = strikes[1] - strikes[0] # Assume regular interval
        atm_strike = int(round(ltp / strike_diff) * strike_diff)

        # Find the closest available strike in the chain
        atm_strike = min(strikes, key=lambda x: abs(x - atm_strike))
        logger.info(f"LTP: {ltp}, Determined ATM strike for {stock_symbol}: {atm_strike}")

        # 6. Fetch OI for all strikes of the nearest expiry
        ce_options = target_options[target_options['instrument_type'] == 'CE']
        pe_options = target_options[target_options['instrument_type'] == 'PE']

        # Create a dictionary of instrument tokens to fetch quotes
        tokens_to_fetch = list(ce_options['instrument_token']) + list(pe_options['instrument_token'])

        try:
            quotes = self.kite.quote(tokens_to_fetch)
        except KiteException as e:
            logger.error(f"Could not fetch quotes for option chain: {e.data['message']}", exc_info=True)
            return None, None

        # 7. Structure the data into a DataFrame
        chain_data = []
        for strike in sorted(target_options['strike'].unique()):
            ce_info = ce_options[ce_options['strike'] == strike]
            pe_info = pe_options[pe_options['strike'] == strike]

            if ce_info.empty or pe_info.empty:
                continue

            ce_token = int(ce_info['instrument_token'].iloc[0])
            pe_token = int(pe_info['instrument_token'].iloc[0])

            ce_quote = quotes.get(str(ce_token))
            pe_quote = quotes.get(str(pe_token))

            if not ce_quote or not pe_quote:
                continue

            chain_data.append({
                'strike': strike,
                'expiry': nearest_expiry.strftime('%Y-%m-%d'),
                'oi_ce': ce_quote['oi'],
                'oi_pe': pe_quote['oi'],
                'token_ce': ce_token,
                'token_pe': pe_token,
                'symbol_ce': ce_info['tradingsymbol'].iloc[0],
                'symbol_pe': pe_info['tradingsymbol'].iloc[0]
            })

        if not chain_data:
            logger.warning(f"Could not construct option chain for {stock_symbol}.")
            return None, None

        chain_df = pd.DataFrame(chain_data).set_index('strike')
        return atm_strike, chain_df


    def get_top_n_liquid_fno_stocks(self, top_n: int) -> list[str]:
        """
        Performs a pre-scan to find the top N most liquid F&O stocks.

        Liquidity is determined by the sum of Open Interest (OI) at the
        At-The-Money (ATM) strike for the nearest expiry.

        Args:
            top_n (int): The number of top stocks to return.

        Returns:
            A list of stock symbols, sorted by liquidity.
        """
        logger.info(f"Starting pre-scan to find top {top_n} liquid F&O stocks...")
        if self.nfo_instruments is None or self.nfo_instruments.empty:
            logger.error("NFO instruments not loaded. Cannot perform pre-scan.")
            return []

        try:
            # 1. Get unique list of all F&O stock symbols
            fno_symbols = sorted(self.nfo_instruments[self.nfo_instruments['segment'] == 'NFO-OPT']['name'].unique())
            logger.info(f"Found {len(fno_symbols)} unique F&O stock symbols.")

            # 2. Get LTP for all underlying equity stocks in a single call
            equity_instruments = [f"NSE:{symbol}" for symbol in fno_symbols]
            try:
                ltp_data = self.kite.ltp(equity_instruments)
            except KiteException as e:
                logger.error(f"Could not fetch LTP for all equity instruments in pre-scan: {e.data['message']}", exc_info=True)
                return [] # Critical error, cannot proceed

            # 3. Find ATM strike and corresponding option tokens for each stock
            atm_option_tokens = []
            stock_atm_info = {} # To store strike info for later processing

            for symbol in fno_symbols:
                try:
                    instrument_name = f"NSE:{symbol}"
                    if instrument_name not in ltp_data or 'last_price' not in ltp_data[instrument_name]:
                        logger.warning(f"LTP not found for {symbol} in pre-scan bulk fetch. Skipping.")
                        continue

                    ltp = ltp_data[instrument_name]['last_price']

                    stock_options = self.nfo_instruments[self.nfo_instruments['name'] == symbol].copy()
                    stock_options['expiry_date'] = pd.to_datetime(stock_options['expiry']).dt.date
                    future_expiries = sorted([d for d in stock_options['expiry_date'].unique() if d >= date.today()])
                    if not future_expiries:
                        logger.warning(f"No future expiries found for {symbol}. Skipping.")
                        continue
                    nearest_expiry = future_expiries[0]

                    target_options = stock_options[stock_options['expiry_date'] == nearest_expiry]
                    strikes = sorted(target_options['strike'].unique())
                    if len(strikes) < 2:
                        logger.warning(f"Not enough strikes to determine interval for {symbol}. Skipping.")
                        continue

                    strike_diff = strikes[1] - strikes[0]
                    atm_strike = int(round(ltp / strike_diff) * strike_diff)
                    atm_strike = min(strikes, key=lambda x: abs(x - atm_strike))

                    ce_token = target_options[(target_options['strike'] == atm_strike) & (target_options['instrument_type'] == 'CE')]['instrument_token'].iloc[0]
                    pe_token = target_options[(target_options['strike'] == atm_strike) & (target_options['instrument_type'] == 'PE')]['instrument_token'].iloc[0]

                    atm_option_tokens.extend([int(ce_token), int(pe_token)])
                    stock_atm_info[symbol] = {'ce_token': int(ce_token), 'pe_token': int(pe_token)}
                except Exception as e:
                    logger.error(f"Error processing symbol {symbol} in pre-scan loop: {e}", exc_info=True)
                    continue # Move to the next symbol

            # 4. Fetch quotes for all ATM option tokens in one call
            if not atm_option_tokens:
                logger.error("No ATM option tokens could be gathered for pre-scan.")
                return []

            logger.info(f"Fetching quotes for {len(atm_option_tokens)} ATM option instruments...")
            try:
                quote_data = self.kite.quote(atm_option_tokens)
            except KiteException as e:
                logger.error(f"Could not fetch bulk quotes for ATM options in pre-scan: {e.data['message']}", exc_info=True)
                return [] # Critical error

            # 5. Calculate total OI for each stock and rank them
            stock_liquidity = {}
            for symbol, info in stock_atm_info.items():
                ce_quote = quote_data.get(str(info['ce_token']))
                pe_quote = quote_data.get(str(info['pe_token']))

                if ce_quote and pe_quote and 'oi' in ce_quote and 'oi' in pe_quote:
                    total_oi = ce_quote['oi'] + pe_quote['oi']
                    if total_oi > 0: # Only consider stocks with some OI
                        stock_liquidity[symbol] = total_oi
                else:
                    logger.warning(f"Could not find quote for one or both ATM strikes for {symbol} in bulk response.")

            if not stock_liquidity:
                logger.error("Could not calculate liquidity for any stock.")
                return []

            # Sort stocks by liquidity (total OI) in descending order
            sorted_stocks = sorted(stock_liquidity.items(), key=lambda item: item[1], reverse=True)

            # Return the top N stock symbols
            top_stocks = [stock[0] for stock in sorted_stocks[:top_n]]
            logger.info(f"Pre-scan complete. Top {len(top_stocks)} liquid stocks: {top_stocks}")
            return top_stocks

        except Exception as e:
            logger.error(f"An unexpected critical error occurred during pre-scan: {e}", exc_info=True)
            return []


if __name__ == '__main__':
    # Example usage for testing
    logger.info("Testing Kite Data Fetcher...")
    if config.api_key == "YOUR_API_KEY" or config.access_token == "YOUR_ACCESS_TOKEN":
        logger.warning("API key or access token not configured in config.py. Skipping test.")
    else:
        try:
            fetcher = KiteDataFetcher(api_key=config.api_key, access_token=config.access_token)

            # Test the new pre-scan function
            print("\n--- Testing Top N Liquid Stocks Function ---")
            liquid_stocks = fetcher.get_top_n_liquid_fno_stocks(top_n=10)
            if liquid_stocks:
                logger.info(f"Successfully fetched top 10 liquid stocks: {liquid_stocks}")
            else:
                logger.error("Failed to fetch top N liquid stocks.")

            # Test the option chain function
            print("\n--- Testing Option Chain Function ---")
            test_stock = "RELIANCE"
            atm, chain = fetcher.fetch_option_chain(test_stock)
            if atm and not chain.empty:
                logger.info(f"\n--- Option Chain for {test_stock} (ATM: {atm}) ---")
                atm_row = chain.loc[atm]
                print(chain[chain.index.isin([atm - atm_row.name % 100, atm, atm + atm_row.name % 100])])
                logger.info("Option chain test successful.")
            else:
                logger.error("Test failed. Could not fetch option chain.")
        except Exception as e:
            logger.error(f"An error occurred during testing: {e}", exc_info=True)
