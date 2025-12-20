
import asyncio
import logging
from datetime import datetime
from typing import Optional

from backend.replay_engine.websocket_simulator import ws_manager

logger = logging.getLogger(__name__)

class ReplayController:
    """
    Controls the playback of historical market data.
    """
    
    def __init__(self):
        self._is_running = False
        self._speed = 1.0
        self._current_date = None
        self._task = None
        
    async def start_replay(self, date: datetime, speed: float = 1.0):
        """
        Start replaying data for the given date.
        """
        if self._is_running:
            logger.warning("Replay already running.")
            return
            
        self._is_running = True
        self._speed = speed
        self._current_date = date
        logger.info(f"Starting replay for {date} at {speed}x speed")
        
        self._task = asyncio.create_task(self._replay_loop())
        
    async def stop_replay(self):
        """Stop the current replay."""
        self._is_running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Replay stopped.")
        
    async def _replay_loop(self):
        """
        Main replay loop.
        In a real implementation, this would iterate over intraday snapshots.
        For EOD-only, it might just emit the EOD state or simulated intraday variations.
        """
        try:
            logger.info("Replay loop started (simulation mode)")
            
            # Simulation: Emit 10 ticks representing the day
            # In a real scenario, this would load data from DB/Files
            for i in range(10):
                if not self._is_running:
                    break
                    
                tick_data = {
                    "type": "tick",
                    "symbol": "NIFTY",
                    "timestamp": datetime.now().isoformat(),
                    "price_update": i + 1,
                    "progress": f"{(i+1)*10}%"
                }
                
                logger.info(f"Emitting tick {i+1}/10")
                await ws_manager.broadcast(tick_data)
                
                await asyncio.sleep(1 / self._speed)
                
            logger.info("Replay finished for the day.")
            await ws_manager.broadcast({"type": "status", "message": "Replay finished"})
            self._is_running = False
            
        except Exception as e:
            logger.error(f"Replay error: {e}")
            self._is_running = False
