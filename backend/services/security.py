"""
Security service for code validation and sanitization.
"""
import ast
import logging
from typing import List, Set, Dict, Any

from app.utils.exceptions import SecurityException

logger = logging.getLogger(__name__)


class CodeSecurityValidator:
    """Validates and sanitizes user-generated code for safe execution."""
    
    def __init__(self):
        # Allowed modules and functions
        self.allowed_modules = {
            'pandas', 'pd', 'numpy', 'np', 'matplotlib', 'plt', 
            'seaborn', 'sns', 'plotly', 'sklearn', 'json', 'math',
            'datetime', 'collections', 'itertools', 'functools'
        }
        
        # Dangerous functions/modules to block
        self.blocked_functions = {
            'open', 'file', 'input', 'raw_input', 'eval', 'exec', 
            'compile', '__import__', 'reload', 'help', 'dir',
            'vars', 'locals', 'globals', 'getattr', 'setattr',
            'delattr', 'hasattr'
        }
        
        self.blocked_modules = {
            'os', 'sys', 'subprocess', 'socket', 'urllib', 'requests',
            'http', 'ftplib', 'smtplib', 'telnetlib', 'ssl',
            'hashlib', 'hmac', 'secrets', 'random', 'pickle',
            'marshal', 'shelve', 'dbm', 'sqlite3', 'threading',
            'multiprocessing', 'concurrent', 'asyncio'
        }
        
        # Allowed file operations (restricted to /tmp)
        self.allowed_file_paths = {'/tmp'}
    
    def validate_code(self, code: str) -> str:
        """
        Validate and sanitize Python code for safe execution.
        
        Args:
            code: Python code string to validate
            
        Returns:
            Sanitized code string
            
        Raises:
            SecurityException: If code contains dangerous operations
        """
        try:
            # Parse the code into AST
            tree = ast.parse(code)
            
            # Validate the AST
            self._validate_ast(tree)
            
            # Additional string-based checks
            self._validate_code_string(code)
            
            logger.debug("Code validation passed")
            return code
            
        except SyntaxError as e:
            raise SecurityException(f"Invalid Python syntax: {e}")
        except SecurityException:
            raise
        except Exception as e:
            raise SecurityException(f"Code validation error: {e}")
    
    def _validate_ast(self, tree: ast.AST) -> None:
        """Validate AST nodes for security issues."""
        
        for node in ast.walk(tree):
            # Check for dangerous function calls
            if isinstance(node, ast.Call):
                self._validate_function_call(node)
            
            # Check for imports
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                self._validate_import(node)
            
            # Check for attribute access
            elif isinstance(node, ast.Attribute):
                self._validate_attribute_access(node)
            
            # Check for file operations
            elif isinstance(node, ast.Str):
                self._validate_string_literal(node)
    
    def _validate_function_call(self, node: ast.Call) -> None:
        """Validate function calls for security."""
        
        # Get function name
        func_name = self._get_function_name(node)
        
        if func_name in self.blocked_functions:
            raise SecurityException(f"Blocked function call: {func_name}")
        
        # Special checks for specific functions
        if func_name == 'open':
            raise SecurityException("File operations not allowed")
        
        if func_name in ['eval', 'exec', 'compile']:
            raise SecurityException("Dynamic code execution not allowed")
    
    def _validate_import(self, node: ast.AST) -> None:
        """Validate import statements."""
        
        if isinstance(node, ast.Import):
            for alias in node.names:
                module_name = alias.name.split('.')[0]
                if module_name in self.blocked_modules:
                    raise SecurityException(f"Blocked module import: {module_name}")
                if module_name not in self.allowed_modules:
                    logger.warning(f"Potentially unsafe module: {module_name}")
        
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                module_name = node.module.split('.')[0]
                if module_name in self.blocked_modules:
                    raise SecurityException(f"Blocked module import: {module_name}")
    
    def _validate_attribute_access(self, node: ast.Attribute) -> None:
        """Validate attribute access for dangerous operations."""
        
        # Check for dangerous attribute patterns
        dangerous_attrs = {'__import__', '__builtins__', '__globals__', '__locals__'}
        
        if node.attr in dangerous_attrs:
            raise SecurityException(f"Blocked attribute access: {node.attr}")
    
    def _validate_string_literal(self, node: ast.Str) -> None:
        """Validate string literals for file paths."""
        
        value = node.s
        
        # Check for file paths outside allowed directories
        if any(path in value for path in ['/etc/', '/home/', '/root/', '/usr/']):
            if not any(allowed in value for allowed in self.allowed_file_paths):
                raise SecurityException(f"File path outside allowed directories: {value}")
    
    def _validate_code_string(self, code: str) -> None:
        """Additional string-based validation."""
        
        # Check for shell command patterns
        shell_patterns = ['system(', 'popen(', 'subprocess', '`', 'shell=True']
        for pattern in shell_patterns:
            if pattern in code:
                raise SecurityException(f"Shell command pattern detected: {pattern}")
        
        # Check for network-related patterns
        network_patterns = ['socket', 'urllib', 'requests', 'http']
        for pattern in network_patterns:
            if pattern in code.lower():
                raise SecurityException(f"Network operation detected: {pattern}")
        
        # Check for file operation patterns
        file_patterns = ['open(', 'file(', 'read(', 'write(']
        for pattern in file_patterns:
            if pattern in code and '/tmp' not in code:
                raise SecurityException(f"File operation outside /tmp: {pattern}")
    
    def _get_function_name(self, node: ast.Call) -> str:
        """Extract function name from call node."""
        
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            return node.func.attr
        else:
            return "unknown"
    
    def generate_safe_imports(self) -> str:
        """Generate safe import statements for code execution."""
        
        return """
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, mean_squared_error, classification_report
from sklearn.preprocessing import StandardScaler, LabelEncoder
import json
import math
from datetime import datetime, timedelta
"""