"""通用响应模型"""

from typing import Any, Optional
from pydantic import BaseModel


class MessageResponse(BaseModel):
    """通用消息响应"""
    message: str
    success: bool = True
    data: Optional[Any] = None


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    database: str
    message: str


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    message: str
    details: Optional[Any] = None