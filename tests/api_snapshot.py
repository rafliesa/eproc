"""Write what the API returns for the demo data, without per-run values, to compare modes."""

import json
import os
import sys

import httpx2

# Generated identifiers and observation times differ between two correct runs.
VOLATILE = {"id", "source_id", "official_url"}


def stable(value):
    if isinstance(value, dict):
        return {
            key: stable(item)
            for key, item in value.items()
            if key not in VOLATILE and not key.endswith("_at")
        }
    if isinstance(value, list):
        return [stable(item) for item in value]
    return value


def main(target: str) -> None:
    base_url = os.environ["E2E_BASE_URL"]
    # A loopback test stack uses a self-signed certificate.
    with httpx2.Client(base_url=base_url, verify=False, trust_env=False) as client:
        client.post(
            "/api/session", json={"password": os.environ["E2E_PASSWORD"]}
        ).raise_for_status()
        listing = client.get("/api/tenders", params={"sort": "title", "page_size": 100})
        items = sorted(listing.json()["items"], key=lambda item: item["code"])
        sources = client.get("/api/sources").json()["items"]
        result = {
            "tenders": stable(items),
            "details": [
                stable(client.get(f"/api/tenders/{item['id']}").json())
                for item in items
            ],
            "sources": sorted(stable(sources), key=lambda source: source["url"]),
            "ai": stable(client.get("/api/ai").json()),
            "missing": client.get(
                "/api/tenders/00000000-0000-4000-8000-000000000000"
            ).json(),
        }
    assert len(items) == 18
    with open(target, "w") as file:
        json.dump(result, file, indent=2, sort_keys=True, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
