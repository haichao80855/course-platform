"""优惠券服务模块"""

from typing import Optional, List
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, or_, select, func
from fastapi import HTTPException, status

from app.models.coupon import Coupon, CouponUsage
from app.models.order import Order
from app.schemas.order import (
    CouponCreate, CouponUpdate, CouponResponse, CouponValidateRequest,
    CouponValidateResponse, CouponUsageResponse, DiscountType
)


class CouponService:
    """优惠券服务类
    
    处理优惠券相关的业务逻辑，包括创建、验证、使用和统计等
    """
    
    def __init__(self, db: AsyncSession):
        """初始化优惠券服务
        
        Args:
            db: 异步数据库会话
        """
        self.db = db
    
    async def create_coupon(self, coupon_data: CouponCreate) -> CouponResponse:
        """创建优惠券
        
        Args:
            coupon_data: 优惠券创建数据
            
        Returns:
            CouponResponse: 创建的优惠券信息
            
        Raises:
            HTTPException: 优惠券代码已存在时抛出异常
        """
        # 检查优惠券代码是否已存在
        stmt = select(Coupon).where(Coupon.code == coupon_data.code)
        result = await self.db.execute(stmt)
        existing_coupon = result.scalar_one_or_none()
        
        if existing_coupon:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="优惠券代码已存在"
            )
        
        # 创建优惠券
        coupon = Coupon(
            code=coupon_data.code,
            name=coupon_data.name,
            description=coupon_data.description,
            discount_type=coupon_data.discount_type,
            discount_value=coupon_data.discount_value,
            min_order_amount=coupon_data.min_order_amount,
            max_discount_amount=coupon_data.max_discount_amount,
            usage_limit=coupon_data.usage_limit,
            valid_from=coupon_data.valid_from,
            valid_until=coupon_data.valid_until,
            is_active=coupon_data.is_active
        )
        
        self.db.add(coupon)
        await self.db.commit()
        await self.db.refresh(coupon)
        
        return CouponResponse.model_validate(coupon)
    
    async def get_coupon_by_id(self, coupon_id: UUID) -> Optional[CouponResponse]:
        """根据ID获取优惠券
        
        Args:
            coupon_id: 优惠券ID
            
        Returns:
            CouponResponse: 优惠券信息，不存在时返回None
        """
        stmt = select(Coupon).where(Coupon.id == coupon_id)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        if not coupon:
            return None
        
        return CouponResponse.model_validate(coupon)
    
    async def get_coupon_by_code(self, code: str) -> Optional[CouponResponse]:
        """根据代码获取优惠券
        
        Args:
            code: 优惠券代码
            
        Returns:
            CouponResponse: 优惠券信息，不存在时返回None
        """
        stmt = select(Coupon).where(Coupon.code == code)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        if not coupon:
            return None
        
        return CouponResponse.model_validate(coupon)
    
    async def update_coupon(
        self, 
        coupon_id: UUID, 
        coupon_data: CouponUpdate
    ) -> CouponResponse:
        """更新优惠券
        
        Args:
            coupon_id: 优惠券ID
            coupon_data: 更新数据
            
        Returns:
            CouponResponse: 更新后的优惠券信息
            
        Raises:
            HTTPException: 优惠券不存在时抛出异常
        """
        stmt = select(Coupon).where(Coupon.id == coupon_id)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        if not coupon:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="优惠券不存在"
            )
        
        # 更新字段
        update_data = coupon_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(coupon, field, value)
        
        await self.db.commit()
        await self.db.refresh(coupon)
        
        return CouponResponse.model_validate(coupon)
    
    async def delete_coupon(self, coupon_id: UUID) -> bool:
        """删除优惠券
        
        Args:
            coupon_id: 优惠券ID
            
        Returns:
            bool: 删除成功返回True
            
        Raises:
            HTTPException: 优惠券不存在或已被使用时抛出异常
        """
        stmt = select(Coupon).where(Coupon.id == coupon_id)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        if not coupon:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="优惠券不存在"
            )
        
        # 检查是否已被使用
        usage_stmt = select(func.count(CouponUsage.id)).where(
            CouponUsage.coupon_id == coupon_id
        )
        usage_result = await self.db.execute(usage_stmt)
        usage_count = usage_result.scalar()
        
        if usage_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="优惠券已被使用，无法删除"
            )
        
        await self.db.delete(coupon)
        await self.db.commit()
        
        return True
    
    async def validate_coupon(
        self, 
        validate_data: CouponValidateRequest,
        user_id: Optional[UUID] = None
    ) -> CouponValidateResponse:
        """验证优惠券
        
        Args:
            validate_data: 验证请求数据
            user_id: 用户ID（可选）
            
        Returns:
            CouponValidateResponse: 验证结果
        """
        stmt = select(Coupon).where(Coupon.code == validate_data.code)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        
        # 基础验证
        if not coupon:
            return CouponValidateResponse(
                is_valid=False,
                discount_amount=0,
                message="优惠券不存在"
            )
        
        if not coupon.is_active:
            return CouponValidateResponse(
                is_valid=False,
                discount_amount=0,
                message="优惠券已停用"
            )
        
        # 时间验证
        now = datetime.utcnow()
        if coupon.valid_from and now < coupon.valid_from:
            return CouponValidateResponse(
                is_valid=False,
                discount_amount=0,
                message="优惠券尚未生效"
            )
        
        if coupon.valid_until and now > coupon.valid_until:
            return CouponValidateResponse(
                is_valid=False,
                discount_amount=0,
                message="优惠券已过期"
            )
        
        # 使用次数验证
        if coupon.usage_limit is not None:
            usage_stmt = select(func.count(CouponUsage.id)).where(
                CouponUsage.coupon_id == coupon.id
            )
            usage_result = await self.db.execute(usage_stmt)
            total_usage = usage_result.scalar()
            
            if total_usage >= coupon.usage_limit:
                return CouponValidateResponse(
                    is_valid=False,
                    discount_amount=0,
                    message="优惠券使用次数已达上限"
                )
        
        # 用户使用次数验证
        # 假设每个用户对同一优惠券只能使用1次（可以根据需求调整）
        if user_id:
            user_usage_stmt = select(func.count(CouponUsage.id)).where(
                and_(
                    CouponUsage.coupon_id == coupon.id,
                    CouponUsage.user_id == user_id
                )
            )
            user_usage_result = await self.db.execute(user_usage_stmt)
            user_usage_count = user_usage_result.scalar()
            
            # 假设每个用户对同一优惠券只能使用1次
            if user_usage_count >= 1:
                return CouponValidateResponse(
                    is_valid=False,
                    discount_amount=0,
                    message="用户使用次数已达上限"
                )
        
        # 最小订单金额验证
        if (coupon.min_order_amount is not None and 
            validate_data.order_amount < coupon.min_order_amount):
            return CouponValidateResponse(
                is_valid=False,
                discount_amount=0,
                message=f"订单金额需满足最低 {coupon.min_order_amount} 元"
            )
        
        # 计算折扣金额
        discount_amount = self._calculate_discount(
            coupon, 
            validate_data.order_amount
        )
        
        return CouponValidateResponse(
            is_valid=True,
            coupon=CouponResponse.model_validate(coupon),
            discount_amount=discount_amount,
            message="优惠券验证成功"
        )
    
    async def use_coupon(
        self, 
        coupon_code: str, 
        user_id: UUID, 
        order_id: UUID,
        order_amount: float
    ) -> float:
        """使用优惠券
        
        Args:
            coupon_code: 优惠券代码
            user_id: 用户ID
            order_id: 订单ID
            order_amount: 订单金额
            
        Returns:
            float: 折扣金额
            
        Raises:
            HTTPException: 优惠券无效时抛出异常
        """
        # 验证优惠券
        validate_result = await self.validate_coupon(
            CouponValidateRequest(
                code=coupon_code,
                order_amount=order_amount
            ),
            user_id=user_id
        )
        
        if not validate_result.is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=validate_result.message
            )
        
        # 创建使用记录
        usage = CouponUsage(
            coupon_id=validate_result.coupon.id,
            user_id=user_id,
            order_id=order_id,
            discount_amount=validate_result.discount_amount
        )
        
        self.db.add(usage)
        
        # 更新优惠券使用次数
        stmt = select(Coupon).where(Coupon.id == validate_result.coupon.id)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one()
        coupon.used_count += 1
        
        await self.db.commit()
        
        return validate_result.discount_amount
    
    async def get_user_coupons(
        self, 
        user_id: UUID, 
        only_available: bool = True
    ) -> List[CouponResponse]:
        """获取用户可用的优惠券
        
        Args:
            user_id: 用户ID
            only_available: 是否只返回可用的优惠券
            
        Returns:
            List[CouponResponse]: 优惠券列表
        """
        stmt = select(Coupon)
        
        if only_available:
            now = datetime.utcnow()
            stmt = stmt.where(
                and_(
                    Coupon.is_active == True,
                    or_(
                        Coupon.valid_from.is_(None),
                        Coupon.valid_from <= now
                    ),
                    or_(
                        Coupon.valid_until.is_(None),
                        Coupon.valid_until >= now
                    )
                )
            )
            
            result = await self.db.execute(stmt)
            coupons = result.scalars().all()
            
            # 过滤已达使用上限的优惠券
            available_coupons = []
            for coupon in coupons:
                # 检查总使用次数
                if (coupon.usage_limit is not None and 
                    coupon.used_count >= coupon.usage_limit):
                    continue
                
                # 检查用户使用次数 - 暂时跳过，因为模型中没有user_usage_limit字段
                # 如果需要限制用户使用次数，可以在这里添加相关逻辑
                
                available_coupons.append(coupon)
            
            return [CouponResponse.model_validate(coupon) for coupon in available_coupons]
        
        result = await self.db.execute(stmt)
        coupons = result.scalars().all()
        return [CouponResponse.model_validate(coupon) for coupon in coupons]
    
    async def get_coupon_usage_history(
        self, 
        coupon_id: UUID,
        page: int = 1,
        size: int = 10
    ) -> List[CouponUsageResponse]:
        """获取优惠券使用历史
        
        Args:
            coupon_id: 优惠券ID
            page: 页码
            size: 每页大小
            
        Returns:
            List[CouponUsageResponse]: 使用历史列表
        """
        stmt = select(CouponUsage).where(
            CouponUsage.coupon_id == coupon_id
        ).order_by(
            CouponUsage.used_at.desc()
        ).offset((page - 1) * size).limit(size)
        
        result = await self.db.execute(stmt)
        usages = result.scalars().all()
        
        return [CouponUsageResponse.model_validate(usage) for usage in usages]
    
    async def get_user_usage_history(
        self, 
        user_id: UUID,
        page: int = 1,
        size: int = 10
    ) -> List[CouponUsageResponse]:
        """获取用户优惠券使用历史
        
        Args:
            user_id: 用户ID
            page: 页码
            size: 每页大小
            
        Returns:
            List[CouponUsageResponse]: 使用历史列表
        """
        stmt = select(CouponUsage).where(
            CouponUsage.user_id == user_id
        ).order_by(
            CouponUsage.used_at.desc()
        ).offset((page - 1) * size).limit(size)
        
        result = await self.db.execute(stmt)
        usages = result.scalars().all()
        
        return [CouponUsageResponse.model_validate(usage) for usage in usages]
    
    def _calculate_discount(self, coupon: Coupon, order_amount: float) -> float:
        """计算折扣金额
        
        Args:
            coupon: 优惠券对象
            order_amount: 订单金额
            
        Returns:
            float: 折扣金额
        """
        if coupon.discount_type == "fixed_amount":
            # 固定金额折扣
            discount = min(coupon.discount_value, order_amount)
        else:
            # 百分比折扣
            discount = order_amount * (coupon.discount_value / 100)
        
        # 应用最大折扣限制
        if coupon.max_discount_amount is not None:
            discount = min(discount, coupon.max_discount_amount)
        
        return round(discount, 2)
    
    async def get_coupon_statistics(self, coupon_id: UUID) -> dict:
        """获取优惠券统计信息
        
        Args:
            coupon_id: 优惠券ID
            
        Returns:
            dict: 统计信息
        """
        stmt = select(Coupon).where(Coupon.id == coupon_id)
        result = await self.db.execute(stmt)
        coupon = result.scalar_one_or_none()
        if not coupon:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="优惠券不存在"
            )
        
        # 使用统计
        usage_stmt = select(
            func.count(CouponUsage.id).label('total_usage'),
            func.sum(CouponUsage.discount_amount).label('total_discount'),
            func.count(func.distinct(CouponUsage.user_id)).label('unique_users')
        ).where(CouponUsage.coupon_id == coupon_id)
        
        usage_result = await self.db.execute(usage_stmt)
        usage_stats = usage_result.first()
        
        return {
            "coupon_info": {
                "code": coupon.code,
                "name": coupon.name,
                "discount_type": coupon.discount_type,
                "discount_value": coupon.discount_value,
                "usage_limit": coupon.usage_limit,
                "used_count": coupon.used_count
            },
            "usage_stats": {
                "total_usage": usage_stats.total_usage or 0,
                "total_discount": float(usage_stats.total_discount or 0),
                "unique_users": usage_stats.unique_users or 0,
                "remaining_usage": (
                    coupon.usage_limit - coupon.used_count 
                    if coupon.usage_limit else None
                )
            }
        }