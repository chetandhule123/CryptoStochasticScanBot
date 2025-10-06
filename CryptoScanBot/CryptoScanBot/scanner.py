import time
import threading
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np

from data_handler import DataHandler
from indicators import StochasticRSI, SRPowerIndicator, calculate_multi_timeframe_stochastic
from telegram_bot import TelegramBot
from state_manager import StateManager

class BTCScanner:
    """
    Main BTC scanning class that orchestrates all components
    """
    
    def __init__(self):
        self.data_handler = DataHandler()
        self.stoch_rsi = StochasticRSI(rsi_length=14, stoch_length=14, smooth_k=3, smooth_d=3)
        self.sr_power = SRPowerIndicator(length=80, extend=25)
        self.telegram_bot = TelegramBot()
        self.state_manager = StateManager()
        
        # Scanning configuration
        self.scan_timeframes = ['30m', '1h', '4h', '1d']
        self.report_timeframes = ['15m', '30m', '1h', '4h', '1d', '1w']
        
        # Threading control
        self._scanning = False
        self._scan_thread = None
        
        # Initialize state
        self._initialize_scanner()
    
    def _initialize_scanner(self):
        """Initialize scanner with default state"""
        state = self.state_manager.get_state()
        if 'signal_history' not in state:
            state['signal_history'] = []
        if 'last_signals' not in state:
            state['last_signals'] = {}
        if 'last_sr_alert_time' not in state:
            state['last_sr_alert_time'] = None
        
        self.state_manager.save_state(state)
    
    def start_auto_scan(self):
        """Start automatic scanning every 5 minutes"""
        self._scanning = True
        
        while self._scanning:
            try:
                self.scan_for_signals()
                
                # Sleep for 5 minutes (300 seconds)
                for _ in range(300):
                    if not self._scanning:
                        break
                    time.sleep(1)
                    
            except Exception as e:
                print(f"Error in auto scan: {e}")
                time.sleep(60)  # Wait 1 minute before retrying on error
    
    def stop_auto_scan(self):
        """Stop automatic scanning"""
        self._scanning = False
    
    def manual_scan(self):
        """Perform manual scan"""
        return self.scan_for_signals()
    
    def scan_for_signals(self) -> bool:
        """
        Main scanning function that checks for crossovers and SR proximity
        
        Returns:
            True if scan completed successfully, False otherwise
        """
        try:
            print(f"Starting scan at {datetime.now()}")
            
            # Update scan time
            state = self.state_manager.get_state()
            state['last_scan_time'] = datetime.now().isoformat()
            
            # Get current BTC data for all timeframes
            data_dict = {}
            for tf in self.report_timeframes:  # Include all reporting timeframes
                data_dict[tf] = self.data_handler.get_btc_data(tf, limit=500)
            
            if not any(df is not None for df in data_dict.values()):
                print("Failed to fetch BTC data")
                return False
            
            # Get current price
            current_data = data_dict.get('1h')  # Use 1h as reference
            if current_data is None or len(current_data) == 0:
                print("No current price data available")
                return False
            
            current_price = float(current_data['Close'].iloc[-1])
            
            # Check for crossovers in scanning timeframes
            crossover_detected = False
            
            for timeframe in self.scan_timeframes:
                df = data_dict.get(timeframe)
                if df is None or len(df) < 50:
                    continue
                
                # Calculate Stochastic RSI
                stoch_data = self.stoch_rsi.calculate(df)
                
                if len(stoch_data['k']) == 0 or len(stoch_data['d']) == 0:
                    continue
                
                # Detect crossover
                crossover = self.stoch_rsi.detect_crossover(stoch_data['k'], stoch_data['d'])
                
                if crossover:
                    # Check if this is a new signal (avoid duplicates)
                    if self._is_new_signal(timeframe, crossover):
                        crossover_detected = True
                        
                        # Get multi-timeframe data for report
                        stochastic_table = calculate_multi_timeframe_stochastic(data_dict)
                        
                        # Get previous signal data
                        previous_data = self._get_previous_signal_data(timeframe, crossover)
                        
                        # Create signal data
                        signal_data = {
                            'timeframe': timeframe,
                            'signal': f"{crossover.upper()} CROSSOVER",
                            'current_price': current_price,
                            'timestamp': datetime.now().isoformat(),
                            'k_value': float(stoch_data['k'][-1]),
                            'd_value': float(stoch_data['d'][-1])
                        }
                        
                        # Send Telegram alert
                        success = self.telegram_bot.send_crossover_alert(
                            signal_data, stochastic_table, previous_data
                        )
                        
                        if success:
                            # Save signal to history
                            self._save_signal_to_history(signal_data)
                            print(f"Crossover alert sent: {crossover.upper()} on {timeframe}")
                        else:
                            print(f"Failed to send crossover alert for {timeframe}")
            
            # Check SR Power proximity
            self._check_sr_proximity(data_dict.get('1h'), current_price)
            
            # Save updated state
            self.state_manager.save_state(state)
            
            print(f"Scan completed. Crossover detected: {crossover_detected}")
            return True
            
        except Exception as e:
            print(f"Error in scan_for_signals: {e}")
            return False
    
    def _is_new_signal(self, timeframe: str, signal_type: str) -> bool:
        """
        Check if this is a new signal (not a duplicate)
        
        Args:
            timeframe: Trading timeframe
            signal_type: 'bullish' or 'bearish'
            
        Returns:
            True if signal is new, False if duplicate
        """
        state = self.state_manager.get_state()
        last_signals = state.get('last_signals', {})
        
        key = f"{timeframe}_{signal_type}"
        current_time = datetime.now()
        
        if key in last_signals:
            last_signal_time = datetime.fromisoformat(last_signals[key])
            
            # Consider signal new if more than 4 hours have passed
            # This prevents duplicate signals on the same crossover
            if (current_time - last_signal_time) < timedelta(hours=4):
                return False
        
        # Update last signal time
        last_signals[key] = current_time.isoformat()
        state['last_signals'] = last_signals
        
        return True
    
    def _get_previous_signal_data(self, timeframe: str, signal_type: str) -> Optional[Dict[str, Any]]:
        """
        Get data from the most recent occurrence of the same signal type
        
        Args:
            timeframe: Trading timeframe
            signal_type: 'bullish' or 'bearish'
            
        Returns:
            Dictionary with previous signal data or None
        """
        state = self.state_manager.get_state()
        signal_history = state.get('signal_history', [])
        
        # Find most recent signal of same type and timeframe
        for signal in reversed(signal_history):
            if (signal.get('timeframe') == timeframe and 
                signal_type.upper() in signal.get('signal', '').upper()):
                
                return {
                    'price': signal.get('current_price'),
                    'timestamp': signal.get('timestamp')
                }
        
        return None
    
    def _save_signal_to_history(self, signal_data: Dict[str, Any]):
        """Save signal to history"""
        state = self.state_manager.get_state()
        signal_history = state.get('signal_history', [])
        
        signal_history.append(signal_data)
        
        # Keep only last 100 signals to prevent memory issues
        if len(signal_history) > 100:
            signal_history = signal_history[-100:]
        
        state['signal_history'] = signal_history
    
    def _check_sr_proximity(self, data: Optional[pd.DataFrame], current_price: float):
        """
        Check if price is near SR Power levels and send alerts
        
        Args:
            data: Current price data
            current_price: Current BTC price
        """
        if data is None or len(data) < 80:
            return
        
        try:
            # Calculate SR Power levels
            sr_data = self.sr_power.calculate(data)
            
            if not sr_data:
                return
            
            # Check proximity
            alerts = self.sr_power.check_proximity_alert(current_price, sr_data)
            
            if alerts:
                # Check if we should send alert (avoid spam)
                state = self.state_manager.get_state()
                last_sr_alert = state.get('last_sr_alert_time')
                current_time = datetime.now()
                
                send_alert = True
                if last_sr_alert:
                    last_alert_time = datetime.fromisoformat(last_sr_alert)
                    if (current_time - last_alert_time) < timedelta(hours=1):
                        send_alert = False
                
                if send_alert:
                    price_data = {
                        'current_price': current_price,
                        'timestamp': current_time.isoformat()
                    }
                    
                    success = self.telegram_bot.send_sr_proximity_alert(price_data, sr_data)
                    
                    if success:
                        state['last_sr_alert_time'] = current_time.isoformat()
                        print(f"SR proximity alert sent: {alerts[0]}")
                    else:
                        print("Failed to send SR proximity alert")
        
        except Exception as e:
            print(f"Error checking SR proximity: {e}")
    
    def get_latest_data(self) -> Optional[Dict[str, Any]]:
        """
        Get latest data for dashboard display
        
        Returns:
            Dictionary with latest data or None if error
        """
        try:
            # Get data for multiple timeframes
            data_dict = {}
            for tf in self.report_timeframes:
                data_dict[tf] = self.data_handler.get_btc_data(tf, limit=200)
            
            # Get current price from 1h data
            current_data = data_dict.get('1h')
            if current_data is None or len(current_data) == 0:
                return None
            
            current_price = float(current_data['Close'].iloc[-1])
            
            # Calculate price change
            if len(current_data) >= 24:  # Approximate 24h change
                price_24h_ago = float(current_data['Close'].iloc[-24])
                price_change_24h = ((current_price - price_24h_ago) / price_24h_ago) * 100
            else:
                price_change_24h = 0
            
            # Calculate multi-timeframe Stochastic RSI
            stochastic_data = calculate_multi_timeframe_stochastic(data_dict)
            
            # Calculate SR Power levels
            sr_power_data = {}
            if current_data is not None and len(current_data) >= 80:
                sr_power_data = self.sr_power.calculate(current_data)
            
            return {
                'current_price': current_price,
                'price_change_24h': price_change_24h,
                'stochastic_data': stochastic_data,
                'sr_power': sr_power_data,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"Error getting latest data: {e}")
            return None
    
    def get_chart_data(self) -> Optional[Dict[str, Any]]:
        """
        Get data for chart visualization
        
        Returns:
            Dictionary with chart data or None if error
        """
        try:
            # Get 1h data for charts (200 periods)
            df = self.data_handler.get_btc_data('1h', limit=200)
            
            if df is None or len(df) == 0:
                return None
            
            # Calculate Stochastic RSI for chart
            stoch_data = self.stoch_rsi.calculate(df)
            
            # Calculate SR Power levels
            sr_power_data = {}
            if len(df) >= 80:
                sr_power_data = self.sr_power.calculate(df)
            
            return {
                'price_data': df,
                'stochastic_1h': {
                    'k': stoch_data['k'].tolist() if len(stoch_data['k']) > 0 else [],
                    'd': stoch_data['d'].tolist() if len(stoch_data['d']) > 0 else []
                },
                'sr_power': sr_power_data
            }
            
        except Exception as e:
            print(f"Error getting chart data: {e}")
            return None
    
    def test_telegram(self) -> bool:
        """Test Telegram bot functionality"""
        return self.telegram_bot.send_test_message()
    
    def test_telegram_with_signals(self) -> bool:
        """Test Telegram bot with comprehensive signal status"""
        try:
            # Get latest data
            latest_data = self.get_latest_data()
            
            if latest_data is None:
                return self.telegram_bot.send_test_message()
            
            # Build comprehensive status message
            current_price = latest_data['current_price']
            stochastic_data = latest_data.get('stochastic_data', {})
            sr_power = latest_data.get('sr_power', {})
            
            message = f"""
🤖 <b>BTC SCANNER STATUS TEST</b>

💰 <b>Current Price:</b> ${current_price:,.2f}

<b>📊 Multi-Timeframe Stochastic RSI Signals:</b>
<pre>
Timeframe │   K   │   D   │ Signal
──────────┼───────┼───────┼─────────"""
            
            timeframes = ['15m', '30m', '1h', '4h', '1d', '1w']
            for tf in timeframes:
                if tf in stochastic_data:
                    data = stochastic_data[tf]
                    k_val = data.get('k', 0)
                    d_val = data.get('d', 0)
                    
                    # Determine signal
                    if k_val > d_val and k_val > 20:
                        signal = "🟢 Bull"
                    elif k_val < d_val and k_val < 80:
                        signal = "🔴 Bear"
                    else:
                        signal = "⚪ Neut"
                    
                    message += f"\n{tf:>9} │ {k_val:5.1f} │ {d_val:5.1f} │ {signal}"
                else:
                    message += f"\n{tf:>9} │   N/A │   N/A │   N/A"
            
            message += "</pre>\n"
            
            # Add SR Power levels
            if sr_power:
                support = sr_power.get('support_level', 0)
                resistance = sr_power.get('resistance_level', 0)
                buy_power = sr_power.get('buy_power', 0)
                sell_power = sr_power.get('sell_power', 0)
                
                message += f"""
<b>🎯 SR Power Levels:</b>
Support: ${support:,.2f}
Resistance: ${resistance:,.2f}
Buy Power: {buy_power} bars
Sell Power: {sell_power} bars
"""
            else:
                message += "\n<b>🎯 SR Power Levels:</b> Calculating...\n"
            
            # Add recent signals
            state = self.state_manager.get_state()
            signal_history = state.get('signal_history', [])
            
            if signal_history:
                recent = sorted(signal_history, key=lambda x: x['timestamp'], reverse=True)[:3]
                message += "\n<b>📈 Recent Signals:</b>\n"
                for sig in recent:
                    sig_type = sig.get('signal', 'Unknown')
                    tf = sig.get('timeframe', 'N/A')
                    price = sig.get('current_price', 0)
                    message += f"• {sig_type} ({tf}) @ ${price:,.2f}\n"
            
            message += f"\n<i>Test sent at {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</i>"
            
            return self.telegram_bot.send_message(message)
            
        except Exception as e:
            print(f"Error sending test telegram with signals: {e}")
            return self.telegram_bot.send_test_message()
