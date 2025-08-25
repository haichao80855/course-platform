"""用户管理API端点"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def users_placeholder():
    """用户管理模块占位接口"""
    return {"message": "用户管理模块待实现"}