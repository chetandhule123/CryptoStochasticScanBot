import streamlit as st
import pandas as pd
import numpy as np
import time
import threading
from datetime import datetime, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json

from scanner import BTCScanner
from state_manager import StateManager
from indicators import StochasticRSI, SRPowerIndicator
from data_handler import DataHandler

st.set_page_config(
    page_title="BTC Stochastic RSI Scanner",
    page_icon="₿",
    layout="wide",
    initial_sidebar_state="expanded"
)

@st.cache_resource
def initialize_components():
    scanner = BTCScanner()
    return scanner

def main():
    st.markdown("""
    <style>
    .main-title {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 10px;
    }
    .sub-title {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 30px;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 20px;
        border-radius: 10px;
        color: white;
        margin: 10px 0;
    }
    .signal-card {
        padding: 15px;
        border-radius: 8px;
        margin: 10px 0;
        border-left: 4px solid #1f77b4;
        background-color: #f0f2f6;
    }
    .bullish {
        border-left-color: #00c853 !important;
        background-color: rgba(0, 200, 83, 0.1) !important;
    }
    .bearish {
        border-left-color: #d50000 !important;
        background-color: rgba(213, 0, 0, 0.1) !important;
    }
    </style>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="main-title">₿ BTC Stochastic RSI Scanner</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Real-time Bitcoin Analysis with SR Power Levels & Telegram Alerts</div>', unsafe_allow_html=True)
    
    scanner = initialize_components()
    
    # Sidebar configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        st.subheader("Scanner Settings")
        st.info("""
        **Timeframes:** 30m, 1h, 4h, 1d
        
        **Stochastic RSI:**
        - RSI Length: 14
        - Stochastic Length: 14
        - K Smoothing: 3
        - D Smoothing: 3
        
        **SR Power:**
        - Length: 80
        - Extend: 25
        
        **Scan Interval:** 5 minutes
        """)
        
        st.divider()
        
        # Control buttons
        st.subheader("🎛️ Controls")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Scan Now", width='stretch'):
                with st.spinner("Scanning..."):
                    scanner.manual_scan()
                    st.success("✅ Scan completed!")
                    time.sleep(1)
                    st.rerun()
        
        with col2:
            if st.button("📱 Test Alert", width='stretch'):
                success = scanner.test_telegram_with_signals()
                if success:
                    st.success("✅ Message sent!")
                else:
                    st.error("❌ Failed to send")
        
        st.divider()
        
        # Auto-scan toggle
        auto_scan = st.toggle("🔄 Auto Scan (5 min)", value=True)
        
        if auto_scan and not st.session_state.get('scanner_running', False):
            st.session_state.scanner_running = True
            scanner_thread = threading.Thread(target=scanner.start_auto_scan, daemon=True)
            scanner_thread.start()
        elif not auto_scan:
            st.session_state.scanner_running = False
            scanner.stop_auto_scan()
        
        st.divider()
        
        # System status
        st.subheader("📊 System Status")
        state = scanner.state_manager.get_state()
        
        status_color = "🟢" if st.session_state.get('scanner_running', False) else "🔴"
        st.metric("Scanner", f"{status_color} {'Active' if st.session_state.get('scanner_running', False) else 'Stopped'}")
        
        last_scan = state.get('last_scan_time', 'Never')
        if isinstance(last_scan, str) and last_scan != 'Never':
            try:
                last_scan_dt = datetime.fromisoformat(last_scan)
                minutes_ago = int((datetime.now() - last_scan_dt).total_seconds() / 60)
                st.metric("Last Scan", f"{minutes_ago}m ago")
            except:
                st.metric("Last Scan", "Never")
        else:
            st.metric("Last Scan", "Never")
        
        total_signals = len(state.get('signal_history', []))
        st.metric("Total Signals", total_signals)
    
    # Main dashboard
    create_dashboard(scanner)
    
    # Auto-refresh
    if 'last_refresh' not in st.session_state:
        st.session_state.last_refresh = time.time()
    
    current_time = time.time()
    if current_time - st.session_state.last_refresh > 30:
        st.session_state.last_refresh = current_time
        st.rerun()

def create_dashboard(scanner):
    state = scanner.state_manager.get_state()
    latest_data = scanner.get_latest_data()
    
    if latest_data is None:
        st.error("⚠️ Unable to fetch BTC data. Please check your internet connection.")
        return
    
    # Top metrics row
    current_price = latest_data['current_price']
    price_change = latest_data.get('price_change_24h', 0)
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        delta_color = "normal" if price_change >= 0 else "inverse"
        st.metric(
            "💰 BTC Price (USD)", 
            f"${current_price:,.2f}",
            delta=f"{price_change:+.2f}%",
            delta_color=delta_color
        )
    
    with col2:
        last_scan = state.get('last_scan_time', 'Never')
        if isinstance(last_scan, str) and last_scan != 'Never':
            try:
                last_scan = datetime.fromisoformat(last_scan).strftime("%H:%M:%S")
            except:
                last_scan = 'Never'
        st.metric("⏱️ Last Scan", last_scan)
    
    with col3:
        total_signals = len(state.get('signal_history', []))
        st.metric("📊 Total Signals", total_signals)
    
    with col4:
        scanner_status = "🟢 Running" if st.session_state.get('scanner_running', False) else "🔴 Stopped"
        st.metric("🖥️ Status", scanner_status)
    
    st.divider()
    
    # Main content in tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📈 Multi-Timeframe Analysis", "🎯 SR Power Levels", "📊 Recent Signals", "📉 Charts"])
    
    with tab1:
        st.subheader("📈 Multi-Timeframe Stochastic RSI")
        display_stochastic_table(latest_data)
    
    with tab2:
        st.subheader("🎯 SR Power Levels")
        display_sr_power_levels(latest_data)
    
    with tab3:
        st.subheader("📊 Recent Signals")
        display_recent_signals(state)
    
    with tab4:
        st.subheader("📉 BTC Price & Indicators")
        display_charts(scanner)

def display_recent_signals(state):
    signal_history = state.get('signal_history', [])
    
    if not signal_history:
        st.info("ℹ️ No signals detected yet. Scanner will check for crossovers every 5 minutes.")
        return
    
    recent_signals = sorted(signal_history, key=lambda x: x['timestamp'], reverse=True)[:10]
    
    for signal in recent_signals:
        signal_type = signal.get('signal', '')
        is_bullish = 'BULLISH' in signal_type.upper()
        card_class = 'bullish' if is_bullish else 'bearish'
        icon = '🟢' if is_bullish else '🔴'
        
        st.markdown(f"""
        <div class="signal-card {card_class}">
            <h4>{icon} {signal_type}</h4>
            <p><strong>Timeframe:</strong> {signal.get('timeframe', 'N/A')}</p>
            <p><strong>Price:</strong> ${signal.get('current_price', 0):,.2f}</p>
            <p><strong>Time:</strong> {datetime.fromisoformat(signal['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        """, unsafe_allow_html=True)

def display_stochastic_table(data):
    if 'stochastic_data' not in data:
        st.warning("⚠️ Stochastic RSI data not available")
        return
    
    stoch_data = data['stochastic_data']
    
    # Include all timeframes: 15m, 30m, 1h, 4h, 1d, 1w
    timeframes = ['15m', '30m', '1h', '4h', '1d', '1w']
    table_data = []
    
    for tf in timeframes:
        if tf in stoch_data:
            k_val = stoch_data[tf].get('k', 0)
            d_val = stoch_data[tf].get('d', 0)
            
            # Determine signal
            if k_val > d_val and k_val > 20:
                signal = "🟢 Bullish"
            elif k_val < d_val and k_val < 80:
                signal = "🔴 Bearish"
            else:
                signal = "⚪ Neutral"
            
            table_data.append({
                'Timeframe': tf.upper(),
                'K Value': f"{k_val:.2f}",
                'D Value': f"{d_val:.2f}",
                'Signal': signal
            })
        else:
            table_data.append({
                'Timeframe': tf.upper(),
                'K Value': 'N/A',
                'D Value': 'N/A',
                'Signal': '⚪ N/A'
            })
    
    if table_data:
        df = pd.DataFrame(table_data)
        st.dataframe(df, width='stretch', hide_index=True)

def display_sr_power_levels(data):
    if 'sr_power' not in data or not data['sr_power']:
        st.warning("⚠️ SR Power data not available - need at least 80 periods of data")
        return
    
    sr_data = data['sr_power']
    current_price = data['current_price']
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 🟢 Support Levels")
        support_level = sr_data.get('support_level', 0)
        
        if support_level > 0:
            distance_to_support = ((current_price - support_level) / support_level) * 100
            st.metric(
                "Support Level",
                f"${support_level:,.2f}",
                delta=f"{distance_to_support:+.2f}%"
            )
        else:
            st.metric("Support Level", "N/A")
        
        buy_power = sr_data.get('buy_power', 0)
        st.metric("Buy Power", f"{buy_power} bars")
        
        min_low = sr_data.get('min_low', 0)
        if min_low > 0:
            st.metric("Period Low", f"${min_low:,.2f}")
    
    with col2:
        st.markdown("### 🔴 Resistance Levels")
        resistance_level = sr_data.get('resistance_level', 0)
        
        if current_price > 0 and resistance_level > 0:
            distance_to_resistance = ((resistance_level - current_price) / current_price) * 100
            st.metric(
                "Resistance Level",
                f"${resistance_level:,.2f}",
                delta=f"{distance_to_resistance:+.2f}%"
            )
        else:
            st.metric("Resistance Level", "N/A")
        
        sell_power = sr_data.get('sell_power', 0)
        st.metric("Sell Power", f"{sell_power} bars")
        
        max_high = sr_data.get('max_high', 0)
        if max_high > 0:
            st.metric("Period High", f"${max_high:,.2f}")
    
    # Proximity alerts
    atr_distance = sr_data.get('atr_distance', 0)
    if support_level > 0 and abs(current_price - support_level) <= atr_distance:
        st.warning(f"⚠️ Price is near Support Level! Distance: ${abs(current_price - support_level):,.2f}")
    
    if resistance_level > 0 and abs(current_price - resistance_level) <= atr_distance:
        st.warning(f"⚠️ Price is near Resistance Level! Distance: ${abs(current_price - resistance_level):,.2f}")

def display_charts(scanner):
    chart_data = scanner.get_chart_data()
    
    if chart_data is None:
        st.warning("⚠️ Chart data not available")
        return
    
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        subplot_titles=('BTC Price with SR Levels', 'Stochastic RSI'),
        row_heights=[0.7, 0.3]
    )
    
    df = chart_data['price_data']
    
    # Candlestick chart
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df['Open'],
            high=df['High'],
            low=df['Low'],
            close=df['Close'],
            name="BTC Price"
        ),
        row=1, col=1
    )
    
    # SR Power levels
    sr_data = chart_data.get('sr_power', {})
    if sr_data:
        support = sr_data.get('support_level', 0)
        resistance = sr_data.get('resistance_level', 0)
        
        if support > 0:
            fig.add_hline(y=support, line_dash="dash", line_color="lime", 
                         annotation_text="Support", row=1, col=1)
        
        if resistance > 0:
            fig.add_hline(y=resistance, line_dash="dash", line_color="fuchsia", 
                         annotation_text="Resistance", row=1, col=1)
    
    # Stochastic RSI
    stoch_data = chart_data.get('stochastic_1h', {})
    if stoch_data and stoch_data.get('k'):
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=stoch_data.get('k', []),
                name="K",
                line=dict(color='#2962FF', width=2)
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=stoch_data.get('d', []),
                name="D",
                line=dict(color='#FF6D00', width=2)
            ),
            row=2, col=1
        )
        
        # Overbought/oversold lines
        fig.add_hline(y=80, line_dash="dot", line_color="red", row=2, col=1, annotation_text="Overbought")
        fig.add_hline(y=20, line_dash="dot", line_color="green", row=2, col=1, annotation_text="Oversold")
    
    fig.update_layout(height=800, xaxis_rangeslider_visible=False, showlegend=True)
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_yaxes(title_text="Stochastic RSI", row=2, col=1)
    
    st.plotly_chart(fig, use_container_width=True)

if __name__ == "__main__":
    main()
