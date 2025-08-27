"""订单管理API端点"""

# CHANGED: 修复 get_current_active_user_dependency 调用错误
# 为什么出错: get_current_active_user_dependency 是 FastAPI 依赖函数，不应该被调用
# 为什么这样修复: 依赖函数应该直接赋值给变量，而不是调用后赋值

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import get_current_active_user_dependency
from app.models import User
from app.schemas.order import (
    OrderCreate, OrderResponse, OrderListResponse, OrderSearchRequest,
    OrderStatus, PaymentResponse
)
from app.schemas.common import MessageResponse
from app.services.order import OrderService
from app.services.payment import PaymentService

router = APIRouter()

# 获取当前用户的依赖
get_current_user = get_current_active_user_dependency


@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    order_data: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """创建新订单
    
    根据课程ID和支付方式创建订单，支持优惠券，并自动创建支付记录
    
    Args:
        order_data: 订单创建数据
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderResponse: 创建的订单信息
        
    Raises:
        HTTPException: 创建失败时抛出异常
    """
    order_service = OrderService(db)
    order = await order_service.create_order(current_user.id, order_data)
    
    # 自动创建支付记录
    from app.services.payment import PaymentService
    from app.schemas.order import PaymentCreateRequest
    
    payment_service = PaymentService(db)
    payment_data = PaymentCreateRequest(
        order_id=order.id,
        payment_method=order_data.payment_method.value
    )
    
    try:
        await payment_service.create_payment(payment_data)
    except Exception as e:
        # 如果支付记录创建失败，记录日志但不影响订单创建
        import traceback
        print(f"Warning: Failed to create payment record for order {order.id}: {e}")
        print(f"Traceback: {traceback.format_exc()}")
    
    return order


@router.get("/", response_model=OrderListResponse)
async def get_user_orders(
    status: OrderStatus = Query(None, description="订单状态过滤"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取当前用户的订单列表
    
    支持按状态过滤和分页查询
    
    Args:
        status: 订单状态过滤
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderListResponse: 订单列表响应
    """
    search_params = OrderSearchRequest(
        status=status,
        page=page,
        size=size
    )
    
    order_service = OrderService(db)
    return await order_service.get_user_orders(current_user.id, search_params)


@router.get("/my", response_model=List[OrderResponse])
async def get_my_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取当前用户的所有订单
    
    简化版本的订单列表接口，直接返回订单数组
    
    Args:
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        List[OrderResponse]: 订单列表
    """
    search_params = OrderSearchRequest(
        page=1,
        size=100  # 返回更多订单
    )
    
    order_service = OrderService(db)
    result = await order_service.get_user_orders(current_user.id, search_params)
    return result.orders


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order_by_id(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """根据ID获取订单详情
    
    只能获取当前用户的订单
    
    Args:
        order_id: 订单ID
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderResponse: 订单详情
        
    Raises:
        HTTPException: 订单不存在时抛出404异常
    """
    order_service = OrderService(db)
    return await order_service.get_order_by_id(order_id, current_user.id)


@router.get("/number/{order_number}", response_model=OrderResponse)
async def get_order_by_number(
    order_number: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """根据订单号获取订单详情
    
    只能获取当前用户的订单
    
    Args:
        order_number: 订单号
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderResponse: 订单详情
        
    Raises:
        HTTPException: 订单不存在时抛出404异常
    """
    order_service = OrderService(db)
    return await order_service.get_order_by_number(order_number, current_user.id)


@router.patch("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """取消订单
    
    只能取消当前用户的待支付订单
    
    Args:
        order_id: 订单ID
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderResponse: 更新后的订单信息
        
    Raises:
        HTTPException: 订单不存在或无法取消时抛出异常
    """
    order_service = OrderService(db)
    return await order_service.cancel_order(order_id, current_user.id)


@router.get("/{order_id}/payment", response_model=PaymentResponse)
async def get_order_payment(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取订单的支付信息
    
    Args:
        order_id: 订单ID
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        PaymentResponse: 支付信息
        
    Raises:
        HTTPException: 订单不存在或支付记录不存在时抛出异常
    """
    # 验证订单归属
    order_service = OrderService(db)
    await order_service.get_order_by_id(order_id, current_user.id)
    
    # 获取支付信息
    payment_service = PaymentService(db)
    payment = await payment_service.get_payment_by_order_id(order_id)
    
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该订单暂无支付记录"
        )
    
    return payment


# 管理员专用端点
@router.get("/admin/all", response_model=OrderListResponse)
async def get_all_orders(
    status: OrderStatus = Query(None, description="订单状态过滤"),
    user_id: UUID = Query(None, description="用户ID过滤"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取所有订单列表（管理员专用）
    
    支持按状态和用户过滤，分页查询
    
    Args:
        status: 订单状态过滤
        user_id: 用户ID过滤
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderListResponse: 订单列表响应
        
    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )
    
    from sqlalchemy import and_, desc, select, func
    
    # 构建查询条件
    conditions = []
    if status:
        conditions.append(Order.status == status)
    if user_id:
        conditions.append(Order.user_id == user_id)
    
    # 计算总数
    count_query = select(func.count(Order.id))
    if conditions:
        count_query = count_query.where(and_(*conditions))
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # 查询订单列表
    orders_query = select(Order).order_by(desc(Order.created_at)).offset(
        (page - 1) * size
    ).limit(size)
    if conditions:
        orders_query = orders_query.where(and_(*conditions))
    orders_result = await db.execute(orders_query)
    orders = orders_result.scalars().all()
    
    # 计算总页数
    pages = (total + size - 1) // size
    
    return OrderListResponse(
        orders=[OrderResponse.from_orm(order) for order in orders],
        total=total,
        page=page,
        size=size,
        pages=pages
    )


@router.patch("/admin/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: UUID,
    new_status: OrderStatus,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """更新订单状态（管理员专用）
    
    Args:
        order_id: 订单ID
        new_status: 新状态
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        OrderResponse: 更新后的订单信息
        
    Raises:
        HTTPException: 权限不足或订单不存在时抛出异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )
    
    order_service = OrderService(db)
    return await order_service.update_order_status(order_id, new_status)


@router.post("/admin/cleanup-expired", response_model=MessageResponse)
async def cleanup_expired_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """清理过期订单（管理员专用）
    
    将过期的待支付订单状态更新为已取消
    
    Args:
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        MessageResponse: 清理结果消息
        
    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )
    
    order_service = OrderService(db)
    count = await order_service.cleanup_expired_orders()
    
    return MessageResponse(
        message=f"成功清理 {count} 个过期订单"
    )