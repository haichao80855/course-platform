"""支付相关数据模型"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text, ForeignKey, 
    Numeric, CheckConstraint, JSON
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Payment(Base):
    """支付记录模型
    
    存储支付的详细信息和状态
    """
    __tablename__ = "payments"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('status IN (\'pending\', \'processing\', \'completed\', \'failed\', \'cancelled\', \'refunded\')', name='check_payment_status'),
        CheckConstraint('amount >= 0', name='check_payment_amount'),
        CheckConstraint('refund_amount >= 0', name='check_refund_amount'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, comment="订单ID")
    
    # 支付基本信息
    payment_method = Column(String(50), nullable=False, comment="支付方式")
    payment_provider = Column(String(50), nullable=False, comment="支付提供商")
    external_payment_id = Column(String(255), nullable=True, comment="外部支付ID")
    
    # 金额信息
    amount = Column(Numeric(10, 2), nullable=False, comment="支付金额")
    currency = Column(String(3), default="USD", nullable=False, comment="货币类型")
    
    # 状态信息
    status = Column(String(20), default="pending", nullable=False, comment="支付状态")
    payment_url = Column(String(500), nullable=True, comment="支付链接")
    
    # 退款信息
    refund_amount = Column(Numeric(10, 2), default=0.00, nullable=False, comment="退款金额")
    refund_reason = Column(Text, nullable=True, comment="退款原因")
    
    # 支付网关响应数据
    gateway_response = Column(JSON, nullable=True, comment="支付网关响应数据")
    
    # 时间信息
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")
    failed_at = Column(DateTime(timezone=True), nullable=True, comment="失败时间")
    refunded_at = Column(DateTime(timezone=True), nullable=True, comment="退款时间")
    
    # 错误信息
    error_code = Column(String(50), nullable=True, comment="错误代码")
    error_message = Column(Text, nullable=True, comment="错误信息")
    
    # 关联关系
    order = relationship("Order", back_populates="payments")
    
    def __repr__(self) -> str:
        return f"<Payment(id={self.id}, order_id={self.order_id}, status='{self.status}', amount={self.amount})>"
    
    @property
    def is_pending(self) -> bool:
        """检查支付是否为待处理状态"""
        return self.status == "pending"
    
    @property
    def is_processing(self) -> bool:
        """检查支付是否正在处理"""
        return self.status == "processing"
    
    @property
    def is_completed(self) -> bool:
        """检查支付是否已完成"""
        return self.status == "completed"
    
    @property
    def is_failed(self) -> bool:
        """检查支付是否失败"""
        return self.status == "failed"
    
    @property
    def is_cancelled(self) -> bool:
        """检查支付是否已取消"""
        return self.status == "cancelled"
    
    @property
    def is_refunded(self) -> bool:
        """检查支付是否已退款"""
        return self.status == "refunded"
    
    @property
    def is_successful(self) -> bool:
        """检查支付是否成功（已完成且未退款）"""
        return self.status == "completed" and self.refund_amount == 0
    
    @property
    def remaining_amount(self) -> Decimal:
        """获取剩余金额（扣除退款后）"""
        return self.amount - self.refund_amount
    
    def can_be_refunded(self) -> bool:
        """检查支付是否可以退款"""
        return self.status == "completed" and self.refund_amount < self.amount
    
    def update_status(self, new_status: str, error_code: str = None, error_message: str = None) -> None:
        """更新支付状态"""
        self.status = new_status
        
        if new_status == "completed":
            self.completed_at = func.now()
            self.error_code = None
            self.error_message = None
        elif new_status == "failed":
            self.failed_at = func.now()
            self.error_code = error_code
            self.error_message = error_message
        elif new_status == "refunded":
            self.refunded_at = func.now()
    
    def add_refund(self, refund_amount: Decimal, reason: str = None) -> None:
        """添加退款"""
        if refund_amount <= 0:
            raise ValueError("退款金额必须大于0")
        
        if self.refund_amount + refund_amount > self.amount:
            raise ValueError("退款金额不能超过支付金额")
        
        self.refund_amount += refund_amount
        self.refund_reason = reason
        
        # 如果全额退款，更新状态
        if self.refund_amount >= self.amount:
            self.update_status("refunded")