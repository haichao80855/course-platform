"""请求ID中间件"""

import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class RequestIDMiddleware(BaseHTTPMiddleware):
    """为每个请求生成唯一ID的中间件"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """处理请求，添加请求ID"""
        # 生成请求ID
        request_id = str(uuid.uuid4())
        
        # 将请求ID添加到请求状态中
        request.state.request_id = request_id
        
        # 调用下一个中间件或路由处理器
        response = await call_next(request)
        
        # 将请求ID添加到响应头中
        response.headers["X-Request-ID"] = request_id
        
        return response