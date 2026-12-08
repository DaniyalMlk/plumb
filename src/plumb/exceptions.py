"""The two things that go wrong: bad input, and bad data."""

from __future__ import annotations

__all__ = ["ParseError", "PlumbError", "ValidationError"]


class PlumbError(Exception):
    """Base class, so a caller can catch everything this library raises."""


class ValidationError(PlumbError):
    """An argument could not describe a sensible question."""


class ParseError(PlumbError):
    """A payload did not have the shape the SEC documents.

    Raised rather than skipped: a filing this library cannot read is a filing
    it must not silently report as clean.
    """
