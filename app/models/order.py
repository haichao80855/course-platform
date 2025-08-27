"""订单相关数据模型"""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text, ForeignKey, 
    Numeric, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Order(Base):
    """订单模型
    
    存储用户的订单信息，包括订单状态、总金额、支付信息等
    """
    __tablename__ = "orders"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('status IN (\'pending\', \'paid\', \'cancelled\', \'refunded\')', name='check_order_status'),
        CheckConstraint('total_amount >= 0', name='check_total_amount'),
        CheckConstraint('discount_amount >= 0', name='check_discount_amount'),
        CheckConstraint('final_amount >= 0', name='check_final_amount'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    
    # 订单基本信息
    order_number = Column(String(32), unique=True, nullable=False, comment="订单号")
    status = Column(String(20), default="pending", nullable=False, comment="订单状态")
    
    # 金额信息
    total_amount = Column(Numeric(10, 2), nullable=False, comment="订单总金额")
    discount_amount = Column(Numeric(10, 2), default=0.00, nullable=False, comment="优惠金额")
    final_amount = Column(Numeric(10, 2), nullable=False, comment="最终支付金额")
    
    # 支付信息
    payment_method = Column(String(50), nullable=True, comment="支付方式")
    payment_url = Column(Text, nullable=True, comment="支付链接")
    
    # 优惠券信息
    coupon_code = Column(String(50), nullable=True, comment="使用的优惠券代码")
    
    # 时间信息
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    expires_at = Column(DateTime(timezone=True), nullable=True, comment="订单过期时间")
    paid_at = Column(DateTime(timezone=True), nullable=True, comment="支付时间")
    
    # 关联关系
    user = relationship("User", foreign_keys=[user_id])
    order_items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="order", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Order(id={self.id}, order_number='{self.order_number}', status='{self.status}')>"
    
    @property
    def is_pending(self) -> bool:
        """检查订单是否为待支付状态"""
        return self.status == "pending"
    
    @property
    def is_paid(self) -> bool:
        """检查订单是否已支付"""
        return self.status == "paid"
    
    @property
    def is_cancelled(self) -> bool:
        """检查订单是否已取消"""
        return self.status == "cancelled"
    
    @property
    def is_refunded(self) -> bool:
        """检查订单是否已退款"""
        return self.status == "refunded"
    
    @property
    def is_expired(self) -> bool:
        """检查订单是否已过期"""
        if not self.expires_at:
            return False
        return datetime.now(self.expires_at.tzinfo) > self.expires_at
    
    @property
    def item_count(self) -> int:
        """获取订单项数量"""
        return len(self.order_items) if self.order_items else 0
    
    def can_be_cancelled(self) -> bool:
        """检查订单是否可以取消"""
        return self.status == "pending" and not self.is_expired
    
    def can_be_paid(self) -> bool:
        """检查订单是否可以支付"""
        return self.status == "pending" and not self.is_expired
    
    def calculate_final_amount(self) -> Decimal:
        """计算最终支付金额"""
        return max(Decimal('0.00'), self.total_amount - self.discount_amount)
    
    def update_status(self, new_status: str) -> None:
        """更新订单状态"""
        self.status = new_status
        if new_status == "paid":
            self.paid_at = func.now()


class OrderItem(Base):
    """订单项模型
    
    存储订单中的具体商品信息
    """
    __tablename__ = "order_items"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('quantity > 0', name='check_quantity'),
        CheckConstraint('unit_price >= 0', name='check_unit_price'),
        CheckConstraint('total_price >= 0', name='check_total_price'),
        UniqueConstraint('order_id', 'course_id', name='uq_order_course'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, comment="订单ID")
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, comment="课程ID")
    
    # 商品信息
    course_title = Column(String(255), nullable=False, comment="课程标题（快照）")
    quantity = Column(Integer, default=1, nullable=False, comment="数量")
    unit_price = Column(Numeric(10, 2), nullable=False, comment="单价")
    total_price = Column(Numeric(10, 2), nullable=False, comment="总价")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    
    # 关联关系
    order = relationship("Order", back_populates="order_items")
    course = relationship("Course", foreign_keys=[course_id])
    
    def __repr__(self) -> str:
        return f"<OrderItem(id={self.id}, course_title='{self.course_title}', quantity={self.quantity})>"
    
    def calculate_total_price(self) -> Decimal:
        """计算订单项总价"""
        return self.unit_price * self.quantity