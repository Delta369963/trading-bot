import hmac
import hashlib
import time
import urllib.parse
import requests
import logging

logger = logging.getLogger("trading_bot.client")

class BinanceFuturesClient:
    """
    Direct REST API Client for Binance Futures (USDT-M) Testnet.
    Handles HMAC-SHA256 request signing and local clock drift synchronization.
    """
    def __init__(self, api_key: str, api_secret: str, base_url: str = "https://testnet.binancefuture.com"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url
        self.time_offset_ms = 0
        
        # Verify credentials presence
        if not self.api_key or not self.api_secret:
            logger.warning("API credentials are not fully set. Public endpoints will work, but signed operations will fail.")
        
        # Sync time on initialization
        self.sync_time()

    def sync_time(self):
        """
        Queries the Binance server time and calculates clock drift offset (local_time - server_time).
        This offset is added to local timestamps to prevent 'timestamp outside recvWindow' errors.
        """
        try:
            url = f"{self.base_url}/fapi/v1/time"
            logger.debug(f"Syncing clock: Sending request GET {url}")
            start_time = time.time() * 1000
            
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            end_time = time.time() * 1000
            server_time = response.json().get("serverTime")
            
            if server_time:
                # Estimate round-trip time and calculate approximate time offset
                rtt = (end_time - start_time) / 2
                self.time_offset_ms = int(server_time - (start_time + rtt))
                logger.info(f"Time synchronized with Binance Futures. Estimated latency: {rtt:.2f}ms. Clock offset: {self.time_offset_ms}ms")
            else:
                logger.error("Failed to parse serverTime from response.")
        except Exception as e:
            logger.exception("Error syncing time with Binance server. Defaulting to local clock.")
            self.time_offset_ms = 0

    def get_timestamp(self) -> int:
        """
        Returns the local timestamp in milliseconds, adjusted by the calculated time offset.
        """
        return int(time.time() * 1000) + self.time_offset_ms

    def _sign_payload(self, query_string: str) -> str:
        """
        Generates HMAC-SHA256 signature for the given query string using the API Secret.
        """
        return hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

    def _send_request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        """
        Internal helper to execute HTTP requests with robust error handling and signature processing.
        """
        url = f"{self.base_url}{endpoint}"
        params = params.copy() if params else {}
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json"
        }
        
        if signed:
            if not self.api_key or not self.api_secret:
                raise ValueError("API Key and Secret must be provided for signed requests.")
            
            headers["X-MBX-APIKEY"] = self.api_key
            params["timestamp"] = self.get_timestamp()
            params["recvWindow"] = 5000
            
            # Format and sign the payload query string
            query_string = urllib.parse.urlencode(params)
            signature = self._sign_payload(query_string)
            params["signature"] = signature
            
        logger.debug(f"HTTP Request: {method} {url} | Params: {params} | Headers: {headers}")

        try:
            if method.upper() == "GET":
                response = requests.get(url, params=params, headers=headers, timeout=10)
            elif method.upper() == "POST":
                # For POST endpoints, Binance accepts parameters in query string or request body.
                # Form URL encoded is standard for Futures API.
                response = requests.post(url, data=params, headers=headers, timeout=10)
            elif method.upper() == "DELETE":
                response = requests.delete(url, params=params, headers=headers, timeout=10)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            logger.debug(f"HTTP Response Code: {response.status_code}")
            # Truncate large response bodies in debug logs to prevent file bloat
            response_preview = response.text if len(response.text) < 1000 else f"{response.text[:1000]}... [TRUNCATED {len(response.text)} bytes]"
            logger.debug(f"HTTP Response Body: {response_preview}")
            
            # Parse response
            res_json = response.json()
            
            if response.status_code != 200:
                code = res_json.get("code", "UNKNOWN")
                msg = res_json.get("msg", "No error message provided")
                logger.error(f"Binance API Error: Code {code} - {msg}")
                raise BinanceAPIException(code=code, message=msg, status_code=response.status_code)
                
            return res_json
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error executing request: {e}")
            raise NetworkException(f"Failed to communicate with Binance server: {e}")
        except ValueError as e:
            # Catch json decode error or signature issue
            if "response" in locals() and response.status_code != 200:
                logger.error(f"Failed to parse error response: {response.text}")
                raise BinanceAPIException(code="PARSE_ERROR", message=response.text, status_code=response.status_code)
            raise e

    def get_exchange_info(self) -> dict:
        """
        Fetches current exchange information, rules, and symbol filters.
        """
        return self._send_request("GET", "/fapi/v1/exchangeInfo")

    def get_ticker_price(self, symbol: str) -> float:
        """
        Fetches current ticker price for a symbol.
        """
        res = self._send_request("GET", "/fapi/v1/ticker/price", params={"symbol": symbol.upper()})
        return float(res.get("price", 0.0))

    def place_order(self, symbol: str, side: str, order_type: str, quantity: float, price: float = None, stop_price: float = None) -> dict:
        """
        Places a market, limit, or stop-market order on Binance Futures Testnet.
        """
        endpoint = "/fapi/v1/order"
        
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": str(quantity),
        }
        
        if order_type.upper() == "LIMIT":
            if price is None:
                raise ValueError("Price is required for LIMIT orders.")
            params["price"] = str(price)
            params["timeInForce"] = "GTC"  # Good Till Cancel
            
        elif order_type.upper() == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("Stop Price is required for STOP_MARKET orders.")
            params["stopPrice"] = str(stop_price)
            
        return self._send_request("POST", endpoint, params=params, signed=True)


class BinanceAPIException(Exception):
    """Exception raised for errors returned by the Binance API."""
    def __init__(self, code, message, status_code=None):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(f"Binance API Error Code {code}: {message} (HTTP {status_code})")


class NetworkException(Exception):
    """Exception raised for network connectivity errors."""
    pass
