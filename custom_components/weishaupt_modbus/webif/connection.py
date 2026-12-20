"""Bound WebIF traffic and expose only data confirmed in this poll."""

from typing import override

from httpx import AsyncClient, Request
from weishaupt_webif_api import WebifConnection, WeishauptWebifError

_MAX_REQUESTS = 7


class PollingWebifConnection(WebifConnection):
    """Adapt the pinned WebIF client without making additional requests."""

    requests_sent = 0

    @override
    async def _get_client(self) -> AsyncClient:
        client = await super()._get_client()
        hooks = client.event_hooks["request"]
        if self._count_request not in hooks:
            hooks.append(self._count_request)
        return client

    async def _count_request(self, _request: Request) -> None:
        # HTTPX runs this hook before every send, including login and redirects.
        if self.requests_sent >= _MAX_REQUESTS:
            raise WeishauptWebifError("WebIF request limit reached")
        self.requests_sent += 1

    @override
    async def _fetch_category_data(
        self, category: str, info_header: str
    ) -> dict[str, str] | None:
        data = await super()._fetch_category_data(category, info_header)
        if data:
            # In 0.1.5 update_all passes a normalized key (e.g. heat_pump)
            # here, then tries to normalize it again if we return a mapping.
            # Store the decoded page once under the already validated key.
            # Returning None skips just that broken insertion in the parent.
            self._values["Info"][category] = data
            self._stats["successes"] += 1
            self._received.add(category)
        return None

    @override
    async def update_all(
        self, categories: list[str] | None = None
    ) -> dict[str, dict[str, str]]:
        """Exclude cached categories when a page was incomplete or missing."""
        self.requests_sent = 0
        self._received: set[str] = set()
        # 0.1.5 returns the entire cache even if _fetch_category_data failed.
        # Use its post-processed values, but only for successful page reads.
        result = await super().update_all(categories)
        return {name: result[name] for name in self._received if name in result}
