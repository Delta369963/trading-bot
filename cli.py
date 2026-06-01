import os
import sys
import click
from dotenv import load_dotenv

# Add the project root to sys.path so we can import local modules
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from bot.logging_config import setup_logging
from bot.client import BinanceFuturesClient
from bot.orders import OrderPlacer

# Initialize logging immediately
logger = setup_logging(current_dir)

def load_credentials(api_key_arg, api_secret_arg, env_file_path):
    """
    Resolves API credentials from CLI arguments, .env file, or environment variables.
    """
    # Load from specific .env path if provided, otherwise default search
    if env_file_path:
        load_dotenv(env_file_path)
    else:
        # Check current working directory, then the project root directory
        load_dotenv(os.path.join(os.getcwd(), ".env"))
        load_dotenv(os.path.join(current_dir, ".env"))

    api_key = api_key_arg or os.getenv("BINANCE_API_KEY")
    api_secret = api_secret_arg or os.getenv("BINANCE_API_SECRET")
    
    return api_key, api_secret

def run_interactive_wizard(api_key, api_secret):
    """
    Launches an interactive console wizard to collect credentials and order parameters.
    """
    click.secho("\n" + "="*50, fg="cyan", bold=True)
    click.secho("   Welcome to the Binance Futures Trading Bot Wizard   ", fg="cyan", bold=True)
    click.secho("="*50 + "\n", fg="cyan", bold=True)
    
    # 1. Credentials collection
    if not api_key or not api_secret:
        click.secho("API credentials not found in environment. Please provide them now.", fg="yellow")
        if not api_key:
            api_key = click.prompt("Binance Testnet API Key", type=str, hide_input=False).strip()
        if not api_secret:
            api_secret = click.prompt("Binance Testnet API Secret", type=str, hide_input=True).strip()
            
        # Offer to save to a local .env file
        save_env = click.confirm("\nWould you like to save these credentials to a local '.env' file for future runs?", default=True)
        if save_env:
            try:
                env_path = os.path.join(current_dir, ".env")
                with open(env_path, "w") as f:
                    f.write(f"BINANCE_API_KEY={api_key}\n")
                    f.write(f"BINANCE_API_SECRET={api_secret}\n")
                click.secho(f"Credentials successfully saved to: {env_path}", fg="green")
            except Exception as e:
                click.secho(f"Failed to write .env file: {e}", fg="red")
    
    # 2. Collect order parameters
    click.secho("\n--- Configure Your Order ---", fg="cyan", bold=True)
    symbol = click.prompt("Symbol (e.g. BTCUSDT, ETHUSDT)", type=str, default="BTCUSDT").upper().strip()
    side = click.prompt("Side", type=click.Choice(["BUY", "SELL"], case_sensitive=False)).upper()
    order_type = click.prompt("Order Type", type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False)).upper()
    
    quantity = click.prompt("Quantity", type=float)
    
    price = None
    if order_type == "LIMIT":
        price = click.prompt("Limit Price (USDT)", type=float)
        
    stop_price = None
    if order_type == "STOP_MARKET":
        stop_price = click.prompt("Stop Price (USDT)", type=float)

    # 3. Confirm order details
    click.secho("\n--- Order Summary ---", fg="cyan", bold=True)
    click.secho(f"  Symbol:     {symbol}", fg="white")
    click.secho(f"  Side:       {side}", fg="green" if side == "BUY" else "red", bold=True)
    click.secho(f"  Type:       {order_type}", fg="white")
    click.secho(f"  Quantity:   {quantity}", fg="white")
    if price is not None:
        click.secho(f"  Price:      {price} USDT", fg="white")
    if stop_price is not None:
        click.secho(f"  Stop Price: {stop_price} USDT", fg="white")
    click.secho("-" * 25, fg="cyan")

    confirmed = click.confirm("Do you want to place this order on the Binance Futures Testnet?", default=False)
    
    if not confirmed:
        click.secho("Order placement cancelled by user.", fg="yellow")
        sys.exit(0)
        
    return api_key, api_secret, symbol, side, order_type, quantity, price, stop_price


@click.command(context_settings=dict(help_option_names=['-h', '--help']))
@click.option('--symbol', '-s', type=str, help='Trading symbol, e.g., BTCUSDT')
@click.option('--side', '-d', type=click.Choice(['BUY', 'SELL'], case_sensitive=False), help='BUY or SELL')
@click.option('--type', '-t', 'order_type', type=click.Choice(['MARKET', 'LIMIT', 'STOP_MARKET'], case_sensitive=False), help='Order type')
@click.option('--quantity', '-q', type=float, help='Order quantity')
@click.option('--price', '-p', type=float, help='Price (required for LIMIT orders)')
@click.option('--stop-price', '-sp', type=float, help='Stop price (required for STOP_MARKET orders)')
@click.option('--api-key', type=str, help='Binance Testnet API Key')
@click.option('--api-secret', type=str, help='Binance Testnet API Secret')
@click.option('--env-file', type=click.Path(exists=True), help='Path to custom .env file')
@click.option('--interactive', '-i', is_flag=True, help='Run in interactive wizard mode')
def main(symbol, side, order_type, quantity, price, stop_price, api_key, api_secret, env_file, interactive):
    """
    Binance Futures Testnet Trading Bot CLI.
    Allows placing Market, Limit, and Stop-Market orders.
    """
    # Determine if we should trigger interactive mode
    # Trigger if requested, or if no core arguments are supplied
    is_interactive = interactive or not (symbol or side or order_type or quantity)

    # 1. Load credentials from files/args
    resolved_api_key, resolved_api_secret = load_credentials(api_key, api_secret, env_file)

    # 2. Gather order inputs
    if is_interactive:
        resolved_api_key, resolved_api_secret, symbol, side, order_type, quantity, price, stop_price = run_interactive_wizard(
            resolved_api_key, resolved_api_secret
        )
    else:
        # Validate CLI parameters before proceeding (non-interactive mode)
        if not symbol or not side or not order_type or quantity is None:
            click.secho("Error: Missing core parameters (--symbol, --side, --type, --quantity are required in CLI mode).", fg="red", err=True)
            click.secho("Use -i or --interactive to launch the wizard, or run with -h for help.", fg="yellow", err=True)
            sys.exit(1)

    # 3. Check credentials existence before proceeding
    if not resolved_api_key or not resolved_api_secret:
        click.secho("\nError: API Credentials are required to execute orders.", fg="red", bold=True, err=True)
        click.secho("Please set BINANCE_API_KEY and BINANCE_API_SECRET in a '.env' file or provide them as options.", fg="yellow", err=True)
        sys.exit(1)

    # 4. Initialize client and placer
    try:
        client = BinanceFuturesClient(api_key=resolved_api_key, api_secret=resolved_api_secret)
        placer = OrderPlacer(client)
    except Exception as e:
        click.secho(f"\nFailed to initialize Binance Client: {e}", fg="red", bold=True, err=True)
        sys.exit(1)

    # 5. Place order
    click.secho("\nProcessing order...", fg="cyan")
    result = placer.execute(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price
    )

    # 6. Display results beautifully
    click.secho("\n" + "="*50, fg="cyan", bold=True)
    if result["success"]:
        click.secho("   ORDER PLACED SUCCESSFULLY! 🎉   ", fg="green", bold=True)
        click.secho("="*50 + "\n", fg="cyan", bold=True)
        click.secho(f"  Order ID:     {result['order_id']}", fg="white")
        click.secho(f"  Status:       {result['status']}", fg="white")
        click.secho(f"  Executed Qty: {result['executed_qty']}", fg="white")
        click.secho(f"  Avg Price:    {result['avg_price']} USDT", fg="white")
        click.secho("\nDetailed transaction logged to trading_bot.log", fg="cyan")
    else:
        click.secho("   ORDER PLACEMENT FAILED ❌   ", fg="red", bold=True)
        click.secho("="*50 + "\n", fg="cyan", bold=True)
        click.secho(f"  Error Type:   {result['error_type']}", fg="white")
        if "code" in result:
            click.secho(f"  Error Code:   {result['code']}", fg="white")
        click.secho(f"  Reason:       {result['message']}", fg="yellow", bold=True)
        click.secho("\nFailure details logged to trading_bot.log", fg="cyan")
    
    click.secho("="*50, fg="cyan", bold=True)
    
    # Exit code based on success
    if not result["success"]:
        sys.exit(1)

if __name__ == "__main__":
    main()
