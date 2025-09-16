"""
Security configuration for sandbox execution.
"""
import sys
import os

# Remove dangerous modules from sys.modules
BLOCKED_MODULES = {
    'os', 'sys', 'subprocess', 'socket', 'urllib', 'requests',
    'http', 'ftplib', 'smtplib', 'threading', 'multiprocessing',
    'pickle', 'marshal', 'eval', 'exec', 'compile'
}

def setup_security():
    """Setup security restrictions for sandbox."""
    
    # Block dangerous built-ins
    restricted_builtins = {
        'open': _restricted_open,
        'eval': _blocked_function,
        'exec': _blocked_function,
        'compile': _blocked_function,
        '__import__': _restricted_import,
    }
    
    # Update builtins
    import builtins
    for name, func in restricted_builtins.items():
        setattr(builtins, name, func)


def _restricted_open(filename, mode='r', **kwargs):
    """Restricted open function that only allows /tmp access."""
    
    if not filename.startswith('/tmp/'):
        raise PermissionError("File access restricted to /tmp directory")
    
    # Use original open
    import builtins
    return builtins.__dict__['__open__'](filename, mode, **kwargs)


def _blocked_function(*args, **kwargs):
    """Block dangerous functions."""
    raise PermissionError("Function blocked for security")


def _restricted_import(name, *args, **kwargs):
    """Restricted import that blocks dangerous modules."""
    
    if name.split('.')[0] in BLOCKED_MODULES:
        raise ImportError(f"Module '{name}' is blocked for security")
    
    # Use original import
    import builtins
    return builtins.__dict__['__import__'](name, *args, **kwargs)


# Apply security restrictions
setup_security()