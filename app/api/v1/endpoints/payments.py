"""支付管理API端点"""

# CHANGED: 修复 get_current_active_user_dependency 调用错误
# 为什么出错: get_current_active_user_dependency 是 FastAPI 依赖函数，不应该被调用
# 为什么这样修复: 依赖函数应该直接赋值给变量，而不是调用后赋值

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import get_current_active_user_dependency
from app.models import User
from app.schemas.order import (
    PaymentCreateRequest, PaymentResponse, PaymentCallbackRequest,
    PaymentStatus
)
from app.schemas.common import MessageResponse
from app.services.payment import PaymentService
from app.services.order import OrderService

router = APIRouter()

# 获取当前用户的依赖
get_current_user = get_current_active_user_dependency


@router.post("/", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment(
    payment_data: PaymentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """创建支付

    为指定订单创建支付记录和支付链接

    Args:
        payment_data: 支付创建数据
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        PaymentResponse: 创建的支付信息

    Raises:
        HTTPException: 创建失败时抛出异常
    """
    # 验证订单归属
    order_service = OrderService(db)
    order = order_service.get_order_by_id(payment_data.order_id, current_user.id)

    payment_service = PaymentService(db)
    return await payment_service.create_payment(payment_data)


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取支付详情

    Args:
        payment_id: 支付ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        PaymentResponse: 支付详情

    Raises:
        HTTPException: 支付不存在或无权访问时抛出异常
    """
    payment_service = PaymentService(db)
    payment = await payment_service.get_payment_by_id(payment_id)

    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="支付记录不存在"
        )

    # 验证支付归属（通过订单验证）
    order_service = OrderService(db)
    order_service.get_order_by_id(payment.order_id, current_user.id)

    return payment


@router.get("/order/{order_id}", response_model=PaymentResponse)
async def get_payment_by_order(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """根据订单ID获取支付记录

    Args:
        order_id: 订单ID
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        PaymentResponse: 支付详情

    Raises:
        HTTPException: 支付不存在或无权访问时抛出异常
    """
    # 验证订单归属
    order_service = OrderService(db)
    await order_service.get_order_by_id(order_id, current_user.id)

    payment_service = PaymentService(db)
    payment = await payment_service.get_payment_by_order_id(order_id)

    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该订单暂无支付记录"
        )

    return payment


@router.post("/callback", response_model=PaymentResponse)
async def payment_callback(
    callback_data: PaymentCallbackRequest,
    db: AsyncSession = Depends(get_db)
):
    """支付回调处理

    处理支付网关的回调通知

    Args:
        callback_data: 回调数据
        db: 数据库会话

    Returns:
        PaymentResponse: 更新后的支付信息

    Raises:
        HTTPException: 回调处理失败时抛出异常
    """
    payment_service = PaymentService(db)
    return await payment_service.handle_payment_callback(callback_data)


@router.patch("/{payment_id}/status", response_model=PaymentResponse)
async def update_payment_status(
    payment_id: UUID,
    new_status: PaymentStatus,
    error_message: Optional[str] = Query(None, description="错误信息"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """更新支付状态（管理员专用）

    Args:
        payment_id: 支付ID
        new_status: 新状态
        error_message: 错误信息
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        PaymentResponse: 更新后的支付信息

    Raises:
        HTTPException: 权限不足或支付不存在时抛出异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    payment_service = PaymentService(db)
    return await payment_service.update_payment_status(
        payment_id,
        new_status,
        error_message=error_message
    )


@router.post("/{payment_id}/refund", response_model=PaymentResponse)
async def refund_payment(
    payment_id: UUID,
    refund_amount: Optional[float] = Query(None, description="退款金额，不填表示全额退款"),
    reason: Optional[str] = Query(None, description="退款原因"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """申请退款

    用户可以申请退款，管理员可以直接处理退款

    Args:
        payment_id: 支付ID
        refund_amount: 退款金额
        reason: 退款原因
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        PaymentResponse: 退款后的支付信息

    Raises:
        HTTPException: 退款失败时抛出异常
    """
    payment_service = PaymentService(db)
    payment = await payment_service.get_payment_by_id(payment_id)

    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="支付记录不存在"
        )

    # 验证权限：管理员可以处理任何退款，用户只能处理自己的订单
    if not current_user.is_admin:
        order_service = OrderService(db)
        await order_service.get_order_by_id(payment.order_id, current_user.id)

    return await payment_service.refund_payment(
        payment_id,
        refund_amount,
        reason
    )


# 管理员专用端点
@router.get("/admin/all", response_model=list[PaymentResponse])
async def get_all_payments(
    status: Optional[PaymentStatus] = Query(None, description="支付状态过滤"),
    payment_method: Optional[str] = Query(None, description="支付方式过滤"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页大小"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取所有支付记录（管理员专用）

    支持按状态和支付方式过滤，分页查询

    Args:
        status: 支付状态过滤
        payment_method: 支付方式过滤
        page: 页码
        size: 每页大小
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        list[PaymentResponse]: 支付记录列表

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    from app.models.payment import Payment
    from sqlalchemy import desc, select

    query = select(Payment)

    # 应用过滤条件
    if status:
        query = query.filter(Payment.status == status)

    if payment_method:
        query = query.filter(Payment.payment_method == payment_method)

    # 应用分页和排序
    query = query.order_by(desc(Payment.created_at)).offset(
        (page - 1) * size
    ).limit(size)
    
    result = await db.execute(query)
    payments = result.scalars().all()

    return [PaymentResponse.model_validate(payment) for payment in payments]


@router.get("/admin/statistics", response_model=dict)
async def get_payment_statistics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取支付统计信息（管理员专用）

    Args:
        current_user: 当前登录用户
        db: 数据库会话

    Returns:
        dict: 支付统计数据

    Raises:
        HTTPException: 权限不足时抛出403异常
    """
    # 检查管理员权限
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足"
        )

    from app.models.payment import Payment
    from sqlalchemy import func, and_, select
    from datetime import datetime, timedelta

    # 总支付统计
    total_payments_result = await db.execute(select(func.count(Payment.id)))
    total_payments = total_payments_result.scalar()
    
    total_amount_result = await db.execute(
        select(func.sum(Payment.amount)).filter(Payment.status == "completed")
    )
    total_amount = total_amount_result.scalar() or 0

    # 今日统计
    today = datetime.utcnow().date()
    today_payments_result = await db.execute(
        select(func.count(Payment.id)).filter(func.date(Payment.created_at) == today)
    )
    today_payments = today_payments_result.scalar()

    today_amount_result = await db.execute(
        select(func.sum(Payment.amount)).filter(
            and_(
                func.date(Payment.created_at) == today,
                Payment.status == "completed"
            )
        )
    )
    today_amount = today_amount_result.scalar() or 0

    # 按状态统计
    status_stats_result = await db.execute(
        select(
            Payment.status,
            func.count(Payment.id).label('count'),
            func.sum(Payment.amount).label('amount')
        ).group_by(Payment.status)
    )
    status_stats = status_stats_result.all()

    # 按支付方式统计
    method_stats_result = await db.execute(
        select(
            Payment.payment_method,
            func.count(Payment.id).label('count'),
            func.sum(Payment.amount).label('amount')
        ).filter(Payment.status == "completed").group_by(Payment.payment_method)
    )
    method_stats = method_stats_result.all()

    return {
        "total": {
            "payments": total_payments,
            "amount": float(total_amount)
        },
        "today": {
            "payments": today_payments,
            "amount": float(today_amount)
        },
        "by_status": [
            {
                "status": stat.status,
                "count": stat.count,
                "amount": float(stat.amount or 0)
            }
            for stat in status_stats
        ],
        "by_method": [
            {
                "method": stat.payment_method,
                "count": stat.count,
                "amount": float(stat.amount or 0)
            }
            for stat in method_stats
        ]
    }


@router.post("/stripe/webhook", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """处理Stripe webhook事件

    接收并处理来自Stripe的webhook通知

    Args:
        request: FastAPI请求对象
        db: 数据库会话

    Returns:
        dict: 处理结果

    Raises:
        HTTPException: webhook处理失败时抛出异常
    """
    try:
        # 获取请求体和签名
        payload = await request.body()
        sig_header = request.headers.get('stripe-signature')

        if not sig_header:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing stripe-signature header"
            )

        payment_service = PaymentService(db)
        result = await payment_service.handle_stripe_webhook(payload, sig_header)

        return {"status": "success", "processed": True}

    except ValueError as e:
        # 签名验证失败
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid signature: {str(e)}"
        )
    except Exception as e:
        # 其他处理错误
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Webhook processing failed: {str(e)}"
        )