"""
audit_filters.py
────────────────
Export all Jira saved filters that reference the 'Test' issue type.
Outputs a CSV for review before running remediation.

Usage:
    python audit_filters.py --output filters_audit.csv [--max-results 5000]
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

import requests
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# ── Patterns that indicate a filter references the Test issue type ───────────
TEST_PATTERNS = [
    re.compile(r'issuetype\s*=\s*["\']?Test["\']?', re.IGNORECASE),
    re.compile(r'issuetype\s+in\s*\([^)]*\bTest\b[^)]*\)', re.IGNORECASE),
    re.compile(r'\btype\s*=\s*["\']?Test["\']?', re.IGNORECASE),
]


def load_config(config_path: str) -> dict:
    with open(config_path) as f:
        return yaml.safe_load(f)


def get_jira_session(config: dict) -> requests.Session:
    session = requests.Session()
    session.auth = (config["jira"]["email"], config["jira"]["api_token"])
    session.headers.update({"Accept": "application/json", "Content-Type": "application/json"})
    return session


def fetch_all_filters(session: requests.Session, base_url: str, max_results: int = 5000) -> list[dict]:
    """Paginate through all filters in the Jira instance."""
    filters = []
    start_at = 0
    page_size = 50

    while True:
        url = f"{base_url}/rest/api/3/filter/search"
        params = {
            "startAt": start_at,
            "maxResults": min(page_size, max_results - len(filters)),
            "expand": "jql,owner,sharePermissions",
        }
        resp = session.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

        batch = data.get("values", [])
        filters.extend(batch)
        log.info("Fetched %d filters (total so far: %d)", len(batch), len(filters))

        if data.get("isLast", True) or len(filters) >= max_results:
            break
        start_at += page_size

    return filters


def references_test_type(jql: str) -> bool:
    """Return True if the JQL contains any Test issue type reference."""
    return any(p.search(jql) for p in TEST_PATTERNS)


def classify_filter(jql: str) -> str:
    """Return remediation action recommendation."""
    jql_stripped = jql.strip()

    # Filter is ONLY about Test issues — likely useless after migration
    only_test = re.fullmatch(
        r'issuetype\s*(=|in\s*\(\s*["\']?Test["\']?\s*\))\s*["\']?Test["\']?',
        jql_stripped, re.IGNORECASE
    )
    if only_test:
        return "REVIEW_DELETE"

    # Test is one of many issue types in an IN clause
    if re.search(r'issuetype\s+in\s*\([^)]*\bTest\b[^)]*,', jql, re.IGNORECASE):
        return "REMOVE_TEST_FROM_LIST"

    # Simple equality reference
    if re.search(r'issuetype\s*=\s*["\']?Test["\']?', jql, re.IGNORECASE):
        return "REMOVE_CLAUSE"

    return "MANUAL_REVIEW"


def audit_filters(config_path: str, output_path: str, max_results: int) -> None:
    config = load_config(config_path)
    base_url = config["jira"]["base_url"].rstrip("/")
    session = get_jira_session(config)

    log.info("Fetching filters from %s ...", base_url)
    all_filters = fetch_all_filters(session, base_url, max_results)
    log.info("Total filters fetched: %d", len(all_filters))

    impacted = []
    for f in all_filters:
        jql = f.get("jql", "")
        if references_test_type(jql):
            owner = f.get("owner", {}).get("displayName", "Unknown")
            subscriber_count = len(f.get("subscriptions", {}).get("items", []))
            impacted.append({
                "filter_id": f["id"],
                "filter_name": f["name"],
                "owner": owner,
                "subscriber_count": subscriber_count,
                "original_jql": jql,
                "recommended_action": classify_filter(jql),
                "remediate": "true" if classify_filter(jql) != "MANUAL_REVIEW" else "false",
                "notes": "",
                "status": "PENDING",
            })

    log.info("Impacted filters (reference Test issue type): %d / %d", len(impacted), len(all_filters))

    # Sort by subscriber count descending (fix high-impact filters first)
    impacted.sort(key=lambda x: int(x["subscriber_count"]), reverse=True)

    fieldnames = [
        "filter_id", "filter_name", "owner", "subscriber_count",
        "original_jql", "recommended_action", "remediate", "notes", "status"
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(impacted)

    log.info("Audit complete. Output written to: %s", output_path)
    log.info("Next: review the CSV and set remediate=true for filters to update, then run remediate_filters.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Audit Jira filters referencing Test issue type")
    parser.add_argument("--config", default="config/config.yaml", help="Path to config.yaml")
    parser.add_argument("--output", default="filters_audit.csv", help="Output CSV path")
    parser.add_argument("--max-results", type=int, default=5000, help="Max filters to fetch")
    args = parser.parse_args()

    if not Path(args.config).exists():
        log.error("Config file not found: %s. Copy config/config.example.yaml and fill in your credentials.", args.config)
        sys.exit(1)

    audit_filters(args.config, args.output, args.max_results)
