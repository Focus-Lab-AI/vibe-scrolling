"""Keep the app's HTTP API private to this machine's own UI.

The API has no login, and it can read collected feeds, start collections and
delete data. Binding to loopback keeps other devices out, but any website open
in the user's browser can still send requests to localhost. This middleware
rejects those: a foreign `Host` (DNS rebinding) or a foreign `Origin`
(cross-site request) gets a 403.
"""

from urllib.parse import urlsplit

from starlette.responses import PlainTextResponse

# The server only ever listens here.
BIND_HOST = "127.0.0.1"

LOCAL_HOSTNAMES = {"localhost", "127.0.0.1"}


def is_allowed(host: str | None, origin: str | None) -> bool:
    """True when the request comes from the app's own UI or a local tool."""
    if not host:
        return False
    try:
        if urlsplit(f"//{host}").hostname not in LOCAL_HOSTNAMES:
            return False
    except ValueError:
        return False
    # Browsers send Origin on every cross-site write. curl and plain same-origin
    # GETs send none. Same-origin means the exact host:port the UI was loaded
    # from, so a different local dev server doesn't qualify.
    return origin is None or origin.lower() == f"http://{host}".lower()


class LocalOnlyMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k: v.decode("latin-1") for k, v in scope["headers"]}
            if not is_allowed(headers.get(b"host"), headers.get(b"origin")):
                response = PlainTextResponse("Forbidden: local app only", status_code=403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
