"""Strict request validation; money is always whole Indonesian rupiah."""

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Money = Annotated[int, Field(strict=True, gt=0, le=1_000_000_000_000)]
NonnegativeMoney = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000_000)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Register(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        value = value.strip().lower()
        if value.count("@") != 1 or any(c.isspace() for c in value) or not all(value.split("@")):
            raise ValueError("Enter an email-style address.")
        return value

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Use at least two characters for your name.")
        return value


class Login(Model):
    code: str = Field(default="",max_length=64)
    recovery: bool = False
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class CircleDraft(Model):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=10, max_length=1000)
    monthly_contribution: Money = 100_000
    reserve_floor: NonnegativeMoney = 1_000_000
    request_cap: Money = 2_000_000
    quorum_pct: int = Field(default=50, strict=True, ge=1, le=100)
    approval_pct: int = Field(default=75, strict=True, ge=51, le=100)
    voting_hours: int = Field(default=48, strict=True, ge=1, le=168)
    member_cap: int = Field(default=50, strict=True, ge=3, le=50)


class Acceptance(Model):
    version: Literal[2,3]
    accept_rules: Literal[True]

    @field_validator("accept_rules", mode="before")
    @classmethod
    def explicit_acceptance(cls, value):
        if value is not True:
            raise ValueError("Explicit acceptance is required.")
        return value

    @field_validator("version", mode="before")
    @classmethod
    def exact_version(cls, value):
        if type(value) is not int:
            raise ValueError("Choose the displayed agreement version.")
        return value


class CircleCreate(CircleDraft, Acceptance):
    pass


class InvitePreview(Model):
    token: str = Field(min_length=20, max_length=100)


class Join(InvitePreview, Acceptance):
    pass


class Contribution(Model):
    amount: Money
    reference: str = Field(min_length=8, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")


class AidRequest(Model):
    title: str = Field(min_length=3, max_length=100)
    category: Literal["Health", "Housing", "Livelihood", "Family", "Other"]
    summary: str = Field(min_length=10, max_length=1200)
    private_details: str = Field(default="", max_length=3000)
    share_name: bool = Field(default=False, strict=True)
    amount: Money
    reconsideration_of: str | None = Field(default=None, max_length=40)


class Vote(Model):
    choice: Literal["yes", "no", "abstain"]


class Comment(Model):
    body: str = Field(min_length=1, max_length=2000)
    audience: Literal["circle", "private"] = "circle"


class Reversal(Model):
    reason: str = Field(min_length=10, max_length=500)


class Simulation(Model):
    members: int = Field(default=30, strict=True, ge=3, le=50)
    monthly_contribution: Money = 100_000
    starting_balance: NonnegativeMoney = 0
    reserve_floor: NonnegativeMoney = 1_000_000
    months: int = Field(default=12, strict=True, ge=1, le=60)
    missed_pct: int = Field(default=10, strict=True, ge=0, le=100)
    requests_per_month: int = Field(default=1, strict=True, ge=0, le=50)
    request_amount: Money = 1_000_000
    shock_month: int = Field(default=4, strict=True, ge=0, le=60)
    shock_requests: int = Field(default=3, strict=True, ge=0, le=100)


class Profile(Model):
    name: str = Field(min_length=2, max_length=60)
    introduction: str = Field(default="", max_length=500)
    interests: str = Field(default="", max_length=240)
    skills: str = Field(default="", max_length=240)
    offers: str = Field(default="", max_length=240)
    shared: bool = Field(strict=True)


class Body(Model):
    body: str = Field(min_length=1, max_length=2000)


class Post(Body):
    kind: Literal["offer", "help", "event", "resource", "update", "announcement"]


class PostStatus(Model):
    status: Literal["open", "fulfilled", "closed"]


class Signed(Model):
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class Volunteer(Model):
    enrolled: bool = Field(strict=True)


class CaseFile(Model):
    category: Literal["assistance", "transaction", "steward", "conduct", "misuse"]
    allegation: str = Field(min_length=10, max_length=1200)
    concern: str = Field(default="", max_length=2000)
    requested: str = Field(min_length=5, max_length=1000)
    evidence: str = Field(default="", max_length=2000)
    respondent: str = Field(default="", max_length=64)
    contact_reference: str = Field(default="", max_length=32)
    urgency: Literal["standard", "urgent"] = "standard"
    link_kind: Literal["", "request", "transaction", "post", "comment", "discussion", "proposal", "need", "term"] = ""
    link_id: str = Field(default="", max_length=64)


class Statement(Body):
    shared: bool = Field(strict=True)


class Urgency(Model):
    urgency: Literal["standard", "urgent"]


class Decision(Body):
    remedy: Literal["explanation", "correction", "reconsideration", "hide", "restore", "suspend", "reinstate", "review_again", "invalid_vote", "material_conflict",
                    "allow_relief", "decline_relief", "incident", "excused", "unsubstantiated"]
    exceptions_checked: bool = Field(default=False, strict=True)


class Empty(Model):
    pass


class ConflictRuling(Body):
    uphold: bool = Field(strict=True)


class Scenario(Model):
    seed: int = Field(default=42, strict=True, ge=0, le=1_000_000)
