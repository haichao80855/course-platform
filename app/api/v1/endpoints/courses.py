"""课程管理API端点"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def courses_placeholder():
    """课程管理模块占位接口"""
    return {"message": "课程管理模块待实现"}