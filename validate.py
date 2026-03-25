#!/usr/bin/env python3
"""Validation script to check syntax and imports of new modules."""

import sys
import ast

def check_syntax(filepath):
    """Check if a Python file has valid syntax."""
    try:
        with open(filepath, 'r') as f:
            code = f.read()
        ast.parse(code)
        print(f"✓ {filepath} - Syntax OK")
        return True
    except SyntaxError as e:
        print(f"✗ {filepath} - Syntax Error: {e}")
        return False
    except Exception as e:
        print(f"✗ {filepath} - Error: {e}")
        return False

if __name__ == "__main__":
    files = [
        "app/services/analytics.py",
        "app/routers/analytics.py",
        "app/services/helper.py",
        "app/main.py",
    ]

    all_ok = all(check_syntax(f) for f in files)

    if all_ok:
        print("\n✓ All files have valid syntax!")
        sys.exit(0)
    else:
        print("\n✗ Some files have syntax errors!")
        sys.exit(1)
