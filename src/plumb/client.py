"""Reading company facts from the SEC.

The SEC asks every automated client to identify itself and to stay under ten
requests a second. Both are honoured here, and the user agent has to be
supplied rather than defaulted: a shared default would make every user of this
library look like one abusive client, and the SEC blocks on that basis.
"""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Any

from .exceptions import ValidationError

__all__ = ["COMPANY_CONCEPT", "COMPANY_FACTS", "SecClient"]

COMPANY_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
COMPANY_CONCEPT = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json"

#: The SEC's published ceiling is ten requests a second.
MIN_INTERVAL = 0.1


class SecClient:
    """A small, polite client. One connection, one request at a time."""

    def __init__(self, user_agent: str, *, min_interval: float = MIN_INTERVAL) -> None:
        if not user_agent or "@" not in user_agent:
            raise ValidationError(
                "the SEC requires a user agent naming a contact address, "
                "for example 'plumb (you@example.com)'"
            )
        self.user_agent = user_agent
        self.min_interval = min_interval
        self._last = 0.0

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last = time.monotonic()

    def get_json(self, url: str, *, timeout: float = 30.0) -> dict[str, Any]:
        self._wait()
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValidationError(f"{url} did not return a JSON object")
        return payload

    def company_facts(self, cik: int) -> dict[str, Any]:
        return self.get_json(COMPANY_FACTS.format(cik=cik))

    def company_concept(self, cik: int, tag: str, taxonomy: str = "us-gaap") -> dict[str, Any]:
        return self.get_json(COMPANY_CONCEPT.format(cik=cik, taxonomy=taxonomy, tag=tag))
