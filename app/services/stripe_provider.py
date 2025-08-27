"""Stripe支付提供商服务"""

import stripe
from typing import Dict, Any, Optional
from decimal import Decimal
from datetime import datetime, timedelta

from app.core.config import settings
from app.core.exceptions import PaymentError
# CHANGED: 修复PaymentStatus导入错误 - PaymentStatus在schemas中定义，不在models中
# 为什么出错：代码试图从app.models.payment导入PaymentStatus，但该枚举实际在app.schemas.order中定义
# 为什么这样修复：将PaymentStatus的导入源改为正确的schemas.order模块，确保导入的一致性
from app.schemas.order import PaymentStatus
from app.models.order import Order


class StripeProvider:
    """Stripe支付提供商"""
    
    def __init__(self):
        """初始化Stripe配置"""
        if not settings.STRIPE_SECRET_KEY:
            raise ValueError("STRIPE_SECRET_KEY is required")
        
        stripe.api_key = settings.STRIPE_SECRET_KEY
        self.currency = settings.STRIPE_CURRENCY
        self.success_url = settings.PAYMENT_SUCCESS_URL
        self.cancel_url = settings.PAYMENT_CANCEL_URL
    
    async def create_payment_intent(
        self,
        order: Order,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """创建支付意图
        
        Args:
            order: 订单对象
            metadata: 额外的元数据
            
        Returns:
            包含支付意图信息的字典
            
        Raises:
            PaymentError: 创建支付意图失败时抛出
        """
        try:
            # 准备元数据
            payment_metadata = {
                "order_id": str(order.id),
                "order_number": order.order_number,
                "user_id": str(order.user_id),
                "platform": "course_platform"
            }
            
            if metadata:
                payment_metadata.update(metadata)
            
            # 创建支付意图
            intent = stripe.PaymentIntent.create(
                amount=int(order.total_amount * 100),  # Stripe使用分为单位
                currency=self.currency,
                metadata=payment_metadata,
                description=f"Course Platform Order #{order.order_number}",
                automatic_payment_methods={
                    "enabled": True
                }
            )
            
            return {
                "payment_intent_id": intent.id,
                "client_secret": intent.client_secret,
                "amount": intent.amount,
                "currency": intent.currency,
                "status": intent.status,
                "metadata": intent.metadata
            }
            
        except stripe.error.StripeError as e:
            raise PaymentError(f"Failed to create payment intent: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error creating payment intent: {str(e)}")
    
    async def create_checkout_session(
        self,
        order: Order,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """创建Checkout会话
        
        Args:
            order: 订单对象
            metadata: 额外的元数据
            
        Returns:
            包含Checkout会话信息的字典
            
        Raises:
            PaymentError: 创建Checkout会话失败时抛出
        """
        try:
            # 准备元数据
            session_metadata = {
                "order_id": str(order.id),
                "order_number": order.order_number,
                "user_id": str(order.user_id),
                "platform": "course_platform"
            }
            
            if metadata:
                session_metadata.update(metadata)
            
            # 准备订单项
            line_items = []
            for item in order.items:
                line_items.append({
                    "price_data": {
                        "currency": self.currency,
                        "product_data": {
                            "name": item.course.title,
                            "description": item.course.description[:500] if item.course.description else None,
                        },
                        "unit_amount": int(item.price * 100),  # Stripe使用分为单位
                    },
                    "quantity": item.quantity,
                })
            
            # 创建Checkout会话
            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                line_items=line_items,
                mode="payment",
                success_url=f"{self.success_url}?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{self.cancel_url}?order_id={order.id}",
                metadata=session_metadata,
                expires_at=int((datetime.utcnow() + timedelta(hours=1)).timestamp()),
                customer_email=order.user.email if order.user else None,
            )
            
            return {
                "session_id": session.id,
                "checkout_url": session.url,
                "payment_status": session.payment_status,
                "metadata": session.metadata
            }
            
        except stripe.error.StripeError as e:
            raise PaymentError(f"Failed to create checkout session: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error creating checkout session: {str(e)}")
    
    async def retrieve_payment_intent(self, payment_intent_id: str) -> Dict[str, Any]:
        """获取支付意图信息
        
        Args:
            payment_intent_id: 支付意图ID
            
        Returns:
            支付意图信息字典
            
        Raises:
            PaymentError: 获取支付意图失败时抛出
        """
        try:
            intent = stripe.PaymentIntent.retrieve(payment_intent_id)
            
            return {
                "id": intent.id,
                "amount": intent.amount,
                "currency": intent.currency,
                "status": intent.status,
                "metadata": intent.metadata,
                "created": datetime.fromtimestamp(intent.created),
                "charges": [{
                    "id": charge.id,
                    "amount": charge.amount,
                    "status": charge.status,
                    "receipt_url": charge.receipt_url
                } for charge in intent.charges.data] if intent.charges else []
            }
            
        except stripe.error.StripeError as e:
            raise PaymentError(f"Failed to retrieve payment intent: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error retrieving payment intent: {str(e)}")
    
    async def retrieve_checkout_session(self, session_id: str) -> Dict[str, Any]:
        """获取Checkout会话信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话信息字典
            
        Raises:
            PaymentError: 获取会话失败时抛出
        """
        try:
            session = stripe.checkout.Session.retrieve(session_id)
            
            return {
                "id": session.id,
                "payment_intent": session.payment_intent,
                "payment_status": session.payment_status,
                "amount_total": session.amount_total,
                "currency": session.currency,
                "metadata": session.metadata,
                "customer_email": session.customer_details.email if session.customer_details else None,
                "created": datetime.fromtimestamp(session.created)
            }
            
        except stripe.error.StripeError as e:
            raise PaymentError(f"Failed to retrieve checkout session: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error retrieving checkout session: {str(e)}")
    
    async def create_refund(
        self,
        payment_intent_id: str,
        amount: Optional[Decimal] = None,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """创建退款
        
        Args:
            payment_intent_id: 支付意图ID
            amount: 退款金额（如果为None则全额退款）
            reason: 退款原因
            
        Returns:
            退款信息字典
            
        Raises:
            PaymentError: 创建退款失败时抛出
        """
        try:
            refund_data = {
                "payment_intent": payment_intent_id
            }
            
            if amount is not None:
                refund_data["amount"] = int(amount * 100)  # Stripe使用分为单位
            
            if reason:
                refund_data["reason"] = reason
            
            refund = stripe.Refund.create(**refund_data)
            
            return {
                "id": refund.id,
                "amount": refund.amount,
                "currency": refund.currency,
                "status": refund.status,
                "reason": refund.reason,
                "receipt_number": refund.receipt_number,
                "created": datetime.fromtimestamp(refund.created)
            }
            
        except stripe.error.StripeError as e:
            raise PaymentError(f"Failed to create refund: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error creating refund: {str(e)}")
    
    def verify_webhook_signature(
        self,
        payload: bytes,
        signature: str
    ) -> Dict[str, Any]:
        """验证webhook签名
        
        Args:
            payload: 请求体
            signature: 签名
            
        Returns:
            事件数据字典
            
        Raises:
            PaymentError: 签名验证失败时抛出
        """
        try:
            if not settings.STRIPE_WEBHOOK_SECRET:
                raise PaymentError("STRIPE_WEBHOOK_SECRET is not configured")
            
            event = stripe.Webhook.construct_event(
                payload,
                signature,
                settings.STRIPE_WEBHOOK_SECRET
            )
            
            return event
            
        except ValueError as e:
            raise PaymentError(f"Invalid payload: {str(e)}")
        except stripe.error.SignatureVerificationError as e:
            raise PaymentError(f"Invalid signature: {str(e)}")
        except Exception as e:
            raise PaymentError(f"Unexpected error verifying webhook: {str(e)}")
    
    def map_stripe_status_to_payment_status(self, stripe_status: str) -> PaymentStatus:
        """将Stripe状态映射到系统支付状态
        
        Args:
            stripe_status: Stripe状态
            
        Returns:
            系统支付状态
        """
        status_mapping = {
            "requires_payment_method": PaymentStatus.PENDING,
            "requires_confirmation": PaymentStatus.PENDING,
            "requires_action": PaymentStatus.PENDING,
            "processing": PaymentStatus.PROCESSING,
            "requires_capture": PaymentStatus.PROCESSING,
            "succeeded": PaymentStatus.COMPLETED,
            "canceled": PaymentStatus.CANCELLED,
            "payment_failed": PaymentStatus.FAILED,
        }
        
        return status_mapping.get(stripe_status, PaymentStatus.PENDING)