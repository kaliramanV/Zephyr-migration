"""
remediate_filters.py
────────────────────
Bulk-update Jira saved filters to remove references to the deprecated 'Test' issue type.
Reads the CSV produced by audit_filters.py, applies JQL rewrites, and updates via API.

Usage:
    python remediate_filters.py --input filters_audit.csv --dry-run   # Preview changes
    python remediate_filters.py --input filters_audit.csv --apply     # Apply changes
    python remediate_filters.py --input filters_audit.csv --apply --filter-id 12345  # Single filter
"""

import argparse
import csv
import logging
import re
import sys
import time
from pathlib import Path

import requests
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    with open(config_path) as f:
        return yaml.safe_load(f)


def get_session(config: dict) -> requests.Session:
    s = requests.Session()
    s.auth = (config["jira"]["email"], config["jira"]["api_token"])
    s.headers.update({"Accept": "application/json", "Content-Type": "application/json"})
    return s


# ── JQL Rewrite Engine ────────────────────────────────────────────────────────

def rewrite_jql(jql: str, action: str) -> str | None:
    """
    Apply the appropriate JQL rewrite for a given action.
    Returns the rewritten JQL, or None if the filter should be skipped.
    """
    if action == "REMOVE_TEST_FROM_LIST":
        # Remove 'Test' from an IN list: issuetype in (Test, Story) → issuetype in (Story)
        def remove_from_in(match):
            inner = match.group(1)
            items = [i.strip().strip("'\"") for i in inner.split(",")]
            cleaned = [i for i in items if i.lower() != "test"]
            if not cleaned:
                return ""  # Empty list — entire clause should be removed
            return f"issuetype in ({', '.join(cleaned)})"

        result = re.sub(
            r'issuetype\s+in\s*\(([^)]+)\)',
            remove_from_in,
            jql,
            flags=re.IGNORECASE
        )
        # Clean up any double AND/OR from empty clause removal
        result = re.sub(r'\s+(AND|OR)\s+$', '', result, flags=re.IGNORECASE).strip()
        result = re.sub(r'^\s*(AND|OR)\s+', '', result, flags=re.IGNORECASE).strip()
        result = re.sub(r'\s+(AND|OR)\s+(AND|OR)\s+', r' \1 ', result, flags=re.IGNORECASE)
        return result.strip() or None

    elif action == "REMOVE_CLAUSE":
        # Remove standalone issuetype = Test clause
        result = re.sub(
            r'\s*(AND|OR)?\s*issuetype\s*=\s*["\']?Test["\']?\s*(AND|OR)?\s*',
            ' ',
            jql,
            flags=re.IGNORECASE
        )
        result = result.strip().lstrip("AND ").lstrip("OR ").strip()
        return result or None

    elif action == "REVIEW_DELETE":
        # Flag for manual review — don't auto-delete
        log.warning("Filter flagged as REVIEW_DELETE — skipping auto-remediation. Manual action required.")
        return None

    return None  # MANUAL_REVIEW and unknowns — skip


def update_filter(session: requests.Session, base_url: str, filter_id: str, new_jql: str) -> bool:
    url = f"{base_url}/rest/api/3/filter/{filter_id}"
    payload = {"jql": new_jql}
    resp = session.put(url, json=payload)
    if resp.status_code == 200:
        return True
    log.error("Failed to update filter %s: %s %s", filter_id, resp.status_code, resp.text[:200])
    return False


def remediate(config_path: str, input_csv: str, dry_run: bool, single_filter_id: str | None) -> None:
    config = load_config(config_path)
    base_url = config["jira"]["base_url"].rstrip("/")
    session = get_session(config)

    with open(input_csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    to_process = [r for r in rows if r.get("remediate", "").lower() == "true"]
    if single_filter_id:
        to_process = [r for r in to_process if r["filter_id"] == single_filter_id]

    log.info("Filters to remediate: %d%s", len(to_process), " (DRY RUN)" if dry_run else "")

    results = {"success": 0, "skipped": 0, "failed": 0}

    for row in to_process:
        fid = row["filter_id"]
        name = row["filter_name"]
        original_jql = row["original_jql"]
        action = row["recommended_action"]

        new_jql = rewrite_jql(original_jql, action)

        if new_jql is None:
            log.warning("[SKIP] Filter %s (%s) — action=%s, no safe rewrite", fid, name, action)
            results["skipped"] += 1
            continue

        log.info("[%s] Filter %s (%s)", "DRY RUN" if dry_run else "UPDATE", fid, name)
        log.info("  Original: %s", original_jql[:120])
        log.info("  Rewritten: %s", new_jql[:120])

        if not dry_run:
            success = update_filter(session, base_url, fid, new_jql)
            if success:
                results["success"] += 1
                log.info("  --> Updated OK")
            else:
                results["failed"] += 1
            time.sleep(0.3)  # Rate limiting
        else:
            results["success"] += 1

    log.info("=" * 60)
    log.info("Remediation complete: %d success, %d skipped, %d failed",
             results["success"], results["skipped"], results["failed"])
    if dry_run:
        log.info("This was a DRY RUN. Re-run with --apply to apply changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bulk-remediate Jira filters after Zephyr migration")
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--input", default="filters_audit.csv")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without applying")
    parser.add_argument("--apply", action="store_true", help="Apply changes to Jira")
    parser.add_argument("--filter-id", help="Process a single filter only")
    args = parser.parse_args()

    if not args.dry_run and not args.apply:
        log.error("Specify --dry-run to preview or --apply to apply changes.")
        sys.exit(1)

    if not Path(args.config).exists():
        log.error("Config not found: %s", args.config)
        sys.exit(1)

    remediate(args.config, args.input, dry_run=args.dry_run, single_filter_id=args.filter_id)
