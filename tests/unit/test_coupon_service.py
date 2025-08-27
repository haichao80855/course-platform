"""优惠券服务单元测试"""

import pytest
from uuid import uuid4
from decimal import Decimal
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.services.coupon import CouponService
from app.schemas.order import CouponCreate, CouponUpdate, CouponValidateRequest, DiscountType
from app.models.coupon import Coupon, CouponUsage
from app.models.user import User
from app.core.exceptions import (
    CouponNotFoundException,
    CouponExpiredException,
    InsufficientOrderAmountException
)


class TestCouponService:
    """优惠券服务测试类"""
    
    @pytest.fixture
    def mock_db_session(self):
        """模拟数据库会话"""
        session = AsyncMock(spec=AsyncSession)
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.add = Mock()
        session.refresh = AsyncMock()
        session.delete = AsyncMock()
        # 为同步方法添加query属性
        session.query = MagicMock()
        return session

    @pytest.fixture
    def coupon_service(self, mock_db_session):
        """创建CouponService实例"""
        return CouponService(mock_db_session)
    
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
    def test_coupon(self):
        """创建测试用的优惠券对象"""
        from uuid import uuid4
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        coupon = Coupon(
            id=uuid4(),
            code="TEST2024",
            name="测试优惠券",
            description="这是一个测试优惠券",
            discount_type="percentage",
            discount_value=Decimal('20.00'),
            min_order_amount=Decimal('100.00'),
            max_discount_amount=Decimal('50.00'),
            usage_limit=100,
            used_count=0,
            valid_from=now - timedelta(days=1),  # 昨天开始生效
            valid_until=now + timedelta(days=30),  # 30天后过期
            is_active=True,
            created_at=now,
            updated_at=now
        )
        return coupon
    
    @pytest.fixture
    def test_coupon_usage(self, test_user, test_coupon):
        """创建测试用的优惠券使用记录"""
        from uuid import uuid4
        usage = CouponUsage(
            user_id=test_user.id,
            coupon_id=test_coupon.id,
            order_id=uuid4(),
            discount_amount=Decimal('30.00'),
            used_at=datetime.now()
        )
        # 确保关联的coupon和user对象有正确的属性
        usage.coupon = test_coupon
        usage.user = test_user
        return usage
    
    @pytest.mark.asyncio
    async def test_create_coupon_success(self, mock_db_session):
        """测试成功创建优惠券"""
        # 准备测试数据
        coupon_data = CouponCreate(
            code="NEW2024",
            name="新年优惠券",
            description="新年特惠",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal('15.00'),
            min_order_amount=Decimal('50.00'),
            max_discount_amount=Decimal('30.00'),
            usage_limit=50,
            valid_from=datetime.now(),
            valid_until=datetime.now() + timedelta(days=30)
        )
        
        # 重置mock_db_session的所有调用
        mock_db_session.reset_mock()
        
        # 模拟数据库查询（检查代码是否存在）- 返回None表示不存在
        mock_result = Mock()  # 使用普通Mock而不是AsyncMock
        mock_result.scalar_one_or_none = Mock(return_value=None)  # scalar_one_or_none不是异步方法
        
        # 直接设置execute的返回值
        mock_db_session.execute = AsyncMock(return_value=mock_result)
        
        # 模拟refresh操作，设置数据库生成的字段
        async def mock_refresh(coupon):
            coupon.id = uuid4()
            coupon.used_count = 0
            coupon.created_at = datetime.now()
            coupon.updated_at = datetime.now()
        
        mock_db_session.refresh = AsyncMock(side_effect=mock_refresh)
        
        # 在设置好mock之后创建CouponService实例
        coupon_service = CouponService(mock_db_session)
        
        # 执行测试
        result = await coupon_service.create_coupon(coupon_data)
        
        # 验证结果
        assert result is not None
        assert result.code == "NEW2024"
        assert result.name == "新年优惠券"
        assert result.discount_type == DiscountType.PERCENTAGE
        assert result.discount_value == Decimal('15.00')
        assert result.is_active is True
        
        # 验证数据库操作
        mock_db_session.add.assert_called()
        mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_coupon_duplicate_code(self, coupon_service, test_coupon, mock_db_session):
        """测试创建重复代码的优惠券"""
        # 准备测试数据
        coupon_data = CouponCreate(
            code="TEST2024",
            name="重复优惠券",
            description="重复代码测试",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal('10.00'),
            min_order_amount=Decimal('50.00'),
            usage_limit=10,
            valid_from=datetime.now(),
            valid_until=datetime.now() + timedelta(days=30)
        )
        
        # 模拟数据库查询（代码已存在）
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = test_coupon
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试并验证异常
        with pytest.raises(HTTPException) as exc_info:
            await coupon_service.create_coupon(coupon_data)
        
        assert exc_info.value.status_code == 400
        assert "优惠券代码已存在" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_coupon_by_code_success(self, coupon_service, test_coupon, mock_db_session):
        """测试成功通过代码获取优惠券"""
        # 模拟数据库查询
        mock_result = Mock()
        mock_result.scalar_one_or_none = Mock(return_value=test_coupon)
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await coupon_service.get_coupon_by_code("TEST2024")
        
        # 验证结果
        assert result is not None
        assert result.code == "TEST2024"
    
    @pytest.mark.asyncio
    async def test_get_coupon_by_code_not_found(self, coupon_service, mock_db_session):
        """测试获取不存在的优惠券"""
        # 模拟数据库查询返回空
        mock_result = Mock()
        mock_result.scalar_one_or_none = Mock(return_value=None)
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        result = await coupon_service.get_coupon_by_code("NOTEXIST")
        
        # 验证结果
        assert result is None
    
    @pytest.mark.asyncio
    async def test_validate_coupon_success(self, coupon_service, test_coupon, test_user, mock_db_session):
        """测试成功验证优惠券"""
        # 模拟优惠券查询结果
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟使用次数查询结果
        mock_usage_result = Mock()
        mock_usage_result.scalar = Mock(return_value=0)  # 返回0次使用
        
        # 模拟总使用次数查询结果 - 未达总限制
        mock_total_usage_result = Mock()
        mock_total_usage_result.scalar = Mock(return_value=0)  # 总使用次数为0，未达限制
        
        # 设置execute方法的side_effect来处理多次调用
        # 顺序：1) 查找优惠券 2) 检查总使用次数 3) 检查用户使用次数
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_total_usage_result, mock_usage_result]
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, test_user.id)
        
        # 验证结果
        assert result.is_valid is True
        assert result.discount_amount == Decimal('20.00')  # 100 * 0.2
    
    @pytest.mark.asyncio
    async def test_validate_coupon_not_found(self, coupon_service, test_user, mock_db_session):
        """测试验证不存在的优惠券"""
        # 模拟数据库查询返回空
        mock_result = Mock()
        mock_result.scalar_one_or_none = Mock(return_value=None)
        
        # 设置execute方法返回mock_result
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        validate_request = CouponValidateRequest(
            code="NOTEXIST",
            order_amount=Decimal('100.00')
        )
        result = await coupon_service.validate_coupon(validate_request, test_user.id)
        
        # 验证结果
        assert result.is_valid is False
        assert "优惠券不存在" in result.message
    
    @pytest.mark.asyncio
    async def test_validate_coupon_inactive(self, coupon_service, test_coupon, mock_db_session):
        """测试优惠券未激活"""
        # 设置优惠券为未激活状态
        test_coupon.is_active = False
        
        # 模拟数据库查询结果
        mock_result = Mock()
        mock_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 设置execute方法返回mock_result
        mock_db_session.execute.return_value = mock_result
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        user_id = uuid4()
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, user_id)
        
        # 验证结果
        assert result.is_valid is False
        assert "停用" in result.message
    
    @pytest.mark.asyncio
    async def test_validate_coupon_user_usage_limit_exceeded(self, coupon_service, test_user, mock_db_session):
        """测试验证用户使用次数超限的优惠券"""
        from datetime import datetime, timedelta
        from uuid import uuid4
        
        # 创建一个新的优惠券对象，避免修改共享的test_coupon
        test_coupon = Coupon(
            id=uuid4(),
            code="TEST2024",
            name="测试优惠券",
            description="这是一个测试优惠券",
            discount_type="percentage",
            discount_value=Decimal('20.00'),
            min_order_amount=Decimal('100.00'),
            max_discount_amount=Decimal('50.00'),
            usage_limit=100,
            used_count=0,
            valid_from=datetime.utcnow() - timedelta(days=1),
            valid_until=datetime.utcnow() + timedelta(days=30),
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        # 模拟优惠券查询结果
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟总使用次数查询结果 - 未达上限
        mock_total_usage_result = Mock()
        mock_total_usage_result.scalar = Mock(return_value=0)
        
        # 模拟用户使用次数查询结果 - 已达上限
        mock_user_usage_result = Mock()
        mock_user_usage_result.scalar = Mock(return_value=1)
        
        # 设置execute方法的side_effect来处理多次调用
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_total_usage_result, mock_user_usage_result]
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, test_user.id)
        
        # 验证结果
        assert result.is_valid is False
        assert "用户使用次数已达上限" in result.message
    
    @pytest.mark.asyncio
    async def test_validate_coupon_expired(self, coupon_service, test_coupon, mock_db_session):
        """测试优惠券已过期"""
        from datetime import datetime, timedelta
        # 设置优惠券为已过期
        test_coupon.valid_until = datetime.utcnow() - timedelta(days=1)
        
        # 模拟优惠券查询结果
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 设置execute方法返回mock_result
        mock_db_session.execute.return_value = mock_coupon_result
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        
        # 执行测试
        result = await coupon_service.validate_coupon(request)
        
        # 验证结果
        assert result.is_valid is False
        assert "过期" in result.message
    
    @pytest.mark.asyncio
    async def test_validate_coupon_insufficient_amount(self, coupon_service, test_coupon, mock_db_session):
        """测试订单金额不足"""
        # 模拟优惠券查询结果
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟总使用次数查询结果
        mock_total_usage_result = Mock()
        mock_total_usage_result.scalar = Mock(return_value=0)
        
        # 模拟用户使用次数查询结果
        mock_user_usage_result = Mock()
        mock_user_usage_result.scalar = Mock(return_value=0)
        
        # 设置execute方法的side_effect来处理多次调用
        # 顺序：1) 查找优惠券 2) 检查总使用次数 3) 检查用户使用次数
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_total_usage_result, mock_user_usage_result]
        
        # 创建验证请求（金额不足）
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('50.00')  # 小于最小订单金额100
        )
        user_id = uuid4()
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, user_id)
        
        # 验证结果
        assert result.is_valid is False
        assert "订单金额需满足最低" in result.message
    
    @pytest.mark.asyncio
    async def test_use_coupon_success(self, coupon_service, test_coupon, test_user, mock_db_session):
        """测试成功使用优惠券"""
        from unittest.mock import patch
        from app.schemas.order import CouponValidateResponse, CouponResponse
        
        # 模拟validate_coupon返回成功响应
        mock_validate_response = CouponValidateResponse(
            is_valid=True,
            coupon=CouponResponse.model_validate(test_coupon),
            discount_amount=Decimal('30.00'),
            message="优惠券验证成功"
        )
        
        # 创建异步mock
        async def mock_validate(*args, **kwargs):
            return mock_validate_response
            
        with patch.object(coupon_service, 'validate_coupon', side_effect=mock_validate):
            # 设置test_coupon的数值字段为实际值
            test_coupon.used_count = 0
            test_coupon.usage_limit = 100
            
            # 模拟数据库查询 - 查找优惠券
            mock_coupon_result = Mock()
            mock_coupon_result.scalar_one.return_value = test_coupon
            mock_db_session.execute.return_value = mock_coupon_result
            
            # 执行测试
            result = await coupon_service.use_coupon(
                "TEST2024", 
                test_user.id,
                uuid4(),  # order_id
                150.00    # order_amount
            )
            
            # 验证结果
            assert result == Decimal('30.00')
            
            # 验证优惠券使用次数增加和数据库操作
            mock_db_session.add.assert_called()
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_coupon_success(self, coupon_service, test_coupon, mock_db_session):
        """测试成功更新优惠券"""
        # 模拟数据库查询
        mock_result = Mock()
        mock_result.scalar_one_or_none = Mock(return_value=test_coupon)
        mock_db_session.execute.return_value = mock_result
        
        # 准备更新数据
        update_data = CouponUpdate(
            discount_value=Decimal('25.00'),
            min_order_amount=Decimal('120.00')
        )
        
        # 执行测试
        result = await coupon_service.update_coupon(1, update_data)
        
        # 验证结果
        assert result.discount_value == Decimal('25.00')
        assert result.min_order_amount == Decimal('120.00')
        mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_coupon_success(self, coupon_service, test_coupon, mock_db_session):
        """测试成功删除优惠券"""
        # 模拟优惠券查询
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟CouponUsage查询返回0（无使用记录）
        mock_usage_result = Mock()
        mock_usage_result.scalar = Mock(return_value=0)
        
        # 设置execute方法的side_effect来处理不同查询
        def mock_execute_side_effect(stmt):
            if "count" in str(stmt).lower():
                return mock_usage_result
            return mock_coupon_result
                
        mock_db_session.execute.side_effect = mock_execute_side_effect
        
        # 执行测试
        result = await coupon_service.delete_coupon(test_coupon.id)
        
        # 验证删除成功
        assert result is True
        mock_db_session.delete.assert_called_once()
        mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_coupon_with_usage(self, coupon_service, test_coupon, mock_db_session):
        """测试删除有使用记录的优惠券"""
        import pytest
        from fastapi import HTTPException
        
        # 模拟优惠券查询
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟CouponUsage查询返回大于0的计数
        mock_usage_result = Mock()
        mock_usage_result.scalar = Mock(return_value=5)
        
        # 设置execute方法的side_effect来处理不同查询
        def mock_execute_side_effect(stmt):
            if "count" in str(stmt).lower():
                return mock_usage_result
            return mock_coupon_result
                
        mock_db_session.execute.side_effect = mock_execute_side_effect
        
        # 执行测试 - 应该抛出异常
        with pytest.raises(HTTPException) as exc_info:
            await coupon_service.delete_coupon(1)
        
        assert exc_info.value.status_code == 400
        assert "已被使用" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_user_coupons_success(self, coupon_service, test_coupon, test_user, mock_db_session):
        """测试获取用户可用优惠券"""
        # 模拟数据库查询结果
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [test_coupon]
        mock_result.scalars.return_value = mock_scalars
        
        # 设置execute方法返回mock_result
        mock_db_session.execute.return_value = mock_result
        
        # 执行测试
        user_id = uuid4()
        result = await coupon_service.get_user_coupons(user_id)
        
        # 验证结果
        assert len(result) == 1
        assert result[0].code == test_coupon.code
    
    @pytest.mark.asyncio
    async def test_validate_coupon_usage_limit_exceeded(self, coupon_service, test_coupon, test_user, mock_db_session):
        """测试验证使用次数超限的优惠券"""
        # 设置优惠券使用次数已达上限
        test_coupon.usage_limit = 1
        
        # 模拟优惠券查询结果
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟使用次数查询结果 - 已达上限
        mock_usage_result = Mock()
        mock_usage_result.scalar = Mock(return_value=1)  # 已使用1次，达到上限
        
        # 设置execute方法的side_effect来处理多次调用
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_usage_result]
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        user_id = uuid4()
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, user_id)
        
        # 验证结果
        assert result.is_valid is False
        assert "使用次数已达上限" in result.message
    
    @pytest.mark.asyncio
    async def test_validate_coupon_user_usage_limit_exceeded(self, coupon_service, test_user, mock_db_session):
        """测试用户使用次数超限"""
        from datetime import datetime, timedelta
        from app.models.coupon import Coupon
        
        # 创建一个独立的优惠券对象，避免修改共享的fixture
        from uuid import uuid4
        now = datetime.now()
        test_coupon = Coupon(
            id=uuid4(),
            code="TEST2024",
            name="测试优惠券",
            discount_type="percentage",
            discount_value=Decimal('20.00'),
            max_discount_amount=Decimal('50.00'),
            min_order_amount=Decimal('100.00'),
            usage_limit=100,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=30),
            is_active=True,
            used_count=0,
            created_at=now,
            updated_at=now
        )
        
        # 模拟数据库查询结果 - 优惠券存在
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=test_coupon)
        
        # 模拟总使用次数查询结果 - 未达上限
        mock_total_usage_result = Mock()
        mock_total_usage_result.scalar = Mock(return_value=5)  # 总共使用5次，未达100次上限
        
        # 模拟用户使用次数查询结果 - 已达上限
        mock_user_usage_result = Mock()
        mock_user_usage_result.scalar = Mock(return_value=1)  # 用户已使用1次，达到上限
        
        # 设置execute方法的side_effect来处理多次调用
        # 顺序：优惠券查询、总使用次数查询、用户使用次数查询
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_total_usage_result, mock_user_usage_result]
        
        # 创建验证请求
        request = CouponValidateRequest(
            code="TEST2024",
            order_amount=Decimal('100.00')
        )
        user_id = uuid4()
        
        # 执行测试
        result = await coupon_service.validate_coupon(request, user_id)
        
        # 验证结果
        assert result.is_valid is False
        assert "用户使用次数已达上限" in result.message
    
    @pytest.mark.asyncio
    async def test_get_coupon_statistics_success(self, coupon_service, test_coupon, mock_db_session):
        """测试获取优惠券统计信息"""
        # 创建一个新的优惠券对象，确保所有字段都是实际值
        from app.models.coupon import Coupon
        from decimal import Decimal
        
        # 创建一个真实的Coupon对象而不是Mock
        from datetime import datetime, timedelta
        now = datetime.now()
        real_coupon = Coupon(
            id=1,
            code="TEST2024",
            name="测试优惠券",
            discount_type="percentage",
            discount_value=Decimal('20.0'),
            usage_limit=100,
            used_count=10,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=30),
            is_active=True,
            min_order_amount=Decimal('0.00'),
            max_discount_amount=Decimal('50.00')
        )
        
        # 模拟优惠券查询 - 直接返回真实对象
        mock_coupon_result = Mock()
        mock_coupon_result.scalar_one_or_none = Mock(return_value=real_coupon)
        
        # 模拟统计查询结果
        mock_stats_result = Mock()
        mock_stats = Mock()
        mock_stats.total_usage = 10
        mock_stats.total_discount = 500.0
        mock_stats.unique_users = 5
        mock_stats_result.first.return_value = mock_stats
        
        # 设置execute方法的side_effect来返回不同的mock对象
        mock_db_session.execute.side_effect = [mock_coupon_result, mock_stats_result]
        
        # 执行测试
        result = await coupon_service.get_coupon_statistics(1)
        
        # 验证结果
        assert 'coupon_info' in result
        assert 'usage_stats' in result
        assert result['coupon_info']['code'] == "TEST2024"
        assert result['usage_stats']['total_usage'] == 10
        assert result['usage_stats']['unique_users'] == 5
        assert result['usage_stats']['total_discount'] == 500.0
        assert result['usage_stats']['remaining_usage'] == 90  # 100 - 10 = 90
    
    def test_calculate_discount_percentage(self, coupon_service, test_coupon):
        """测试计算百分比折扣"""
        # 执行测试
        discount = coupon_service._calculate_discount(
            test_coupon, 
            Decimal('200.00')
        )
        
        # 验证结果（20%折扣，最大50元）
        assert discount == 40.0  # 200 * 0.2 = 40
    
    def test_calculate_discount_fixed_amount(self, coupon_service):
        """测试计算固定金额折扣"""
        # 创建固定金额优惠券
        fixed_coupon = Coupon(
            discount_type="fixed_amount",
            discount_value=Decimal('30.00'),
            max_discount_amount=None
        )
        
        # 执行测试
        discount = coupon_service._calculate_discount(
            fixed_coupon, 
            Decimal('100.00')
        )
        
        # 验证结果
        assert discount == 30.0
    
    def test_calculate_discount_with_max_limit(self, coupon_service, test_coupon):
        """测试计算折扣时的最大限制"""
        # 执行测试（订单金额很大，但有最大折扣限制）
        discount = coupon_service._calculate_discount(
            test_coupon, 
            Decimal('1000.00')
        )
        
        # 验证结果（20%折扣应该是200，但最大限制50）
        assert discount == 50.0