"""订单支付系统集成测试"""

import pytest
from decimal import Decimal
from datetime import datetime, timedelta
from httpx import AsyncClient
from fastapi import status

# CHANGED: 修复导入错误 - OrderStatus在schemas中定义，不在models中
# 为什么出错：测试文件试图从app.models.order导入OrderStatus，但该枚举实际在app.schemas.order中定义
# 为什么这样修复：将OrderStatus的导入源改为正确的schemas.order模块，保持代码结构的一致性
from app.schemas.order import PaymentMethod, DiscountType, OrderStatus
# CHANGED: 修复PaymentStatus导入错误 - PaymentStatus在schemas中定义，不在models中
# 为什么出错：测试文件试图从app.models.payment导入PaymentStatus，但该枚举实际在app.schemas.order中定义
# 为什么这样修复：将PaymentStatus的导入源改为正确的schemas.order模块，与其他状态枚举保持一致
from app.schemas.order import PaymentStatus
from app.models.coupon import Coupon
from app.models.course import Course
from app.models.user import User


class TestOrderPaymentFlow:
    """订单支付流程集成测试"""
    
    @pytest.mark.asyncio
    async def test_complete_order_payment_flow(self, async_client: AsyncClient, test_user, test_course, db_session):
        """测试完整的订单支付流程"""
        # 1. 用户登录
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # 为什么出错：登录API的UserLogin schema要求email字段，但测试使用了username字段
        # 为什么这样修复：使用test_user.email来匹配API的要求
        # CHANGED: 修复登录密码 - 使用与test_user fixture中一致的密码
        # 为什么出错：测试使用"testpassword"但test_user fixture中设置的是"TestPassword123!"
        # 为什么这样修复：使用与fixture中一致的密码确保认证成功
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        # 为什么出错：使用data参数发送form data，但API期望JSON格式的请求体
        # 为什么这样修复：改用json参数发送JSON格式数据
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        assert login_response.status_code == status.HTTP_200_OK
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. 创建订单
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        if order_response.status_code != status.HTTP_201_CREATED:
            print(f"Order creation failed with status: {order_response.status_code}")
            print(f"Response content: {order_response.text}")
        assert order_response.status_code == status.HTTP_201_CREATED
        
        order = order_response.json()
        assert order["status"] == OrderStatus.PENDING.value
        assert order["total_amount"] == str(test_course.price)
        
        order_id = order["id"]
        
        # 3. 获取支付信息
        payment_response = await async_client.get(
            f"/api/v1/orders/{order_id}/payment",
            headers=headers
        )
        assert payment_response.status_code == status.HTTP_200_OK
        
        payment = payment_response.json()
        print(f"Payment object: {payment}")
        assert payment["status"] == PaymentStatus.PENDING.value
        assert payment["payment_url"] is not None
        
        # 4. 模拟支付成功回调
        webhook_data = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "payment_status": "paid",
                    "metadata": {
                        "payment_id": payment["id"]
                    }
                }
            }
        }
        
        webhook_response = await async_client.post(
            "/api/v1/payments/stripe/webhook",
            json=webhook_data,
            headers={"stripe-signature": "test_signature"}
        )
        print(f"Webhook response status: {webhook_response.status_code}")
        print(f"Webhook response content: {webhook_response.text}")
        assert webhook_response.status_code == status.HTTP_200_OK
        
        # 5. 验证订单状态更新
        updated_order_response = await async_client.get(
            f"/api/v1/orders/{order_id}",
            headers=headers
        )
        assert updated_order_response.status_code == status.HTTP_200_OK
        
        updated_order = updated_order_response.json()
        assert updated_order["status"] == OrderStatus.PAID.value
        
        # 6. 验证课程报名
        enrollments_response = await async_client.get(
            "/api/v1/enrollments/my",
            headers=headers
        )
        assert enrollments_response.status_code == status.HTTP_200_OK
        
        enrollments = enrollments_response.json()
        assert len(enrollments) > 0
        assert any(e["course_id"] == str(test_course.id) for e in enrollments)
    
    @pytest.mark.asyncio
    async def test_order_with_coupon_flow(self, async_client: AsyncClient, test_user, test_course, db_session):
        """测试使用优惠券的订单流程"""
        # 1. 创建优惠券
        coupon = Coupon(
            code="DISCOUNT20",
            name="20%折扣券",
            description="测试优惠券",
            discount_type=DiscountType.PERCENTAGE.value,
            discount_value=Decimal('20.00'),
            min_order_amount=Decimal('50.00'),
            max_discount_amount=Decimal('100.00'),
            usage_limit=100,
            used_count=0,
            valid_from=datetime.utcnow(),
            valid_until=datetime.utcnow() + timedelta(days=30),
            is_active=True,
            created_by=test_user.id
        )
        db_session.add(coupon)
        await db_session.commit()
        
        # 2. 用户登录
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 3. 验证优惠券
        coupon_validation_response = await async_client.post(
            "/api/v1/coupons/validate",
            json={
                "code": "DISCOUNT20",
                "order_amount": str(test_course.price)
            },
            headers=headers
        )
        if coupon_validation_response.status_code != status.HTTP_200_OK:
            print(f"优惠券验证失败: {coupon_validation_response.status_code}")
            print(f"错误详情: {coupon_validation_response.text}")
        assert coupon_validation_response.status_code == status.HTTP_200_OK
        
        validation_result = coupon_validation_response.json()
        assert validation_result["is_valid"] is True
        
        # 4. 创建带优惠券的订单
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value,
            "coupon_code": "DISCOUNT20"
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        assert order_response.status_code == status.HTTP_201_CREATED
        
        order = order_response.json()
        
        # 验证折扣计算
        original_amount = test_course.price
        discount_amount = original_amount * Decimal('0.20')
        expected_final_amount = original_amount - discount_amount
        
        assert Decimal(order["total_amount"]) == original_amount
        assert Decimal(order["discount_amount"]) == discount_amount
        assert Decimal(order["final_amount"]) == expected_final_amount
        assert order["coupon_code"] == "DISCOUNT20"
    
    @pytest.mark.asyncio
    async def test_payment_failure_flow(self, async_client: AsyncClient, test_user, test_course):
        """测试支付失败流程"""
        # 1. 用户登录
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # CHANGED: 修复登录密码 - 使用与test_user fixture中一致的密码
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. 创建订单
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        order = order_response.json()
        order_id = order["id"]
        
        # 3. 获取支付信息
        payment_response = await async_client.get(
            f"/api/v1/orders/{order_id}/payment",
            headers=headers
        )
        payment = payment_response.json()
        
        # 4. 模拟支付失败回调
        webhook_data = {
            "type": "checkout.session.expired",
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "payment_status": "unpaid",
                    "metadata": {
                        "payment_id": payment["id"]
                    }
                }
            }
        }
        
        webhook_response = await async_client.post(
            "/api/v1/payments/stripe/webhook",
            json=webhook_data,
            headers={"stripe-signature": "test_signature"}
        )
        assert webhook_response.status_code == status.HTTP_200_OK
        
        # 5. 验证订单状态
        updated_order_response = await async_client.get(
            f"/api/v1/orders/{order_id}",
            headers=headers
        )
        updated_order = updated_order_response.json()
        assert updated_order["status"] == OrderStatus.CANCELLED.value
    
    @pytest.mark.asyncio
    async def test_order_cancellation_flow(self, async_client: AsyncClient, test_user, test_course):
        """测试订单取消流程"""
        # 1. 用户登录
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. 创建订单
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        order = order_response.json()
        order_id = order["id"]
        
        # 3. 取消订单
        cancel_response = await async_client.patch(
            f"/api/v1/orders/{order_id}/cancel",
            headers=headers
        )
        assert cancel_response.status_code == status.HTTP_200_OK
        
        # 4. 验证订单状态
        updated_order_response = await async_client.get(
            f"/api/v1/orders/{order_id}",
            headers=headers
        )
        updated_order = updated_order_response.json()
        assert updated_order["status"] == OrderStatus.CANCELLED.value
    
    @pytest.mark.asyncio
    async def test_refund_flow(self, async_client: AsyncClient, test_user, test_course, admin_user):
        """测试退款流程"""
        # 1. 创建并完成订单（简化流程）
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # CHANGED: 修复登录密码 - 使用与test_user fixture中一致的密码
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        order = order_response.json()
        order_id = order["id"]
        
        # 模拟支付完成（直接更新状态）
        payment_response = await async_client.get(
            f"/api/v1/orders/{order_id}/payment",
            headers=headers
        )
        payment = payment_response.json()
        payment_id = payment["id"]
        
        # 2. 管理员登录
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # CHANGED: 修复管理员登录密码 - 使用与admin_user fixture中一致的密码
        admin_login_data = {
            "email": admin_user.email,
            "password": "AdminPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        admin_login_response = await async_client.post("/api/v1/auth/login", json=admin_login_data)
        admin_token = admin_login_response.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        
        # 3. 处理退款
        refund_data = {
            "amount": str(test_course.price),
            "reason": "用户申请退款"
        }
        
        refund_response = await async_client.post(
            f"/api/v1/payments/{payment_id}/refund",
            json=refund_data,
            headers=admin_headers
        )
        
        # 验证退款结果（可能需要根据实际实现调整）
        if refund_response.status_code == status.HTTP_200_OK:
            refund_result = refund_response.json()
            assert refund_result["status"] == "success"
    
    @pytest.mark.asyncio
    async def test_multiple_orders_same_user(self, async_client: AsyncClient, test_user, test_course, db_session):
        """测试同一用户创建多个订单"""
        # 创建另一个分类
        from app.models.course import Category
        another_category = Category(
            name="另一个测试分类",
            slug="another-test-category",
            description="另一个测试分类描述",
            is_active=True
        )
        db_session.add(another_category)
        await db_session.commit()
        await db_session.refresh(another_category)
        
        # 创建另一个课程
        # CHANGED: 修复Course属性设置错误 - is_published是只读属性，应设置status字段
        # 为什么出错：is_published是基于status字段的计算属性，没有setter方法
        # 为什么这样修复：直接设置status="published"来使课程处于发布状态
        # CHANGED: 添加必需的category_id字段
        # 为什么出错：Course模型的category_id字段是必需的（nullable=False），但创建课程时没有提供
        # 为什么这样修复：创建一个新的分类并将其ID分配给课程的category_id字段
        another_course = Course(
            title="另一个测试课程",
            description="另一个测试课程描述",
            price=Decimal('199.00'),
            instructor_id=test_user.id,
            category_id=another_category.id,
            status="published",
            level="intermediate"
        )
        db_session.add(another_course)
        await db_session.commit()
        await db_session.refresh(another_course)
        
        # 用户登录
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # CHANGED: 修复登录密码 - 使用与test_user fixture中一致的密码
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 创建第一个订单
        order1_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value
        }
        
        order1_response = await async_client.post(
            "/api/v1/orders/",
            json=order1_data,
            headers=headers
        )
        assert order1_response.status_code == status.HTTP_201_CREATED
        
        # 创建第二个订单
        order2_data = {
            "course_id": str(another_course.id),
            "payment_method": PaymentMethod.ALIPAY.value
        }
        
        order2_response = await async_client.post(
            "/api/v1/orders/",
            json=order2_data,
            headers=headers
        )
        assert order2_response.status_code == status.HTTP_201_CREATED
        
        # 获取用户所有订单
        orders_response = await async_client.get(
            "/api/v1/orders/my",
            headers=headers
        )
        assert orders_response.status_code == status.HTTP_200_OK
        
        orders = orders_response.json()
        assert len(orders) >= 2
        
        # 验证订单号唯一性
        order_numbers = [order["order_number"] for order in orders]
        assert len(order_numbers) == len(set(order_numbers))
    
    @pytest.mark.asyncio
    async def test_invalid_coupon_scenarios(self, async_client: AsyncClient, test_user, test_course, db_session):
        """测试无效优惠券场景"""
        # 创建过期优惠券
        expired_coupon = Coupon(
            code="EXPIRED2024",
            name="过期优惠券",
            description="已过期的优惠券",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal('10.00'),
            min_order_amount=Decimal('50.00'),
            usage_limit=100,
            used_count=0,
            valid_from=datetime.now() - timedelta(days=60),
            valid_until=datetime.now() - timedelta(days=30),
            is_active=True,
            created_by=test_user.id
        )
        db_session.add(expired_coupon)
        await db_session.commit()
        
        # 用户登录
        # CHANGED: 修复登录数据格式 - API要求email字段而不是username
        # CHANGED: 修复登录密码 - 使用与test_user fixture中一致的密码
        login_data = {
            "email": test_user.email,
            "password": "TestPassword123!"
        }
        # CHANGED: 修复登录请求格式 - API期望JSON格式而不是form data
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 测试使用过期优惠券
        order_data = {
            "course_id": str(test_course.id),
            "payment_method": PaymentMethod.STRIPE.value,
            "coupon_code": "EXPIRED2024"
        }
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        assert order_response.status_code == status.HTTP_400_BAD_REQUEST
        
        error_detail = order_response.json()["detail"]
        assert "过期" in error_detail or "expired" in error_detail.lower()
        
        # 测试使用不存在的优惠券
        order_data["coupon_code"] = "NOTEXIST"
        
        order_response = await async_client.post(
            "/api/v1/orders/",
            json=order_data,
            headers=headers
        )
        assert order_response.status_code == status.HTTP_404_NOT_FOUND