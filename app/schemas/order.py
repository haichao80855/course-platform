"""订单相关的Pydantic模式定义"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, Field, field_validator, ConfigDict
from enum import Enum


class OrderStatus(str, Enum):
    """订单状态枚举"""
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class PaymentMethod(str, Enum):
    """支付方式枚举"""
    STRIPE = "stripe"
    PAYPAL = "paypal"
    ALIPAY = "alipay"
    WECHAT = "wechat"


# 订单项相关模式
class OrderItemBase(BaseModel):
    """订单项基础模式"""
    course_id: UUID = Field(..., description="课程ID")
    quantity: int = Field(1, ge=1, description="数量")


class OrderItemCreate(OrderItemBase):
    """创建订单项请求模式"""
    pass


class OrderItemResponse(OrderItemBase):
    """订单项响应模式"""
    id: UUID
    order_id: UUID
    course_title: str = Field(..., description="课程标题")
    unit_price: Decimal = Field(..., ge=0, description="单价")
    total_price: Decimal = Field(..., ge=0, description="总价")
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


# 订单相关模式
class OrderBase(BaseModel):
    """订单基础模式"""
    pass


class OrderCreate(BaseModel):
    """创建订单请求模式"""
    course_id: UUID = Field(..., description="课程ID")
    payment_method: PaymentMethod = Field(..., description="支付方式")
    coupon_code: Optional[str] = Field(None, max_length=50, description="优惠券代码")
    
    @field_validator('coupon_code')
    @classmethod
    def validate_coupon_code(cls, v):
        if v is not None:
            v = v.strip().upper()
            if not v:
                return None
        return v


class OrderResponse(OrderBase):
    """订单响应模式"""
    id: UUID
    user_id: UUID
    order_number: str = Field(..., description="订单号")
    status: OrderStatus = Field(..., description="订单状态")
    total_amount: Decimal = Field(..., ge=0, description="订单总金额")
    discount_amount: Decimal = Field(..., ge=0, description="优惠金额")
    final_amount: Decimal = Field(..., ge=0, description="最终支付金额")
    payment_method: Optional[str] = Field(None, description="支付方式")
    payment_url: Optional[str] = Field(None, description="支付链接")
    coupon_code: Optional[str] = Field(None, description="使用的优惠券代码")
    created_at: datetime
    updated_at: datetime
    expires_at: Optional[datetime] = Field(None, description="订单过期时间")
    paid_at: Optional[datetime] = Field(None, description="支付时间")
    order_items: List[OrderItemResponse] = Field(default_factory=list, description="订单项列表")
    
    model_config = ConfigDict(from_attributes=True)


class OrderListResponse(BaseModel):
    """订单列表响应模式"""
    orders: List[OrderResponse]
    total: int = Field(..., ge=0, description="总数量")
    page: int = Field(..., ge=1, description="当前页码")
    size: int = Field(..., ge=1, le=100, description="每页大小")
    pages: int = Field(..., ge=0, description="总页数")


class OrderSearchRequest(BaseModel):
    """订单搜索请求模式"""
    status: Optional[OrderStatus] = Field(None, description="订单状态")
    start_date: Optional[datetime] = Field(None, description="开始日期")
    end_date: Optional[datetime] = Field(None, description="结束日期")
    page: int = Field(1, ge=1, description="页码")
    size: int = Field(10, ge=1, le=100, description="每页大小")
    
    @field_validator('end_date')
    @classmethod
    def validate_date_range(cls, v, info):
        if v is not None and info.data.get('start_date') is not None:
            if v <= info.data['start_date']:
                raise ValueError('结束日期必须晚于开始日期')
        return v


# 支付相关模式
class PaymentStatus(str, Enum):
    """支付状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class PaymentResponse(BaseModel):
    """支付响应模式"""
    id: UUID
    order_id: UUID
    payment_method: str = Field(..., description="支付方式")
    payment_provider: str = Field(..., description="支付提供商")
    external_payment_id: Optional[str] = Field(None, description="外部支付ID")
    amount: Decimal = Field(..., ge=0, description="支付金额")
    currency: str = Field(..., description="货币类型")
    status: PaymentStatus = Field(..., description="支付状态")
    payment_url: Optional[str] = Field(None, description="支付链接")
    refund_amount: Decimal = Field(..., ge=0, description="退款金额")
    refund_reason: Optional[str] = Field(None, description="退款原因")
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    failed_at: Optional[datetime] = Field(None, description="失败时间")
    refunded_at: Optional[datetime] = Field(None, description="退款时间")
    error_code: Optional[str] = Field(None, description="错误代码")
    error_message: Optional[str] = Field(None, description="错误信息")
    
    model_config = ConfigDict(from_attributes=True)


class PaymentCreateRequest(BaseModel):
    """创建支付请求模式"""
    order_id: UUID = Field(..., description="订单ID")
    payment_method: PaymentMethod = Field(..., description="支付方式")
    return_url: Optional[str] = Field(None, description="支付成功返回URL")
    cancel_url: Optional[str] = Field(None, description="支付取消返回URL")


class PaymentCallbackRequest(BaseModel):
    """支付回调请求模式"""
    payment_id: str = Field(..., description="支付ID")
    status: str = Field(..., description="支付状态")
    external_payment_id: Optional[str] = Field(None, description="外部支付ID")
    amount: Optional[Decimal] = Field(None, description="支付金额")
    currency: Optional[str] = Field(None, description="货币类型")
    signature: Optional[str] = Field(None, description="签名")
    raw_data: Optional[dict] = Field(None, description="原始回调数据")


# 优惠券相关模式
class DiscountType(str, Enum):
    """折扣类型枚举"""
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"


class CouponBase(BaseModel):
    """优惠券基础模式"""
    code: str = Field(..., max_length=50, description="优惠券代码")
    name: str = Field(..., max_length=255, description="优惠券名称")
    description: Optional[str] = Field(None, description="优惠券描述")
    discount_type: DiscountType = Field(..., description="折扣类型")
    discount_value: Decimal = Field(..., gt=0, description="折扣值")
    min_order_amount: Decimal = Field(0, ge=0, description="最小订单金额")
    max_discount_amount: Optional[Decimal] = Field(None, ge=0, description="最大折扣金额")
    usage_limit: Optional[int] = Field(None, ge=0, description="使用次数限制")
    valid_from: Optional[datetime] = Field(None, description="有效期开始时间")
    valid_until: Optional[datetime] = Field(None, description="有效期结束时间")
    is_active: bool = Field(True, description="是否激活")
    
    @field_validator('code')
    @classmethod
    def validate_code(cls, v):
        return v.strip().upper()
    
    @field_validator('valid_until')
    @classmethod
    def validate_date_range(cls, v, info):
        if v is not None and info.data.get('valid_from') is not None:
            if v <= info.data['valid_from']:
                raise ValueError('有效期结束时间必须晚于开始时间')
        return v


class CouponCreate(CouponBase):
    """创建优惠券请求模式"""
    pass


class CouponUpdate(BaseModel):
    """更新优惠券请求模式"""
    name: Optional[str] = Field(None, max_length=255, description="优惠券名称")
    description: Optional[str] = Field(None, description="优惠券描述")
    discount_value: Optional[Decimal] = Field(None, gt=0, description="折扣值")
    min_order_amount: Optional[Decimal] = Field(None, ge=0, description="最小订单金额")
    max_discount_amount: Optional[Decimal] = Field(None, ge=0, description="最大折扣金额")
    usage_limit: Optional[int] = Field(None, ge=0, description="使用次数限制")
    valid_from: Optional[datetime] = Field(None, description="有效期开始时间")
    valid_until: Optional[datetime] = Field(None, description="有效期结束时间")
    is_active: Optional[bool] = Field(None, description="是否激活")


class CouponResponse(CouponBase):
    """优惠券响应模式"""
    id: UUID
    created_by: Optional[UUID] = Field(None, description="创建者ID")
    used_count: int = Field(..., ge=0, description="已使用次数")
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class CouponValidateRequest(BaseModel):
    """验证优惠券请求模式"""
    code: str = Field(..., max_length=50, description="优惠券代码")
    order_amount: Decimal = Field(..., ge=0, description="订单金额")
    
    @field_validator('code')
    @classmethod
    def validate_code(cls, v):
        return v.strip().upper()


class CouponValidateResponse(BaseModel):
    """验证优惠券响应模式"""
    is_valid: bool = Field(..., description="是否有效")
    coupon: Optional[CouponResponse] = Field(None, description="优惠券信息")
    discount_amount: Decimal = Field(0, ge=0, description="折扣金额")
    message: Optional[str] = Field(None, description="验证消息")


class CouponUsageResponse(BaseModel):
    """优惠券使用记录响应模式"""
    id: UUID
    coupon_id: UUID
    user_id: UUID
    order_id: UUID
    discount_amount: Decimal = Field(..., ge=0, description="实际折扣金额")
    used_at: datetime
    
    model_config = ConfigDict(from_attributes=True)