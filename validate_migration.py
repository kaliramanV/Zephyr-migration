"""
validate_migration.py
─────────────────────
Post-migration validation: compare test case counts between Zephyr Essential (Squad)
and Zephyr Standard for a given Jira project. Flags discrepancies for investigation.

Usage:
    python validate_migration.py --project MY-PROJECT
    python validate_migration.py --all-projects
    python validate_migration.py --project MY-PROJECT --output validation_report.csv
"""

import argparse
import csv
import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import requests
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


@dataclass
class ProjectValidationResult:
    project_key: str
    project_name: str
    essential_test_count: int
    standard_test_count: int
    delta: int = field(init=False)
    status: str = field(init=False)

    def __post_init__(self):
        self.delta = self.standard_test_count - self.essential_test_count
        if self.delta == 0:
            self.status = "MATCH"
        elif self.delta < 0:
            self.status = "LOSS"          # Fewer tests in Standard — investigate
        else:
            self.status = "GAIN"          # More tests in Standard — unexpected


def load_config(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def get_session(config: dict) -> requests.Session:
    s = requests.Session()
    s.auth = (config["jira"]["email"], config["jira"]["api_token"])
    s.headers.update({"Accept": "application/json"})
    return s


def count_essential_tests(session: requests.Session, base_url: str, project_key: str) -> int:
    """Count test cases in Zephyr Essential (Squad) via JQL — Test issue type."""
    url = f"{base_url}/rest/api/3/search"
    params = {
        "jql": f"project = {project_key} AND issuetype = Test",
        "maxResults": 0,
        "fields": "summary",
    }
    resp = session.get(url, params=params)
    resp.raise_for_status()
    return resp.json().get("total", 0)


def count_standard_tests(session: requests.Session, base_url: str, project_key: str) -> int:
    """
    Count test cases in Zephyr Standard.
    Zephyr Standard exposes tests via its own API endpoint.
    Falls back to zero and logs a warning if API is unavailable.
    """
    # Zephyr Standard API — adjust endpoint for your version
    url = f"{base_url}/rest/tests/1.0/testcase/search"
    params = {
        "projectKey": project_key,
        "maxResults": 1,
        "startAt": 0,
    }
    try:
        resp = session.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            return resp.json().get("total", 0)
        elif resp.status_code == 404:
            log.warning("Zephyr Standard API not found for project %s — is Zephyr Standard installed?", project_key)
        else:
            log.warning("Zephyr Standard API returned %d for project %s", resp.status_code, project_key)
    except requests.RequestException as e:
        log.error("Could not reach Zephyr Standard API for %s: %s", project_key, e)

    return 0


def get_all_projects(session: requests.Session, base_url: str) -> list[dict]:
    projects = []
    start_at = 0
    while True:
        resp = session.get(f"{base_url}/rest/api/3/project/search",
                           params={"startAt": start_at, "maxResults": 50})
        resp.raise_for_status()
        data = resp.json()
        projects.extend(data.get("values", []))
        if data.get("isLast", True):
            break
        start_at += 50
    return projects


def validate(config_path: str, project_key: str | None, all_projects: bool, output_path: str) -> None:
    config = load_config(config_path)
    base_url = config["jira"]["base_url"].rstrip("/")
    session = get_session(config)

    if all_projects:
        log.info("Fetching all projects...")
        projects = get_all_projects(session, base_url)
        keys = [(p["key"], p["name"]) for p in projects]
    else:
        keys = [(project_key, project_key)]

    results = []
    for pk, pname in keys:
        log.info("Validating project: %s", pk)
        essential_count = count_essential_tests(session, base_url, pk)
        standard_count = count_standard_tests(session, base_url, pk)

        result = ProjectValidationResult(
            project_key=pk,
            project_name=pname,
            essential_test_count=essential_count,
            standard_test_count=standard_count,
        )
        results.append(result)

        icon = {"MATCH": "OK", "LOSS": "WARN", "GAIN": "INFO"}[result.status]
        log.info("[%s] %s: Essential=%d, Standard=%d, Delta=%d",
                 icon, pk, essential_count, standard_count, result.delta)

    # Print summary
    losses = [r for r in results if r.status == "LOSS"]
    matches = [r for r in results if r.status == "MATCH"]
    log.info("=" * 60)
    log.info("Validation Summary: %d projects | %d MATCH | %d LOSS | %d GAIN",
             len(results), len(matches), len(losses), len(results) - len(matches) - len(losses))

    if losses:
        log.warning("PROJECTS WITH DATA LOSS — investigate before proceeding:")
        for r in losses:
            log.warning("  %s: missing %d test cases", r.project_key, abs(r.delta))

    # Write output CSV
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "project_key", "project_name", "essential_test_count",
            "standard_test_count", "delta", "status"
        ])
        writer.writeheader()
        for r in results:
            writer.writerow({
                "project_key": r.project_key,
                "project_name": r.project_name,
                "essential_test_count": r.essential_test_count,
                "standard_test_count": r.standard_test_count,
                "delta": r.delta,
                "status": r.status,
            })
    log.info("Validation report written to: %s", output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate Zephyr migration test case counts")
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--project", help="Single project key to validate")
    parser.add_argument("--all-projects", action="store_true", help="Validate all projects")
    parser.add_argument("--output", default="validation_report.csv")
    args = parser.parse_args()

    if not args.project and not args.all_projects:
        log.error("Specify --project PROJECT_KEY or --all-projects")
        sys.exit(1)

    validate(args.config, args.project, args.all_projects, args.output)
