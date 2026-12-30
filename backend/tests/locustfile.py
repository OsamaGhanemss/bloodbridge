"""Locust load test for NFR-01 / T-19 (100 concurrent users, p95 < 2.0 s).

Usage:
    locust -f backend/tests/locustfile.py --host https://localhost \
        -u 100 -r 20 -t 120s --headless --only-summary --csv t19

Needs a stack deployed with `sh ops/deploy.sh --demo` (it signs in through the mock provider).
"""

import os
import random

from locust import HttpUser, between, task


class BloodBankOfficerUser(HttpUser):
    """An officer with the web app open: the same calls, with the same limits, as the screens."""

    wait_time = between(0.2, 0.8)

    def on_start(self):
        # The pilot host may still run on the self-signed certificate
        self.client.verify = os.environ.get("LOCUST_VERIFY_TLS", "0") == "1"
        resp = self.client.post("/api/auth/mock-token", json={"role": "bank_officer"})
        resp.raise_for_status()
        token = resp.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {token}"})

    @task(4)
    def view_dashboard(self):
        self.client.get("/api/dashboard/stock")

    @task(2)
    def list_requests(self):
        self.client.get("/api/requests?state=Open&limit=40")

    @task(1)
    def list_units(self):
        self.client.get("/api/units?state=Available&limit=100")

    @task(2)
    def request_allocate_cancel(self):
        """NFR-01 names allocation too: reserve a unit, then cancel so stock never runs out."""
        resp = self.client.post(
            "/api/requests",
            json={
                "ward": "Load test",
                "patient_ref": f"P-{random.randint(500000, 999999)}",
                "blood_group": random.choice(["O+", "A+", "B+", "O-"]),
                "units_needed": 1,
            },
        )
        if resp.status_code != 201:
            return
        req_id = resp.json()["id"]
        self.client.post(f"/api/requests/{req_id}/allocate", name="/api/requests/[id]/allocate")
        self.client.post(f"/api/requests/{req_id}/cancel", name="/api/requests/[id]/cancel")
