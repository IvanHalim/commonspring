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
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class CircleCreate(Model):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=10, max_length=1000)
    monthly_contribution: Money = 100_000
    reserve_floor: NonnegativeMoney = 1_000_000
    request_cap: Money = 2_000_000
    quorum_pct: int = Field(default=50, strict=True, ge=1, le=100)
    approval_pct: int = Field(default=75, strict=True, ge=51, le=100)
    voting_hours: int = Field(default=48, strict=True, ge=1, le=168)
    member_cap: int = Field(default=50, strict=True, ge=3, le=50)
    accept_rules: Literal[True]


class InvitePreview(Model):
    token: str = Field(min_length=20, max_length=100)


class Join(InvitePreview):
    accept_rules: Literal[True]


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
