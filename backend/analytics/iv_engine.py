"""
Implied Volatility and Greeks Engine.

Black-Scholes-Merton model implementation for European options.
Uses numerical root-finding for IV computation.
"""

import math
import logging
from typing import Optional, Tuple, NamedTuple
from dataclasses import dataclass
from enum import Enum
from scipy import optimize
from scipy.stats import norm

from backend.config.settings import settings

logger = logging.getLogger(__name__)


class OptionType(str, Enum):
    """Option type enumeration."""
    CALL = "CE"
    PUT = "PE"


@dataclass
class GreeksResult:
    """Complete Greeks calculation result."""
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


@dataclass
class IVResult:
    """Implied volatility calculation result."""
    implied_vol: Optional[float]
    converged: bool
    iterations: int
    error_msg: Optional[str] = None


@dataclass
class OptionPricingResult:
    """Complete option pricing and Greeks result."""
    price: float
    implied_vol: Optional[float]
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
    converged: bool


class BlackScholes:
    """
    Black-Scholes-Merton model for European options.
    
    Provides:
    - Option pricing (given volatility)
    - Implied volatility (given price)
    - Greeks (Delta, Gamma, Vega, Theta, Rho)
    """
    
    def __init__(
        self,
        risk_free_rate: float = None,
        dividend_yield: float = 0.0,
    ):
        """
        Initialize Black-Scholes model.
        
        Args:
            risk_free_rate: Risk-free interest rate (annual)
            dividend_yield: Continuous dividend yield (for indices)
        """
        self.r = risk_free_rate if risk_free_rate is not None else settings.risk_free_rate
        self.q = dividend_yield  # For index options, typically 0
    
    def _d1(self, S: float, K: float, T: float, sigma: float) -> float:
        """Calculate d1 parameter."""
        if T <= 0 or sigma <= 0:
            return float('inf') if S > K else float('-inf')
        
        return (math.log(S / K) + (self.r - self.q + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    
    def _d2(self, S: float, K: float, T: float, sigma: float) -> float:
        """Calculate d2 parameter."""
        return self._d1(S, K, T, sigma) - sigma * math.sqrt(T)
    
    def price(
        self,
        S: float,
        K: float,
        T: float,
        sigma: float,
        option_type: str = "CE",
    ) -> float:
        """
        Calculate option price using Black-Scholes formula.
        
        Args:
            S: Spot price
            K: Strike price
            T: Time to expiry (in years)
            sigma: Volatility (annualized)
            option_type: "CE" for call, "PE" for put
            
        Returns:
            Option price
        """
        if T <= 0:
            # At expiry, return intrinsic value
            if option_type == "CE":
                return max(0, S - K)
            else:
                return max(0, K - S)
        
        d1 = self._d1(S, K, T, sigma)
        d2 = self._d2(S, K, T, sigma)
        
        discount = math.exp(-self.r * T)
        forward = S * math.exp((self.r - self.q) * T)
        
        if option_type == "CE":
            # Call: S*N(d1) - K*e^(-rT)*N(d2)
            price = S * math.exp(-self.q * T) * norm.cdf(d1) - K * discount * norm.cdf(d2)
        else:
            # Put: K*e^(-rT)*N(-d2) - S*N(-d1)
            price = K * discount * norm.cdf(-d2) - S * math.exp(-self.q * T) * norm.cdf(-d1)
        
        return max(0, price)
    
    def implied_volatility(
        self,
        S: float,
        K: float,
        T: float,
        market_price: float,
        option_type: str = "CE",
        initial_guess: float = 0.3,
        max_iterations: int = 100,
        tolerance: float = 1e-6,
    ) -> IVResult:
        """
        Calculate implied volatility using Brent's method.
        
        Args:
            S: Spot price
            K: Strike price
            T: Time to expiry (in years)
            market_price: Market option price
            option_type: "CE" for call, "PE" for put
            initial_guess: Initial volatility guess
            max_iterations: Maximum iterations
            tolerance: Convergence tolerance
            
        Returns:
            IVResult with implied volatility and convergence status
        """
        if T <= 0:
            return IVResult(
                implied_vol=None,
                converged=False,
                iterations=0,
                error_msg="Time to expiry must be positive"
            )
        
        if market_price <= 0:
            return IVResult(
                implied_vol=None,
                converged=False,
                iterations=0,
                error_msg="Market price must be positive"
            )
        
        # Check intrinsic value bounds
        if option_type == "CE":
            intrinsic = max(0, S - K * math.exp(-self.r * T))
            max_price = S
        else:
            intrinsic = max(0, K * math.exp(-self.r * T) - S)
            max_price = K * math.exp(-self.r * T)
        
        if market_price < intrinsic * 0.99:
            return IVResult(
                implied_vol=None,
                converged=False,
                iterations=0,
                error_msg="Market price below intrinsic value"
            )
        
        if market_price > max_price * 1.01:
            return IVResult(
                implied_vol=None,
                converged=False,
                iterations=0,
                error_msg="Market price exceeds theoretical maximum"
            )
        
        # Define objective function
        def objective(sigma):
            if sigma <= 0:
                return float('inf')
            return self.price(S, K, T, sigma, option_type) - market_price
        
        try:
            # Use Brent's method for root finding
            # Search between 0.01 (1% vol) and 5.0 (500% vol)
            result = optimize.brentq(
                objective,
                a=0.01,
                b=5.0,
                xtol=tolerance,
                maxiter=max_iterations,
                full_output=True,
            )
            
            iv = result[0]
            info = result[1]
            
            return IVResult(
                implied_vol=iv,
                converged=True,
                iterations=info.iterations,
            )
            
        except ValueError as e:
            # Root not bracketed - try Newton-Raphson
            return self._newton_iv(S, K, T, market_price, option_type, initial_guess, max_iterations, tolerance)
        
        except Exception as e:
            logger.warning(f"IV calculation failed: {e}")
            return IVResult(
                implied_vol=None,
                converged=False,
                iterations=0,
                error_msg=str(e)
            )
    
    def _newton_iv(
        self,
        S: float,
        K: float,
        T: float,
        market_price: float,
        option_type: str,
        initial_guess: float,
        max_iterations: int,
        tolerance: float,
    ) -> IVResult:
        """Newton-Raphson method for IV calculation (fallback)."""
        sigma = initial_guess
        
        for i in range(max_iterations):
            price = self.price(S, K, T, sigma, option_type)
            vega = self.vega(S, K, T, sigma)
            
            if abs(vega) < 1e-10:
                break
            
            diff = market_price - price
            if abs(diff) < tolerance:
                return IVResult(implied_vol=sigma, converged=True, iterations=i + 1)
            
            # Newton step
            sigma = sigma + diff / vega
            
            # Keep sigma in reasonable bounds
            sigma = max(0.01, min(5.0, sigma))
        
        return IVResult(
            implied_vol=sigma,
            converged=False,
            iterations=max_iterations,
            error_msg="Did not converge within max iterations"
        )
    
    def delta(self, S: float, K: float, T: float, sigma: float, option_type: str = "CE") -> float:
        """
        Calculate Delta.
        
        Delta measures the rate of change of option price with respect to spot price.
        """
        if T <= 0:
            if option_type == "CE":
                return 1.0 if S > K else 0.0
            else:
                return -1.0 if S < K else 0.0
        
        d1 = self._d1(S, K, T, sigma)
        
        if option_type == "CE":
            return math.exp(-self.q * T) * norm.cdf(d1)
        else:
            return math.exp(-self.q * T) * (norm.cdf(d1) - 1)
    
    def gamma(self, S: float, K: float, T: float, sigma: float) -> float:
        """
        Calculate Gamma.
        
        Gamma measures the rate of change of Delta with respect to spot price.
        Same for calls and puts.
        """
        if T <= 0 or sigma <= 0:
            return 0.0
        
        d1 = self._d1(S, K, T, sigma)
        return math.exp(-self.q * T) * norm.pdf(d1) / (S * sigma * math.sqrt(T))
    
    def vega(self, S: float, K: float, T: float, sigma: float) -> float:
        """
        Calculate Vega.
        
        Vega measures the rate of change of option price with respect to volatility.
        Returns vega per 1% change in volatility.
        Same for calls and puts.
        """
        if T <= 0:
            return 0.0
        
        d1 = self._d1(S, K, T, sigma)
        # Multiply by 0.01 to get vega per 1% vol change
        return S * math.exp(-self.q * T) * norm.pdf(d1) * math.sqrt(T) * 0.01
    
    def theta(self, S: float, K: float, T: float, sigma: float, option_type: str = "CE") -> float:
        """
        Calculate Theta.
        
        Theta measures the rate of change of option price with respect to time.
        Returns theta per day.
        """
        if T <= 0:
            return 0.0
        
        d1 = self._d1(S, K, T, sigma)
        d2 = self._d2(S, K, T, sigma)
        
        # Common term
        term1 = -S * math.exp(-self.q * T) * norm.pdf(d1) * sigma / (2 * math.sqrt(T))
        
        if option_type == "CE":
            term2 = self.q * S * math.exp(-self.q * T) * norm.cdf(d1)
            term3 = -self.r * K * math.exp(-self.r * T) * norm.cdf(d2)
            theta = term1 - term2 + term3
        else:
            term2 = -self.q * S * math.exp(-self.q * T) * norm.cdf(-d1)
            term3 = self.r * K * math.exp(-self.r * T) * norm.cdf(-d2)
            theta = term1 - term2 + term3
        
        # Convert to daily theta (divide by 365)
        return theta / 365
    
    def rho(self, S: float, K: float, T: float, sigma: float, option_type: str = "CE") -> float:
        """
        Calculate Rho.
        
        Rho measures the rate of change of option price with respect to interest rate.
        Returns rho per 1% change in rate.
        """
        if T <= 0:
            return 0.0
        
        d2 = self._d2(S, K, T, sigma)
        
        if option_type == "CE":
            rho = K * T * math.exp(-self.r * T) * norm.cdf(d2)
        else:
            rho = -K * T * math.exp(-self.r * T) * norm.cdf(-d2)
        
        # Return per 1% change
        return rho * 0.01
    
    def greeks(self, S: float, K: float, T: float, sigma: float, option_type: str = "CE") -> GreeksResult:
        """Calculate all Greeks at once."""
        return GreeksResult(
            delta=self.delta(S, K, T, sigma, option_type),
            gamma=self.gamma(S, K, T, sigma),
            vega=self.vega(S, K, T, sigma),
            theta=self.theta(S, K, T, sigma, option_type),
            rho=self.rho(S, K, T, sigma, option_type),
        )
    
    def full_analysis(
        self,
        S: float,
        K: float,
        T: float,
        market_price: float,
        option_type: str = "CE",
    ) -> OptionPricingResult:
        """
        Complete analysis: IV and all Greeks.
        
        Args:
            S: Spot price
            K: Strike price
            T: Time to expiry (in years)
            market_price: Market option price
            option_type: "CE" for call, "PE" for put
            
        Returns:
            OptionPricingResult with IV and all Greeks
        """
        # Calculate IV
        iv_result = self.implied_volatility(S, K, T, market_price, option_type)
        
        if iv_result.implied_vol is None:
            # Return with NaN Greeks if IV fails
            return OptionPricingResult(
                price=market_price,
                implied_vol=None,
                delta=float('nan'),
                gamma=float('nan'),
                vega=float('nan'),
                theta=float('nan'),
                rho=float('nan'),
                converged=False,
            )
        
        sigma = iv_result.implied_vol
        greeks = self.greeks(S, K, T, sigma, option_type)
        
        return OptionPricingResult(
            price=self.price(S, K, T, sigma, option_type),
            implied_vol=sigma,
            delta=greeks.delta,
            gamma=greeks.gamma,
            vega=greeks.vega,
            theta=greeks.theta,
            rho=greeks.rho,
            converged=iv_result.converged,
        )


class IVGreeksService:
    """
    Service for computing IV and Greeks for option chain data.
    """
    
    def __init__(self, db_session=None, risk_free_rate: float = None):
        self.bs = BlackScholes(risk_free_rate=risk_free_rate)
        self.db_session = db_session
    
    def compute_for_clean_records(self) -> dict:
        """
        Compute IV and Greeks for all clean option records.
        
        Returns:
            Summary of computation results
        """
        from backend.db.models import OptionChainClean, OptionChainRaw, OptionIVGreeks
        from datetime import datetime, date
        
        result = {
            "processed": 0,
            "successful": 0,
            "failed": 0,
            "errors": [],
        }
        
        if not self.db_session:
            result["errors"].append("No database session provided")
            return result
        
        # Get clean records without IV computation
        query = (
            self.db_session.query(OptionChainClean, OptionChainRaw)
            .join(OptionChainRaw)
            .outerjoin(OptionIVGreeks)
            .filter(OptionChainClean.is_valid == True)
            .filter(OptionIVGreeks.id == None)
        )
        
        records = query.all()
        logger.info(f"Found {len(records)} clean records for IV computation")
        
        for clean, raw in records:
            try:
                # Calculate time to expiry
                # If we are processing historical data, we should ideally use the trade date
                # But for now, using current settings configuration or a fallback
                ref_date = raw.timestamp.date() if raw.timestamp else date.today()
                
                days_to_expiry = (raw.expiry - ref_date).days
                if days_to_expiry < 0:
                     days_to_expiry = 0
                     
                T = max(days_to_expiry / settings.trading_days_per_year, 0.0001) # Avoid T=0 division
                
                # Use clean price or last price
                price = clean.clean_price or raw.last_price
                if not price or price <= 0:
                    continue
                
                # Compute IV and Greeks
                analysis = self.bs.full_analysis(
                    S=raw.spot_price,
                    K=raw.strike,
                    T=T,
                    market_price=price,
                    option_type=raw.option_type,
                )
                
                # Helper to safely cast numpy float to python float
                def to_float(val):
                    if val is None or math.isnan(val) or math.isinf(val):
                        return None
                    return float(val)

                # Create IV Greeks record
                iv_record = OptionIVGreeks(
                    clean_id=clean.id,
                    implied_vol=to_float(analysis.implied_vol),
                    delta=to_float(analysis.delta),
                    gamma=to_float(analysis.gamma),
                    vega=to_float(analysis.vega),
                    theta=to_float(analysis.theta),
                    rho=to_float(analysis.rho),
                    risk_free_rate=float(self.bs.r),
                    time_to_expiry=float(T),
                    model_used="BLACK_SCHOLES",
                    convergence_flag=bool(analysis.converged),
                )
                self.db_session.add(iv_record)
                
                result["processed"] += 1
                if analysis.converged:
                    result["successful"] += 1
                else:
                    result["failed"] += 1
                
            except Exception as e:
                logger.warning(f"Error computing IV for record {clean.id}: {e}")
                result["errors"].append(str(e))
        
        self.db_session.commit()
        logger.info(f"Computed IV for {result['processed']} records: {result['successful']} converged")
        
        return result
