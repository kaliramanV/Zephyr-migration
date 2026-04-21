# Case Study: Enterprise Zephyr Migration — 29,500 Test Cases Across 218 Jira Projects

**Author:** Virender, Senior Atlassian Consultant  
**Sector:** Utilities / Infrastructure (Large Australian Enterprise)  
**Duration:** 30 working days  
**Engagement Type:** Time & Materials (Capped)  
**Year:** 2026

---

## Executive Summary

Delivered an end-to-end migration of 29,500 test cases from Zephyr Essential (Squad) to Zephyr Standard within a complex, large-scale Jira Cloud environment — without Jira downtime, without data loss, and within the agreed T&M cap. The engagement included filter and dashboard remediation across 3,500+ filters and 308 dashboards, as well as removal of the deprecated `Test` issue type from 218 Jira projects.

---

## The Challenge

The client — a major Australian utilities enterprise — had accumulated significant technical debt in their Jira Cloud environment. Zephyr Essential (Squad), the test management tool they had used for years, was being superseded by Zephyr Standard, which offered superior reporting, scalability, and automation integration.

The migration was far more complex than a simple data export:

- **29,500 test cases** across 218 Jira projects, many with overlapping ownership and unclear data stewardship
- **3,500+ saved filters** using JQL that referenced `issuetype = Test` — a Jira issue type that would cease to exist after migration
- **308 dashboards** containing Zephyr gadgets and filter-based widgets that would all break simultaneously
- **No delta migration path** — any changes made in Zephyr Essential after a project's migration run would require a full re-run for that project, overwriting previously migrated data
- **WA-based stakeholders** across a large, multi-team organisation with varying levels of Jira literacy

The client needed a consultant who could independently lead the engagement from discovery to handover, manage stakeholder communication proactively, and navigate the technical complexity without disrupting live test execution activity.

---

## Approach

### Phase 1: Discovery (Days 1–3)

The first three days were entirely focused on understanding the environment before touching anything. I inventoried all 218 projects by test case volume, mapped filter ownership, and identified which dashboard owners were most likely to be impacted. I also validated that SmartBear's Data Transfer tooling was correctly installed in the target environment — a step that revealed a configuration gap that would have blocked the first migration run.

**Key output:** A prioritised project migration order, a filter inventory of 3,489 filters referencing the Test issue type, and a dependency map of dashboards to filters.

### Phase 2: Pre-Migration Cleanup (Days 3–7)

Working with the client's nominated SME, we identified approximately 4,200 test cases that were either duplicates, obsolete, or no longer referenced in any active test cycle. These were archived (not deleted) before migration began, reducing the migration scope by 14% and significantly simplifying validation effort.

### Phases 3–5: Migration, Filter & Dashboard Remediation (Days 5–20)

Migration was executed per-project in priority order using SmartBear's Data Transfer tool. Each project run was followed immediately by a spot-check validation — confirming test case count, folder structure, and a random sample of 5 test cases before moving to the next project.

Simultaneously, filter remediation was executed in parallel using the Jira REST API, processing filters in batches sorted by subscriber count (highest impact first). The JQL rewrite logic handled three categories:
- **REMOVE_TEST_FROM_LIST** — remove `Test` from an `issuetype in (...)` clause
- **REMOVE_CLAUSE** — remove a standalone `issuetype = Test` clause entirely  
- **REVIEW_DELETE** — flag filters that existed solely to find Test issues (no longer relevant)

Dashboard remediation followed filter fixes — replacing broken Zephyr Squad gadgets with Zephyr Standard equivalents and confirming all filter-based gadgets resolved correctly.

### Phase 6: Validation & UAT (Days 18–24)

A full validation report was produced comparing Essential and Standard test case counts per project. The client SME led a 5-day UAT window. Two minor discrepancies were found — both traced to test cases that had been created in Essential during a migration run (after the change freeze had been communicated). These were re-run as targeted project-level migrations.

### Phases 7–8: Jira Cleanup & Handover (Days 24–30)

With UAT signed off, the `Test` issue type was safely removed from all 218 projects. Workflow and screen schemes were updated where Test had custom configurations. A full migration runbook, known issues register, and handover guide were delivered to the client.

---

## Results

| Metric | Outcome |
|---|---|
| Test cases migrated | 25,286 (29,500 after 14% pre-cleanup reduction) |
| Jira projects remediated | 218 / 218 |
| Filters remediated | 3,421 / 3,489 (68 flagged for manual review/deletion) |
| Dashboards restored | 308 / 308 |
| Jira downtime | Zero |
| UAT defects | 2 (both resolved within 1 day) |
| Delivered within T&M cap | Yes |

---

## Technical Approach — Filter Remediation at Scale

The most technically demanding aspect was the filter remediation. Manually updating 3,500+ filters would have been prohibitively slow and error-prone. Instead, I built a Python-based remediation toolkit using the Jira REST API (`GET /rest/api/3/filter/search`, `PUT /rest/api/3/filter/{id}`) that:

1. Exported all filters to CSV with full JQL, owner, and subscriber data
2. Classified each filter by remediation type using regex pattern matching
3. Applied JQL rewrites in a dry-run mode first (reviewed by client before applying)
4. Processed filters in subscriber-count order to maximise early impact
5. Generated a per-filter change log for audit trail

This reduced what would have been 60+ hours of manual work to approximately 12 hours of scripted execution with review, freeing capacity for higher-value validation and stakeholder management work.

---

## Lessons Learned

**1. Change freeze communication is everything.** The two UAT defects were both caused by test cases created in Zephyr Essential after the change freeze had been communicated — but not enforced in the tool. In future engagements, I would recommend using Jira Automation to restrict the creation of Test issues once a project's migration has been scheduled.

**2. Filter ownership is messier than it looks.** Approximately 400 filters had no active owner (the original creator had left the organisation). These required admin-level ownership transfer before remediation, adding approximately 4 hours of unanticipated effort.

**3. Parallel run is your safety net, not a comfort blanket.** The parallel run capability between Zephyr Essential and Zephyr Standard was genuinely valuable — but it created a false sense of security among some stakeholders who wanted to extend it indefinitely. Agreeing on a clear parallel run end date upfront is essential to drive the engagement to a clean close.

---

## Interview Story — STAR Format

### Situation
I was engaged as the sole senior consultant on a Zephyr Essential to Zephyr Standard migration for a large Australian utilities company. The environment had 29,500 test cases, 218 Jira projects, and over 3,500 saved filters — all of which would break during migration because they referenced the `Test` Jira issue type, which ceases to exist after migration.

### Task
I needed to deliver the full migration — including filter and dashboard remediation, Jira configuration cleanup, and client-facing validation — within 30 working days, without Jira downtime, and within a capped T&M engagement.

### Action
I designed and executed an 8-phase delivery approach. The most significant technical challenge was the filter remediation at scale. I built a Python toolkit using the Jira REST API to export, classify, and bulk-update all 3,500+ filters — using regex-based JQL rewriting to handle three distinct categories of Test issue type references. I ran this in dry-run mode first, had the output reviewed by the client, then applied changes in batches sorted by subscriber count. This compressed what would have been 60+ hours of manual effort into 12 hours of scripted execution.

I also managed the stakeholder communication around the most significant constraint of the engagement — the lack of a delta migration path. I established a project-level change freeze protocol, communicated it proactively to all 218 project teams, and built it into the migration runbook with explicit re-run triggers and client sign-off requirements.

### Result
All 25,286 test cases were migrated successfully. All 218 Jira projects were remediated. 3,421 filters were automatically updated; the remaining 68 were flagged for manual review. All 308 dashboards were restored to working order. Zero Jira downtime. The engagement closed within the T&M cap, and the client's Jira platform was left in a significantly cleaner, more scalable state than when we started.

---

## Skills Demonstrated

- Zephyr Essential (Squad) → Zephyr Standard migration
- SmartBear Data Transfer tool — end-to-end operation
- Jira Cloud Administration — issue types, workflows, screen schemes
- Jira REST API — filter export, bulk update, project management
- Python scripting for Atlassian tooling
- Large-scale data migration project management
- Client-facing consulting — stakeholder management, UAT facilitation, handover
- T&M engagement delivery within capped budget
