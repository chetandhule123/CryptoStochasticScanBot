# BTC/ETH Cryptocurrency Technical Analysis Scanner

## Overview

This is a real-time cryptocurrency technical analysis application built with Streamlit that monitors Bitcoin (BTC) and Ethereum (ETH) using advanced technical indicators. The system provides automated scanning capabilities with Telegram notifications for trading signals, featuring Stochastic RSI analysis, Support/Resistance Power indicators, and multi-timeframe analysis across 15-minute to weekly charts.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit web application with wide layout and custom CSS styling
- **Visualization**: Plotly for interactive charts with subplots and candlestick diagrams
- **UI Components**: Custom gradient-styled metric cards and responsive design elements
- **Session Management**: Cached resource initialization using `@st.cache_resource` decorator
- **Real-time Updates**: Auto-refreshing dashboard with live price and indicator data

### Backend Architecture
- **Scanner System**: Modular scanner architecture with dedicated components:
  - `BTCScanner`: Main orchestrator coordinating all scanning activities
  - `StochasticRSI`: Pine Script-inspired Stochastic RSI implementation
  - `SRPowerIndicator`: Support/Resistance Power Channel indicator
  - Multi-timeframe analysis engine for comprehensive signal detection
  
- **Threading Architecture**: 
  - Background auto-scan capability running on 5-minute intervals
  - Thread-safe state management with JSON persistence
  - Concurrent scanning across multiple timeframes (30m, 1h, 4h, 1d)

- **Data Pipeline**:
  - Yahoo Finance API integration via yfinance library
  - Built-in caching with 60-second TTL to reduce API calls
  - Automatic timeframe resampling for 4-hour intervals
  - OHLCV (Open, High, Low, Close, Volume) data processing

- **State Management**:
  - Persistent JSON-based state storage (`scanner_state.json`)
  - Signal deduplication to prevent duplicate alerts
  - Historical tracking of scan statistics and alert timestamps
  - Automatic state validation and recovery mechanisms

### Technical Indicators

**Stochastic RSI Implementation**:
- RSI calculation using TA-Lib momentum indicators (14-period default)
- Stochastic transformation over RSI values (14-period stochastic length)
- K-line smoothing (3-period SMA) and D-line calculation (3-period SMA of K)
- Oversold (<20) and overbought (>80) threshold detection

**SR Power Indicator**:
- Support and Resistance channel identification
- Configurable lookback length (80 periods default)
- Extension projection (25 bars forward default)
- Max/min calculation over rolling windows for level detection

**Multi-Timeframe Analysis**:
- Coordinated scanning across 30m, 1h, 4h, and 1d timeframes
- Comprehensive reporting on 15m, 30m, 1h, 4h, 1d, and 1w intervals
- Automatic timeframe aggregation and resampling

### Signal Generation
- **Crossover Detection**: K/D line crossovers in oversold/overbought zones
- **Signal Validation**: Multi-timeframe confirmation for higher accuracy
- **Alert Management**: Cooldown periods to prevent alert spam
- **Risk Assessment**: Automated stop-loss and take-profit level calculations

## External Dependencies

### Third-Party APIs and Services

**Market Data Provider**:
- **Yahoo Finance API** (via yfinance library): Real-time and historical cryptocurrency price data
  - Symbols: BTC-USD, ETH-USD
  - Intervals: 15m, 30m, 1h, 1d, 1wk
  - No authentication required

**Communication Services**:
- **Telegram Bot API**: Real-time trading alert notifications
  - Bot Token: Hardcoded in `telegram_bot.py`
  - Chat ID: Hardcoded for specific user notifications
  - Message formatting: HTML parse mode with TradingView chart links
  - Webhook-less polling architecture

### Python Libraries

**Core Dependencies**:
- `streamlit`: Web application framework and UI components
- `pandas`: Data manipulation and time series analysis
- `numpy`: Numerical computations and array operations
- `yfinance`: Yahoo Finance API wrapper for market data
- `plotly`: Interactive charting and visualization
- `ta`: Technical analysis library for RSI calculations
- `requests`: HTTP client for Telegram API integration

**Standard Library**:
- `json`: State persistence and configuration management
- `threading`: Background scanning and concurrent operations
- `datetime`/`time`: Timestamp handling and scheduling
- `pickle`: Alternative serialization (available but not actively used)

### Data Storage

**File-based Persistence**:
- `scanner_state.json`: Scanner state, signal history, and statistics
  - Signal deduplication records
  - Last scan timestamps
  - Alert cooldown tracking
  - Total scan counters
- No database system currently implemented (note: system designed to potentially add Postgres/Drizzle later)

### Infrastructure Requirements

**Runtime Environment**:
- Python 3.8+ interpreter
- Internet connectivity for real-time market data
- Sufficient memory for multi-timeframe data caching
- File system write permissions for state persistence

**Optional Enhancements**:
- Database integration capability (Postgres-ready architecture)
- Redis for distributed caching (if scaling needed)
- Webhooks for instant Telegram delivery (currently using polling)