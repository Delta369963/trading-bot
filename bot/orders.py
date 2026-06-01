import logging
from typing import Dict, Any, Optional
from bot.client import BinanceFuturesClient, BinanceAPIException, NetworkException
from bot.validators import validate_basic_inputs, validate_exchange_filters, ValidationError

logger = logging.getLogger("trading_bot.orders")

class OrderPlacer:
    """
    Orchestrates validating input parameters against live exchange constraints
    and placing orders on the Binance Futures Testnet client.
    """
    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def execute(
        self, 
        symbol: str, 
        side: str, 
        order_type: str, 
        quantity: float, 
        price: Optional[float] = None, 
        stop_price: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Executes validation and places the order on the testnet.
        Returns a dictionary summarizing the request and the API response (or failure details).
        """
        symbol_upper = symbol.upper()
        side_upper = side.upper()
        type_upper = order_type.upper()

        logger.info(f"Initiating order request: {side_upper} {type_upper} {quantity} {symbol_upper} "
                    f"(Price: {price}, StopPrice: {stop_price})")

        # 1. Basic client-independent checks
        try:
            validate_basic_inputs(
                symbol=symbol_upper,
                side=side_upper,
                order_type=type_upper,
                quantity=quantity,
                price=price,
                stop_price=stop_price
            )
        except ValidationError as e:
            logger.error(f"Basic validation failed: {e}")
            return {
                "success": False,
                "error_type": "ValidationError",
                "message": str(e)
            }

        # 2. Fetch exchange rules and filters
        try:
            logger.info("Fetching exchange information from Binance Futures Testnet...")
            exchange_info = self.client.get_exchange_info()
        except NetworkException as e:
            logger.error(f"Network error fetching exchange info: {e}")
            return {
                "success": False,
                "error_type": "NetworkError",
                "message": str(e)
            }
        except Exception as e:
            logger.exception("Unexpected error fetching exchange info")
            return {
                "success": False,
                "error_type": "SystemError",
                "message": f"Failed to fetch exchange info: {e}"
            }

        # 3. Find the symbol details in exchangeInfo
        symbols_list = exchange_info.get("symbols", [])
        symbol_info = next((s for s in symbols_list if s["symbol"] == symbol_upper), None)
        
        if not symbol_info:
            err_msg = f"Symbol '{symbol_upper}' is not supported by Binance Futures Testnet."
            logger.error(err_msg)
            return {
                "success": False,
                "error_type": "ValidationError",
                "message": err_msg
            }
            
        if symbol_info.get("status") != "TRADING":
            err_msg = f"Symbol '{symbol_upper}' is currently not trading. Status: {symbol_info.get('status')}"
            logger.error(err_msg)
            return {
                "success": False,
                "error_type": "ValidationError",
                "message": err_msg
            }

        # 4. Fetch ticker price if required for notional validation
        current_price = None
        if type_upper in ["MARKET", "STOP_MARKET"]:
            try:
                logger.info(f"Fetching current ticker price for {symbol_upper} to calculate estimated notional value...")
                current_price = self.client.get_ticker_price(symbol_upper)
                logger.info(f"Current price for {symbol_upper}: {current_price} USDT")
            except Exception as e:
                logger.warning(f"Could not retrieve ticker price for notional validation: {e}. Skipping notional check.")

        # 5. Run exchange filters validation
        try:
            validate_exchange_filters(
                symbol_info=symbol_info,
                side=side_upper,
                order_type=type_upper,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
                current_price=current_price
            )
            logger.info("Exchange filters validation passed successfully.")
        except ValidationError as e:
            logger.error(f"Exchange rules validation failed: {e}")
            return {
                "success": False,
                "error_type": "ValidationError",
                "message": str(e)
            }

        # 6. Place the order
        try:
            logger.info(f"Sending order to Binance Futures Testnet...")
            response = self.client.place_order(
                symbol=symbol_upper,
                side=side_upper,
                order_type=type_upper,
                quantity=quantity,
                price=price,
                stop_price=stop_price
            )
            
            order_id = response.get("orderId")
            status = response.get("status")
            executed_qty = response.get("executedQty", "0.0")
            avg_price = response.get("avgPrice")
            
            # If avgPrice is not returned, try to estimate or get from cummulativeQuote / executedQty
            if not avg_price or float(avg_price) == 0.0:
                cum_quote = float(response.get("cumQuote", 0))
                exec_qty = float(executed_qty)
                if exec_qty > 0:
                    avg_price = str(cum_quote / exec_qty)
                else:
                    avg_price = response.get("price")  # fallback to limit price

            success_msg = f"Order placed successfully! OrderID: {order_id}, Status: {status}, Executed Qty: {executed_qty}, Avg Price: {avg_price}"
            logger.info(success_msg)
            
            return {
                "success": True,
                "order_id": order_id,
                "status": status,
                "executed_qty": executed_qty,
                "avg_price": avg_price,
                "raw_response": response
            }
            
        except BinanceAPIException as e:
            logger.error(f"API Error placing order: {e}")
            return {
                "success": False,
                "error_type": "BinanceAPIError",
                "code": e.code,
                "message": e.message
            }
        except NetworkException as e:
            logger.error(f"Network error placing order: {e}")
            return {
                "success": False,
                "error_type": "NetworkError",
                "message": str(e)
            }
        except Exception as e:
            logger.exception("Unexpected error placing order")
            return {
                "success": False,
                "error_type": "SystemError",
                "message": f"Unexpected system error: {e}"
            }
