"""认证API集成测试"""

import pytest
import pytest_asyncio
from httpx import AsyncClient
from fastapi.testclient import TestClient

from app.models.user import User
from app.core.security import verify_token


class TestAuthAPI:
    """认证API集成测试类"""

    def test_register_user_success(self, client: TestClient, user_data):
        """测试用户注册 - 成功"""
        print(f"\n=== 调试信息 ===")
        print(f"User data: {user_data}")
        print(f"Client base URL: {client.base_url}")
        
        response = client.post("/api/v1/auth/register", json=user_data)
        
        # 临时调试：打印响应内容
        print(f"Response status: {response.status_code}")
        print(f"Response headers: {dict(response.headers)}")
        print(f"Response content: {response.content}")
        try:
            response_json = response.json()
            print(f"Response JSON: {response_json}")
        except Exception as e:
            print(f"Cannot parse response as JSON: {e}")
        
        if response.status_code != 201:
            print(f"\n=== 错误详情 ===")
            print(f"Expected: 201, Got: {response.status_code}")
            if response.status_code == 500:
                try:
                    error_detail = response.json()
                    print(f"Error detail: {error_detail}")
                except:
                    print(f"Raw error content: {response.text}")
        
        assert response.status_code == 201
        data = response.json()
        
        assert "user" in data
        assert "message" in data
        assert data["user"]["email"] == user_data["email"]
        assert data["user"]["username"] == user_data["username"]
        assert data["user"]["role"] == user_data["role"]
        assert data["user"]["is_active"] is True
        assert "id" in data["user"]
        assert "created_at" in data["user"]
        assert "password" not in data["user"]  # 密码不应该返回

    def test_register_user_invalid_email(self, client: TestClient, user_data):
        """测试用户注册 - 无效邮箱"""
        user_data["email"] = "invalid-email"
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 422

    def test_register_user_weak_password(self, client: TestClient, user_data):
        """测试用户注册 - 弱密码"""
        # CHANGED: 修复弱密码测试
        # 为什么出错: 密码"123"长度不足8位，被Pydantic验证拦截返回422，而不是密码强度检查返回400
        # 为什么这样修复: 使用长度符合要求但强度不足的密码（只有小写字母），让密码强度检查生效
        user_data["password"] = "weakpassword"
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 400
        data = response.json()
        assert "密码强度不足" in data["detail"]

    def test_register_user_duplicate_email(self, client: TestClient, test_user, user_data):
        """测试用户注册 - 邮箱重复"""
        # CHANGED: 修复状态码期望
        # 为什么出错: 邮箱重复应该返回409 Conflict而不是400 Bad Request
        # 为什么这样修复: 409更符合HTTP标准，表示资源冲突
        user_data["email"] = test_user.email
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 409
        data = response.json()
        assert "邮箱已被注册" in data["detail"]

    def test_register_user_duplicate_username(self, client: TestClient, test_user, user_data):
        """测试用户注册 - 用户名重复"""
        # CHANGED: 修复状态码期望
        # 为什么出错: 用户名重复应该返回409 Conflict而不是400 Bad Request
        # 为什么这样修复: 409更符合HTTP标准，表示资源冲突
        user_data["username"] = test_user.username
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 409
        data = response.json()
        assert "用户名已被使用" in data["detail"]

    @pytest.mark.asyncio
    async def test_login_user_success(self, async_client: AsyncClient, test_user, login_data):
        """测试用户登录 - 成功"""
        response = await async_client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "access_token" in data
        assert "refresh_token" in data
        assert "token_type" in data
        assert "user" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == test_user.email
        assert data["user"]["username"] == test_user.username
        
        # 验证令牌有效性
        access_payload = verify_token(data["access_token"])
        assert access_payload["sub"] == str(test_user.id)
        assert access_payload["type"] == "access"

        refresh_payload = verify_token(data["refresh_token"], token_type="refresh")
        assert refresh_payload["sub"] == str(test_user.id)
        assert refresh_payload["type"] == "refresh"

    def test_login_user_invalid_email(self, client: TestClient):
        """测试用户登录 - 无效邮箱"""
        login_data = {
            "email": "nonexistent@example.com",
            "password": "password123"
        }
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 401
        data = response.json()
        assert "邮箱或密码错误" in data["detail"]

    def test_login_user_invalid_password(self, client: TestClient, test_user):
        """测试用户登录 - 无效密码"""
        login_data = {
            "email": test_user.email,
            "password": "wrongpassword"
        }
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 401
        data = response.json()
        assert "邮箱或密码错误" in data["detail"]

    def test_login_inactive_user(self, client: TestClient, inactive_user):
        """测试用户登录 - 用户未激活"""
        # CHANGED: 修复同步TestClient与异步服务的兼容性问题
        # 为什么出错: UserService期望AsyncSession，现在TestClient也使用异步数据库会话
        # 为什么这样修复: 恢复使用异步inactive_user fixture，因为TestClient现在兼容异步服务
        login_data = {
            "email": inactive_user.email,
            "password": "InactivePassword123!"  # 修复密码匹配问题
        }
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 403
        data = response.json()
        assert "用户账户未激活" in data["detail"]

    @pytest.mark.asyncio
    async def test_refresh_token_success(self, async_client: AsyncClient, test_user, login_data):
        """测试刷新令牌 - 成功"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        
        assert login_response.status_code == 200
        login_data_response = login_response.json()
        
        refresh_token = login_data_response["refresh_token"]
        
        # 刷新令牌
        refresh_data = {"refresh_token": refresh_token}
        response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "access_token" in data
        assert "token_type" in data
        assert data["token_type"] == "bearer"
        
        # 新的访问令牌应该不同于原来的
        assert data["access_token"] != login_data_response["access_token"]
        
        # 验证新令牌有效性
        payload = verify_token(data["access_token"])
        assert payload["sub"] == str(test_user.id)
        assert payload["type"] == "access"

    def test_refresh_token_invalid(self, client: TestClient):
        """测试刷新令牌 - 无效令牌"""
        refresh_data = {"refresh_token": "invalid_token"}
        response = client.post("/api/v1/auth/refresh", json=refresh_data)
        
        assert response.status_code == 401
        data = response.json()
        assert "无效的刷新令牌" in data["detail"]

    @pytest.mark.asyncio
    async def test_logout_success(self, async_client: AsyncClient, test_user, login_data):
        """测试用户登出 - 成功"""
        # CHANGED: 修复logout路由需要认证令牌的问题
        # 为什么出错: logout路由需要current_user依赖，必须提供Authorization header
        # 为什么这样修复: 添加Authorization header以通过认证
        
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        refresh_token = login_data_response["refresh_token"]
        access_token = login_data_response["access_token"]
        
        # 登出（需要提供Authorization header）
        logout_data = {"refresh_token": refresh_token}
        headers = {"Authorization": f"Bearer {access_token}"}
        response = await async_client.post("/api/v1/auth/logout", json=logout_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "登出成功" in data["message"]
        
        # 尝试使用已撤销的刷新令牌应该失败
        refresh_data = {"refresh_token": refresh_token}
        refresh_response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_current_user_success(self, async_client: AsyncClient, test_user, login_data):
        """测试获取当前用户信息 - 成功"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        access_token = login_data_response["access_token"]
        
        # 获取用户信息
        headers = {"Authorization": f"Bearer {access_token}"}
        response = await async_client.get("/api/v1/auth/me", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["email"] == test_user.email
        assert data["username"] == test_user.username
        assert data["role"] == test_user.role
        assert data["is_active"] == test_user.is_active
        assert "id" in data
        assert "created_at" in data

    def test_get_current_user_no_token(self, client: TestClient):
        """测试获取当前用户信息 - 无令牌"""
        response = client.get("/api/v1/auth/me")
        
        assert response.status_code == 401
        data = response.json()
        assert "未提供认证令牌" in data["detail"]

    def test_get_current_user_invalid_token(self, client: TestClient):
        """测试获取当前用户信息 - 无效令牌"""
        headers = {"Authorization": "Bearer invalid_token"}
        response = client.get("/api/v1/auth/me", headers=headers)
        
        assert response.status_code == 401
        data = response.json()
        assert "无效的认证令牌" in data["detail"]

    @pytest.mark.asyncio
    async def test_change_password_success(self, async_client: AsyncClient, test_user, login_data):
        """测试修改密码 - 成功"""
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        assert login_response.status_code == 200
        login_data_response = login_response.json()
        access_token = login_data_response["access_token"]
        
        # 修改密码
        change_password_data = {
            "old_password": login_data["password"],
            "new_password": "NewPassword123!"
        }
        headers = {"Authorization": f"Bearer {access_token}"}
        response = await async_client.put("/api/v1/auth/change-password", json=change_password_data, headers=headers)
        
        print(f"Change password response status: {response.status_code}")
        print(f"Change password response content: {response.text}")
        assert response.status_code == 200
        data = response.json()
        assert "密码修改成功" in data["message"]
        
        # 使用新密码登录
        new_login_data = {
            "email": test_user.email,
            "password": "NewPassword123!"
        }
        new_login_response = await async_client.post("/api/v1/auth/login", json=new_login_data)
        assert new_login_response.status_code == 200

    @pytest.mark.asyncio
    async def test_change_password_wrong_current_password(self, async_client: AsyncClient, test_user, login_data):
        """测试修改密码 - 当前密码错误"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        access_token = login_data_response["access_token"]
        
        # 修改密码（当前密码错误）
        change_password_data = {
            "old_password": "wrongpassword",
            "new_password": "newpassword123"
        }
        headers = {"Authorization": f"Bearer {access_token}"}
        response = await async_client.put("/api/v1/auth/change-password", json=change_password_data, headers=headers)
        
        assert response.status_code == 400
        data = response.json()
        assert "旧密码错误" in data["detail"]

    @pytest.mark.asyncio
    async def test_verify_token_success(self, async_client: AsyncClient, test_user, login_data):
        """测试验证令牌 - 成功"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        # 先登录获取令牌
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        access_token = login_data_response["access_token"]
        
        # 验证令牌 - CHANGED: 修改为POST方法，因为路由定义为POST
        headers = {"Authorization": f"Bearer {access_token}"}
        response = await async_client.post("/api/v1/auth/verify-token", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is True
        assert data["user_id"] == str(test_user.id)

    def test_verify_token_invalid(self, client: TestClient):
        """测试验证令牌 - 无效令牌"""
        headers = {"Authorization": "Bearer invalid_token"}
        # CHANGED: 修改为POST方法，因为路由定义为POST
        response = client.post("/api/v1/auth/verify-token", headers=headers)
        
        assert response.status_code == 401

    def test_check_email_available(self, client: TestClient):
        """测试检查邮箱可用性 - 可用"""
        response = client.get("/api/v1/auth/check-email/available@example.com")
        
        assert response.status_code == 200
        data = response.json()
        assert data["available"] is True

    @pytest.mark.asyncio
    async def test_check_email_unavailable(self, async_client: AsyncClient, test_user):
        """测试检查邮箱可用性 - 不可用"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        response = await async_client.get(f"/api/v1/auth/check-email/{test_user.email}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["available"] is False

    def test_check_username_available(self, client: TestClient):
        """测试检查用户名可用性 - 可用"""
        response = client.get("/api/v1/auth/check-username/availableuser")
        
        assert response.status_code == 200
        data = response.json()
        assert data["available"] is True

    @pytest.mark.asyncio
    async def test_check_username_unavailable(self, async_client: AsyncClient, test_user):
        """测试检查用户名可用性 - 不可用"""
        # CHANGED: 修复异步fixture依赖问题
        # 为什么出错: test_user是异步fixture，但使用同步client导致用户未保存到数据库
        # 为什么这样修复: 使用async_client确保异步fixture正确工作
        
        response = await async_client.get(f"/api/v1/auth/check-username/{test_user.username}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["available"] is False


class TestAuthAPIAsync:
    """认证API异步集成测试类"""

    @pytest.mark.asyncio
    async def test_register_and_login_flow(self, async_client: AsyncClient, user_data):
        """测试注册和登录流程"""
        # 注册用户
        register_response = await async_client.post("/api/v1/auth/register", json=user_data)
        assert register_response.status_code == 201
        
        # 登录用户
        login_data = {
            "email": user_data["email"],
            "password": user_data["password"]
        }
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        assert login_response.status_code == 200
        
        login_data_response = login_response.json()
        assert "access_token" in login_data_response
        assert "refresh_token" in login_data_response

    @pytest.mark.asyncio
    async def test_token_refresh_flow(self, async_client: AsyncClient, test_user, login_data):
        """测试令牌刷新流程"""
        # 登录
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        
        # 刷新令牌
        refresh_data = {"refresh_token": login_data_response["refresh_token"]}
        refresh_response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == 200
        
        # 使用新令牌访问受保护资源
        new_access_token = refresh_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {new_access_token}"}
        me_response = await async_client.get("/api/v1/auth/me", headers=headers)
        assert me_response.status_code == 200

    @pytest.mark.asyncio
    async def test_logout_flow(self, async_client: AsyncClient, test_user, login_data):
        """测试登出流程"""
        # 登录
        login_response = await async_client.post("/api/v1/auth/login", json=login_data)
        login_data_response = login_response.json()
        access_token = login_data_response["access_token"]
        
        # 登出
        logout_data = {"refresh_token": login_data_response["refresh_token"]}
        headers = {"Authorization": f"Bearer {access_token}"}
        logout_response = await async_client.post("/api/v1/auth/logout", json=logout_data, headers=headers)
        assert logout_response.status_code == 200
        
        # 尝试使用已撤销的刷新令牌
        refresh_data = {"refresh_token": login_data_response["refresh_token"]}
        refresh_response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == 401