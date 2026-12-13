"""Small, deterministic fixtures. Every test gets its own on-disk database."""

import tempfile
import unittest
from pathlib import Path

from commonspring.db import Database
from commonspring.schemas import AidRequest, CircleCreate
from commonspring.security import hash_password
from commonspring.services import DomainError, Service

PASSWORD = "TestingCommonspring1!"
PASSWORD_HASH = hash_password(PASSWORD)


class Clock:
    def __init__(self):
        self.value = 1_800_000_000

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class BaseCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "fund.sqlite3"
        self.db = Database(self.path)
        self.db.initialize()
        self.clock = Clock()
        self.svc = Service(self.db, self.clock)
        self.users = ["alice", "bob", "cara", "dan", "eve"]
        with self.db.transaction(write=True) as conn:
            conn.executemany("INSERT INTO users VALUES (?,?,?,?,?)", [
                (u, u.capitalize(), f"{u}@example.test", PASSWORD_HASH, self.clock()) for u in self.users])
        self.circle = self.svc.create_circle("alice", CircleCreate(
            name="Test circle", description="A test community with fixed rules.", accept_rules=True, version=2,
            reserve_floor=100, request_cap=5000, monthly_contribution=100,
            quorum_pct=50, approval_pct=75, voting_hours=1))["id"]
        for user in self.users[1:]:
            token = self.svc.create_invite("alice", self.circle)["token"]
            self.svc.join(user, token, 2)

    def appoint(self, member, endorser):
        nomination = self.svc._v2_seed_nomination("alice", self.circle, member)
        return self.svc._v2_seed_endorse(endorser, self.circle, nomination["id"])

    def request(self, user="bob", amount=300, **overrides):
        data = dict(title="Essential transport", category="Livelihood", summary="Temporary help with essential transport costs.",
                    private_details="PRIVATE-MEDICAL-NOTE", amount=amount)
        data.update(overrides)
        return self.svc.create_request(user, self.circle, AidRequest(**data))["id"]

    def contribute(self, amount=1000, user="alice", reference="fixture-contribution"):
        return self.svc.contribute(user, self.circle, amount, reference)

    def vote_all(self, request_id, applicant="bob", choice="yes"):
        for user in self.users:
            if user != applicant:
                self.svc.vote(user, request_id, choice)

    def approve(self, user="bob", amount=300):
        request_id = self.request(user, amount)
        self.vote_all(request_id, user)
        self.svc.finalize("alice", request_id)
        return request_id

    def funds(self):
        return self.svc.circle_detail("alice", self.circle)["funds"]

    def assert_domain(self, status, callback):
        with self.assertRaises(DomainError) as caught:
            callback()
        self.assertEqual(caught.exception.status, status)
        return str(caught.exception)
