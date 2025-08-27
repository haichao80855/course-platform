"""安全相关功能模块

包含密码哈希、验证、JWT令牌生成和验证等安全功能
"""

import secrets
import time
import random
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Union

from passlib.context import CryptContext
from jose import JWTError, jwt
from pydantic import ValidationError

from app.core.config import settings
from app.core.exceptions import InvalidCredentialsException


# 密码上下文配置
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_access_token(
    subject: Union[str, Any], expires_delta: Optional[timedelta] = None
) -> str:
    """创建访问令牌
    
    Args:
        subject: 令牌主题（通常是用户ID）
        expires_delta: 过期时间增量，如果为None则使用默认值
        
    Returns:
        str: JWT访问令牌
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    
    # CHANGED: 添加随机数和纳秒级时间戳确保令牌唯一性
    # 为什么出错: JWT令牌在同一秒内生成时可能完全相同，导致刷新令牌测试失败
    # 为什么这样修复: 添加随机数(jti)和纳秒级时间戳确保每个令牌都是唯一的
    now = datetime.utcnow()
    to_encode = {
        "exp": expire, 
        "sub": str(subject), 
        "type": "access", 
        "iat": now,
        "jti": f"{int(time.time_ns())}-{random.randint(1000, 9999)}"  # 唯一标识符
    }
    
    # 使用RS256算法和私钥签名
    try:
        private_key = settings.jwt_private_key
        encoded_jwt = jwt.encode(
            to_encode, private_key, algorithm=settings.ALGORITHM
        )
    except Exception:
        # 如果RS256密钥不可用，回退到HS256
        encoded_jwt = jwt.encode(
            to_encode, settings.SECRET_KEY, algorithm="HS256"
        )
    
    return encoded_jwt


def create_refresh_token(
    subject: Union[str, Any], expires_delta: Optional[timedelta] = None
) -> str:
    """创建刷新令牌
    
    Args:
        subject: 令牌主题（通常是用户ID）
        expires_delta: 过期时间增量，如果为None则使用默认值
        
    Returns:
        str: JWT刷新令牌
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
    
    # CHANGED: 添加随机数和纳秒级时间戳确保令牌唯一性
    # 为什么出错: JWT令牌在同一秒内生成时可能完全相同，导致刷新令牌测试失败
    # 为什么这样修复: 添加随机数(jti)和纳秒级时间戳确保每个令牌都是唯一的
    now = datetime.utcnow()
    to_encode = {
        "exp": expire, 
        "sub": str(subject), 
        "type": "refresh", 
        "iat": now,
        "jti": f"{int(time.time_ns())}-{random.randint(1000, 9999)}"  # 唯一标识符
    }
    
    # 使用RS256算法和私钥签名
    try:
        private_key = settings.jwt_private_key
        encoded_jwt = jwt.encode(
            to_encode, private_key, algorithm=settings.ALGORITHM
        )
    except Exception:
        # 如果RS256密钥不可用，回退到HS256
        encoded_jwt = jwt.encode(
            to_encode, settings.SECRET_KEY, algorithm="HS256"
        )
    
    return encoded_jwt


def verify_token(token: str, token_type: str = "access") -> Dict[str, Any]:
    """验证JWT令牌
    
    Args:
        token: JWT令牌字符串
        token_type: 令牌类型（access或refresh）
        
    Returns:
        Dict[str, Any]: 解码后的令牌载荷
        
    Raises:
        InvalidCredentialsException: 令牌验证失败
    """
    try:
        # 尝试使用RS256算法和公钥验证
        try:
            public_key = settings.jwt_public_key
            payload = jwt.decode(
                token, public_key, algorithms=[settings.ALGORITHM]
            )
        except Exception:
            # 如果RS256验证失败，尝试HS256
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=["HS256"]
            )
        
        # 检查令牌类型
        if payload.get("type") != token_type:
            raise InvalidCredentialsException("令牌类型不匹配")
            
        # 检查过期时间
        exp = payload.get("exp")
        if exp is None or datetime.utcnow() > datetime.fromtimestamp(exp):
            raise InvalidCredentialsException("令牌已过期")
            
        return payload
    except (JWTError, ValidationError):
        raise InvalidCredentialsException("无效的令牌")


def get_password_hash(password: str) -> str:
    """生成密码哈希
    
    Args:
        password: 明文密码
        
    Returns:
        str: 哈希后的密码
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码
    
    Args:
        plain_password: 明文密码
        hashed_password: 哈希后的密码
        
    Returns:
        bool: 密码是否匹配
    """
    return pwd_context.verify(plain_password, hashed_password)


def generate_password_reset_token(email: str) -> str:
    """生成密码重置令牌
    
    Args:
        email: 用户邮箱
        
    Returns:
        str: 密码重置令牌
    """
    delta = timedelta(hours=settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS)
    now = datetime.utcnow()
    expires = now + delta
    exp = expires.timestamp()
    encoded_jwt = jwt.encode(
        {"exp": exp, "nbf": now, "sub": email, "type": "password_reset"},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    return encoded_jwt


def verify_password_reset_token(token: str) -> Optional[str]:
    """验证密码重置令牌
    
    Args:
        token: 密码重置令牌
        
    Returns:
        Optional[str]: 用户邮箱，验证失败返回None
    """
    try:
        decoded_token = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        
        # 检查令牌类型
        if decoded_token.get("type") != "password_reset":
            return None
            
        return decoded_token["sub"]
    except JWTError:
        return None


def generate_random_token(length: int = 32) -> str:
    """生成随机令牌
    
    Args:
        length: 令牌长度
        
    Returns:
        str: 随机令牌
    """
    return secrets.token_urlsafe(length)


def is_password_strong(password: str) -> bool:
    """检查密码强度
    
    Args:
        password: 密码字符串
        
    Returns:
        bool: 密码是否足够强
    """
    if len(password) < 8:
        return False
    
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_special = any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password)
    
    return sum([has_upper, has_lower, has_digit, has_special]) >= 3