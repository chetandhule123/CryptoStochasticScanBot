import requests
import json
import os
from typing import Optional, Dict, Any
from datetime import datetime

class TelegramBot:
    """
    Telegram bot for sending trading alerts
    """
    
    def __init__(self):
        # Use hardcoded values as specified in the request
        self.bot_token = "7260966679:AAEuaS83RplWcxeqDNlk_PcQmJ3PCjghZGY"
        self.chat_id = "6694141390"
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
    
    def send_message(self, message: str, parse_mode: str = "HTML") -> bool:
        """
        Send message to Telegram chat
        
        Args:
            message: Message text to send
            parse_mode: Telegram parse mode (HTML, Markdown, or None)
            
        Returns:
            True if message sent successfully, False otherwise
        """
        url = f"{self.base_url}/sendMessage"
        
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        
        try:
            response = requests.post(url, data=payload, timeout=10)
            response.raise_for_status()
            
            result = response.json()
            return result.get("ok", False)
            
        except requests.exceptions.RequestException as e:
            print(f"Error sending Telegram message: {e}")
            return False
        except json.JSONDecodeError as e:
            print(f"Error parsing Telegram response: {e}")
            return False
    
    def send_crossover_alert(self, signal_data: Dict[str, Any], 
                           stochastic_table: Dict[str, Dict[str, float]],
                           previous_price_data: Optional[Dict[str, Any]] = None) -> bool:
        """
        Send crossover alert with comprehensive information
        
        Args:
            signal_data: Dictionary containing signal information
            stochastic_table: Multi-timeframe stochastic RSI data
            previous_price_data: Previous high/low price data when same signal occurred
            
        Returns:
            True if message sent successfully, False otherwise
        """
        try:
            # Build message
            signal_type = signal_data.get('signal', '').upper()
            timeframe = signal_data.get('timeframe', '')
            current_price = signal_data.get('current_price', 0)
            timestamp = signal_data.get('timestamp', datetime.now().isoformat())
            
            # Format timestamp
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            formatted_time = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
            
            # Signal emoji
            signal_emoji = "🟢" if "BULLISH" in signal_type else "🔴"
            
            message = f"""
{signal_emoji} <b>BTC STOCHASTIC RSI CROSSOVER ALERT</b>

<b>Signal:</b> {signal_type} ({timeframe})
<b>Time:</b> {formatted_time}
<b>Current Price:</b> ${current_price:,.2f}
"""
            
            # Add previous price information if available
            if previous_price_data:
                prev_price = previous_price_data.get('price', 0)
                prev_time = previous_price_data.get('timestamp', '')
                
                if prev_time:
                    prev_dt = datetime.fromisoformat(prev_time.replace('Z', '+00:00'))
                    prev_formatted = prev_dt.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    prev_formatted = "Unknown"
                
                price_change = ((current_price - prev_price) / prev_price) * 100 if prev_price > 0 else 0
                
                message += f"""
<b>Previous {signal_type} Signal:</b>
Price: ${prev_price:,.2f} ({prev_formatted})
Change: {price_change:+.2f}%
"""
            
            # Add multi-timeframe Stochastic RSI table
            message += "\n<b>📊 Multi-Timeframe Stochastic RSI:</b>\n"
            message += "<pre>"
            message += "Timeframe │   K   │   D   │ Signal\n"
            message += "──────────┼───────┼───────┼─────────\n"
            
            timeframe_order = ['15m', '30m', '1h', '1d', '1w']
            
            for tf in timeframe_order:
                if tf in stochastic_table:
                    data = stochastic_table[tf]
                    k_val = data.get('k', 0)
                    d_val = data.get('d', 0)
                    
                    # Determine signal
                    if k_val > d_val and k_val > 20:
                        tf_signal = "🟢 Bull"
                    elif k_val < d_val and k_val < 80:
                        tf_signal = "🔴 Bear"
                    else:
                        tf_signal = "⚪ Neut"
                    
                    message += f"{tf:>9} │ {k_val:5.1f} │ {d_val:5.1f} │ {tf_signal}\n"
                else:
                    message += f"{tf:>9} │   N/A │   N/A │   N/A\n"
            
            message += "</pre>"
            
            # Add footer
            message += f"\n<i>BTC Stochastic RSI Scanner - {formatted_time}</i>"
            
            return self.send_message(message)
            
        except Exception as e:
            print(f"Error formatting crossover alert: {e}")
            return False
    
    def send_sr_proximity_alert(self, price_data: Dict[str, Any], 
                              sr_data: Dict[str, Any]) -> bool:
        """
        Send SR Power level proximity alert
        
        Args:
            price_data: Current price information
            sr_data: Support/Resistance level data
            
        Returns:
            True if message sent successfully, False otherwise
        """
        try:
            current_price = price_data.get('current_price', 0)
            timestamp = price_data.get('timestamp', datetime.now().isoformat())
            
            # Format timestamp
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            formatted_time = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
            
            support_level = sr_data.get('support_level', 0)
            resistance_level = sr_data.get('resistance_level', 0)
            
            # Determine which level is closer
            dist_to_support = abs(current_price - support_level) if support_level > 0 else float('inf')
            dist_to_resistance = abs(current_price - resistance_level) if resistance_level > 0 else float('inf')
            
            if dist_to_support <= dist_to_resistance:
                level_type = "SUPPORT"
                level_price = support_level
                distance = dist_to_support
                emoji = "🟢"
            else:
                level_type = "RESISTANCE"
                level_price = resistance_level
                distance = dist_to_resistance
                emoji = "🔴"
            
            message = f"""
⚠️ <b>BTC SR POWER PROXIMITY ALERT</b>

{emoji} <b>Price Near {level_type} Level</b>

<b>Current Price:</b> ${current_price:,.2f}
<b>{level_type} Level:</b> ${level_price:,.2f}
<b>Distance:</b> ${distance:,.2f}

<b>SR Power Data:</b>
Support: ${support_level:,.2f}
Resistance: ${resistance_level:,.2f}
Buy Power: {sr_data.get('buy_power', 0)}
Sell Power: {sr_data.get('sell_power', 0)}

<b>Time:</b> {formatted_time}

<i>BTC SR Power Scanner</i>
"""
            
            return self.send_message(message)
            
        except Exception as e:
            print(f"Error formatting SR proximity alert: {e}")
            return False
    
    def send_test_message(self) -> bool:
        """
        Send test message to verify bot functionality
        
        Returns:
            True if message sent successfully, False otherwise
        """
        test_message = f"""
🤖 <b>BTC Scanner Test Message</b>

✅ Bot is working correctly!
📱 Telegram integration active
⏰ {datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}

<i>If you receive this message, alerts are configured properly.</i>
"""
        
        return self.send_message(test_message)
    
    def validate_configuration(self) -> bool:
        """
        Validate bot configuration by testing the connection
        
        Returns:
            True if configuration is valid, False otherwise
        """
        try:
            url = f"{self.base_url}/getMe"
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            
            result = response.json()
            return result.get("ok", False)
            
        except:
            return False
