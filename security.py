"""Same-origin enforcement, request size cap and security headers."""
from urllib.parse import urlparse
from fastapi.responses import JSONResponse

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; "
                               "frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}

async def guard(request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request blocked"}, 403)
        if int(request.headers.get("content-length") or 0) > 9_000_000:
            return JSONResponse({"detail": "Request is too large"}, 413)
    response = await call_next(request)
    response.headers.update(HEADERS)
    return response
