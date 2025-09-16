"""
Tests for sandbox security and execution.
"""
import pytest
from unittest.mock import Mock, patch

from app.services.security import CodeSecurityValidator
from app.utils.exceptions import SecurityException


class TestCodeSecurityValidator:
    """Test cases for CodeSecurityValidator."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.validator = CodeSecurityValidator()
    
    def test_safe_code_passes(self):
        """Test that safe code passes validation."""
        safe_code = """
import pandas as pd
import numpy as np
df = pd.DataFrame({'A': [1, 2, 3]})
print(df.describe())
"""
        
        # Should not raise exception
        validated = self.validator.validate_code(safe_code)
        assert validated == safe_code
    
    def test_dangerous_imports_blocked(self):
        """Test that dangerous imports are blocked."""
        dangerous_codes = [
            "import os",
            "import subprocess",
            "import socket",
            "from os import system",
            "import requests"
        ]
        
        for code in dangerous_codes:
            with pytest.raises(SecurityException):
                self.validator.validate_code(code)
    
    def test_dangerous_functions_blocked(self):
        """Test that dangerous functions are blocked."""
        dangerous_codes = [
            "open('/etc/passwd')",
            "eval('malicious_code')",
            "exec('dangerous_code')",
            "__import__('os')",
            "getattr(obj, 'dangerous_attr')"
        ]
        
        for code in dangerous_codes:
            with pytest.raises(SecurityException):
                self.validator.validate_code(code)
    
    def test_file_path_restrictions(self):
        """Test file path restrictions."""
        # Dangerous file paths
        dangerous_codes = [
            "'/etc/passwd'",
            "'/home/user/secret'",
            "'/root/.ssh/id_rsa'"
        ]
        
        for code in dangerous_codes:
            with pytest.raises(SecurityException):
                self.validator.validate_code(code)
        
        # Safe file paths should pass
        safe_code = "'/tmp/safe_file.txt'"
        validated = self.validator.validate_code(safe_code)
        assert validated == safe_code
    
    def test_shell_command_detection(self):
        """Test shell command pattern detection."""
        dangerous_codes = [
            "os.system('rm -rf /')",
            "subprocess.call(['ls', '-la'])",
            "shell=True"
        ]
        
        for code in dangerous_codes:
            with pytest.raises(SecurityException):
                self.validator.validate_code(code)
    
    def test_network_operation_detection(self):
        """Test network operation detection."""
        dangerous_codes = [
            "import urllib",
            "requests.get('http://evil.com')",
            "socket.connect(('host', 80))"
        ]
        
        for code in dangerous_codes:
            with pytest.raises(SecurityException):
                self.validator.validate_code(code)
    
    def test_syntax_error_handling(self):
        """Test syntax error handling."""
        invalid_code = "invalid python syntax ((("
        
        with pytest.raises(SecurityException) as exc_info:
            self.validator.validate_code(invalid_code)
        
        assert "Invalid Python syntax" in str(exc_info.value)
    
    def test_allowed_modules_list(self):
        """Test that allowed modules are properly configured."""
        expected_modules = {
            'pandas', 'numpy', 'matplotlib', 'seaborn', 
            'plotly', 'sklearn', 'json', 'math'
        }
        
        assert expected_modules.issubset(self.validator.allowed_modules)
    
    def test_blocked_modules_list(self):
        """Test that blocked modules are properly configured."""
        expected_blocked = {
            'os', 'sys', 'subprocess', 'socket', 'urllib',
            'requests', 'threading', 'multiprocessing'
        }
        
        assert expected_blocked.issubset(self.validator.blocked_modules)
    
    def test_generate_safe_imports(self):
        """Test safe imports generation."""
        imports = self.validator.generate_safe_imports()
        
        assert "import pandas as pd" in imports
        assert "import numpy as np" in imports
        assert "import matplotlib.pyplot as plt" in imports
        assert "from sklearn" in imports
        
        # Should not contain dangerous imports
        assert "import os" not in imports
        assert "import subprocess" not in imports
    
    def test_function_name_extraction(self):
        """Test function name extraction from AST nodes."""
        import ast
        
        # Test simple function call
        code = "print('hello')"
        tree = ast.parse(code)
        call_node = tree.body[0].value
        
        func_name = self.validator._get_function_name(call_node)
        assert func_name == "print"
        
        # Test attribute function call
        code = "df.head()"
        tree = ast.parse(code)
        call_node = tree.body[0].value
        
        func_name = self.validator._get_function_name(call_node)
        assert func_name == "head"