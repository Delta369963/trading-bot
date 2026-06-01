import logging
from decimal import Decimal
from typing import Dict, Any, Optional

logger = logging.getLogger("trading_bot.validators")

class ValidationError(Exception):
    """Exception raised when input validation fails."""
    pass

def validate_basic_inputs(symbol: str, side: str, order_type: str, quantity: float, price: Optional[float] = None, stop_price: Optional[float] = None):
    """
    Validates general constraints that do not depend on the exchange rules.
    """
    if not symbol or not isinstance(symbol, str):
        raise ValidationError("Symbol must be a non-empty string (e.g., 'BTCUSDT').")
    
    if side.upper() not in ["BUY", "SELL"]:
        raise ValidationError(f"Invalid side '{side}'. Must be either 'BUY' or 'SELL'.")
        
    if order_type.upper() not in ["MARKET", "LIMIT", "STOP_MARKET"]:
        raise ValidationError(f"Invalid order type '{order_type}'. Must be 'MARKET', 'LIMIT', or 'STOP_MARKET'.")
        
    if quantity <= 0:
        raise ValidationError(f"Quantity must be a positive number. Got {quantity}.")
        
    if order_type.upper() == "LIMIT" and (price is None or price <= 0):
        raise ValidationError(f"Price is required and must be a positive number for LIMIT orders. Got {price}.")
        
    if order_type.upper() == "STOP_MARKET" and (stop_price is None or stop_price <= 0):
        raise ValidationError(f"Stop Price is required and must be a positive number for STOP_MARKET orders. Got {stop_price}.")

def validate_exchange_filters(
    symbol_info: Dict[str, Any], 
    side: str, 
    order_type: str, 
    quantity: float, 
    price: Optional[float] = None, 
    stop_price: Optional[float] = None,
    current_price: Optional[float] = None
):
    """
    Validates order parameters against symbol-specific filters fetched from exchangeInfo.
    Filters checked: PRICE_FILTER, LOT_SIZE, and MIN_NOTIONAL.
    """
    symbol = symbol_info["symbol"]
    filters = {f["filterType"]: f for f in symbol_info["filters"]}
    
    # 1. Price Validation (if applicable)
    price_filter = filters.get("PRICE_FILTER")
    if price_filter:
        min_price = Decimal(price_filter["minPrice"])
        max_price = Decimal(price_filter["maxPrice"])
        tick_size = Decimal(price_filter["tickSize"])
        
        def check_price(p_val: float, name: str):
            p = Decimal(str(p_val))
            if p < min_price or p > max_price:
                raise ValidationError(f"{name} {p_val} is out of bounds for {symbol}. Min: {min_price}, Max: {max_price}")
            
            # Check tick size division
            remainder = (p - min_price) % tick_size
            # Floating point buffer
            if remainder != Decimal("0") and remainder > Decimal("1e-9") and tick_size - remainder > Decimal("1e-9"):
                raise ValidationError(
                    f"{name} {p_val} does not match the tick size of {tick_size} for {symbol}. "
                    f"Suggested adjusted price: {round_to_tick(p_val, tick_size)}"
                )
        
        if order_type.upper() == "LIMIT" and price is not None:
            check_price(price, "Price")
        if order_type.upper() == "STOP_MARKET" and stop_price is not None:
            check_price(stop_price, "Stop Price")

    # 2. Quantity Validation
    lot_filter = filters.get("LOT_SIZE")
    if lot_filter:
        min_qty = Decimal(lot_filter["minQty"])
        max_qty = Decimal(lot_filter["maxQty"])
        step_size = Decimal(lot_filter["stepSize"])
        
        q = Decimal(str(quantity))
        if q < min_qty or q > max_qty:
            raise ValidationError(f"Quantity {quantity} is out of bounds for {symbol}. Min: {min_qty}, Max: {max_qty}")
            
        remainder = (q - min_qty) % step_size
        if remainder != Decimal("0") and remainder > Decimal("1e-9") and step_size - remainder > Decimal("1e-9"):
            raise ValidationError(
                f"Quantity {quantity} does not match the step size of {step_size} for {symbol}. "
                f"Suggested adjusted quantity: {round_to_step(quantity, step_size)}"
            )

    # 3. Min Notional Validation
    notional_filter = filters.get("MIN_NOTIONAL")
    if notional_filter:
        min_notional = Decimal(notional_filter["notional"])
        
        # Determine the price to estimate the notional value
        est_price = Decimal("0")
        if order_type.upper() == "LIMIT" and price is not None:
            est_price = Decimal(str(price))
        elif order_type.upper() == "STOP_MARKET" and stop_price is not None:
            est_price = Decimal(str(stop_price))
        elif current_price is not None:
            est_price = Decimal(str(current_price))
            
        if est_price > 0:
            notional_value = Decimal(str(quantity)) * est_price
            if notional_value < min_notional:
                raise ValidationError(
                    f"Order notional value ({notional_value:.2f} USDT) is less than the minimum required ({min_notional} USDT) for {symbol}. "
                    f"Increase the quantity or adjust the price."
                )

def round_to_tick(price: float, tick_size: Decimal) -> float:
    """Rounds a price down to the nearest valid tick size."""
    p_dec = Decimal(str(price))
    return float((p_dec // tick_size) * tick_size)

def round_to_step(qty: float, step_size: Decimal) -> float:
    """Rounds a quantity down to the nearest valid lot step size."""
    q_dec = Decimal(str(qty))
    return float((q_dec // step_size) * step_size)
