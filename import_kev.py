"""Project official CISA KEV JSON onto a minimal local schema."""
import json
import re
import sys
from typing import Any
from datetime import date
from pathlib import Path

FIELDS = dict(id="cveID", title="vulnerabilityName", status="knownRansomwareCampaignUse",
              product="product", observed="dateAdded", action="requiredAction")


def project(data: dict[str, Any]) -> list[dict[str, str]]:
    rows = data["vulnerabilities"]
    if not rows or len(rows) != data["count"] or len(rows) > 50000:
        raise ValueError("Invalid catalog count")
    seen = set()
    result = []
    for item in rows:
        row = {k: item[v] for k, v in FIELDS.items()}
        if not all(isinstance(x, str) and x.strip() and len(x) <= 4096 for x in row.values()):
            raise ValueError("Invalid text")
        if not re.fullmatch(r"CVE-\d{4}-\d{4,}", row["id"]) or row["id"] in seen:
            raise ValueError("Invalid or duplicate CVE")
        seen.add(row["id"])
        date.fromisoformat(row["observed"])
        if row["status"] not in ("Known", "Unknown"):
            raise ValueError("Unexpected ransomware status")
        result.append(row)
    return sorted(result, key=lambda x: x["observed"], reverse=True)


def import_catalog(source: Path) -> None:
    if source.stat().st_size > 30_000_000:
        raise ValueError("File too large")
    records = project(json.loads(source.read_bytes()))
    target = Path(__file__).with_name("catalog.json")
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf8")
    # Keep the last working snapshot until the entire new file is ready.
    temp.replace(target)
    print(len(records), "records imported")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python import_kev.py <official-catalog.json>")
    try:
        import_catalog(Path(sys.argv[1]))
    except (OSError, KeyError, ValueError, TypeError) as error:
        sys.exit(f"Catalog import failed: {error}")
