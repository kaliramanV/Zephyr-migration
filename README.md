# Zephyr Essential → Standard Migration Toolkit

> **Production-grade tooling for migrating Zephyr Squad (Essential) to Zephyr Standard in Jira Cloud environments.**
> Used in a 29,500 test case enterprise migration across 218 Jira projects, 3,500+ filters, and 308 dashboards.

---

## What This Solves

When migrating from Zephyr Essential to Zephyr Standard, the primary pain points are:

- ~3,500 saved Jira filters break because `issuetype = Test` no longer exists
- ~300+ dashboards with Zephyr gadgets stop working
- `Test` issue type must be removed from 200+ project workflow/screen schemes
- No delta migration means any post-run changes in Essential require full re-runs

This toolkit automates the audit, remediation, and validation phases so you can focus your effort where it matters.

---

## Toolkit Contents

```
zephyr-migration-toolkit/
├── scripts/
│   ├── audit_filters.py          # Export all filters referencing Test issue type
│   ├── remediate_filters.py      # Bulk-update JQL via Jira REST API
│   ├── audit_dashboards.py       # Inventory Zephyr gadgets on dashboards
│   ├── validate_migration.py     # Compare test case counts Essential vs Standard
│   └── remove_test_issuetype.py  # Safely remove Test issue type across projects
├── docs/
│   ├── migration-runbook.md      # Step-by-step delivery runbook
│   ├── jql-mapping-table.md      # JQL rewrite reference (Test → Zephyr Standard)
│   ├── pre-migration-checklist.md
│   └── post-migration-validation-guide.md
├── config/
│   └── config.example.yaml       # Environment configuration template
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp config/config.example.yaml config/config.yaml
# Edit config.yaml with your Jira Cloud URL and API token
```

### 3. Run filter audit

```bash
python scripts/audit_filters.py --output filters_audit.csv
```

### 4. Review and approve remediation list

Review `filters_audit.csv`. Mark rows with `remediate=true` for filters to fix.

### 5. Run bulk remediation

```bash
python scripts/remediate_filters.py --input filters_audit.csv --dry-run
# Review output, then:
python scripts/remediate_filters.py --input filters_audit.csv --apply
```

### 6. Validate post-migration

```bash
python scripts/validate_migration.py --project MY-PROJECT
```

---

## Key Configuration

```yaml
# config/config.example.yaml
jira:
  base_url: "https://your-domain.atlassian.net"
  email: "admin@yourdomain.com"
  api_token: "YOUR_API_TOKEN"  # From https://id.atlassian.com/manage-profile/security/api-tokens

migration:
  batch_size: 50
  dry_run: true
  log_level: INFO
```

---

## JQL Rewrite Logic

The core of filter remediation — replacing deprecated `Test` JQL references:

| Original JQL Pattern | Replacement Strategy |
|---|---|
| `issuetype = Test` | Remove clause (Test cases no longer Jira issues) |
| `issuetype in (Test, Story)` | `issuetype in (Story)` — remove Test from list |
| `issuetype in (Test)` | Remove entire clause or entire filter if Test-only |
| `type = Test` | Same as `issuetype = Test` |

See [`docs/jql-mapping-table.md`](docs/jql-mapping-table.md) for the complete reference.

---

## Requirements

- Python 3.9+
- Jira Cloud Admin access
- Zephyr Standard installed in target environment
- API token with read/write filter and dashboard permissions

---

## License

MIT — use freely, attribution appreciated.

---

## Author

**Virender** — Senior Atlassian Consultant  
Specialising in enterprise Jira Cloud migrations, Zephyr test management, and large-scale Atlassian platform transformations.
