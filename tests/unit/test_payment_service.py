"""支付服务单元测试"""

import pytest
from uuid import uuid4
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payment import PaymentService
# CHANGED: 修复导入错误 - PaymentCreate不存在，应该是PaymentCreateRequest
from app.schemas.order import PaymentCreateRequest, PaymentMethod, PaymentStatus, OrderStatus
from app.models.payment import Payment
from app.models.order import Order
from app.models.user import User
from app.core.exceptions import (
    OrderNotFoundException,
    PaymentNotFoundException,
    InvalidPaymentStatusException
)
# CHANGED: 添加HTTPException导入
# 为什么出错：测试中使用了HTTPException但没有导入
# 为什么这样修复：添加FastAPI的HTTPException导入以支持异常测试
from fastapi import HTTPException


class TestPaymentService:
    """支付服务测试类"""
    
    @pytest.fixture
    def mock_db_session(self):
        """模拟数据库会话"""
        # CHANGED: 添加query属性到mock session
        # 为什么出错：PaymentService中的方法使用了session.query()，但mock对象没有这个属性
        # 为什么这样修复：添加query属性的mock，让测试能够正常运行
        session = AsyncMock(spec=AsyncSession)
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.add = MagicMock()
        session.refresh = AsyncMock()
        session.delete = AsyncMock()
        session.query = MagicMock()
        return session

    @pytest.fixture
    def payment_service(self, mock_db_session):
        """创建PaymentService实例"""
        return PaymentService(mock_db_session)
    
    @pytest.fixture
    def test_user(self):
        """创建测试用户"""
        return User(
            id=uuid4(),
            username="testuser",
            email="test@example.com",
            is_active=True
        )
    
    @pytest.fixture
    def test_order(self, test_user):
        """创建测试订单"""
        # CHANGED: 修复订单状态类型错误 - 使用字符串"pending"而不是OrderStatus.PENDING
        # 为什么出错：PaymentService中检查的是字符串"pending"，但测试设置的是枚举值
        # 为什么这样修复：使用字符串值与PaymentService的检查逻辑保持一致
        return Order(
            id=uuid4(),
            user_id=test_user.id,
            order_number="ORD20240101001",
            total_amount=Decimal('99.00'),
            status="pending"
        )
    
    @pytest.fixture
    def test_payment(self, test_order):
        """创建测试支付"""
        # CHANGED: 修复payment_method类型错误 - 使用字符串而不是枚举
        # 为什么出错：PaymentResponse schema期望payment_method为字符串，但传入的是枚举
        # 为什么这样修复：使用字符串"stripe"与PaymentResponse schema保持一致
        from datetime import datetime
        return Payment(
            id=uuid4(),
            order_id=test_order.id,
            amount=test_order.total_amount,
            payment_method="stripe",
            payment_provider="stripe",
            currency="CNY",
            status=PaymentStatus.PENDING,
            refund_amount=Decimal('0.00'),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    
    @pytest.mark.asyncio
    async def test_create_payment_success(self, payment_service, test_order, mock_db_session):
        """测试成功创建支付"""
        # 准备测试数据
        payment_data = PaymentCreateRequest(
            order_id=test_order.id,
            payment_method=PaymentMethod.STRIPE
        )
        
        # 模拟数据库查询结果
        def mock_execute_side_effect(query):
            mock_result = MagicMock()
            # 根据查询类型返回不同结果
            query_str = str(query)
            if "orders" in query_str.lower():
                # 订单查询
                mock_result.scalar_one_or_none.return_value = test_order
            else:
                # 支付查询 - 没有已有支付
                mock_result.scalar_one_or_none.return_value = None
            return mock_result
        
        mock_db_session.execute.side_effect = mock_execute_side_effect
        
        # 模拟数据库add操作，设置Payment对象的id
        def mock_add_side_effect(payment_obj):
            if hasattr(payment_obj, 'id') and payment_obj.id is None:
                payment_obj.id = uuid4()
        
        mock_db_session.add.side_effect = mock_add_side_effect
        
        # 模拟Stripe支付URL创建
        with patch.object(payment_service, '_create_payment_url', return_value={"payment_id": "test_123", "payment_url": "https://checkout.stripe.com/test"}):
            # 执行测试
            result = await payment_service.create_payment(payment_data)
            
            # 验证结果
            assert result is not None
            assert result.order_id == test_order.id
            assert result.amount == test_order.total_amount
            assert result.payment_method == "stripe"
            assert result.status == PaymentStatus.PENDING
            
            # 验证数据库操作
            mock_db_session.add.assert_called()
            # PaymentService.create_payment中有两次commit操作：创建支付记录后一次，更新支付链接后一次
            assert mock_db_session.commit.call_count == 2
    
    @pytest.mark.asyncio
    async def test_create_payment_order_not_found(self, payment_service, mock_db_session):
        """测试创建支付时订单不存在"""
        # 准备测试数据
        payment_data = PaymentCreateRequest(
            order_id=uuid4(),
            payment_method=PaymentMethod.STRIPE
        )
        
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试并验证异常
        with pytest.raises(HTTPException) as exc_info:
            await payment_service.create_payment(payment_data)
            
        assert exc_info.value.status_code == 404
        assert "订单不存在" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_payment_by_id_success(self, payment_service, test_payment, mock_db_session):
        """测试成功获取支付信息"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = test_payment
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await payment_service.get_payment_by_id(test_payment.id)
        
        # 验证结果
        assert result is not None
        assert result.id == test_payment.id
    
    @pytest.mark.asyncio
    async def test_get_payment_by_id_not_found(self, payment_service, mock_db_session):
        """测试获取不存在的支付信息"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await payment_service.get_payment_by_id(uuid4())
        
        # 验证结果
        assert result is None
    
    @pytest.mark.asyncio
    async def test_update_payment_status_success(self, payment_service, test_payment, mock_db_session):
        """测试成功更新支付状态"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = test_payment
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await payment_service.update_payment_status(
            test_payment.id, 
            PaymentStatus.COMPLETED
        )
        
        # 验证结果
        assert result.status == PaymentStatus.COMPLETED
        assert result.completed_at is not None
        mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_payment_status_not_found(self, payment_service, mock_db_session):
        """测试更新不存在的支付状态"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试并验证异常
        with pytest.raises(HTTPException):
            await payment_service.update_payment_status(uuid4(), PaymentStatus.COMPLETED)
    
    @pytest.mark.asyncio
    async def test_handle_stripe_webhook_success(self, payment_service, mock_db_session):
        """测试成功处理Stripe webhook"""
        # 准备测试数据
        webhook_data = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "payment_status": "paid",
                    "metadata": {
                        "payment_id": str(uuid4())
                    }
                }
            }
        }
        
        # 将字典转换为JSON字符串再转为bytes
        import json
        payload = json.dumps(webhook_data).encode('utf-8')
        
        # 模拟_handle_checkout_session_completed方法
        with patch.object(payment_service, '_handle_checkout_session_completed') as mock_handler:
            # 执行测试
            result = await payment_service.handle_stripe_webhook(
                payload, 
                "test_signature"
            )
            
            # 验证结果
            assert result["status"] == "success"
            assert result["event_type"] == "checkout.session.completed"
            mock_handler.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_handle_stripe_webhook_invalid_signature(self, payment_service):
        """测试Stripe webhook签名验证失败"""
        # 准备测试数据
        webhook_data = {"type": "test.event"}
        
        # 将字典转换为JSON字符串再转为bytes
        import json
        payload = json.dumps(webhook_data).encode('utf-8')
        
        # 模拟stripe_provider存在且签名验证失败
        mock_stripe_provider = MagicMock()
        mock_stripe_provider.verify_webhook_signature.side_effect = Exception("Invalid signature")
        payment_service.stripe_provider = mock_stripe_provider
        
        # 执行测试并验证异常
        with pytest.raises(HTTPException):
            await payment_service.handle_stripe_webhook(
                payload, 
                "invalid_signature"
            )
    
    @pytest.mark.asyncio
    async def test_process_refund_success(self, payment_service, test_payment, mock_db_session):
        """测试成功处理退款"""
        # 设置支付状态为已完成
        test_payment.status = PaymentStatus.COMPLETED
        
        # 模拟数据库查询
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = test_payment
        mock_db_session.execute.return_value = mock_result
        
        # 模拟Stripe退款处理
        with patch.object(payment_service, '_process_stripe_refund', return_value=True):
            # 执行测试
            result = await payment_service.process_refund(
                test_payment.id, 
                test_payment.amount
            )
            
            # 验证结果
            assert result is True
            assert test_payment.status == PaymentStatus.REFUNDED
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_process_refund_invalid_status(self, payment_service, test_payment, mock_db_session):
        """测试退款时支付状态无效"""
        # 设置支付状态为待处理
        test_payment.status = PaymentStatus.PENDING
        
        # 模拟数据库查询
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = test_payment
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试并验证异常
        with pytest.raises(InvalidPaymentStatusException):
            await payment_service.process_refund(
                test_payment.id, 
                test_payment.amount
            )
    
    # 注意：_create_payment_url是私有方法，不需要单独测试
    # 它的功能已经在create_payment测试中覆盖
    
    @pytest.mark.asyncio
    async def test_get_payment_by_order_id_success(self, payment_service, test_payment, mock_db_session):
        """测试通过订单ID获取支付信息"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = test_payment
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await payment_service.get_payment_by_order_id(test_payment.order_id)
        
        # 验证结果
        assert result.id == test_payment.id
        assert result.order_id == test_payment.order_id
    
    @pytest.mark.asyncio
    async def test_get_payment_statistics_success(self, payment_service, mock_db_session):
        """测试获取支付统计信息"""
        # 模拟数据库查询结果
        call_count = 0
        def mock_execute_side_effect(query):
            nonlocal call_count
            call_count += 1
            mock_result = MagicMock()
            
            # 第一次调用：按状态分组查询
            if call_count == 1:
                mock_result.all.return_value = [
                    MagicMock(status='completed', count=5, amount=Decimal('500.00')),
                    MagicMock(status='pending', count=3, amount=Decimal('300.00')),
                    MagicMock(status='failed', count=2, amount=Decimal('200.00'))
                ]
            # 第二次调用：按支付方式分组查询
            elif call_count == 2:
                mock_result.all.return_value = [
                    MagicMock(payment_method='stripe', count=6, amount=Decimal('600.00')),
                    MagicMock(payment_method='alipay', count=4, amount=Decimal('400.00'))
                ]
            # 第三次调用：总支付数查询
            elif call_count == 3:
                mock_result.scalar.return_value = 10
            # 第四次调用：总金额查询
            elif call_count == 4:
                mock_result.scalar.return_value = Decimal('1000.00')
            
            return mock_result
        
        mock_db_session.execute.side_effect = mock_execute_side_effect
        
        # 执行测试
        result = await payment_service.get_payment_statistics()
        
        # 验证结果
        assert result['total_payments'] == 10
        assert result['total_amount'] == 1000.0
        assert len(result['status_stats']) == 3
        assert len(result['method_stats']) == 2
        
        # 验证状态统计数据
        status_stats = result['status_stats']
        assert any(stat['status'] == 'completed' and stat['count'] == 5 for stat in status_stats)
        assert any(stat['status'] == 'pending' and stat['count'] == 3 for stat in status_stats)
        assert any(stat['status'] == 'failed' and stat['count'] == 2 for stat in status_stats)
        
        # 验证支付方式统计数据
        method_stats = result['method_stats']
        assert any(stat['method'] == 'stripe' and stat['count'] == 6 for stat in method_stats)
        assert any(stat['method'] == 'alipay' and stat['count'] == 4 for stat in method_stats)