"""Readable names for requests that got no HTTP response."""
import re

def describe(error: Exception) -> str:
    """Drop memory addresses, so Locust counts the same failure on one line."""
    message = re.sub(r"0x[0-9a-fA-F]+", "", str(error))
    return f"{type(error).__name__}: {message[-250:]}"