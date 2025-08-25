"""错误处理中间件"""

import traceback
from typing import Callable

from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from app.core.logging import get_logger

logger = get_logger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """全局错误处理中间件"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """处理请求，捕获并处理异常"""
        try:
            response = await call_next(request)
            return response
        except HTTPException:
            # FastAPI的HTTPException直接抛出，不需要处理
            raise
        except Exception as exc:
            # 记录未处理的异常
            request_id = getattr(request.state, "request_id", "unknown")
            logger.error(
                "未处理的异常",
                request_id=request_id,
                method=request.method,
                url=str(request.url),
                error=str(exc),
                traceback=traceback.format_exc(),
            )
            
            # 返回通用错误响应
            return JSONResponse(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "内部服务器错误",
                    "message": "服务器遇到了一个意外的错误，请稍后重试",
                    "request_id": request_id,
                },
            )