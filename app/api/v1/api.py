"""API v1路由配置"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, courses, health, users, orders, payments, coupons, enrollments

# 创建API路由器
api_router = APIRouter()

# 注册各模块路由
api_router.include_router(health.router, prefix="/health", tags=["健康检查"])
api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(users.router, prefix="/users", tags=["用户管理"])
api_router.include_router(courses.router, prefix="/courses", tags=["课程管理"])
api_router.include_router(orders.router, prefix="/orders", tags=["订单管理"])
api_router.include_router(payments.router, prefix="/payments", tags=["支付管理"])
api_router.include_router(coupons.router, prefix="/coupons", tags=["优惠券管理"])
api_router.include_router(enrollments.router, prefix="/enrollments", tags=["选课管理"])