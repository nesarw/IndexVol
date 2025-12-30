"""
Date and time utilities for Indian markets.
"""

from datetime import date, datetime, time, timedelta
from typing import Optional, List
import pytz

from backend.config.settings import settings


# Indian Standard Time
IST = pytz.timezone(settings.timezone)


def now_ist() -> datetime:
    """Get current datetime in IST."""
    return datetime.now(IST)


def today_ist() -> date:
    """Get current date in IST."""
    return now_ist().date()


def is_market_open() -> bool:
    """Check if Indian markets are currently open."""
    now = now_ist()
    
    # Check weekday (0=Monday, 6=Sunday)
    if now.weekday() >= 5:  # Saturday or Sunday
        return False
    
    # Check time
    market_open = time(settings.market_open_hour, settings.market_open_minute)
    market_close = time(settings.market_close_hour, settings.market_close_minute)
    current_time = now.time()
    
    return market_open <= current_time <= market_close


def get_market_open_time(for_date: Optional[date] = None) -> datetime:
    """Get market open time for a date."""
    target_date = for_date or today_ist()
    return IST.localize(datetime.combine(
        target_date,
        time(settings.market_open_hour, settings.market_open_minute)
    ))


def get_market_close_time(for_date: Optional[date] = None) -> datetime:
    """Get market close time for a date."""
    target_date = for_date or today_ist()
    return IST.localize(datetime.combine(
        target_date,
        time(settings.market_close_hour, settings.market_close_minute)
    ))


def days_to_expiry(expiry_date: date, from_date: Optional[date] = None) -> int:
    """Calculate days to expiry."""
    from_date = from_date or today_ist()
    return (expiry_date - from_date).days


def years_to_expiry(expiry_date: date, from_date: Optional[date] = None) -> float:
    """Calculate time to expiry in years (using trading days)."""
    days = days_to_expiry(expiry_date, from_date)
    return max(0.0, days / settings.trading_days_per_year)


def parse_nse_date(date_str: str) -> Optional[date]:
    """
    Parse NSE date format (DD-Mon-YYYY).
    
    Args:
        date_str: Date string like "26-Dec-2024"
        
    Returns:
        date object or None
    """
    try:
        return datetime.strptime(date_str, "%d-%b-%Y").date()
    except ValueError:
        return None


def format_nse_date(d: date) -> str:
    """Format date for NSE API (DD-Mon-YYYY)."""
    return d.strftime("%d-%b-%Y")


def get_next_thursday(from_date: Optional[date] = None) -> date:
    """Get next Thursday (weekly expiry day for NIFTY/BANKNIFTY)."""
    from_date = from_date or today_ist()
    days_ahead = 3 - from_date.weekday()  # Thursday is 3
    if days_ahead <= 0:
        days_ahead += 7
    return from_date + timedelta(days=days_ahead)


def get_last_thursday_of_month(year: int, month: int) -> date:
    """Get last Thursday of a month (monthly expiry)."""
    # Start from last day of month
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    
    last_day = next_month - timedelta(days=1)
    
    # Go back to Thursday
    days_back = (last_day.weekday() - 3) % 7
    return last_day - timedelta(days=days_back)


def get_upcoming_expiries(count: int = 5) -> List[date]:
    """Get upcoming weekly expiry dates."""
    expiries = []
    current = today_ist()
    
    while len(expiries) < count:
        next_exp = get_next_thursday(current)
        if next_exp > today_ist():
            expiries.append(next_exp)
        current = next_exp + timedelta(days=1)
    
    return expiries


# NSE Holidays 2024-2025 (update annually)
NSE_HOLIDAYS = [
    date(2024, 1, 26),   # Republic Day
    date(2024, 3, 8),    # Mahashivratri
    date(2024, 3, 25),   # Holi
    date(2024, 3, 29),   # Good Friday
    date(2024, 4, 11),   # Id-Ul-Fitr
    date(2024, 4, 14),   # Ambedkar Jayanti
    date(2024, 4, 17),   # Ram Navami
    date(2024, 4, 21),   # Mahavir Jayanti
    date(2024, 5, 23),   # Buddha Purnima
    date(2024, 6, 17),   # Bakrid
    date(2024, 7, 17),   # Muharram
    date(2024, 8, 15),   # Independence Day
    date(2024, 10, 2),   # Gandhi Jayanti
    date(2024, 11, 1),   # Diwali Laxmi Puja
    date(2024, 11, 15),  # Guru Nanak Jayanti
    date(2024, 12, 25),  # Christmas
    # 2025 (add as announced)
]


def is_trading_day(check_date: Optional[date] = None) -> bool:
    """Check if a date is a trading day."""
    check_date = check_date or today_ist()
    
    # Weekend check
    if check_date.weekday() >= 5:
        return False
    
    # Holiday check
    if check_date in NSE_HOLIDAYS:
        return False
    
    return True
