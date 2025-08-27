"""安全模块单元测试"""

import pytest
from datetime import datetime, timedelta
from uuid import uuid4
from jose import jwt, JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    verify_token,
    get_password_hash,
    verify_password
)
from app.core.config import settings
from app.core.exceptions import InvalidCredentialsException


class TestPasswordSecurity:
    """密码安全测试类"""

    def test_password_hashing(self):
        """测试密码哈希"""
        password = "testpassword123"
        hashed = get_password_hash(password)
        
        # 哈希后的密码应该不同于原密码
        assert hashed != password
        # 哈希后的密码应该是字符串
        assert isinstance(hashed, str)
        # 哈希后的密码长度应该大于原密码
        assert len(hashed) > len(password)

    def test_password_verification_success(self):
        """测试密码验证 - 成功"""
        password = "testpassword123"
        hashed = get_password_hash(password)
        
        # 验证正确密码
        assert verify_password(password, hashed) is True

    def test_password_verification_failure(self):
        """测试密码验证 - 失败"""
        password = "testpassword123"
        wrong_password = "wrongpassword"
        hashed = get_password_hash(password)
        
        # 验证错误密码
        assert verify_password(wrong_password, hashed) is False

    def test_different_passwords_different_hashes(self):
        """测试不同密码产生不同哈希"""
        password1 = "password123"
        password2 = "password456"
        
        hash1 = get_password_hash(password1)
        hash2 = get_password_hash(password2)
        
        assert hash1 != hash2

    def test_same_password_different_hashes(self):
        """测试相同密码产生不同哈希（由于盐值）"""
        password = "testpassword123"
        
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        # 由于使用了随机盐值，相同密码的哈希应该不同
        assert hash1 != hash2
        # 但都应该能验证原密码
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True


class TestJWTTokens:
    """JWT令牌测试类"""

    def test_create_access_token(self):
        """测试创建访问令牌"""
        user_id = uuid4()
        token = create_access_token(user_id)
        
        assert isinstance(token, str)
        assert len(token) > 0
        
        # 验证令牌内容
        payload = verify_token(token)
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "access"
        assert "exp" in payload
        assert "iat" in payload

    def test_create_refresh_token(self):
        """测试创建刷新令牌"""
        user_id = uuid4()
        token = create_refresh_token(user_id)
        
        assert isinstance(token, str)
        assert len(token) > 0
        
        # CHANGED: 修复令牌类型验证
        # 为什么出错: verify_token默认验证access类型，但这里是refresh令牌
        # 为什么这样修复: 传入正确的token_type参数
        payload = verify_token(token, token_type="refresh")
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"
        assert "exp" in payload
        assert "iat" in payload

    def test_access_token_expiration(self):
        """测试访问令牌过期时间"""
        user_id = uuid4()
        token = create_access_token(user_id)
        
        payload = verify_token(token)
        exp_timestamp = payload["exp"]
        iat_timestamp = payload["iat"]
        
        # 计算令牌有效期（分钟）
        duration_minutes = (exp_timestamp - iat_timestamp) / 60
        
        # 访问令牌应该在15-30分钟之间过期
        assert 10 <= duration_minutes <= 35

    def test_refresh_token_expiration(self):
        """测试刷新令牌过期时间"""
        user_id = uuid4()
        token = create_refresh_token(user_id)
        
        # CHANGED: 修复令牌类型验证
        # 为什么出错: verify_token默认验证access类型，但这里是refresh令牌
        # 为什么这样修复: 传入正确的token_type参数
        payload = verify_token(token, token_type="refresh")
        exp_timestamp = payload["exp"]
        iat_timestamp = payload["iat"]
        
        # 计算令牌有效期（天）
        duration_days = (exp_timestamp - iat_timestamp) / (60 * 60 * 24)
        
        # CHANGED: 修复刷新令牌过期时间断言
        # 为什么出错: 配置文件中REFRESH_TOKEN_EXPIRE_DAYS设置为30天，但测试期望7天
        # 为什么这样修复: 更新断言范围匹配实际配置的30天
        assert 29 <= duration_days <= 31

    def test_verify_valid_token(self):
        """测试验证有效令牌"""
        user_id = uuid4()
        token = create_access_token(user_id)
        
        payload = verify_token(token)
        
        assert payload is not None
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "access"

    def test_verify_invalid_token(self):
        """测试验证无效令牌"""
        invalid_token = "invalid.token.here"
        
        with pytest.raises(InvalidCredentialsException):
            verify_token(invalid_token)

    def test_verify_expired_token(self):
        """测试验证过期令牌"""
        user_id = uuid4()
        
        # 创建一个已过期的令牌
        expired_time = datetime.utcnow() - timedelta(minutes=1)
        payload = {
            "sub": str(user_id),
            "type": "access",
            "exp": expired_time,
            "iat": expired_time - timedelta(minutes=15)
        }
        
        # 使用HS256算法创建过期令牌
        expired_token = jwt.encode(
            payload, 
            settings.SECRET_KEY, 
            algorithm="HS256"
        )
        
        with pytest.raises(InvalidCredentialsException):
            verify_token(expired_token)

    def test_verify_token_wrong_type(self):
        """测试验证错误类型的令牌"""
        user_id = uuid4()
        
        # 创建一个类型错误的令牌
        payload = {
            "sub": str(user_id),
            "type": "invalid_type",
            "exp": datetime.utcnow() + timedelta(minutes=15),
            "iat": datetime.utcnow()
        }
        
        wrong_type_token = jwt.encode(
            payload, 
            settings.SECRET_KEY, 
            algorithm="HS256"
        )
        
        # CHANGED: 修复令牌类型验证测试
        # 为什么出错: verify_token会检查令牌类型，类型不匹配会抛出异常
        # 为什么这样修复: 应该期望抛出InvalidCredentialsException异常
        with pytest.raises(InvalidCredentialsException):
            verify_token(wrong_type_token)

    def test_token_uniqueness(self):
        """测试令牌唯一性"""
        user_id = uuid4()
        
        token1 = create_access_token(user_id)
        # CHANGED: 修复令牌唯一性测试
        # 为什么出错: 两个令牌在同一秒内生成，时间戳相同导致令牌相同
        # 为什么这样修复: 添加时间延迟确保时间戳不同
        import time
        time.sleep(1)  # 等待1秒确保时间戳不同
        token2 = create_access_token(user_id)
        
        # 即使是同一用户，生成的令牌也应该不同（由于时间戳）
        assert token1 != token2

    def test_different_users_different_tokens(self):
        """测试不同用户生成不同令牌"""
        user_id1 = uuid4()
        user_id2 = uuid4()
        
        token1 = create_access_token(user_id1)
        token2 = create_access_token(user_id2)
        
        assert token1 != token2
        
        payload1 = verify_token(token1)
        payload2 = verify_token(token2)
        
        assert payload1["sub"] != payload2["sub"]

    def test_token_algorithm_fallback(self):
        """测试令牌算法回退机制"""
        user_id = uuid4()
        
        # 测试访问令牌
        access_token = create_access_token(user_id)
        access_payload = verify_token(access_token)
        assert access_payload["sub"] == str(user_id)
        
        # CHANGED: 修复刷新令牌验证
        # 为什么出错: verify_token默认验证access类型，但这里是refresh令牌
        # 为什么这样修复: 传入正确的token_type参数
        refresh_token = create_refresh_token(user_id)
        refresh_payload = verify_token(refresh_token, token_type="refresh")
        assert refresh_payload["sub"] == str(user_id)

    def test_custom_expiration_time(self):
        """测试自定义过期时间"""
        user_id = uuid4()
        custom_expires = timedelta(hours=2)
        
        token = create_access_token(user_id, expires_delta=custom_expires)
        payload = verify_token(token)
        
        exp_timestamp = payload["exp"]
        iat_timestamp = payload["iat"]
        
        # 计算令牌有效期（小时）
        duration_hours = (exp_timestamp - iat_timestamp) / (60 * 60)
        
        # 应该接近2小时
        assert 1.9 <= duration_hours <= 2.1