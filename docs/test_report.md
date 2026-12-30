# Test report

Tested 2026-12-30 on Linux: Python 3.13, PostgreSQL 16, Keycloak 26.0.8, Chrome 159, with `ops/docker-compose.yml`.

**Limit of this evidence:** Docker Hub and quay.io were not reachable from the test machine. The compose file ran on
locally built base images holding the same software (nginx was 1.24 instead of 1.27). Run the GitHub Actions workflow
**Release evidence** once: it repeats T-18, T-19, T-22 and T-23 on a clean machine with the official images.

| Test | Result | Figures | Evidence |
|---|---|---|---|
| T-01 to T-17, T-20, T-25 | Pass | 57 automated tests passed, 0 failed; T-04 runs 100 rounds of 20 parallel allocations | `evidence/automated_tests.txt` |
| NFR-08 coverage | Pass | 92% statement coverage (gate 70%) | same file |
| T-18 security scan | Pass | ZAP spider, passive and active scan as a bank officer: 0 high, 0 medium, 1 low, 4 informational | `evidence/T-18_zap_report.html` |
| T-18 dependencies | Pass | 0 known vulnerabilities, Python and npm | `evidence/dependency_scan.txt` |
| T-19 load, 100 users | Pass | 32,464 requests in 3 minutes, 0 failures; p95 0.32 s overall, 0.34 s allocate, 0.30 s dashboard; no unit reserved twice | `evidence/T-19_load_test.txt` |
| T-22 deployment | Pass here; confirm with official images | One command, smoke test passed in both sign-in modes | `evidence/T-22_*.txt` |
| T-23 backup and restore | Pass | All 12 tables identical after restore into an empty database | `evidence/T-23_backup_restore.txt` |
| T-24 accessibility | Pass | axe, WCAG 2.1 A and AA: 0 violations on 8 views at 1280 px and 768 px. Some contrast checks behind overlapping elements need a look by eye | `evidence/T-24_accessibility.txt` |
| T-21 usability | **Not done** | Needs 5 real participants | `templates/T-21_usability_test.md` |
| T-26 uptime, paper rehearsal | **Not done** | Needs the public host and the team | `templates/T-26_uptime_and_paper.md` |

The remaining low ZAP alert says that ward text is returned as JSON the way it was typed. React escapes it on screen
and the answer is served as JSON with `nosniff`, so it is accepted.

The T-19 figure was measured with the load generator on the same 2-core machine, signed in through the demo provider.
