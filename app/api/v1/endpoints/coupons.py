"""优惠券管理API端点"""

# CHANGED: 修复 get_current_active_user_dependency 调用错误
# 为什么出错: get_current_active_user_dependency 是 FastAPI 依赖函数，不应该被调用
# 为什么这样修复: 依赖函数应该直接赋值给变量，而不是调用后赋值

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_async_db
from app.middleware.auth import get_current_active_user_dependency
from app.models import User
from app.schemas.order import (
    CouponCreate, CouponUpdate, CouponResponse, CouponValidateRequest,
    CouponValidateResponse, CouponUsageResponse
)
from app.schemas.common import MessageResponse
from app.services.coupon import CouponService

router = APIRouter()

# 获取当前用户的依赖
get_current_user = get_current_active_user_dependency


@router.get("/available", response_model=List[CouponResponse])
async def get_available_coupons(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """获取当前用户可用的优惠券

    Args:
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        List[CouponResponse]: 可用优惠券列表
    """
    coupon_service = CouponService(db)
    return await coupon_service.get_user_coupons(current_user.id, only_available=True)


@router.post("/validate", response_model=CouponValidateResponse)
async def validate_coupon(
    validate_data: CouponValidateRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
) -> CouponValidateResponse:
    """验证优惠券"""
    coupon_service = CouponService(db)
    return await coupon_service.validate_coupon(validate_data, current_user.id)


@router.get("/usage-history", response_model=List[CouponUsageResponse])
async def get_user_coupon_usage(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """获取当前用户的优惠券使用历史

    Args:
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        List[CouponUsageResponse]: 使用历史列表
    """
    coupon_service = CouponService(db)
    return await coupon_service.get_user_usage_history(current_user.id, page, size)


@router.get("/{coupon_code}", response_model=CouponResponse)
async def get_coupon_by_code(
    coupon_code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """根据代码获取优惠券信息

    Args:
        coupon_code: 优惠券代码
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        CouponResponse: 优惠券信息

    Raises:
        HTTPException: 优惠券不存在时抛出404异常
    """
    coupon_service = CouponService(db)
    coupon = await coupon_service.get_coupon_by_code(coupon_code)

    if not coupon:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="优惠券不存在"
        )

    return coupon


# 管理员专用端点
@router.post("/admin/", response_model=CouponResponse, status_code=status.HTTP_201_CREATED)
async def create_coupon(
    coupon_data: CouponCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """创建优惠券（管理员专用）

    Args:
        coupon_data: 优惠券创建数据
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        CouponResponse: 创建的优惠券信息

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    return await coupon_service.create_coupon(coupon_data)


@router.get("/admin/all", response_model=List[CouponResponse])
async def get_all_coupons(
    is_active: Optional[bool] = Query(None, description="是否激活状态过滤"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """获取所有优惠券（管理员专用）

    Args:
        is_active: 是否激活状态过滤
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        List[CouponResponse]: 优惠券列表

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    from app.models.coupon import Coupon
    from sqlalchemy import desc, select

    query = select(Coupon)

    # 应用过滤条件
    if is_active is not None:
        query = query.filter(Coupon.is_active == is_active)

    # 应用分页和排序
    query = query.order_by(desc(Coupon.created_at)).offset(
        (page - 1) * size
    ).limit(size)
    
    result = await db.execute(query)
    coupons = result.scalars().all()

    return [CouponResponse.model_validate(coupon) for coupon in coupons]


@router.get("/admin/{coupon_id}", response_model=CouponResponse)
async def get_coupon_by_id(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """根据ID获取优惠券（管理员专用）

    Args:
        coupon_id: 优惠券ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        CouponResponse: 优惠券信息

    Raises:
        HTTPException: 权限不足或优惠券不存在时抛出异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    coupon = await coupon_service.get_coupon_by_id(coupon_id)

    if not coupon:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="优惠券不存在"
        )

    return coupon


@router.put("/admin/{coupon_id}", response_model=CouponResponse)
async def update_coupon(
    coupon_id: UUID,
    coupon_data: CouponUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """更新优惠券（管理员专用）

    Args:
        coupon_id: 优惠券ID
        coupon_data: 更新数据
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        CouponResponse: 更新后的优惠券信息

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    return await coupon_service.update_coupon(coupon_id, coupon_data)


@router.delete("/admin/{coupon_id}", response_model=MessageResponse)
async def delete_coupon(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """删除优惠券（管理员专用）

    Args:
        coupon_id: 优惠券ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        MessageResponse: 删除结果消息

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    await coupon_service.delete_coupon(coupon_id)

    return MessageResponse(message="优惠券删除成功")


@router.get("/admin/{coupon_id}/usage-history", response_model=List[CouponUsageResponse])
async def get_coupon_usage_history(
    coupon_id: UUID,
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """获取优惠券使用历史（管理员专用）

    Args:
        coupon_id: 优惠券ID
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        List[CouponUsageResponse]: 使用历史列表

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    return await coupon_service.get_coupon_usage_history(coupon_id, page, size)


@router.get("/admin/{coupon_id}/statistics", response_model=dict)
async def get_coupon_statistics(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """获取优惠券统计信息（管理员专用）

    Args:
        coupon_id: 优惠券ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        dict: 统计信息

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    return await coupon_service.get_coupon_statistics(coupon_id)


@router.patch("/admin/{coupon_id}/toggle-status", response_model=CouponResponse)
async def toggle_coupon_status(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    """切换优惠券激活状态（管理员专用）

    Args:
        coupon_id: 优惠券ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        CouponResponse: 更新后的优惠券信息

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    coupon_service = CouponService(db)
    coupon = await coupon_service.get_coupon_by_id(coupon_id)

    if not coupon:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="优惠券不存在"
        )

    # 切换状态
    update_data = CouponUpdate(is_active=not coupon.is_active)
    return await coupon_service.update_coupon(coupon_id, update_data)