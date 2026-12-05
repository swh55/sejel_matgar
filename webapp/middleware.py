"""ترويسات الحماية وضغط الردود — طبقة واحدة تُركَّب في create_app."""
from __future__ import annotations

import gzip as gzip_lib
from io import BytesIO

from flask import request

# أنواع المحتوى النصية التي يستفيد ضغطها من Gzip
COMPRESSIBLE_TYPES = (
    "text/html",
    "text/css",
    "text/plain",
    "text/csv",
    "text/javascript",
    "application/javascript",
    "application/json",
    "application/xml",
    "image/svg+xml",
)

MIN_COMPRESS_SIZE = 500

# سياسة أمان المحتوى: مصادر ذاتية فقط للسكربتات (بلا unsafe-inline
# لأن سكربت ثيم الواجهة ملف خارجي)، مع السماح بالأنماط المضمّنة
CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "object-src 'none'"
)


def add_security_headers(response):
    """ترويسات حماية موحّدة لكل الردود (تُطبَّق فقط إن لم تكن موجودة)."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"
    )
    response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
    response.headers.setdefault("Content-Security-Policy", CSP_POLICY)
    if request.path.startswith(("/api/", "/login")):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def gzip_response(response):
    """ضغط الردود النصية الكبيرة بـ Gzip عندما يقبلها المتصفح.

    يستخدم المكتبة القياسية فقط — لا حاجة لأي تبعية إضافية،
    ويستثني الملفات المرفقة وردود التمرير المباشر (downloads).
    """
    if response.status_code < 200 or response.status_code in (204, 304):
        return response
    if response.direct_passthrough:
        return response
    if "Content-Encoding" in response.headers:
        return response
    if "gzip" not in request.headers.get("Accept-Encoding", "").lower():
        return response
    content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if content_type not in COMPRESSIBLE_TYPES:
        return response
    if "attachment" in (response.headers.get("Content-Disposition") or ""):
        return response
    body = response.get_data()
    if len(body) < MIN_COMPRESS_SIZE:
        return response
    buffer = BytesIO()
    with gzip_lib.GzipFile(fileobj=buffer, mode="wb", compresslevel=6) as compressor:
        compressor.write(body)
    compressed = buffer.getvalue()
    if len(compressed) >= len(body):
        return response
    response.set_data(compressed)
    response.headers["Content-Encoding"] = "gzip"
    response.headers["Content-Length"] = str(len(compressed))
    response.headers["Vary"] = "Accept-Encoding"
    return response
