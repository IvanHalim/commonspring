"""Shared domain identifiers and expected user-facing errors."""
import uuid


class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def uid():
    return uuid.uuid4().hex
