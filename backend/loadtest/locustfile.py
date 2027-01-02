"""Virtual buyers: browse the sections, hold tickets and usually pay."""
import csv
import random
import uuid
from pathlib import Path
from errors import describe  # Locust puts this folder on the import path
from locust import HttpUser, between, task
from locust.exception import StopUser

with open(Path(__file__).with_name("users.csv"), newline="") as file:
    TOKENS = [row["token"] for row in csv.DictReader(file)]

class Buyer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        if not TOKENS:  # each buyer needs an account of their own
            raise StopUser
        self.client.headers["Authorization"] = f"Bearer {TOKENS.pop()}"

    def send(self, method, url, name, expected, **kwargs):
        """A refusal such as 'sold out' is a correct answer, not a failure."""
        with self.client.request(method, url, name=name, catch_response=True, **kwargs) as response:
            if response.status_code in expected:
                response.success()
                return response
            if response.status_code:
                response.failure(f"status {response.status_code}")
            else:  # no HTTP response at all: say why
                response.failure(describe(response.error))
    def sections(self):
        return self.send("GET", "/concerts/1/sections", "list sections", (200,))

    @task(3)
    def browse(self):
        self.sections()

    @task(1)
    def buy(self):
        listing = self.sections()
        if not listing:
            return
        open_sections = [s for s in listing.json() if s["available"] > 0]
        if not open_sections:
            return
        body = {"section_id": random.choice(open_sections)["id"], "quantity": random.randint(1, 10)}
        held = self.send("POST", "/reservations", "hold", (201, 409), json=body)
        if not held or held.status_code != 201 or random.random() < 0.1:
            return  # refused, or the buyer walks away and the hold expires
        outcome = random.choices(["success", "fail", "timeout"], [85, 10, 5])[0]
        self.send("POST", f"/reservations/{held.json()['reservation_id']}/pay", "pay", (200, 202),
                  json={"outcome": outcome}, headers={"Idempotency-Key": uuid.uuid4().hex})