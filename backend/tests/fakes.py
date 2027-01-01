"""Shared test doubles for the backend test-suite."""

import httpx


class FakeResponse:
    def __init__(self, *, json_data=None, lines=None, status_code=200):
        self._json = json_data
        self._lines = lines or []
        self.status_code = status_code

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "http://test")
            raise httpx.HTTPStatusError("error", request=request, response=self)

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeAsyncClient:
    """Configurable stand-in for httpx.AsyncClient."""

    get_handler = None
    stream_handler = None
    last_stream = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kwargs):
        return FakeAsyncClient.get_handler(url, kwargs)

    def stream(self, method, url, **kwargs):
        FakeAsyncClient.last_stream = {"method": method, "url": url, **kwargs}
        return FakeAsyncClient.stream_handler(url, kwargs)
