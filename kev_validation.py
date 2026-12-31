"""Project official CISA KEV JSON onto a minimal local schema."""
import re
from typing import Any
from datetime import date

FIELDS = dict(id="cveID", title="vulnerabilityName", status="knownRansomwareCampaignUse",
              vendor="vendorProject", product="product", observed="dateAdded", action="requiredAction")


def project(data: dict[str, Any]) -> list[dict[str, str]]:
    rows = data["vulnerabilities"]
    if not isinstance(rows, list) or type(data["count"]) is not int or not rows or len(rows) != data["count"] or len(rows) > 50000:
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
        if date.fromisoformat(row["observed"]).isoformat() != row["observed"]:
            raise ValueError("Invalid addition date")
        if row["status"] not in ("Known", "Unknown"):
            raise ValueError("Unexpected ransomware status")
        result.append(row)
    return sorted(result, key=lambda x: x["observed"], reverse=True)
