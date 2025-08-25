"""认证API端点"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def auth_placeholder():
    """认证模块占位接口"""
    return {"message": "认证模块待实现"}