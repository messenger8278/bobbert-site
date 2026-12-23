"""Human-readable quarter labels; preserve compact identifiers in the dataset."""
import re

def display_quarters(value):
    return re.sub(r"\b(\d{4})Q([1-4])\b", r"\1 Q\2", value)
