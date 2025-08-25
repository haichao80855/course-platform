"""API v1路由配置"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, courses, health, users

# 创建API路由器
api_router = APIRouter()

# 注册各模块路由
api_router.include_router(health.router, prefix="/health", tags=["健康检查"])
api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(users.router, prefix="/users", tags=["用户管理"])
api_router.include_router(courses.router, prefix="/courses", tags=["课程管理"])