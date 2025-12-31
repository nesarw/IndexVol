"""
FastAPI Backend for Indian Options Volatility Surface Platform.

Exposes analytics endpoints for option chain data, IV, surfaces, and risk metrics.
"""

from datetime import date, datetime
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.db.session import get_db, init_db
from backend.db.models import Instrument, OptionChainRaw, OptionChainClean, OptionIVGreeks, VolSurfaceSnapshot
from backend.ingestion.nse_fetcher import OptionChainIngestionService
from backend.cleaning.cleaner import DataCleaningService
from backend.analytics.iv_engine import IVGreeksService
from backend.analytics.smile import SmileService
from backend.analytics.surface import SurfaceService
from backend.analytics.risk_metrics import RiskAnalytics

from .schemas import (
    InstrumentResponse,
    OptionChainRawResponse,
    OptionChainCleanResponse,
    IVGreeksResponse,
    SmileDataResponse,
    SurfaceDataResponse,
    ATMTermStructureResponse,
    SkewMetricsResponse,
    VolRegimeResponse,
    IngestionRequest,
    IngestionResponse,
    HealthCheckResponse,
    PaginatedResponse,
)


import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Indian Options Volatility Surface Platform",
    description="Analytics API for NIFTY and BANKNIFTY options volatility",
    version=settings.app_version,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============= Startup Events =============

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    try:
        init_db()
    except Exception as e:
        print(f"Database initialization warning: {e}")


# ============= Health Check =============

@app.get("/health", response_model=HealthCheckResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)):
    """Check system health."""
    db_status = "connected"
    try:
        db.execute("SELECT 1")
    except Exception:
        db_status = "disconnected"
    
    return HealthCheckResponse(
        status="healthy",
        version=settings.app_version,
        database=db_status,
        timestamp=datetime.now().isoformat(),
    )


# ============= Data Info =============

@app.get("/data-info", tags=["System"])
def get_data_info(db: Session = Depends(get_db)):
    """Get information about the currently loaded data, including the most recently ingested date."""
    
    # Get the most recently INGESTED surface (by created_at, not snapshot_date)
    # This ensures we show the date of the data that was last ingested, not chronologically recent
    latest_surface = db.query(VolSurfaceSnapshot).order_by(VolSurfaceSnapshot.created_at.desc()).first()
    
    if latest_surface and latest_surface.snapshot_date:
        data_date = latest_surface.snapshot_date.isoformat()
    else:
        data_date = None
    
    return {
        "data_date": data_date,
        "has_data": data_date is not None
    }


# ============= Instruments =============

@app.get("/instruments", response_model=List[InstrumentResponse], tags=["Instruments"])
def get_instruments(db: Session = Depends(get_db)):
    """Get all available instruments."""
    instruments = db.query(Instrument).filter(Instrument.is_active == True).all()
    return instruments


@app.get("/instruments/{symbol}", response_model=InstrumentResponse, tags=["Instruments"])
def get_instrument(symbol: str, db: Session = Depends(get_db)):
    """Get instrument by symbol."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    return instrument


# ============= Data Ingestion =============

@app.post("/ingest", response_model=IngestionResponse, tags=["Ingestion"])
def ingest_data(request: IngestionRequest, db: Session = Depends(get_db)):
    """Trigger option chain data ingestion."""
    service = OptionChainIngestionService(db)
    result = service.ingest_symbol(request.symbol)
    
    return IngestionResponse(**result)


@app.post("/ingest/all", response_model=dict, tags=["Ingestion"])
def ingest_all_data(db: Session = Depends(get_db)):
    """Ingest data for all configured symbols."""
    service = OptionChainIngestionService(db)
    results = service.ingest_all()
    return results


# ============= Raw Options Data =============

@app.get("/options/raw", tags=["Options"])
def get_raw_options(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    expiry: Optional[date] = Query(None, description="Filter by expiry date"),
    option_type: Optional[str] = Query(None, description="CE or PE"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Get raw option chain data with pagination."""
    # Get instrument
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    # Build query
    query = db.query(OptionChainRaw).filter(OptionChainRaw.instrument_id == instrument.id)
    
    if expiry:
        query = query.filter(OptionChainRaw.expiry == expiry)
    if option_type:
        query = query.filter(OptionChainRaw.option_type == option_type.upper())
    
    # Get total count
    total = query.count()
    
    # Paginate
    offset = (page - 1) * page_size
    items = query.order_by(OptionChainRaw.strike).offset(offset).limit(page_size).all()
    
    return {
        "items": [OptionChainRawResponse.from_orm(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


# ============= Cleaned Options Data =============

@app.get("/options/clean", tags=["Options"])
def get_clean_options(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    expiry: Optional[date] = Query(None, description="Filter by expiry date"),
    valid_only: bool = Query(True, description="Only return valid options"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Get cleaned option chain data with pagination."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    query = (
        db.query(OptionChainClean, OptionChainRaw)
        .join(OptionChainRaw)
        .filter(OptionChainRaw.instrument_id == instrument.id)
    )
    
    if expiry:
        query = query.filter(OptionChainRaw.expiry == expiry)
    if valid_only:
        query = query.filter(OptionChainClean.is_valid == True)
    
    total = query.count()
    offset = (page - 1) * page_size
    items = query.order_by(OptionChainRaw.strike).offset(offset).limit(page_size).all()
    
    results = []
    for clean, raw in items:
        results.append({
            "id": clean.id,
            "raw_id": clean.raw_id,
            "is_valid": clean.is_valid,
            "clean_flag": clean.clean_flag,
            "reason": clean.reason,
            "clean_price": clean.clean_price,
            "strike": raw.strike,
            "option_type": raw.option_type,
            "expiry": raw.expiry.isoformat(),
            "spot_price": raw.spot_price,
        })
    
    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


# ============= IV & Greeks =============

@app.get("/iv", tags=["Analytics"])
def get_iv_greeks(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    expiry: Optional[date] = Query(None, description="Filter by expiry date"),
    option_type: Optional[str] = Query(None, description="CE or PE"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Get implied volatility and Greeks data."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    query = (
        db.query(OptionIVGreeks, OptionChainClean, OptionChainRaw)
        .join(OptionChainClean, OptionIVGreeks.clean_id == OptionChainClean.id)
        .join(OptionChainRaw, OptionChainClean.raw_id == OptionChainRaw.id)
        .filter(OptionChainRaw.instrument_id == instrument.id)
        .filter(OptionIVGreeks.implied_vol.isnot(None))
    )
    
    if expiry:
        query = query.filter(OptionChainRaw.expiry == expiry)
    if option_type:
        query = query.filter(OptionChainRaw.option_type == option_type.upper())
    
    total = query.count()
    offset = (page - 1) * page_size
    items = query.order_by(OptionChainRaw.expiry, OptionChainRaw.strike).offset(offset).limit(page_size).all()
    
    results = []
    for iv, clean, raw in items:
        results.append({
            "clean_id": iv.clean_id,
            "strike": raw.strike,
            "option_type": raw.option_type,
            "expiry": raw.expiry.isoformat(),
            "spot_price": raw.spot_price,
            "implied_vol": iv.implied_vol,
            "delta": iv.delta,
            "gamma": iv.gamma,
            "vega": iv.vega,
            "theta": iv.theta,
            "rho": iv.rho,
            "risk_free_rate": iv.risk_free_rate,
            "time_to_expiry": iv.time_to_expiry,
            "converged": iv.convergence_flag,
        })
    
    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


# ============= Volatility Smile =============

@app.get("/smile", response_model=List[SmileDataResponse], tags=["Analytics"])
def get_volatility_smile(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    expiry: Optional[date] = Query(None, description="Specific expiry date"),
    db: Session = Depends(get_db),
):
    """Get volatility smile data for all expiries."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    smile_service = SmileService(db)
    return smile_service.get_smile_data_for_api(instrument.id, expiry)


# ============= Volatility Surface =============

@app.get("/surface", response_model=SurfaceDataResponse, tags=["Analytics"])
def get_volatility_surface(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Get 3D volatility surface data."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    surface_service = SurfaceService(db)
    surface = surface_service.get_surface_for_api(instrument.id)
    
    if not surface:
        raise HTTPException(status_code=404, detail="No surface data available")
    
    return surface


# ============= Risk Analytics =============

@app.get("/analytics/atm", response_model=ATMTermStructureResponse, tags=["Analytics"])
def get_atm_term_structure(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Get ATM volatility term structure."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    analytics = RiskAnalytics(db)
    result = analytics.get_atm_for_api(instrument.id)
    
    if not result:
        raise HTTPException(status_code=404, detail="No ATM data available")
    
    return result


@app.get("/analytics/skew", response_model=List[SkewMetricsResponse], tags=["Analytics"])
def get_skew_metrics(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Get volatility skew metrics by expiry."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    analytics = RiskAnalytics(db)
    return analytics.get_skew_for_api(instrument.id)


@app.get("/analytics/regime", response_model=VolRegimeResponse, tags=["Analytics"])
def get_vol_regime(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Get current volatility regime analysis."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    analytics = RiskAnalytics(db)
    result = analytics.get_regime_for_api(instrument.id)
    
    if not result:
        raise HTTPException(status_code=404, detail="No regime data available")
    
    return result


# ============= Data Processing =============

@app.post("/process/clean", tags=["Processing"])
def run_cleaning(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Run data cleaning pipeline."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    service = DataCleaningService(db)
    result = service.clean_raw_records(instrument_id=instrument.id)
    return result


@app.post("/process/iv", tags=["Processing"])
def compute_iv_greeks(db: Session = Depends(get_db)):
    """Compute IV and Greeks for clean records."""
    service = IVGreeksService(db)
    result = service.compute_for_clean_records()
    return result


@app.post("/process/surface", tags=["Processing"])
def build_surface(
    symbol: str = Query("NIFTY", description="Instrument symbol"),
    db: Session = Depends(get_db),
):
    """Build and store volatility surface."""
    instrument = db.query(Instrument).filter(Instrument.symbol == symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument {symbol} not found")
    
    service = SurfaceService(db)
    surface = service.build_and_store_surface(instrument.id)
    
    if surface:
        return {"status": "success", "atm_vol": surface.atm_vol}
    return {"status": "failed", "message": "Could not build surface"}


# ============= Offline Ingestion & Replay =============

from backend.ingestion.scheduler import IngestionPipeline
from backend.replay_engine.replay_controller import ReplayController

# Global Replay Controller
replay_controller = ReplayController()

@app.post("/ingest/offline", tags=["Ingestion"])
def ingest_offline(
    date_str: str = Query(..., description="Date to ingest (YYYY-MM-DD)"),
    force: bool = False,
    db: Session = Depends(get_db)
):
    """
    Trigger offline ingestion from NSE Archives (Bhavcopy) for a specific date.
    Also triggers the full analytics pipeline: Cleaning -> IV Calculation -> Surface Building.
    """
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d")
        pipeline = IngestionPipeline()
        success = pipeline.run_for_date(target_date)
        
        if success:
            logger.info("Ingestion successful. Starting post-processing pipeline...")
            
            # 1. Clean Data
            instruments = db.query(Instrument).filter(Instrument.symbol.in_(["NIFTY", "BANKNIFTY"])).all()
            cleaner = DataCleaningService(db)
            surface_service = SurfaceService(db)
            
            for inst in instruments:
                logger.info(f"Cleaning data for {inst.symbol}...")
                cleaner.clean_raw_records(instrument_id=inst.id)
            
            # 2. Compute IV/Greeks
            logger.info("Computing IV and Greeks (this may take a moment)...")
            iv_service = IVGreeksService(db)
            iv_service.compute_for_clean_records()
            
            # 3. Build Surfaces
            for inst in instruments:
                logger.info(f"Building Volatility Surface for {inst.symbol} on {target_date.date()}...")
                surface_service.build_and_store_surface(
                    instrument_id=inst.id, 
                    as_of_date=target_date.date()
                )
            
            return {"status": "success", "message": f"Successfully ingested and processed data for {date_str}"}
        else:
            # If pipeline returns False, it's usually because the file wasn't found (Holiday/Weekend)
            # or validation failed.
            raise HTTPException(
                status_code=400, 
                detail=f"Ingestion failed for {date_str}. The date might be a holiday, weekend, or data is not yet available."
            )
            
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/replay/start", tags=["Replay"])
async def start_replay(
    date_str: str = Query(..., description="Date to replay (YYYY-MM-DD)"),
    speed: float = Query(1.0, ge=0.1, le=100.0)
):
    """
    Start the historical data replay engine.
    """
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d")
        await replay_controller.start_replay(target_date, speed)
        return {"status": "started", "date": date_str, "speed": speed}
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/replay/stop", tags=["Replay"])
async def stop_replay():
    """
    Stop the active replay session.
    """
    await replay_controller.stop_replay()
    return {"status": "stopped"}


# ============= WebSocket =============

from fastapi import WebSocket, WebSocketDisconnect
from backend.replay_engine.websocket_simulator import ws_manager

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep the connection open and listen for client messages if needed
            data = await websocket.receive_text()
            # process client message
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# ============= Main Entry Point =============

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
