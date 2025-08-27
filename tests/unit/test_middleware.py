"""中间件单元测试"""

import time
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException, Request
from datetime import datetime, timedelta


from app.middleware.auth import (
    AuthMiddleware,
    get_current_user,
    get_current_active_user,
    require_auth,
    require_role,
    verify_refresh_token,
    RateLimitMiddleware
)
from app.models.user import User, RefreshToken
from app.core.security import create_access_token, create_refresh_token
from app.core.exceptions import (
    InvalidCredentialsException,
    InactiveUserException,
    InsufficientPermissionsException
)


class TestAuthMiddleware:
    """认证中间件测试类"""

    @pytest.fixture
    def auth_middleware(self, db_session):
        """创建认证中间件实例"""
        return AuthMiddleware(db_session)

    @pytest.fixture
    def mock_request(self):
        """创建模拟请求"""
        request = MagicMock(spec=Request)
        request.headers = {}
        return request

    @pytest.mark.asyncio
    async def test_extract_token_from_header_success(self, auth_middleware, mock_request):
        """测试从请求头提取令牌 - 成功"""
        token = "test_token_123"
        mock_request.headers = {"Authorization": f"Bearer {token}"}

        extracted_token = auth_middleware._extract_token_from_request(mock_request)
        assert extracted_token == token

    @pytest.mark.asyncio
    async def test_extract_token_from_header_no_auth(self, auth_middleware, mock_request):
        """测试从请求头提取令牌 - 无认证头"""
        mock_request.headers = {}

        extracted_token = auth_middleware._extract_token_from_request(mock_request)
        assert extracted_token is None

    @pytest.mark.asyncio
    async def test_extract_token_from_header_invalid_format(self, auth_middleware, mock_request):
        """测试从请求头提取令牌 - 格式无效"""
        mock_request.headers = {"Authorization": "InvalidFormat token"}

        extracted_token = auth_middleware._extract_token_from_request(mock_request)
        assert extracted_token is None

    @pytest.mark.asyncio
    async def test_extract_token_from_header_no_token(self, auth_middleware, mock_request):
        """测试从请求头提取令牌 - 只有Bearer"""
        mock_request.headers = {"Authorization": "Bearer"}

        extracted_token = auth_middleware._extract_token_from_request(mock_request)
        assert extracted_token is None

    @pytest.mark.asyncio
    async def test_get_current_user_from_token_success(self, auth_middleware, test_user):
        """测试从令牌获取当前用户 - 成功"""
        token = create_access_token(test_user.id)

        with patch.object(auth_middleware, '_get_user_by_id', return_value=test_user):
            user = await auth_middleware.get_current_user_from_token(token)
            assert user == test_user

    @pytest.mark.asyncio
    async def test_get_current_user_from_token_invalid_token(self, auth_middleware):
        """测试从令牌获取当前用户 - 无效令牌"""
        invalid_token = "invalid_token"

        with pytest.raises(InvalidCredentialsException):
            await auth_middleware.get_current_user_from_token(invalid_token)

    @pytest.mark.asyncio
    async def test_get_current_user_from_token_user_not_found(self, auth_middleware):
        """测试从令牌获取当前用户 - 用户不存在"""
        # CHANGED: 修复UUID使用问题
        # 为什么出错: 使用uuid4()但没有导入，且User模型使用整数ID
        # 为什么这样修复: 改为使用不存在的整数ID进行测试
        user_id = 999  # 使用不存在的整数ID
        token = create_access_token(user_id)

        with patch.object(auth_middleware, '_get_user_by_id', return_value=None):
            with pytest.raises(InvalidCredentialsException):
                await auth_middleware.get_current_user_from_token(token)

    @pytest.mark.asyncio
    async def test_verify_user_permissions_admin(self, auth_middleware, admin_user):
        """测试验证用户权限 - 管理员"""
        # 管理员应该有所有权限
        auth_middleware.verify_user_permissions(admin_user, "admin")
        auth_middleware.verify_user_permissions(admin_user, "instructor")
        auth_middleware.verify_user_permissions(admin_user, "student")

    @pytest.mark.asyncio
    async def test_verify_user_permissions_instructor(self, auth_middleware, db_session):
        """测试验证用户权限 - 讲师"""
        # CHANGED: 修复User实例ID类型问题
        # 为什么出错: 使用uuid4()作为ID，但User模型的ID字段是Integer类型
        # 为什么这样修复: 改为使用整数ID，符合User模型的定义
        instructor = User(
            id=5,  # 使用整数ID而不是UUID
            email="instructor@example.com",
            username="instructor",
            hashed_password="hashed",
            is_active=True,
            role="instructor"
        )

        # 讲师应该有讲师和学生权限
        auth_middleware.verify_user_permissions(instructor, "instructor")
        auth_middleware.verify_user_permissions(instructor, "student")

        # 讲师不应该有管理员权限
        with pytest.raises(InsufficientPermissionsException):
            auth_middleware.verify_user_permissions(instructor, "admin")

    @pytest.mark.asyncio
    async def test_verify_user_permissions_student(self, auth_middleware, test_user):
        """测试验证用户权限 - 学生"""
        # 学生只应该有学生权限
        auth_middleware.verify_user_permissions(test_user, "student")

        # 学生不应该有其他权限
        with pytest.raises(InsufficientPermissionsException):
            auth_middleware.verify_user_permissions(test_user, "instructor")

        with pytest.raises(InsufficientPermissionsException):
            auth_middleware.verify_user_permissions(test_user, "admin")


class TestAuthDependencies:
    """认证依赖测试类"""

    @pytest.fixture
    def mock_request(self):
        """创建模拟请求"""
        # CHANGED: 添加mock_request fixture
        # 为什么出错: TestAuthDependencies类中的测试需要mock_request但没有定义
        # 为什么这样修复: 在类中添加mock_request fixture以支持测试
        request = MagicMock(spec=Request)
        request.headers = {}
        return request

    @pytest.mark.asyncio
    async def test_get_current_user_success(self, db_session, test_user, mock_request):
        """测试获取当前用户 - 成功"""
        # CHANGED: 修复获取当前用户测试
        # 为什么出错: 测试使用了mock但实际函数直接查询数据库
        # 为什么这样修复: 将用户添加到数据库，直接测试get_current_user函数

        # 将测试用户添加到数据库
        db_session.add(test_user)
        await db_session.commit()
        await db_session.refresh(test_user)

        token = create_access_token(test_user.id)
        mock_request.headers = {"Authorization": f"Bearer {token}"}

        user = await get_current_user(mock_request, db_session)
        assert user.id == test_user.id
        assert user.email == test_user.email

    @pytest.mark.asyncio
    async def test_get_current_user_no_token(self, db_session, mock_request):
        """测试获取当前用户 - 无令牌"""
        mock_request.headers = {}

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(mock_request, db_session)

        assert exc_info.value.status_code == 401
        assert "未提供认证令牌" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_current_active_user_success(self, test_user):
        """测试获取当前活跃用户 - 成功"""
        user = await get_current_active_user(test_user)
        assert user == test_user

    @pytest.mark.asyncio
    async def test_get_current_active_user_inactive(self, inactive_user):
        """测试获取当前活跃用户 - 用户未激活"""
        with pytest.raises(HTTPException) as exc_info:
            await get_current_active_user(inactive_user)

        assert exc_info.value.status_code == 403
        assert "用户账户未激活" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_verify_refresh_token_success(self, db_session, test_user):
        """测试验证刷新令牌 - 成功"""
        # CHANGED: 修复verify_refresh_token测试
        # 为什么出错: 测试使用了mock但实际函数直接查询数据库，需要先将用户添加到数据库
        # 为什么这样修复: 将test_user添加到数据库，然后直接测试verify_refresh_token函数

        # 将测试用户添加到数据库
        db_session.add(test_user)
        await db_session.commit()
        await db_session.refresh(test_user)

        # 创建并保存刷新令牌
        refresh_token = create_refresh_token(test_user.id)
        token_record = RefreshToken(
            user_id=test_user.id,
            token=refresh_token,
            expires_at=datetime.utcnow() + timedelta(days=30)
        )
        db_session.add(token_record)
        await db_session.commit()

        # 验证刷新令牌
        user = await verify_refresh_token(refresh_token, db_session)
        assert user.id == test_user.id
        assert user.email == test_user.email

    @pytest.mark.asyncio
    async def test_verify_refresh_token_invalid(self, db_session):
        """测试验证刷新令牌 - 无效令牌"""
        with pytest.raises(HTTPException) as exc_info:
            await verify_refresh_token("invalid_token", db_session)

        assert exc_info.value.status_code == 401
        assert "无效的刷新令牌" in exc_info.value.detail


class TestAuthDecorators:
    """认证装饰器测试类"""

    @pytest.mark.asyncio
    async def test_require_auth_decorator_success(self, test_user):
        """测试认证装饰器 - 成功"""
        @require_auth
        async def protected_function(current_user: User):
            return f"Hello {current_user.username}"

        result = await protected_function(test_user)
        assert result == f"Hello {test_user.username}"

    @pytest.mark.asyncio
    async def test_require_role_decorator_success(self, admin_user):
        """测试角色装饰器 - 成功"""
        @require_role("admin")
        async def admin_function(current_user: User):
            return f"Admin: {current_user.username}"

        result = await admin_function(admin_user)
        assert result == f"Admin: {admin_user.username}"

    @pytest.mark.asyncio
    async def test_require_role_decorator_insufficient_permissions(self, test_user):
        """测试角色装饰器 - 权限不足"""
        @require_role("admin")
        async def admin_function(current_user: User):
            return f"Admin: {current_user.username}"

        with pytest.raises(HTTPException) as exc_info:
            await admin_function(test_user)

        assert exc_info.value.status_code == 403
        assert "权限不足" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_require_role_decorator_multiple_roles(self, test_user):
        """测试角色装饰器 - 多个角色"""
        @require_role(["student", "instructor"])
        async def student_or_instructor_function(current_user: User):
            return f"User: {current_user.username}"

        result = await student_or_instructor_function(test_user)
        assert result == f"User: {test_user.username}"


class TestRateLimitMiddleware:
    """速率限制中间件测试类"""

    @pytest.fixture
    def rate_limit_middleware(self):
        """创建速率限制中间件实例"""
        return RateLimitMiddleware(max_requests=5, window_seconds=60)

    @pytest.mark.asyncio
    async def test_rate_limit_within_limit(self, rate_limit_middleware):
        """测试速率限制 - 在限制内"""
        client_ip = "192.168.1.1"

        # 在限制内的请求应该被允许
        for i in range(5):
            result = await rate_limit_middleware.is_allowed(client_ip)
            assert result is True

    @pytest.mark.asyncio
    async def test_rate_limit_exceed_limit(self, rate_limit_middleware):
        """测试速率限制 - 超出限制"""
        client_ip = "192.168.1.2"

        # 前5个请求应该被允许
        for i in range(5):
            result = await rate_limit_middleware.is_allowed(client_ip)
            assert result is True

        # 第6个请求应该被拒绝
        result = await rate_limit_middleware.is_allowed(client_ip)
        assert result is False

    @pytest.mark.asyncio
    async def test_rate_limit_different_ips(self, rate_limit_middleware):
        """测试速率限制 - 不同IP"""
        client_ip1 = "192.168.1.3"
        client_ip2 = "192.168.1.4"

        # 不同IP应该有独立的限制
        for i in range(5):
            result1 = await rate_limit_middleware.is_allowed(client_ip1)
            result2 = await rate_limit_middleware.is_allowed(client_ip2)
            assert result1 is True
            assert result2 is True

    @pytest.mark.asyncio
    async def test_rate_limit_reset_after_window(self, rate_limit_middleware):
        """测试速率限制 - 窗口重置后"""
        client_ip = "192.168.1.5"

        # 达到限制
        for i in range(5):
            await rate_limit_middleware.is_allowed(client_ip)

        # 超出限制
        result = await rate_limit_middleware.is_allowed(client_ip)
        assert result is False

        # 模拟时间窗口重置（这里需要根据实际实现调整）
        # 在实际测试中，可能需要使用时间模拟或等待
        with patch('time.time', return_value=time.time() + 61):
            result = await rate_limit_middleware.is_allowed(client_ip)
            assert result is True


class TestAuthMiddlewareIntegration:
    """认证中间件集成测试类"""

    @pytest.fixture
    def mock_request(self):
        """创建模拟请求对象"""
        # CHANGED: 添加mock_request fixture
        # 为什么出错: TestAuthMiddlewareIntegration类缺少mock_request fixture
        # 为什么这样修复: 在类中添加mock_request fixture，使用MagicMock与其他测试类保持一致
        request = MagicMock(spec=Request)
        request.headers = {}
        return request

    @pytest.mark.asyncio
    async def test_full_auth_flow(self, db_session, test_user, mock_request):
        """测试完整认证流程"""
        # CHANGED: 修复完整认证流程测试
        # 为什么出错: 测试使用了mock但实际函数直接查询数据库
        # 为什么这样修复: 将用户添加到数据库，直接测试认证流程

        # 将测试用户添加到数据库
        db_session.add(test_user)
        await db_session.commit()
        await db_session.refresh(test_user)

        # 创建令牌
        access_token = create_access_token(test_user.id)
        mock_request.headers = {"Authorization": f"Bearer {access_token}"}

        # 获取当前用户
        user = await get_current_user(mock_request, db_session)
        assert user.id == test_user.id
        assert user.email == test_user.email

        # 验证用户是活跃的
        active_user = await get_current_active_user(user)
        assert active_user.id == test_user.id

    @pytest.mark.asyncio
    async def test_auth_flow_with_role_check(self, db_session, admin_user, mock_request):
        """测试带角色检查的认证流程"""
        # CHANGED: 修复带角色检查的认证流程测试
        # 为什么出错: 测试使用了mock但实际函数直接查询数据库
        # 为什么这样修复: 将管理员用户添加到数据库，直接测试认证流程

        # 将管理员用户添加到数据库
        db_session.add(admin_user)
        await db_session.commit()
        await db_session.refresh(admin_user)

        access_token = create_access_token(admin_user.id)
        mock_request.headers = {"Authorization": f"Bearer {access_token}"}

        user = await get_current_user(mock_request, db_session)

        # 测试角色装饰器
        @require_role("admin")
        async def admin_only_function(current_user: User):
            return current_user.role

        result = await admin_only_function(user)
        assert result == "admin"