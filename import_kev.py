"""Refresh the local inbox from CISA or a trusted local KEV file."""
import sys

from catalog_store import refresh


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python import_kev.py --download | <official-catalog.json>")
    if not refresh(sys.argv[1]):
        sys.exit("Refresh failed. Previous snapshot retained. Check the source and retry.")
    print("Catalog validated and saved.")
