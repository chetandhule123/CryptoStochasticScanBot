import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import time

class DataHandler:
    """
    Handles fetching and processing of BTC price data using yfinance
    """
    
    def __init__(self):
        self.symbol = 'BTC-USD'
        self._cache = {}
        self._cache_expiry = {}
        self.cache_duration = 60  # Cache data for 60 seconds
    
    def get_btc_data(self, timeframe: str, limit: int = 500) -> Optional[pd.DataFrame]:
        """
        Fetch BTC price data for specified timeframe
        
        Args:
            timeframe: Timeframe string ('15m', '30m', '1h', '4h', '1d', '1w')
            limit: Number of periods to fetch
            
        Returns:
            DataFrame with OHLCV data or None if error
        """
        cache_key = f"{timeframe}_{limit}"
        current_time = time.time()
        
        # Check cache first
        if (cache_key in self._cache and 
            cache_key in self._cache_expiry and
            current_time < self._cache_expiry[cache_key]):
            return self._cache[cache_key].copy()
        
        try:
            # Map timeframes to yfinance intervals
            interval_map = {
                '15m': '15m',
                '30m': '30m',
                '1h': '1h',
                '4h': '1d',  # yfinance doesn't have 4h, we'll resample 1h data
                '1d': '1d',
                '1w': '1wk'
            }
            
            yf_interval = interval_map.get(timeframe, '1h')
            
            # Calculate period based on timeframe and limit
            period_map = {
                '15m': min(limit * 15, 7 * 24 * 60),  # Max 7 days for 15m
                '30m': min(limit * 30, 60 * 24 * 60),  # Max 60 days for 30m
                '1h': min(limit, 730 * 24),  # Max 730 days for 1h
                '4h': min(limit * 4, 730 * 24),  # Max 730 days worth of hours
                '1d': min(limit, 730),  # Max 730 days
                '1w': min(limit * 7, 730 * 7)  # Max 730 weeks worth of days
            }
            
            total_minutes = period_map.get(timeframe, limit)
            
            # Calculate start date
            if timeframe in ['1d', '1w']:
                days_back = total_minutes if timeframe == '1d' else total_minutes // 7
                start_date = (datetime.now() - timedelta(days=days_back)).strftime('%Y-%m-%d')
            else:
                minutes_back = total_minutes
                start_date = (datetime.now() - timedelta(minutes=minutes_back)).strftime('%Y-%m-%d')
            
            # Fetch data from yfinance
            ticker = yf.Ticker(self.symbol)
            
            if timeframe == '4h':
                # Special handling for 4h - fetch hourly data and resample
                df = ticker.history(
                    start=start_date,
                    interval='1h',
                    auto_adjust=True,
                    prepost=True
                )
                
                if df is not None and len(df) > 0:
                    # Resample to 4h
                    df_4h = df.resample('4h').agg({
                        'Open': 'first',
                        'High': 'max',
                        'Low': 'min',
                        'Close': 'last',
                        'Volume': 'sum'
                    }).dropna()
                    df = df_4h
            else:
                df = ticker.history(
                    start=start_date,
                    interval=yf_interval,
                    auto_adjust=True,
                    prepost=True
                )
            
            if df is None or len(df) == 0:
                print(f"No data returned for {timeframe}")
                return None
            
            # Ensure we have the required columns
            required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
            if not all(col in df.columns for col in required_columns):
                print(f"Missing required columns for {timeframe}")
                return None
            
            # Clean data
            df = df[required_columns].copy()
            df = df.dropna()
            
            # Limit to requested number of periods
            if len(df) > limit:
                df = df.tail(limit)
            
            if len(df) == 0:
                print(f"No valid data after cleaning for {timeframe}")
                return None
            
            # Cache the result
            self._cache[cache_key] = df.copy()
            self._cache_expiry[cache_key] = current_time + self.cache_duration
            
            print(f"Fetched {len(df)} periods of {timeframe} data")
            return df.copy()
            
        except Exception as e:
            print(f"Error fetching data for {timeframe}: {e}")
            return None
    
    def get_current_price(self) -> Optional[float]:
        """
        Get current BTC price
        
        Returns:
            Current price as float or None if error
        """
        try:
            ticker = yf.Ticker(self.symbol)
            info = ticker.info
            
            current_price = info.get('regularMarketPrice')
            if current_price is None:
                current_price = info.get('previousClose')
            
            if current_price is None:
                # Fallback - get from recent data
                df = self.get_btc_data('1h', limit=1)
                if df is not None and len(df) > 0:
                    current_price = float(df['Close'].iloc[-1])
            
            return float(current_price) if current_price is not None else None
            
        except Exception as e:
            print(f"Error getting current price: {e}")
            return None
    
    def get_price_info(self) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive price information
        
        Returns:
            Dictionary with price info or None if error
        """
        try:
            ticker = yf.Ticker(self.symbol)
            info = ticker.info
            
            current_price = info.get('regularMarketPrice')
            if current_price is None:
                current_price = info.get('previousClose')
            
            # Get 24h data for change calculation
            df_24h = self.get_btc_data('1h', limit=24)
            price_change_24h = 0
            price_change_pct_24h = 0
            
            if df_24h is not None and len(df_24h) >= 24:
                price_24h_ago = float(df_24h['Close'].iloc[0])
                current_price_from_data = float(df_24h['Close'].iloc[-1])
                
                if current_price is None:
                    current_price = current_price_from_data
                
                price_change_24h = current_price - price_24h_ago
                price_change_pct_24h = (price_change_24h / price_24h_ago) * 100
            
            return {
                'current_price': float(current_price) if current_price else None,
                'price_change_24h': price_change_24h,
                'price_change_pct_24h': price_change_pct_24h,
                'market_cap': info.get('marketCap'),
                'volume_24h': info.get('volume24Hr'),
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"Error getting price info: {e}")
            return None
    
    def validate_data(self, df: pd.DataFrame) -> bool:
        """
        Validate that DataFrame contains required data
        
        Args:
            df: DataFrame to validate
            
        Returns:
            True if data is valid, False otherwise
        """
        if df is None or len(df) == 0:
            return False
        
        required_columns = ['Open', 'High', 'Low', 'Close']
        if not all(col in df.columns for col in required_columns):
            return False
        
        # Check for any null values in OHLC data
        if df[required_columns].isnull().any().any():
            return False
        
        # Check for reasonable price values (BTC should be > $1000)
        if df['Close'].min() < 1000 or df['Close'].max() > 1000000:
            return False
        
        return True
    
    def clear_cache(self):
        """Clear data cache"""
        self._cache.clear()
        self._cache_expiry.clear()
        print("Data cache cleared")
