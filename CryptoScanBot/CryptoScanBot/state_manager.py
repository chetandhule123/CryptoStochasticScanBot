import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
import pickle

class StateManager:
    """
    Manages persistent state for the scanner to avoid duplicate signals
    """
    
    def __init__(self, state_file: str = "scanner_state.json"):
        self.state_file = state_file
        self.state = self._load_state()
    
    def _load_state(self) -> Dict[str, Any]:
        """
        Load state from file
        
        Returns:
            Dictionary with state data
        """
        if not os.path.exists(self.state_file):
            return self._get_default_state()
        
        try:
            with open(self.state_file, 'r') as f:
                state = json.load(f)
                
            # Validate state structure
            return self._validate_state(state)
            
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading state file: {e}")
            return self._get_default_state()
    
    def _get_default_state(self) -> Dict[str, Any]:
        """
        Get default state structure
        
        Returns:
            Dictionary with default state
        """
        return {
            'signal_history': [],
            'last_signals': {},
            'last_scan_time': None,
            'last_sr_alert_time': None,
            'scanner_started': datetime.now().isoformat(),
            'total_scans': 0,
            'successful_scans': 0,
            'telegram_messages_sent': 0
        }
    
    def _validate_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and fix state structure
        
        Args:
            state: State dictionary to validate
            
        Returns:
            Validated state dictionary
        """
        default_state = self._get_default_state()
        
        # Ensure all required keys exist
        for key, default_value in default_state.items():
            if key not in state:
                state[key] = default_value
        
        # Validate data types
        if not isinstance(state.get('signal_history', []), list):
            state['signal_history'] = []
        
        if not isinstance(state.get('last_signals', {}), dict):
            state['last_signals'] = {}
        
        # Ensure numeric values are numeric
        numeric_fields = ['total_scans', 'successful_scans', 'telegram_messages_sent']
        for field in numeric_fields:
            if not isinstance(state.get(field, 0), (int, float)):
                state[field] = 0
        
        return state
    
    def save_state(self, state: Optional[Dict[str, Any]] = None):
        """
        Save state to file
        
        Args:
            state: State dictionary to save (uses current state if None)
        """
        if state is not None:
            self.state = state
        
        try:
            # Create backup of existing state
            if os.path.exists(self.state_file):
                backup_file = f"{self.state_file}.backup"
                os.rename(self.state_file, backup_file)
            
            # Save new state
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=2, default=str)
            
            # Remove backup on successful save
            backup_file = f"{self.state_file}.backup"
            if os.path.exists(backup_file):
                os.remove(backup_file)
                
        except Exception as e:
            print(f"Error saving state: {e}")
            
            # Restore backup if save failed
            backup_file = f"{self.state_file}.backup"
            if os.path.exists(backup_file):
                os.rename(backup_file, self.state_file)
    
    def get_state(self) -> Dict[str, Any]:
        """
        Get current state
        
        Returns:
            Current state dictionary
        """
        return self.state.copy()
    
    def update_state(self, updates: Dict[str, Any]):
        """
        Update specific state values
        
        Args:
            updates: Dictionary with updates to apply
        """
        self.state.update(updates)
        self.save_state()
    
    def add_signal_to_history(self, signal_data: Dict[str, Any]):
        """
        Add signal to history
        
        Args:
            signal_data: Signal data to add
        """
        if 'signal_history' not in self.state:
            self.state['signal_history'] = []
        
        # Add timestamp if not present
        if 'timestamp' not in signal_data:
            signal_data['timestamp'] = datetime.now().isoformat()
        
        self.state['signal_history'].append(signal_data)
        
        # Keep only last 1000 signals to prevent file from growing too large
        if len(self.state['signal_history']) > 1000:
            self.state['signal_history'] = self.state['signal_history'][-1000:]
        
        self.save_state()
    
    def get_recent_signals(self, count: int = 10) -> list:
        """
        Get recent signals from history
        
        Args:
            count: Number of recent signals to return
            
        Returns:
            List of recent signal dictionaries
        """
        signals = self.state.get('signal_history', [])
        
        # Sort by timestamp (most recent first)
        try:
            sorted_signals = sorted(
                signals, 
                key=lambda x: datetime.fromisoformat(x.get('timestamp', '1970-01-01')),
                reverse=True
            )
            return sorted_signals[:count]
        except:
            # Fallback if timestamp parsing fails
            return signals[-count:] if len(signals) >= count else signals
    
    def get_last_signal_time(self, timeframe: str, signal_type: str) -> Optional[datetime]:
        """
        Get timestamp of last signal of specified type and timeframe
        
        Args:
            timeframe: Timeframe string
            signal_type: Signal type ('bullish' or 'bearish')
            
        Returns:
            datetime of last signal or None if not found
        """
        key = f"{timeframe}_{signal_type}"
        last_signals = self.state.get('last_signals', {})
        
        if key in last_signals:
            try:
                return datetime.fromisoformat(last_signals[key])
            except:
                return None
        
        return None
    
    def set_last_signal_time(self, timeframe: str, signal_type: str, timestamp: Optional[datetime] = None):
        """
        Set timestamp of last signal
        
        Args:
            timeframe: Timeframe string
            signal_type: Signal type ('bullish' or 'bearish')
            timestamp: Timestamp to set (uses current time if None)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        key = f"{timeframe}_{signal_type}"
        
        if 'last_signals' not in self.state:
            self.state['last_signals'] = {}
        
        self.state['last_signals'][key] = timestamp.isoformat()
        self.save_state()
    
    def increment_counter(self, counter_name: str):
        """
        Increment a counter in state
        
        Args:
            counter_name: Name of counter to increment
        """
        if counter_name not in self.state:
            self.state[counter_name] = 0
        
        self.state[counter_name] += 1
        self.save_state()
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get scanner statistics
        
        Returns:
            Dictionary with statistics
        """
        state = self.get_state()
        
        total_signals = len(state.get('signal_history', []))
        
        # Count signals by type
        bullish_signals = 0
        bearish_signals = 0
        
        for signal in state.get('signal_history', []):
            signal_text = signal.get('signal', '').upper()
            if 'BULLISH' in signal_text:
                bullish_signals += 1
            elif 'BEARISH' in signal_text:
                bearish_signals += 1
        
        # Calculate uptime
        started_time = state.get('scanner_started')
        uptime_hours = 0
        if started_time:
            try:
                start_dt = datetime.fromisoformat(started_time)
                uptime_delta = datetime.now() - start_dt
                uptime_hours = uptime_delta.total_seconds() / 3600
            except:
                pass
        
        return {
            'total_signals': total_signals,
            'bullish_signals': bullish_signals,
            'bearish_signals': bearish_signals,
            'total_scans': state.get('total_scans', 0),
            'successful_scans': state.get('successful_scans', 0),
            'telegram_messages_sent': state.get('telegram_messages_sent', 0),
            'uptime_hours': uptime_hours,
            'last_scan_time': state.get('last_scan_time'),
            'success_rate': (
                state.get('successful_scans', 0) / max(state.get('total_scans', 1), 1) * 100
            )
        }
    
    def clear_history(self, keep_recent: int = 0):
        """
        Clear signal history
        
        Args:
            keep_recent: Number of recent signals to keep
        """
        if keep_recent > 0:
            recent_signals = self.get_recent_signals(keep_recent)
            self.state['signal_history'] = recent_signals
        else:
            self.state['signal_history'] = []
        
        self.save_state()
        print(f"Signal history cleared, kept {keep_recent} recent signals")
    
    def reset_state(self):
        """Reset state to default values"""
        self.state = self._get_default_state()
        self.save_state()
        print("State reset to default values")
