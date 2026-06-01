import logging
import os
import sys

def setup_logging(project_root: str):
    """
    Configures logging for the trading bot.
    Log messages are sent to:
      1. The console (stdout) with simple, clean formatting (INFO level by default).
      2. A file 'trading_bot.log' in the project root with more detailed debug-level information.
    """
    log_file_path = os.path.join(project_root, "trading_bot.log")

    # Set up root logger
    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.DEBUG)  # Capture all levels at root

    # Remove any existing handlers
    if logger.hasHandlers():
        logger.handlers.clear()

    # Create formatters
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(filename)s:%(lineno)d | %(message)s"
    )
    console_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S"
    )

    # File Handler (captures detailed logs, down to DEBUG)
    file_handler = logging.FileHandler(log_file_path, mode="a", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)

    # Console Handler (cleaner logs, INFO and above)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)

    # Add handlers to logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    # Prevent propagation to standard root logger to avoid duplicate output
    logger.propagate = False

    logger.debug(f"Logging initialized. Logs are being written to {log_file_path}")
    return logger
