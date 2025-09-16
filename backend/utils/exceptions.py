"""
Custom exception classes for the application.
"""


class AppException(Exception):
    """Base application exception."""
    
    def __init__(self, detail: str, status_code: int = 500):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


class DataProcessingException(AppException):
    """Exception for data processing errors."""
    
    def __init__(self, detail: str):
        super().__init__(detail, status_code=400)


class LLMException(AppException):
    """Exception for LLM service errors."""
    
    def __init__(self, detail: str):
        super().__init__(detail, status_code=500)


class SecurityException(AppException):
    """Exception for security violations."""
    
    def __init__(self, detail: str):
        super().__init__(detail, status_code=403)


class ExecutionException(AppException):
    """Exception for code execution errors."""
    
    def __init__(self, detail: str):
        super().__init__(detail, status_code=500)