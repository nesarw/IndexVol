# IndexVol - Indian Options Volatility Surface Platform

> An institutional-grade options analytics platform for NIFTY and BANKNIFTY, featuring real-time volatility surface modeling, risk analytics, and historical data replay capabilities.

![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-blue)
![Python](https://img.shields.io/badge/Python-3.11+-green)
![React](https://img.shields.io/badge/React-18+-61DAFB)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Overview

IndexVol is an offline-first options analytics platform that ingests official NSE derivatives settlement data and provides comprehensive volatility analysis tools. The system supports live-replay simulation for intraday strategy testing without requiring market hours access.

### Key Features

- **📊 Dashboard**: Real-time overview with spot price, ATM volatility, regime indicators, and skew metrics
- **📋 Option Chain**: Full option chain with IV, Greeks, and moneyness filtering
- **📈 Volatility Smile**: IV vs strike visualization across multiple expiries
- **🌐 3D Volatility Surface**: Interactive 3D/heatmap surface with spline interpolation
- **⚠️ Risk Analytics**: Term structure analysis, skew profiles, and volatility regime detection
- **📥 Offline Ingestion**: Downloads official NSE EOD Bhavcopy files
- **🔄 Market Replay**: Simulates live ticks from historical data for backtesting

## Screenshots

The platform features a Bloomberg Terminal-inspired dark theme with institutional-grade aesthetics:

- **Teal accent color** (#1e7898) for primary UI elements
- **Green indicators** (#00f08c) for bullish/positive data
- **Red indicators** for bearish/negative data
- **Monospace fonts** (JetBrains Mono) for data display

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Frontend                           │
│  (Dashboard, Option Chain, Volatility Smile, Surface, Risk)    │
└──────────────────────────┬──────────────────────────────────────┘
                           │ REST API / WebSocket
┌──────────────────────────▼──────────────────────────────────────┐
│                     FastAPI Backend                              │
│            (API Routes, WebSocket Handler)                       │
└──────┬─────────────┬─────────────┬─────────────┬────────────────┘
       │             │             │             │
┌──────▼──────┐ ┌────▼─────┐ ┌─────▼─────┐ ┌─────▼──────┐
│ Ingestion   │ │ Analytics│ │  Cleaning │ │   Replay   │
│ Pipeline    │ │ Engine   │ │  Engine   │ │   Engine   │
└──────┬──────┘ └────┬─────┘ └─────┬─────┘ └─────┬──────┘
       │             │             │             │
┌──────▼─────────────▼─────────────▼─────────────▼────────────────┐
│                    PostgreSQL Database                           │
│    (Instruments, Raw Options, Clean Options, IV/Greeks,         │
│     Volatility Smiles, Surfaces)                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Tech Stack

### Backend
- **Python 3.11+** - Core runtime
- **FastAPI** - REST API & WebSocket server
- **PostgreSQL** - Primary database
- **SQLAlchemy** - ORM
- **NumPy/SciPy** - Numerical computations
- **Black-Scholes** - IV computation via Newton-Raphson

### Frontend
- **React 18** - UI framework
- **React Router DOM** - Navigation
- **Tailwind CSS 3** - Styling
- **Plotly.js** - Interactive charts (2D/3D)
- **Lucide React** - Icons
- **Vite** - Build tool

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Node.js 18+

### Backend Setup

```bash
# Clone repository
git clone https://github.com/nesarw/IndexVol.git
cd "IndexVol"

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env with your database credentials

# Initialize database
python -c "from backend.db.models import Base, engine; Base.metadata.create_all(engine)"

# Run backend
uvicorn backend.api.main:app --reload
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

The application will be available at:
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

## API Endpoints

### Data Ingestion
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/ingest?symbol=NIFTY&date=2024-01-05` | Trigger EOD ingestion |

### Option Chain
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/option-chain?symbol=NIFTY` | Get option chain with IV/Greeks |

### Volatility Analytics
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/smile?symbol=NIFTY` | Volatility smile data |
| GET | `/surface?symbol=NIFTY` | 3D volatility surface |
| GET | `/api/risk-analytics?symbol=NIFTY` | Risk metrics & regime |

### Market Replay
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/replay/start` | Start historical replay |
| WS | `/ws` | WebSocket for streaming ticks |

## Project Structure

```
IndexVol/
├── backend/
│   ├── api/              # FastAPI endpoints
│   │   └── main.py       # API routes & WebSocket
│   ├── ingestion/        # Data pipeline
│   │   ├── nse_fetcher.py
│   │   ├── nse_downloader.py
│   │   ├── normalizer.py
│   │   └── db_ingestion.py
│   ├── cleaning/         # Data validation
│   │   └── cleaner.py    # Quality filters
│   ├── analytics/        # Computations
│   │   ├── iv_engine.py  # Black-Scholes IV
│   │   ├── smile.py      # Smile construction
│   │   ├── surface.py    # Surface modeling
│   │   └── risk_metrics.py
│   ├── replay_engine/    # Market simulation
│   ├── db/               # Database models
│   │   └── models.py
│   └── config/           # Settings
│       └── settings.py
├── frontend/
│   ├── src/
│   │   ├── components/   # React components
│   │   │   └── Layout.jsx
│   │   ├── pages/        # Page components
│   │   │   ├── Dashboard.jsx
│   │   │   ├── OptionChain.jsx
│   │   │   ├── VolatilitySmile.jsx
│   │   │   ├── VolatilitySurface.jsx
│   │   │   ├── RiskAnalytics.jsx
│   │   │   ├── OfflineIngestion.jsx
│   │   │   └── ReplaySession.jsx
│   │   ├── context/      # React context
│   │   ├── App.jsx
│   │   └── index.css     # Tailwind + theme
│   ├── tailwind.config.js
│   └── vite.config.js
├── data/                 # Data storage
│   ├── raw/              # Downloaded files
│   ├── extracted/        # Unzipped CSVs
│   └── clean/            # Processed data
└── requirements.txt
```

## Data Sources

1. **NSE Official Files**: Downloads daily FO Bhavcopy from NSE Archives
2. **Replay Engine**: Simulates intraday ticks for testing without live market

### Recommended Test Dates

| Date | Description |
|------|-------------|
| 2024-01-05 | Recommended first test |
| 2024-01-24 | Pre-expiry week |
| 2024-02-01 | Union Budget (High Vol) |
| 2024-02-29 | Monthly Expiry |

## Configuration

Key settings in `backend/config/settings.py`:

```python
# Market Parameters
risk_free_rate = 0.065      # RBI reference rate
trading_days_per_year = 252

# Data Cleaning
max_bid_ask_spread_pct = 0.20
min_volume = 0
max_otm_pct = 0.30

# Lot Sizes
nifty_lot_size = 25
banknifty_lot_size = 15
```

## Recent Updates

### v0.2.0 (December 2024)
- **UI Redesign**: Complete frontend overhaul with Bloomberg Terminal aesthetics
- **Theme System**: HSL-based theming with teal primary color
- **Chart Improvements**: Fixed Plotly modebar alignment
- **Data Cleaning Fix**: Historical data now processes correctly
- **Stability**: Multiple bug fixes for option chain and analytics pages

### v0.1.0 (Initial Release)
- Core ingestion pipeline
- IV/Greeks computation
- Basic API endpoints
- Database schema

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Troubleshooting
 
 ### Virtual Environment Issues
 
 If you encounter errors related to `python.exe` not being found or permission denied when creating the virtual environment:
 
 1. **Deactivate and Remove**:
    ```powershell
    deactivate
    Remove-Item -Recurse -Force venv
    ```
 2. **Recreate**:
    ```powershell
    python -m venv venv
    .\venv\Scripts\activate
    pip install -r requirements.txt
    ```
 
 ### Port Conflicts
 
 - If the backend fails to start, ensure port `8000` is free.
 - If the frontend fails, ensure port `5173` is free.
 
 ## Acknowledgments

- NSE India for providing official derivatives data
- Black-Scholes model implementation
- React and FastAPI communities

---

**Note**: This platform is designed for educational and research purposes. Always verify data accuracy before making trading decisions.
