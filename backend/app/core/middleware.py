"""One log line per request, security headers and a safe answer to unexpected errors (Module 10)."""

import logging
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.requests")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}
# The API sends data, never pages, so a browser may load nothing from it.
API_POLICY = "default-src 'none'; frame-ancestors 'none'"
DOCS_PATHS = ("/docs", "/redoc")  # these two are pages and need their scripts


class RequestMiddleware:
    """Written as plain ASGI, so background work and downloads pass through untouched.

    The log has method, path, status and time. It leaves out the query string,
    headers and body, because those can contain personal data or passwords.
    """

    def __init__(self, app: ASGIApp, https_only: bool = False):
        self.app = app
        self.https_only = https_only

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        answered = False

        async def send_answer(message: Message) -> None:
            nonlocal answered
            if message["type"] == "http.response.start":
                answered = True
                self._add_headers(MutableHeaders(scope=message), scope["path"], request_id)
                logger.info("%s %s -> %s in %.0f ms [%s]", scope["method"], scope["path"], message["status"],
                            (time.perf_counter() - started) * 1000, request_id)
            await send(message)

        try:
            await self.app(scope, receive, send_answer)
        except Exception:
            logger.exception("%s %s failed [%s]", scope["method"], scope["path"], request_id)
            if answered:
                raise
            # The reader gets a number to report, the details stay in the log.
            answer = JSONResponse({"detail": f"Something went wrong on the server. Error number: {request_id}"}, 500)
            await answer(scope, receive, send_answer)

    def _add_headers(self, headers: MutableHeaders, path: str, request_id: str) -> None:
        headers["X-Request-ID"] = request_id
        for name, value in SECURITY_HEADERS.items():
            headers[name] = value
        if not path.startswith(DOCS_PATHS):
            headers["Content-Security-Policy"] = API_POLICY
        if self.https_only:
            headers["Strict-Transport-Security"] = "max-age=31536000"
