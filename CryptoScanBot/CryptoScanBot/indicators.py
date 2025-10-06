import numpy as np
import pandas as pd
import ta
from typing import Dict, List, Tuple, Optional

class StochasticRSI:
    """
    Stochastic RSI indicator implementation based on Pine Script logic
    """
    
    def __init__(self, rsi_length: int = 14, stoch_length: int = 14, 
                 smooth_k: int = 3, smooth_d: int = 3):
        self.rsi_length = rsi_length
        self.stoch_length = stoch_length
        self.smooth_k = smooth_k
        self.smooth_d = smooth_d
    
    def calculate(self, data: pd.DataFrame) -> Dict[str, np.ndarray]:
        """
        Calculate Stochastic RSI
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            Dictionary with 'k' and 'd' arrays
        """
        if len(data) < max(self.rsi_length, self.stoch_length) + self.smooth_k + self.smooth_d:
            return {'k': np.array([]), 'd': np.array([])}
        
        # Calculate RSI
        close_prices = data['Close'].values
        rsi = ta.momentum.RSIIndicator(close=pd.Series(close_prices), window=self.rsi_length).rsi()
        
        # Calculate Stochastic of RSI
        rsi_values = rsi.values
        
        # Remove NaN values
        valid_mask = ~np.isnan(rsi_values)
        if not np.any(valid_mask):
            return {'k': np.array([]), 'd': np.array([])}
        
        # Calculate stochastic on RSI values
        stoch_k = []
        
        for i in range(len(rsi_values)):
            if i < self.stoch_length - 1:
                stoch_k.append(np.nan)
            else:
                # Get RSI window
                rsi_window = rsi_values[i - self.stoch_length + 1:i + 1]
                valid_rsi = rsi_window[~np.isnan(rsi_window)]
                
                if len(valid_rsi) < 2:
                    stoch_k.append(np.nan)
                else:
                    highest = np.max(valid_rsi)
                    lowest = np.min(valid_rsi)
                    current_rsi = rsi_values[i]
                    
                    if highest == lowest:
                        stoch_k.append(50.0)
                    else:
                        k_value = 100 * (current_rsi - lowest) / (highest - lowest)
                        stoch_k.append(k_value)
        
        stoch_k = np.array(stoch_k)
        
        # Apply smoothing to K
        k_smoothed = self._sma(stoch_k, self.smooth_k)
        
        # Calculate D as smoothed K
        d_smoothed = self._sma(k_smoothed, self.smooth_d)
        
        return {
            'k': k_smoothed,
            'd': d_smoothed
        }
    
    def _sma(self, data: np.ndarray, period: int) -> np.ndarray:
        """Simple moving average"""
        if len(data) < period:
            return np.full_like(data, np.nan)
        
        result = np.full_like(data, np.nan)
        
        for i in range(period - 1, len(data)):
            window = data[i - period + 1:i + 1]
            valid_values = window[~np.isnan(window)]
            
            if len(valid_values) == period:
                result[i] = np.mean(valid_values)
        
        return result
    
    def detect_crossover(self, k: np.ndarray, d: np.ndarray) -> Optional[str]:
        """
        Detect crossover between K and D lines
        
        Returns:
            'bullish' if K crosses above D
            'bearish' if K crosses below D
            None if no crossover
        """
        if len(k) < 2 or len(d) < 2:
            return None
        
        # Get last two values
        k_prev, k_curr = k[-2], k[-1]
        d_prev, d_curr = d[-2], d[-1]
        
        if np.isnan(k_prev) or np.isnan(k_curr) or np.isnan(d_prev) or np.isnan(d_curr):
            return None
        
        # Bullish crossover: K crosses above D
        if k_prev <= d_prev and k_curr > d_curr:
            return 'bullish'
        
        # Bearish crossover: K crosses below D
        if k_prev >= d_prev and k_curr < d_curr:
            return 'bearish'
        
        return None


class SRPowerIndicator:
    """
    Support and Resistance Power Channel indicator based on Pine Script
    """
    
    def __init__(self, length: int = 80, extend: int = 25):
        self.length = length
        self.extend = extend
    
    def calculate(self, data: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate SR Power levels
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            Dictionary with support/resistance levels and power metrics
        """
        if len(data) < self.length:
            return {}
        
        # Get recent data window
        recent_data = data.tail(self.length)
        
        # Find max and min
        max_high = recent_data['High'].max()
        min_low = recent_data['Low'].min()
        mid_point = (max_high + min_low) / 2
        
        # Calculate ATR for band width
        atr_values = self._calculate_atr(data, 200)
        current_atr = atr_values[-1] if len(atr_values) > 0 else (max_high - min_low) * 0.01
        
        band_width = current_atr * 0.5
        
        # Define support and resistance levels
        resistance_level = max_high + band_width
        support_level = min_low - band_width
        
        # Calculate buy/sell power
        buy_power = 0
        sell_power = 0
        
        for _, row in recent_data.iterrows():
            if row['Close'] > row['Open']:
                buy_power += 1
            elif row['Close'] < row['Open']:
                sell_power += 1
        
        # Find index of max/min for reference
        max_idx = recent_data['High'].idxmax()
        min_idx = recent_data['Low'].idxmin()
        
        return {
            'support_level': support_level,
            'resistance_level': resistance_level,
            'mid_point': mid_point,
            'max_high': max_high,
            'min_low': min_low,
            'buy_power': buy_power,
            'sell_power': sell_power,
            'atr_distance': band_width,
            'max_high_time': max_idx,
            'min_low_time': min_idx
        }
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> np.ndarray:
        """Calculate Average True Range"""
        try:
            atr_indicator = ta.volatility.AverageTrueRange(
                high=data['High'],
                low=data['Low'],
                close=data['Close'],
                window=period
            )
            return atr_indicator.average_true_range().fillna(0).values
        except:
            # Fallback calculation
            high_low = data['High'] - data['Low']
            high_close_prev = abs(data['High'] - data['Close'].shift(1))
            low_close_prev = abs(data['Low'] - data['Close'].shift(1))
            
            true_range = pd.concat([high_low, high_close_prev, low_close_prev], axis=1).max(axis=1)
            atr = true_range.rolling(window=period).mean().fillna(0)
            
            return atr.values
    
    def check_proximity_alert(self, current_price: float, sr_data: Dict[str, float]) -> List[str]:
        """
        Check if price is near support or resistance levels
        
        Returns:
            List of alert messages
        """
        alerts = []
        
        if not sr_data:
            return alerts
        
        support_level = sr_data.get('support_level', 0)
        resistance_level = sr_data.get('resistance_level', 0)
        atr_distance = sr_data.get('atr_distance', 0)
        
        # Check proximity to support
        if support_level > 0:
            distance_to_support = abs(current_price - support_level)
            if distance_to_support <= atr_distance:
                alerts.append(f"Price near Support Level: ${support_level:,.2f} (Distance: ${distance_to_support:,.2f})")
        
        # Check proximity to resistance
        if resistance_level > 0:
            distance_to_resistance = abs(current_price - resistance_level)
            if distance_to_resistance <= atr_distance:
                alerts.append(f"Price near Resistance Level: ${resistance_level:,.2f} (Distance: ${distance_to_resistance:,.2f})")
        
        return alerts


def calculate_multi_timeframe_stochastic(data_dict: Dict[str, pd.DataFrame]) -> Dict[str, Dict[str, float]]:
    """
    Calculate Stochastic RSI for multiple timeframes
    
    Args:
        data_dict: Dictionary with timeframe keys and DataFrame values
        
    Returns:
        Dictionary with timeframe keys and stochastic values
    """
    stoch_rsi = StochasticRSI()
    results = {}
    
    for timeframe, df in data_dict.items():
        if df is not None and len(df) > 0:
            stoch_data = stoch_rsi.calculate(df)
            
            if len(stoch_data['k']) > 0 and len(stoch_data['d']) > 0:
                k_current = stoch_data['k'][-1]
                d_current = stoch_data['d'][-1]
                
                if not (np.isnan(k_current) or np.isnan(d_current)):
                    results[timeframe] = {
                        'k': float(k_current),
                        'd': float(d_current),
                        'crossover': stoch_rsi.detect_crossover(stoch_data['k'], stoch_data['d'])
                    }
    
    return results
