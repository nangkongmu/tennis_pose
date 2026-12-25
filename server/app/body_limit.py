"""너무 큰 요청을 다 받기 전에 거절한다 (POST /videos/upload 처럼 서버를 거치는 업로드용)."""

from __future__ import annotations

from starlette.responses import JSONResponse

from app.config import get_settings

EXTRA = 1024 * 1024  # 파일 말고 폼 머리말 등이 차지하는 여유


class BodyLimitMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            limit_mb = get_settings().max_upload_mb
            length = headers.get(b"content-length")
            reject = None
            if length is not None and int(length) > limit_mb * 1024 * 1024 + EXTRA:
                reject = JSONResponse({"detail": f"영상은 {limit_mb}MB 까지 올릴 수 있어요"}, 413)
            elif length is None and b"transfer-encoding" in headers:  # 크기를 알리지 않으면 미리 막을 수 없다
                reject = JSONResponse({"detail": "요청 크기(Content-Length)가 필요해요"}, 411)
            if reject is not None:
                await reject(scope, receive, send)
                return
        await self.app(scope, receive, send)
