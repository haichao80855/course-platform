"""优惠券相关数据模型"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text, ForeignKey, 
    Numeric, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Coupon(Base):
    """优惠券模型
    
    存储优惠券的基本信息和使用规则
    """
    __tablename__ = "coupons"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('discount_type IN (\'percentage\', \'fixed_amount\')', name='check_discount_type'),
        CheckConstraint('discount_value > 0', name='check_discount_value'),
        CheckConstraint('min_order_amount >= 0', name='check_min_order_amount'),
        CheckConstraint('max_discount_amount >= 0', name='check_max_discount_amount'),
        CheckConstraint('usage_limit >= 0', name='check_usage_limit'),
        CheckConstraint('used_count >= 0', name='check_used_count'),
        CheckConstraint('used_count <= usage_limit', name='check_used_count_limit'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="创建者ID")
    
    # 优惠券基本信息
    code = Column(String(50), unique=True, nullable=False, comment="优惠券代码")
    name = Column(String(255), nullable=False, comment="优惠券名称")
    description = Column(Text, nullable=True, comment="优惠券描述")
    
    # 折扣信息
    discount_type = Column(String(20), nullable=False, comment="折扣类型：percentage(百分比) 或 fixed_amount(固定金额)")
    discount_value = Column(Numeric(10, 2), nullable=False, comment="折扣值")
    
    # 使用条件
    min_order_amount = Column(Numeric(10, 2), default=0.00, nullable=False, comment="最小订单金额")
    max_discount_amount = Column(Numeric(10, 2), nullable=True, comment="最大折扣金额（仅对百分比折扣有效）")
    
    # 使用限制
    usage_limit = Column(Integer, nullable=True, comment="使用次数限制（NULL表示无限制）")
    used_count = Column(Integer, default=0, nullable=False, comment="已使用次数")
    
    # 时间限制
    valid_from = Column(DateTime(timezone=True), nullable=True, comment="有效期开始时间")
    valid_until = Column(DateTime(timezone=True), nullable=True, comment="有效期结束时间")
    
    # 状态
    is_active = Column(Boolean, default=True, nullable=False, comment="是否激活")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    
    # 关联关系
    creator = relationship("User", foreign_keys=[created_by])
    coupon_usages = relationship("CouponUsage", back_populates="coupon", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Coupon(id={self.id}, code='{self.code}', discount_type='{self.discount_type}', discount_value={self.discount_value})>"
    
    @property
    def is_percentage_discount(self) -> bool:
        """检查是否为百分比折扣"""
        return self.discount_type == "percentage"
    
    @property
    def is_fixed_amount_discount(self) -> bool:
        """检查是否为固定金额折扣"""
        return self.discount_type == "fixed_amount"
    
    @property
    def is_valid_now(self) -> bool:
        """检查优惠券当前是否有效"""
        if not self.is_active:
            return False
        
        now = datetime.now()
        
        # 检查开始时间
        if self.valid_from and now < self.valid_from.replace(tzinfo=None):
            return False
        
        # 检查结束时间
        if self.valid_until and now > self.valid_until.replace(tzinfo=None):
            return False
        
        return True
    
    @property
    def is_usage_limit_reached(self) -> bool:
        """检查使用次数是否已达上限"""
        if self.usage_limit is None:
            return False
        return self.used_count >= self.usage_limit
    
    @property
    def remaining_usage_count(self) -> Optional[int]:
        """获取剩余使用次数"""
        if self.usage_limit is None:
            return None
        return max(0, self.usage_limit - self.used_count)
    
    def can_be_used(self, order_amount: Decimal = None) -> bool:
        """检查优惠券是否可以使用"""
        # 检查基本有效性
        if not self.is_valid_now:
            return False
        
        # 检查使用次数限制
        if self.is_usage_limit_reached:
            return False
        
        # 检查最小订单金额
        if order_amount is not None and order_amount < self.min_order_amount:
            return False
        
        return True
    
    def calculate_discount(self, order_amount: Decimal) -> Decimal:
        """计算折扣金额"""
        if not self.can_be_used(order_amount):
            return Decimal('0.00')
        
        if self.is_percentage_discount:
            # 百分比折扣
            discount = order_amount * (self.discount_value / 100)
            # 应用最大折扣金额限制
            if self.max_discount_amount is not None:
                discount = min(discount, self.max_discount_amount)
        else:
            # 固定金额折扣
            discount = min(self.discount_value, order_amount)
        
        return discount
    
    def use_coupon(self, user_id: uuid.UUID, order_id: uuid.UUID) -> None:
        """使用优惠券"""
        if not self.can_be_used():
            raise ValueError("优惠券不可用")
        
        self.used_count += 1
        
        # 创建使用记录
        usage = CouponUsage(
            coupon_id=self.id,
            user_id=user_id,
            order_id=order_id
        )
        self.coupon_usages.append(usage)


class CouponUsage(Base):
    """优惠券使用记录模型
    
    记录优惠券的使用历史
    """
    __tablename__ = "coupon_usages"
    
    # 添加表级约束
    __table_args__ = (
        UniqueConstraint('coupon_id', 'order_id', name='uq_coupon_order'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    coupon_id = Column(UUID(as_uuid=True), ForeignKey("coupons.id", ondelete="CASCADE"), nullable=False, comment="优惠券ID")
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, comment="订单ID")
    
    # 使用信息
    discount_amount = Column(Numeric(10, 2), nullable=False, comment="实际折扣金额")
    
    # 时间戳
    used_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="使用时间")
    
    # 关联关系
    coupon = relationship("Coupon", back_populates="coupon_usages")
    user = relationship("User", foreign_keys=[user_id])
    order = relationship("Order", foreign_keys=[order_id])
    
    def __repr__(self) -> str:
        return f"<CouponUsage(id={self.id}, coupon_id={self.coupon_id}, user_id={self.user_id}, discount_amount={self.discount_amount})>"