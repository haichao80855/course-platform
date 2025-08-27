"""限流中间件"""

import time
from typing import Callable, Dict

from fastapi import Request, Response, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.status import HTTP_429_TOO_MANY_REQUESTS

from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """基于内存的简单限流中间件"""
    
    def __init__(self, app, requests_per_minute: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds
        self.clients: Dict[str, Dict] = {}
    
    def _get_client_ip(self, request: Request) -> str:
        """获取客户端IP地址"""
        # 优先从X-Forwarded-For头获取真实IP
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        # 从X-Real-IP头获取
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # 最后使用客户端IP
        return request.client.host if request.client else "unknown"
    
    def _is_rate_limited(self, client_ip: str) -> bool:
        """检查客户端是否被限流"""
        current_time = time.time()
        
        # 如果客户端不存在，初始化
        if client_ip not in self.clients:
            self.clients[client_ip] = {
                "requests": [],
                "last_request": current_time,
            }
        
        client_data = self.clients[client_ip]
        
        # 清理过期的请求记录
        window_start = current_time - self.window_seconds
        client_data["requests"] = [
            req_time for req_time in client_data["requests"]
            if req_time > window_start
        ]
        
        # 检查是否超过限制
        if len(client_data["requests"]) >= self.requests_per_minute:
            return True
        
        # 记录当前请求
        client_data["requests"].append(current_time)
        client_data["last_request"] = current_time
        
        return False
    
    def _cleanup_old_clients(self) -> None:
        """清理长时间未活动的客户端记录"""
        current_time = time.time()
        cleanup_threshold = current_time - (self.window_seconds * 2)
        
        clients_to_remove = [
            client_ip for client_ip, data in self.clients.items()
            if data["last_request"] < cleanup_threshold
        ]
        
        for client_ip in clients_to_remove:
            del self.clients[client_ip]
    
    async def is_allowed(self, client_ip: str) -> bool:
        """检查客户端IP是否被允许访问（用于测试）
        
        Args:
            client_ip: 客户端IP地址
            
        Returns:
            bool: True表示允许，False表示被限流
        """
        return not self._is_rate_limited(client_ip)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """处理请求，应用限流逻辑"""
        # 跳过健康检查端点的限流
        if request.url.path.startswith("/api/v1/health"):
            return await call_next(request)
        
        client_ip = self._get_client_ip(request)
        
        # 检查是否被限流
        if self._is_rate_limited(client_ip):
            logger.warning(
                "客户端被限流",
                client_ip=client_ip,
                path=request.url.path,
                method=request.method,
            )
            
            raise HTTPException(
                status_code=HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "请求过于频繁",
                    "message": f"每{self.window_seconds}秒最多允许{self.requests_per_minute}个请求",
                    "retry_after": self.window_seconds,
                },
                headers={"Retry-After": str(self.window_seconds)},
            )
        
        # 定期清理旧的客户端记录
        if len(self.clients) > 1000:  # 当客户端记录过多时触发清理
            self._cleanup_old_clients()
        
        return await call_next(request)