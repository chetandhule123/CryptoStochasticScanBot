# [file name]: scanners/rsi_scanner.py
"""
RSI Scanner for BTC and ETH with real price data
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List
from utils.data_fetcher import DataFetcher
from utils.technical_indicators import TechnicalIndicators

logger = logging.getLogger(__name__)

class RSIScanner:
    """Scanner for RSI values of BTC and ETH across multiple timeframes"""
    
    def __init__(self):
        self.data_fetcher = DataFetcher()
        self.tech_indicators = TechnicalIndicators()
        # Use the same symbols as MACD scanner (yfinance format)
        self.symbols = ['BTC-USD', 'ETH-USD']  # Changed to yfinance format
        self.timeframes = ['15m', '30m', '1h', '4h', '1d']
    
    def calculate_rsi_tradingview(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate RSI using the exact TradingView formula
        
        Args:
            data (pd.DataFrame): OHLC data with 'Close' column
            period (int): RSI period (default: 14)
            
        Returns:
            pd.Series: RSI values
        """
        try:
            if 'Close' not in data.columns or len(data) < period:
                return pd.Series()
            
            close_prices = data['Close']
            
            # Calculate price changes
            change = close_prices.diff()
            
            # Calculate up and down moves
            up = change.where(change > 0, 0)
            down = -change.where(change < 0, 0)
            
            # Calculate RMA (Running Moving Average) for up and down moves
            # RMA is similar to EMA but with alpha = 1/length
            def rma(series, length):
                alpha = 1.0 / length
                return series.ewm(alpha=alpha, adjust=False).mean()
            
            up_rma = rma(up, period)
            down_rma = rma(down, period)
            
            # Calculate RSI
            rsi = 100 - (100 / (1 + up_rma / down_rma))
            
            return rsi
            
        except Exception as e:
            logger.error(f"Error calculating RSI using TradingView formula: {e}")
            return pd.Series()
    
    def get_current_price(self, symbol: str) -> float:
        """
        Get current price for a symbol (like MACD scanner)
        
        Args:
            symbol (str): Stock symbol
            
        Returns:
            float: Current price
        """
        try:
            return self.data_fetcher.get_current_price(symbol)
        except Exception as e:
            logger.error(f"Error getting current price for {symbol}: {e}")
            return 0.0
    
    def get_price_change(self, data: pd.DataFrame) -> float:
        """
        Calculate price change percentage (like MACD scanner)
        
        Args:
            data (pd.DataFrame): Price data
            
        Returns:
            float: Price change percentage
        """
        try:
            if len(data) < 2:
                return 0.0
            
            current_price = data['Close'].iloc[-1]
            prev_price = data['Close'].iloc[-2]
            price_change = ((current_price - prev_price) / prev_price) * 100
            return round(price_change, 2)
            
        except Exception as e:
            logger.error(f"Error calculating price change: {e}")
            return 0.0
    
    def get_rsi_values(self, symbol: str, timeframe: str) -> dict:
        """
        Get RSI value and price data for a specific symbol and timeframe
        
        Args:
            symbol (str): Symbol to analyze (BTC-USD or ETH-USD)
            timeframe (str): Timeframe for analysis
            
        Returns:
            dict: RSI value, price data, and signals
        """
        try:
            # Fetch actual data like MACD scanner
            params = self.get_timeframe_params(timeframe)
            data = self.data_fetcher.get_stock_data(symbol, params["period"], params["interval"])
            
            if data.empty or len(data) < 15:
                return {
                    'rsi_value': 0.0,
                    'current_price': 0.0,
                    'price_change': 0.0,
                    'macd_signal': "No Data"
                }
            
            # Calculate RSI using TradingView formula
            rsi = self.calculate_rsi_tradingview(data, period=14)
            rsi_value = round(rsi.iloc[-1], 2) if not rsi.empty else 0.0
            
            # Get MACD signal
            macd_data = self.tech_indicators.calculate_macd(data)
            macd_signal = self.get_macd_signal_from_data(macd_data)
            
            # Get price data
            current_price = data['Close'].iloc[-1]
            price_change = self.get_price_change(data)
            
            return {
                'rsi_value': rsi_value,
                'current_price': round(current_price, 2),
                'price_change': price_change,
                'macd_signal': macd_signal
            }
            
        except Exception as e:
            logger.error(f"Error getting RSI data for {symbol} {timeframe}: {e}")
            return {
                'rsi_value': 0.0,
                'current_price': 0.0,
                'price_change': 0.0,
                'macd_signal': "Error"
            }
    
    def get_timeframe_params(self, timeframe: str) -> dict:
        """
        Get timeframe parameters like MACD scanner
        
        Args:
            timeframe (str): Timeframe for analysis
            
        Returns:
            dict: Period and interval parameters
        """
        timeframe_mapping = {
            "15m": {"period": "5d", "interval": "15m"},
            "30m": {"period": "10d", "interval": "30m"},
            "1h": {"period": "30d", "interval": "1h"},
            "4h": {"period": "60d", "interval": "1h"},
            "1d": {"period": "1y", "interval": "1d"}
        }
        return timeframe_mapping.get(timeframe, {"period": "5d", "interval": "15m"})
    
    def get_macd_signal_from_data(self, macd_data: pd.DataFrame) -> str:
        """
        Get MACD signal from MACD data (like MACD scanner)
        
        Args:
            macd_data (pd.DataFrame): MACD data
            
        Returns:
            str: MACD signal description
        """
        try:
            if macd_data.empty or len(macd_data) < 3:
                return "No Signal"
            
            # Get recent MACD values
            current_macd = macd_data['MACD'].iloc[-1]
            current_signal = macd_data['Signal'].iloc[-1]
            current_histogram = macd_data['Histogram'].iloc[-1]
            
            prev_macd = macd_data['MACD'].iloc[-2]
            prev_signal = macd_data['Signal'].iloc[-2]
            prev_histogram = macd_data['Histogram'].iloc[-2]
            
            # Detect signals (same logic as MACD scanner)
            if (prev_macd <= prev_signal and current_macd > current_signal):
                return "Bullish Crossover"
            elif (current_histogram > 0 and prev_histogram <= 0):
                return "Bullish Momentum"
            elif (current_macd > current_signal and current_histogram > prev_histogram and current_histogram > 0):
                return "Bullish Divergence"
            elif (prev_macd >= prev_signal and current_macd < current_signal):
                return "Bearish Crossover"
            elif (current_histogram < 0 and prev_histogram >= 0):
                return "Bearish Momentum"
            elif (current_macd < current_signal and current_histogram < prev_histogram and current_histogram < 0):
                return "Bearish Divergence"
            elif current_macd > current_signal:
                return "Bullish"
            elif current_macd < current_signal:
                return "Bearish"
            else:
                return "Neutral"
                
        except Exception as e:
            logger.error(f"Error getting MACD signal: {e}")
            return "Error"

    # In scanners/rsi_scanner.py, update the scan method:
    def scan(self) -> pd.DataFrame:
        """
        Scan BTC and ETH for RSI and MACD signals across all timeframes
    
        Returns:
            pd.DataFrame: Results in a format the main app expects
        """
        try:
            results = []
        
            for symbol in self.symbols:
                for timeframe in self.timeframes:
                    # Get RSI value and price data
                    data = self.get_rsi_values(symbol, timeframe)
                
                    # Determine RSI signal
                    rsi_value = data['rsi_value']
                    rsi_signal = "Neutral"
                    if rsi_value > 70:
                        rsi_signal = "Overbought"
                    elif rsi_value < 30:
                        rsi_signal = "Oversold"
                
                    # Clean symbol name for display
                    display_symbol = symbol.replace('-USD', '')
                
                    # Create result entry with actual prices
                    result = {
                        'Symbol': display_symbol,
                        'Timeframe': timeframe,
                        'RSI_Value': rsi_value,
                        'RSI_Signal': rsi_signal,
                        'MACD_Signal': data['macd_signal'],
                        'Current_Price': data['current_price'],
                        'Price_Change_%': data['price_change'],
                        'Scan_Time': pd.Timestamp.now().strftime('%H:%M:%S')
                    }
                    results.append(result)
        
            # Convert to DataFrame
            df = pd.DataFrame(results)
        
            if not df.empty:
                logger.info(f"RSI scan completed: {len(df)} data points found")
            else:
                logger.info("RSI scan completed: No data found")
        
            return df
        
        except Exception as e:
            logger.error(f"Error in RSI scanner: {e}")
            return pd.DataFrame()
    
    
    
    
