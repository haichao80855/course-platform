#!/usr/bin/env python3

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from app.models.payment import Payment
from app.schemas.order import PaymentResponse
from app.schemas.order import PaymentMethod, PaymentStatus

# 创建一个Payment对象，模拟PaymentService中的创建过程
current_time = datetime.utcnow()

payment = Payment(
    id=uuid4(),
    order_id=uuid4(),
    payment_method=PaymentMethod.STRIPE,
    payment_provider="stripe",
    amount=Decimal('99.00'),
    currency="CNY",
    status="pending",
    refund_amount=Decimal('0.00'),
    created_at=current_time,
    updated_at=current_time
)

print("Payment object created:")
print(f"ID: {payment.id}")
print(f"Order ID: {payment.order_id}")
print(f"Payment Method: {payment.payment_method}")
print(f"Payment Provider: {payment.payment_provider}")
print(f"Amount: {payment.amount}")
print(f"Currency: {payment.currency}")
print(f"Status: {payment.status}")
print(f"Refund Amount: {payment.refund_amount}")
print(f"Created At: {payment.created_at}")
print(f"Updated At: {payment.updated_at}")

try:
    # 尝试创建PaymentResponse
    response = PaymentResponse.model_validate(payment)
    print("\nPaymentResponse created successfully!")
    print(response)
except Exception as e:
    print(f"\nError creating PaymentResponse: {e}")
    print(f"Error type: {type(e)}")

    # 检查Payment对象的所有属性
    print("\nPayment object attributes:")
    for attr in dir(payment):
        if not attr.startswith('_'):
            try:
                value = getattr(payment, attr)
                print(f"{attr}: {value} ({type(value)})")
            except Exception as attr_e:
                print(f"{attr}: Error getting attribute - {attr_e}")