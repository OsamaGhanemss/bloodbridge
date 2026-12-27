"""Locust load test for NFR-01 / T-19 (100 concurrent users, p95 < 2.0 s).

Usage:
    locust -f backend/tests/locustfile.py --host http://127.0.0.1:8000 `
        -u 100 -r 20 -t 30s --headless
"""

from locust import HttpUser, between, task


class BloodBankOfficerUser(HttpUser):
    wait_time = between(0.2, 0.8)

    def on_start(self):
        resp = self.client.post("/api/auth/mock-token", json={"role": "bank_officer"})
        resp.raise_for_status()
        token = resp.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {token}"})

    @task(4)
    def view_dashboard(self):
        self.client.get("/api/dashboard/stock")

    @task(2)
    def list_requests(self):
        self.client.get("/api/requests?state=Open")

    @task(1)
    def list_units(self):
        self.client.get("/api/units?state=Available")
