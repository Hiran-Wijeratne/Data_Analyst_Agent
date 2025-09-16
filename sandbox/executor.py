"""
Secure code executor for sandbox environment.
"""
import sys
import json
import traceback
from security_config import setup_security

def main():
    """Main executor function."""
    
    try:
        # Setup security
        setup_security()
        
        # Read code from stdin or file
        if len(sys.argv) > 1:
            with open(sys.argv[1], 'r') as f:
                code = f.read()
        else:
            code = sys.stdin.read()
        
        # Execute code
        exec(code)
        
    except Exception as e:
        print(f"Execution error: {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()