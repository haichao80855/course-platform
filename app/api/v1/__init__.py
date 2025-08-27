"""API v1版本路由配置"""

from fastapi import APIRouter

from .endpoints import auth, health, courses, orders, payments, coupons, enrollments


api_router = APIRouter()

# 包含各个端点路由
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["健康检查"]
)

api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["用户认证"]
)

# CHANGED: 添加缺失的courses路由
# 为什么出错: courses.py文件存在但没有在API路由中注册，导致所有课程相关的API返回404
# 为什么这样修复: 导入courses模块并将其路由注册到api_router中
api_router.include_router(
    courses.router,
    prefix="/courses",
    tags=["课程管理"]
)

api_router.include_router(
    orders.router,
    prefix="/orders",
    tags=["订单管理"]
)

api_router.include_router(
    payments.router,
    prefix="/payments",
    tags=["支付管理"]
)

api_router.include_router(
    coupons.router,
    prefix="/coupons",
    tags=["优惠券管理"]
)

api_router.include_router(
    enrollments.router,
    prefix="/enrollments",
    tags=["报名管理"]
)