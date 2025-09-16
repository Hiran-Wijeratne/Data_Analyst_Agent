"""
Structured logging configuration.
"""
import logging
import sys
from pythonjsonlogger import jsonlogger

from app.config import settings


def setup_logging():
    """Setup structured JSON logging."""
    
    # Create JSON formatter
    json_formatter = jsonlogger.JsonFormatter(
        fmt='%(asctime)s %(name)s %(levelname)s %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Setup root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)
    
    # Remove default handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler with JSON formatting
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(json_formatter)
    root_logger.addHandler(console_handler)
    
    # Set specific logger levels
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    
    # Security: Never log sensitive data
    class SensitiveDataFilter(logging.Filter):
        def filter(self, record):
            # Filter out sensitive information from logs
            if hasattr(record, 'msg'):
                msg = str(record.msg)
                if any(keyword in msg.lower() for keyword in ['api_key', 'password', 'secret']):
                    record.msg = "[SENSITIVE DATA FILTERED]"
            return True
    
    root_logger.addFilter(SensitiveDataFilter())