"""订单服务单元测试"""

import pytest
from uuid import uuid4
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.services.order import OrderService
from app.schemas.order import OrderCreate, OrderItemCreate, OrderStatus
from app.models.order import Order, OrderItem
from app.models.course import Course
from app.models.user import User
from app.models.coupon import Coupon
from app.schemas.order import OrderStatus
from app.core.exceptions import (
    CourseNotFoundException,
    OrderNotFoundException
)


class TestOrderService:
    """订单服务测试类"""

    @pytest.fixture
    def mock_db_session(self):
        """模拟数据库会话"""
        session = AsyncMock(spec=AsyncSession)
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.add = MagicMock()
        session.refresh = AsyncMock()
        session.delete = AsyncMock()
        session.query = MagicMock()
        session.flush = MagicMock()
        return session

    @pytest.fixture
    def order_service(self, mock_db_session):
        """创建OrderService实例"""
        return OrderService(mock_db_session)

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
    def test_course(self):
        """创建测试课程"""
        return Course(
            id=uuid4(),
            title="测试课程",
            price=Decimal('99.00'),
            status="published"  # 设置为已发布状态
        )

    @pytest.fixture
    def test_order(self, test_user):
        """创建测试订单"""
        return Order(
            id=uuid4(),
            user_id=test_user.id,
            order_number="ORD20240101001",
            total_amount=Decimal('99.00'),
            discount_amount=Decimal('0.00'),
            final_amount=Decimal('99.00'),
            status=OrderStatus.PENDING,
            payment_method="stripe",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

    @pytest.mark.asyncio
    async def test_create_order_success(self, order_service, test_user, test_course, mock_db_session):
        """测试成功创建订单"""
        from app.schemas.order import OrderCreate, PaymentMethod
        from unittest.mock import Mock, MagicMock

        # 准备测试数据
        order_data = OrderCreate(
            course_id=test_course.id,
            payment_method=PaymentMethod.STRIPE
        )

        # 模拟数据库查询结果
        def mock_execute_side_effect(query):
            mock_result = MagicMock()
            query_str = str(query)
            if "courses" in query_str.lower():
                # 课程查询
                mock_result.scalar_one_or_none.return_value = test_course
            elif "enrollment" in query_str.lower():
                # 注册查询 - 用户未购买过该课程
                mock_result.scalar_one_or_none.return_value = None
            return mock_result

        mock_db_session.execute.side_effect = mock_execute_side_effect
        
        # 模拟异步方法
        from unittest.mock import AsyncMock
        mock_db_session.flush = AsyncMock()
        mock_db_session.commit = AsyncMock()
        mock_db_session.rollback = AsyncMock()

        # 模拟OrderResponse.model_validate
        mock_response = MagicMock()
        with patch('app.schemas.order.OrderResponse.model_validate', return_value=mock_response):
            try:
                # 执行测试
                result = await order_service.create_order(test_user.id, order_data)
                # 验证结果
                assert result is not None
                mock_db_session.add.assert_called()
                mock_db_session.commit.assert_called_once()
            except Exception as e:
                print(f"Original exception: {type(e).__name__}: {str(e)}")
                import traceback
                traceback.print_exc()
                raise

    @pytest.mark.asyncio
    async def test_create_order_course_not_found(self, order_service, test_user, mock_db_session):
        """测试课程不存在时创建订单"""
        from app.schemas.order import OrderCreate, PaymentMethod
        from unittest.mock import Mock
        from fastapi import HTTPException

        # 准备测试数据
        order_data = OrderCreate(
            course_id=uuid4(),
            payment_method=PaymentMethod.STRIPE
        )

        # 模拟数据库查询返回None
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        # 执行测试并验证异常
        with pytest.raises(HTTPException) as exc_info:
            await order_service.create_order(test_user.id, order_data)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_order_by_id_success(self, order_service, test_order, mock_db_session):
        """测试成功根据ID获取订单"""
        from unittest.mock import Mock
        from app.schemas.order import OrderResponse

        # 模拟数据库查询
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = test_order
        mock_db_session.execute.return_value = mock_result

        # 执行测试
        result = await order_service.get_order_by_id(test_order.id)

        # 验证结果
        assert isinstance(result, OrderResponse)
        assert result.id == test_order.id
        assert result.order_number == test_order.order_number
        assert result.status == test_order.status

    @pytest.mark.asyncio
    async def test_get_order_by_id_not_found(self, order_service, mock_db_session):
        """测试获取不存在的订单"""
        from unittest.mock import Mock
        from fastapi import HTTPException

        # 模拟数据库查询返回None
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        # 执行测试并验证异常
        with pytest.raises(HTTPException) as exc_info:
            await order_service.get_order_by_id(uuid4())

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_update_order_status_success(self, order_service, test_order, mock_db_session):
        """测试成功更新订单状态"""
        from unittest.mock import Mock, MagicMock

        # 模拟数据库查询
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = test_order
        mock_db_session.execute.return_value = mock_result
        test_order.update_status = Mock()

        # 模拟OrderResponse.model_validate
        mock_response = MagicMock()
        with patch('app.schemas.order.OrderResponse.model_validate', return_value=mock_response):
            # 执行测试
            result = await order_service.update_order_status(
                test_order.id,
                OrderStatus.PAID
            )

        # 验证结果
        assert result is not None
        test_order.update_status.assert_called_once()
        mock_db_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_order_status_not_found(self, order_service, mock_db_session):
        """测试更新不存在订单的状态"""
        from unittest.mock import Mock
        from fastapi import HTTPException

        # 模拟数据库查询返回None
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        # 执行测试并验证异常
        with pytest.raises(HTTPException):
            await order_service.update_order_status(uuid4(), OrderStatus.PAID)

    @pytest.mark.asyncio
    async def test_get_user_orders_success(self, order_service, test_user, test_order, mock_db_session):
        """测试成功获取用户订单列表"""
        from app.schemas.order import OrderSearchRequest
        from unittest.mock import Mock

        # 模拟数据库查询
        def mock_execute_side_effect(query):
            mock_result = Mock()
            query_str = str(query)
            if "SELECT count(" in query_str:
                # 计数查询
                mock_result.scalar.return_value = 1
            else:
                # 数据查询
                mock_scalars = Mock()
                mock_scalars.all = Mock(return_value=[test_order])
                mock_result.scalars = Mock(return_value=mock_scalars)
            return mock_result

        mock_db_session.execute.side_effect = mock_execute_side_effect

        # 执行测试
        search_params = OrderSearchRequest(page=1, size=10)
        result = await order_service.get_user_orders(test_user.id, search_params)
        # 验证结果
        assert result.total == 1
        assert len(result.orders) == 1

    # 移除不存在的方法测试
    # def test_calculate_order_total_success(self, order_service, test_course):
    #     """测试计算订单总金额"""
    #     # OrderService中没有calculate_order_total方法

    def test_generate_order_number(self, order_service):
        """测试生成订单号"""
        order_number = order_service.generate_order_number()

        assert order_number is not None
        assert order_number.startswith("ORD")
        assert len(order_number) == 23  # ORD + 14位时间戳 + 6位随机数

    @pytest.mark.asyncio
    async def test_cancel_order_success(self, order_service, test_order, test_user, mock_db_session):
        """测试成功取消订单"""
        from unittest.mock import Mock, MagicMock

        # 模拟数据库查询
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = test_order
        mock_db_session.execute.return_value = mock_result

        # 模拟订单可以取消
        test_order.can_be_cancelled = Mock(return_value=True)
        test_order.update_status = Mock()

        # 模拟OrderResponse.model_validate
        mock_response = MagicMock()
        with patch('app.schemas.order.OrderResponse.model_validate', return_value=mock_response):
            # 执行测试
            result = await order_service.cancel_order(test_order.id, test_user.id)

        # 验证结果
        assert result is not None
        test_order.update_status.assert_called_once()
        mock_db_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_cancel_order_not_found(self, order_service, test_user, mock_db_session):
        """测试取消不存在的订单"""
        from unittest.mock import Mock
        from fastapi import HTTPException

        # 模拟数据库查询返回None
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        # 执行测试并验证异常
        with pytest.raises(HTTPException):
            await order_service.cancel_order(uuid4(), test_user.id)