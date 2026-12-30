# T-26 Uptime monitor and paper fallback (NFR-02)

## Monitor
1. At uptimerobot.com add an HTTP(s) monitor for `https://<your host>/api/health`, every 5 minutes, alert to the group.
2. Stop the API for 10 minutes: `docker compose -f ops/docker-compose.yml stop api`. Check that the alert arrives, then `start api`.
3. A free Render site sleeps when idle, and these checks keep it awake.

| Outage started | Alert received | Service back | Monitor shows recovery |
|---|---|---|---|
| | | | |

## Paper rehearsal (about 20 minutes, 2 people)
1. On the dashboard press **Print Fallback Sheet** and print the compatibility table from `docs/compatibility_table_signoff.md`.
2. Stop the API. One person fills in the form below for a ward, the other allocates by hand: same group first, earliest expiry first, nothing that expires within 24 hours.
3. Start the API and key the entries in. Keep the form: the app has no "entered late" flag (K-2).

| Time | Ward | Patient ref. | Group | Units | Unit numbers given | Crossmatch done by | Officer | Keyed in at |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

Time to allocate by hand: ____ · Entries keyed in correctly: ____ of ____
