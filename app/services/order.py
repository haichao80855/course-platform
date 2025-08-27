"""订单服务层

处理订单相关的业务逻辑
"""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, or_, desc, select
from fastapi import HTTPException, status

from app.models import Order, OrderItem, Course, User, Coupon, CouponUsage
from app.schemas.order import (
    OrderCreate, OrderResponse, OrderSearchRequest, OrderListResponse,
    OrderStatus, PaymentMethod
)
from app.core.database import get_db
import uuid
import secrets
import string


class OrderService:
    """订单服务类"""

    def __init__(self, db: AsyncSession):
        self.db = db

    def generate_order_number(self) -> str:
        """生成唯一的订单号"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        random_suffix = ''.join(secrets.choice(string.digits) for _ in range(6))
        return f"ORD{timestamp}{random_suffix}"

    def calculate_order_expires_at(self) -> datetime:
        """计算订单过期时间（默认30分钟）"""
        return datetime.now() + timedelta(minutes=30)

    async def validate_course_availability(self, course_id: UUID, user_id: UUID) -> Course:
        """验证课程是否可购买

        Args:
            course_id: 课程ID
            user_id: 用户ID

        Returns:
            Course: 课程对象

        Raises:
            HTTPException: 课程不存在、不可购买或用户已购买
        """
        # 检查课程是否存在
        result = await self.db.execute(select(Course).where(Course.id == course_id))
        course = result.scalar_one_or_none()
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        # 检查课程是否已发布
        if not course.is_published:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="课程尚未发布，无法购买"
            )

        # 检查用户是否已经购买过该课程
        from app.models import Enrollment
        result = await self.db.execute(
            select(Enrollment).where(
                and_(
                    Enrollment.user_id == user_id,
                    Enrollment.course_id == course_id
                )
            )
        )
        existing_enrollment = result.scalar_one_or_none()

        if existing_enrollment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="您已经购买过该课程"
            )

        return course

    async def validate_and_apply_coupon(self, coupon_code: str, order_amount: Decimal) -> Tuple[Optional[Coupon], Decimal]:
        """验证并应用优惠券

        Args:
            coupon_code: 优惠券代码
            order_amount: 订单金额

        Returns:
            Tuple[Optional[Coupon], Decimal]: 优惠券对象和折扣金额

        Raises:
            HTTPException: 优惠券无效或不可用
        """
        if not coupon_code:
            return None, Decimal('0.00')

        # 查找优惠券
        result = await self.db.execute(
            select(Coupon).where(Coupon.code == coupon_code.upper())
        )
        coupon = result.scalar_one_or_none()

        if not coupon:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="优惠券不存在"
            )

        # 验证优惠券是否可用
        if not coupon.can_be_used(order_amount):
            if not coupon.is_valid_now:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="优惠券已过期或未激活"
                )
            elif coupon.is_usage_limit_reached:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="优惠券使用次数已达上限"
                )
            elif order_amount < coupon.min_order_amount:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"订单金额不满足优惠券使用条件，最低需要 {coupon.min_order_amount} 元"
                )

        # 计算折扣金额
        discount_amount = coupon.calculate_discount(order_amount)
        return coupon, discount_amount

    async def create_order(self, user_id: UUID, order_data: OrderCreate) -> OrderResponse:
        """创建订单

        Args:
            user_id: 用户ID
            order_data: 订单创建数据

        Returns:
            OrderResponse: 创建的订单信息

        Raises:
            HTTPException: 创建失败时抛出异常
        """
        try:
            # 验证课程可用性
            course = await self.validate_course_availability(order_data.course_id, user_id)

            # 计算订单金额
            total_amount = course.price

            # 验证并应用优惠券
            coupon, discount_amount = await self.validate_and_apply_coupon(
                order_data.coupon_code, total_amount
            )

            # 计算最终金额
            final_amount = max(Decimal('0.00'), total_amount - discount_amount)

            # 生成订单号
            order_number = self.generate_order_number()

            # 创建订单
            order = Order(
                id=uuid.uuid4(),
                user_id=user_id,
                order_number=order_number,
                status=OrderStatus.PENDING,
                total_amount=total_amount,
                discount_amount=discount_amount,
                final_amount=final_amount,
                payment_method=order_data.payment_method,
                coupon_code=coupon.code if coupon else None,
                expires_at=self.calculate_order_expires_at()
            )

            self.db.add(order)
            await self.db.flush()  # 获取订单ID

            # 创建订单项
            order_item = OrderItem(
                id=uuid.uuid4(),
                order_id=order.id,
                course_id=course.id,
                course_title=course.title,
                quantity=1,
                unit_price=course.price,
                total_price=course.price
            )

            self.db.add(order_item)

            # 如果使用了优惠券，增加使用次数
            if coupon:
                coupon.used_count += 1

                # 创建优惠券使用记录
                coupon_usage = CouponUsage(
                    id=uuid.uuid4(),
                    coupon_id=coupon.id,
                    user_id=user_id,
                    order_id=order.id,
                    discount_amount=discount_amount
                )
                self.db.add(coupon_usage)

            await self.db.commit()

            # 重新查询订单以获取关联数据
            from sqlalchemy.orm import selectinload
            query = select(Order).options(selectinload(Order.order_items)).filter(Order.id == order.id)
            result = await self.db.execute(query)
            order_with_items = result.scalar_one()

            return OrderResponse.model_validate(order_with_items)

        except HTTPException:
            await self.db.rollback()  # 修复：在同步方法中使用同步rollback
            raise
        except Exception as e:
            await self.db.rollback()  # 修复：在异步方法中使用异步rollback
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"创建订单失败: {str(e)}"
            )

    async def get_order_by_id(self, order_id: UUID, user_id: UUID = None) -> OrderResponse:
        """根据ID获取订单

        Args:
            order_id: 订单ID
            user_id: 用户ID（如果提供，则只返回该用户的订单）

        Returns:
            OrderResponse: 订单信息

        Raises:
            HTTPException: 订单不存在时抛出异常
        """
        from sqlalchemy import select
        
        query = select(Order).filter(Order.id == order_id)

        if user_id:
            query = query.filter(Order.user_id == user_id)

        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        # 预加载order_items关联
        from sqlalchemy.orm import selectinload
        query = select(Order).options(selectinload(Order.order_items)).filter(Order.id == order_id)
        if user_id:
            query = query.filter(Order.user_id == user_id)
        
        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        return OrderResponse.model_validate(order)

    async def get_order_by_number(self, order_number: str, user_id: UUID = None) -> OrderResponse:
        """根据订单号获取订单

        Args:
            order_number: 订单号
            user_id: 用户ID（如果提供，则只返回该用户的订单）

        Returns:
            OrderResponse: 订单信息

        Raises:
            HTTPException: 订单不存在时抛出异常
        """
        from sqlalchemy import select
        
        query = select(Order).filter(Order.order_number == order_number)

        if user_id:
            query = query.filter(Order.user_id == user_id)

        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        # 预加载order_items关联
        from sqlalchemy.orm import selectinload
        query = select(Order).options(selectinload(Order.order_items)).filter(Order.order_number == order_number)
        if user_id:
            query = query.filter(Order.user_id == user_id)
        
        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        return OrderResponse.model_validate(order)

    async def get_user_orders(self, user_id: UUID, search_params: OrderSearchRequest) -> OrderListResponse:
        """获取用户订单列表

        Args:
            user_id: 用户ID
            search_params: 搜索参数

        Returns:
            OrderListResponse: 订单列表响应
        """
        from sqlalchemy import select, func, desc
        
        query = select(Order).filter(Order.user_id == user_id)

        # 应用过滤条件
        if search_params.status:
            query = query.filter(Order.status == search_params.status)

        if search_params.start_date:
            query = query.filter(Order.created_at >= search_params.start_date)

        if search_params.end_date:
            query = query.filter(Order.created_at <= search_params.end_date)

        # 计算总数
        count_query = select(func.count(Order.id)).filter(Order.user_id == user_id)
        if search_params.status:
            count_query = count_query.filter(Order.status == search_params.status)
        if search_params.start_date:
            count_query = count_query.filter(Order.created_at >= search_params.start_date)
        if search_params.end_date:
            count_query = count_query.filter(Order.created_at <= search_params.end_date)
            
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # 应用分页和排序，预加载order_items关联
        from sqlalchemy.orm import selectinload
        query = query.options(selectinload(Order.order_items)).order_by(desc(Order.created_at)).offset(
            (search_params.page - 1) * search_params.size
        ).limit(search_params.size)
        
        result = await self.db.execute(query)
        orders = result.scalars().all()

        # 计算总页数
        pages = (total + search_params.size - 1) // search_params.size

        return OrderListResponse(
            orders=[OrderResponse.model_validate(order) for order in orders],
            total=total,
            page=search_params.page,
            size=search_params.size,
            pages=pages
        )

    async def cancel_order(self, order_id: UUID, user_id: UUID) -> OrderResponse:
        """取消订单

        Args:
            order_id: 订单ID
            user_id: 用户ID

        Returns:
            OrderResponse: 更新后的订单信息

        Raises:
            HTTPException: 订单不存在或无法取消时抛出异常
        """
        from sqlalchemy import select, delete
        
        # 查询订单
        query = select(Order).filter(
            and_(Order.id == order_id, Order.user_id == user_id)
        )
        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        if not order.can_be_cancelled():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="订单无法取消"
            )

        try:
            # 更新订单状态
            order.update_status(OrderStatus.CANCELLED)

            # 如果使用了优惠券，需要回退使用次数
            if order.coupon_code:
                coupon_query = select(Coupon).filter(
                    Coupon.code == order.coupon_code
                )
                coupon_result = await self.db.execute(coupon_query)
                coupon = coupon_result.scalar_one_or_none()
                if coupon:
                    coupon.used_count = max(0, coupon.used_count - 1)

                # 删除优惠券使用记录
                delete_query = delete(CouponUsage).filter(
                    CouponUsage.order_id == order_id
                )
                await self.db.execute(delete_query)

            await self.db.commit()
            
            # 重新查询订单以获取关联数据
            from sqlalchemy.orm import selectinload
            query = select(Order).options(selectinload(Order.order_items)).filter(Order.id == order.id)
            result = await self.db.execute(query)
            order_with_items = result.scalar_one()

            return OrderResponse.model_validate(order_with_items)

        except Exception as e:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"取消订单失败: {str(e)}"
            )

    async def update_order_status(self, order_id: UUID, new_status: OrderStatus) -> OrderResponse:
        """更新订单状态（内部使用）

        Args:
            order_id: 订单ID
            new_status: 新状态

        Returns:
            OrderResponse: 更新后的订单信息

        Raises:
            HTTPException: 订单不存在时抛出异常
        """
        from sqlalchemy import select
        
        query = select(Order).filter(Order.id == order_id)
        result = await self.db.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在"
            )

        try:
            order.update_status(new_status.value)
            await self.db.commit()
            
            # 重新查询订单以获取关联数据
            from sqlalchemy.orm import selectinload
            query = select(Order).options(selectinload(Order.order_items)).filter(Order.id == order.id)
            result = await self.db.execute(query)
            order_with_items = result.scalar_one()

            return OrderResponse.model_validate(order_with_items)

        except Exception as e:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"更新订单状态失败: {str(e)}"
            )

    async def get_expired_orders(self) -> List[Order]:
        """获取已过期的待支付订单

        Returns:
            List[Order]: 过期订单列表
        """
        from sqlalchemy import select
        
        now = datetime.now()
        query = select(Order).filter(
            and_(
                Order.status == OrderStatus.PENDING,
                Order.expires_at < now
            )
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def cleanup_expired_orders(self) -> int:
        """清理过期订单

        Returns:
            int: 清理的订单数量
        """
        from sqlalchemy import select, delete
        
        expired_orders = await self.get_expired_orders()
        count = 0

        for order in expired_orders:
            try:
                # 取消过期订单
                order.update_status(OrderStatus.CANCELLED)

                # 如果使用了优惠券，回退使用次数
                if order.coupon_code:
                    coupon_query = select(Coupon).filter(
                        Coupon.code == order.coupon_code
                    )
                    coupon_result = await self.db.execute(coupon_query)
                    coupon = coupon_result.scalar_one_or_none()
                    if coupon:
                        coupon.used_count = max(0, coupon.used_count - 1)

                    # 删除优惠券使用记录
                    delete_query = delete(CouponUsage).filter(
                        CouponUsage.order_id == order.id
                    )
                    await self.db.execute(delete_query)

                count += 1

            except Exception as e:
                # 记录错误但继续处理其他订单
                print(f"清理订单 {order.id} 失败: {str(e)}")
                continue

        if count > 0:
            await self.db.commit()

        return count