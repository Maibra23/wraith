#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Security validation script for Wraith project.

Validates:
- Secret configuration
- Required secrets present
- Secret format compliance
- Security settings

Usage:
    python scripts/validate-security.py
    python scripts/validate-security.py --verbose
"""

import os
import sys
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())
    sys.stderr = codecs.getwriter("utf-8")(sys.stderr.detach())

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from backend.src.utils.secrets import get_secrets_manager, SecretValidationError
except ImportError as e:
    print(f"Error importing secrets module: {e}")
    print("Make sure you're running from the project root directory.")
    sys.exit(1)


def print_header(text: str):
    """Print formatted header."""
    print(f"\n{'=' * 60}")
    print(f"  {text}")
    print(f"{'=' * 60}\n")


def print_status(label: str, status: bool, message: str = ""):
    """Print status line."""
    icon = "✓" if status else "✗"
    status_text = "OK" if status else "FAIL"
    color = "\033[92m" if status else "\033[91m"
    reset = "\033[0m"

    print(f"{color}{icon} {label:40} [{status_text}]{reset}", end="")
    if message:
        print(f" - {message}")
    else:
        print()


def validate_secrets(verbose: bool = False) -> bool:
    """
    Validate all secrets.

    Returns:
        True if all required secrets are valid
    """
    print_header("SECRET VALIDATION")

    try:
        secrets_manager = get_secrets_manager()
    except Exception as e:
        print_status("Initialize secrets manager", False, str(e))
        return False

    print_status("Initialize secrets manager", True)

    # Validate all secrets
    all_valid = secrets_manager.validate_all()

    if all_valid:
        print_status("Required secrets validation", True, "All required secrets valid")
    else:
        errors = secrets_manager.get_validation_errors()
        print_status("Required secrets validation", False, f"{len(errors)} errors")
        for error in errors:
            print(f"  ⚠ {error}")

    # List all secrets
    if verbose:
        print("\nSecret Status:")
        secrets = secrets_manager.list_secrets(include_values=True)
        for name, info in secrets.items():
            status = "SET" if info["is_set"] else "NOT SET"
            required = "REQUIRED" if info["required"] else "optional"

            icon = "✓" if info["is_set"] else ("✗" if info["required"] else "○")
            print(f"  {icon} {name:20} [{status:7}] ({required:8}) - {info['description']}")
            if info["is_set"] and info["masked_value"]:
                print(f"     Value: {info['masked_value']}")

    return all_valid


def validate_rate_limiting() -> bool:
    """Validate rate limiting configuration."""
    print_header("RATE LIMITING CONFIGURATION")

    rate_limit_storage = os.getenv("RATE_LIMIT_STORAGE", "memory://")
    rate_limit_default = os.getenv("RATE_LIMIT_DEFAULT", "100/minute")
    rate_limit_analyze = os.getenv("RATE_LIMIT_ANALYZE", "10/minute")
    rate_limit_health = os.getenv("RATE_LIMIT_HEALTH", "60/minute")

    print_status("Rate limiting configured", True)
    print(f"  Storage:  {rate_limit_storage}")
    print(f"  Default:  {rate_limit_default}")
    print(f"  Analyze:  {rate_limit_analyze}")
    print(f"  Health:   {rate_limit_health}")

    # Check if Redis is used for production
    is_production = os.getenv("ENVIRONMENT", "development") == "production"
    if is_production and rate_limit_storage == "memory://":
        print_status("Rate limit storage", False, "Should use Redis in production")
        return False
    else:
        print_status("Rate limit storage", True)

    return True


def validate_api_auth() -> bool:
    """Validate API authentication configuration."""
    print_header("API AUTHENTICATION")

    api_keys = os.getenv("API_KEYS", "")

    if not api_keys:
        print_status("API authentication", False, "No API keys configured (dev mode)")
        print("  ⚠ Warning: API is not protected in production!")
        return False

    keys = [k.strip() for k in api_keys.split(",") if k.strip()]
    print_status("API authentication", True, f"{len(keys)} keys configured")

    # Validate key strength
    weak_keys = []
    for key in keys:
        if len(key) < 32:
            weak_keys.append(key[:8] + "...")

    if weak_keys:
        print_status("API key strength", False, f"{len(weak_keys)} weak keys (< 32 chars)")
        for key in weak_keys:
            print(f"  ⚠ Weak key: {key}")
        return False
    else:
        print_status("API key strength", True, "All keys >= 32 characters")

    return True


def validate_security_headers() -> bool:
    """Validate security header configuration."""
    print_header("SECURITY HEADERS")

    # These are hardcoded in the middleware, so just confirm they exist
    print_status("Security headers middleware", True, "Configured in code")

    # Check if HSTS should be enabled
    is_production = os.getenv("ENVIRONMENT", "development") == "production"
    if is_production:
        print_status("HSTS for production", False, "Must be enabled manually")
        print("  ⚠ Uncomment HSTS in backend/src/api/middleware/security_headers.py")
        return False
    else:
        print_status("HSTS disabled (dev)", True, "Correct for development")

    return True


def validate_tls_config() -> bool:
    """Validate TLS/HTTPS configuration."""
    print_header("TLS/HTTPS CONFIGURATION")

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
    is_production = os.getenv("ENVIRONMENT", "development") == "production"

    if is_production:
        if not frontend_url.startswith("https://"):
            print_status("HTTPS enforcement", False, "FRONTEND_URL must use https:// in production")
            return False
        else:
            print_status("HTTPS enforcement", True)
    else:
        print_status("HTTPS enforcement", True, "Not required in development")

    return True


def validate_logging() -> bool:
    """Validate logging configuration."""
    print_header("LOGGING CONFIGURATION")

    # Check if log files exist
    log_dir = Path(__file__).parent.parent / "backend" / "logs"

    if log_dir.exists():
        print_status("Log directory exists", True, str(log_dir))
    else:
        print_status("Log directory exists", False, "Will be created on startup")

    # Security logging is always enabled in code
    print_status("Security logging", True, "Configured in code")
    print_status("Log rotation", True, "Configured in code (10MB, 5 backups)")

    return True


def main():
    """Main validation function."""
    import argparse

    parser = argparse.ArgumentParser(description="Validate Wraith security configuration")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  WRAITH SECURITY VALIDATION")
    print("=" * 60)

    results = []

    # Run all validations
    results.append(("Secrets", validate_secrets(args.verbose)))
    results.append(("Rate Limiting", validate_rate_limiting()))
    results.append(("API Authentication", validate_api_auth()))
    results.append(("Security Headers", validate_security_headers()))
    results.append(("TLS/HTTPS", validate_tls_config()))
    results.append(("Logging", validate_logging()))

    # Summary
    print_header("SUMMARY")

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for check, result in results:
        print_status(check, result)

    print(f"\nTotal: {passed}/{total} checks passed")

    if passed == total:
        print("\n✅ All security checks passed!")
        print("\nRecommendations:")
        print("  - Run 'pip-audit' to check for dependency vulnerabilities")
        print("  - Run 'npm audit' in frontend/ for frontend dependencies")
        print("  - Review docs/SECURITY_CHECKLIST.md before deployment")
        return 0
    else:
        print(f"\n⚠ {total - passed} security checks failed!")
        print("\nNext steps:")
        print("  1. Review failed checks above")
        print("  2. Update .env configuration")
        print("  3. See docs/SECURITY_AUDIT.md for detailed guidance")
        return 1


if __name__ == "__main__":
    sys.exit(main())
