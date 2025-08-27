"""用户服务层"""

import re
from typing import Optional, Dict, Any, Union
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from app.models.user import User, RefreshToken
from app.schemas.user import UserCreate, UserUpdate
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token
)
from app.core.exceptions import (
    UserAlreadyExistsException,
    EmailAlreadyExistsException,
    UsernameAlreadyExistsException,
    UserNotFoundException,
    InvalidCredentialsException,
    WeakPasswordException,
    CurrentPasswordIncorrectException,
    InvalidTokenException,
    RefreshTokenNotFoundException
)


class UserService:
    """用户服务类"""
    
    def __init__(self, db: AsyncSession):
        """初始化用户服务
        
        Args:
            db: 数据库会话
        """
        self.db = db
    
    async def get_user_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户
        
        Args:
            email: 用户邮箱
            
        Returns:
            用户对象或None
        """
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()
    
    async def get_user_by_username(self, username: str) -> Optional[User]:
        """根据用户名获取用户
        
        Args:
            username: 用户名
            
        Returns:
            用户对象或None
        """
        result = await self.db.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()
    
    async def get_user_by_id(self, user_id: Union[int, UUID, str]) -> Optional[User]:
        """根据ID获取用户
        
        Args:
            user_id: 用户ID
            
        Returns:
            用户对象或None
        """
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def create_user(self, user_data: UserCreate) -> User:
        """创建新用户
        
        Args:
            user_data: 用户创建数据
            
        Returns:
            创建的用户对象
            
        Raises:
            EmailAlreadyExistsException: 邮箱已存在
            UsernameAlreadyExistsException: 用户名已存在
            WeakPasswordException: 密码强度不足
        """
        # 检查邮箱是否已存在
        existing_user = await self.get_user_by_email(user_data.email)
        if existing_user:
            raise EmailAlreadyExistsException()
        
        # 检查用户名是否已存在
        existing_user = await self.get_user_by_username(user_data.username)
        if existing_user:
            raise UsernameAlreadyExistsException()
        
        # 检查密码强度
        if not self._check_password_strength(user_data.password):
            raise WeakPasswordException()
        
        # 创建用户
        hashed_password = get_password_hash(user_data.password)
        user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            role=user_data.role or "student",
            is_active=True
        )
        
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        
        return user
    
    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """验证用户凭据
        
        Args:
            email: 用户邮箱
            password: 密码
            
        Returns:
            验证成功的用户对象或None
        """
        user = await self.get_user_by_email(email)
        if not user:
            return None
        
        if not verify_password(password, user.hashed_password):
            return None
        
        return user
    
    async def generate_tokens(self, user_id: Union[int, UUID, str]) -> Dict[str, str]:
        """生成访问令牌和刷新令牌
        
        Args:
            user_id: 用户ID
            
        Returns:
            包含访问令牌和刷新令牌的字典
        """
        access_token = create_access_token(user_id)
        refresh_token = create_refresh_token(user_id)
        
        # 将刷新令牌保存到数据库
        from datetime import datetime, timedelta
        from app.core.config import settings
        
        # 计算刷新令牌过期时间
        expires_at = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        # CHANGED: 修改刷新令牌保存逻辑，不自动提交事务
        # 为什么出错：在同一个数据库会话中多次提交事务会导致冲突
        # 为什么这样修复：让调用方控制事务的提交，避免事务冲突
        
        # 保存刷新令牌到数据库（不提交事务）
        refresh_token_record = RefreshToken(
            user_id=user_id,
            token=refresh_token,
            expires_at=expires_at
        )
        self.db.add(refresh_token_record)
        # 注意：不在这里提交事务，由调用方控制
        
        # 从配置中获取访问令牌过期时间（默认30分钟）
        expires_in = int(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)  # 转换为秒
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": expires_in
        }
    
    async def refresh_access_token(self, refresh_token: str) -> Dict[str, str]:
        """刷新访问令牌
        
        Args:
            refresh_token: 刷新令牌
            
        Returns:
            新的令牌对
            
        Raises:
            InvalidTokenException: 无效的刷新令牌
        """
        # CHANGED: 修复令牌验证逻辑
        # 问题原因：verify_token需要指定token_type为"refresh"，且需要正确处理None返回值
        # 修复方法：指定token_type并检查返回值
        try:
            payload = verify_token(refresh_token, token_type="refresh")
            if payload is None:
                raise InvalidTokenException("无效的刷新令牌")
                
            user_id = UUID(payload.get("sub"))
            
            # 验证用户是否存在
            user = await self.get_user_by_id(user_id)
            if not user:
                raise InvalidTokenException("用户不存在")
            
            # 生成新的令牌对
            return await self.generate_tokens(user_id)
            
        except Exception:
            raise InvalidTokenException("无效的刷新令牌")
    
    async def revoke_refresh_token(self, refresh_token: str) -> bool:
        """撤销刷新令牌
        
        Args:
            refresh_token: 要撤销的刷新令牌
            
        Returns:
            撤销是否成功
        """
        # CHANGED: 修复令牌验证逻辑
        # 问题原因：verify_token需要指定token_type为"refresh"，且需要正确处理None返回值
        # 修复方法：指定token_type并检查返回值
        try:
            payload = verify_token(refresh_token, token_type="refresh")
            if payload is None:
                return False
                
            user_id = UUID(payload.get("sub"))
            
            # 查找并删除刷新令牌记录
            result = await self.db.execute(
                select(RefreshToken).where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.token == refresh_token
                )
            )
            token_record = result.scalar_one_or_none()
            
            if token_record:
                await self.db.delete(token_record)
                await self.db.commit()
                return True
            
            return False
            
        except Exception:
            return False
    
    async def update_user_password(self, user_id: Union[int, UUID, str], current_password: str, new_password: str) -> User:
        """更新用户密码
        
        Args:
            user_id: 用户ID
            current_password: 当前密码
            new_password: 新密码
            
        Returns:
            更新后的用户对象
            
        Raises:
            UserNotFoundException: 用户不存在
            CurrentPasswordIncorrectException: 当前密码错误
            WeakPasswordException: 新密码强度不足
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            raise UserNotFoundException()
        
        # 验证当前密码
        if not verify_password(current_password, user.hashed_password):
            raise CurrentPasswordIncorrectException()
        
        # 检查新密码强度
        if not self._check_password_strength(new_password):
            raise WeakPasswordException()
        
        # 更新密码
        user.hashed_password = get_password_hash(new_password)
        await self.db.commit()
        await self.db.refresh(user)
        
        return user
    
    def _check_password_strength(self, password: str) -> bool:
        """检查密码强度
        
        Args:
            password: 要检查的密码
            
        Returns:
            密码是否符合强度要求
        """
        # 密码长度至少8位
        if len(password) < 8:
            return False
        
        # 必须包含大写字母
        if not re.search(r'[A-Z]', password):
            return False
        
        # 必须包含小写字母
        if not re.search(r'[a-z]', password):
            return False
        
        # 必须包含数字
        if not re.search(r'\d', password):
            return False
        
        # 必须包含特殊字符
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            return False
        
        return True
    
    async def check_email_availability(self, email: str) -> bool:
        """检查邮箱是否可用
        
        Args:
            email: 要检查的邮箱
            
        Returns:
            邮箱是否可用
        """
        user = await self.get_user_by_email(email)
        return user is None
    
    async def update_password(self, user_id: Union[int, UUID, str], old_password: str, new_password: str) -> bool:
        """更新用户密码（为兼容性保留的方法名）
        
        Args:
            user_id: 用户ID
            old_password: 旧密码
            new_password: 新密码
            
        Returns:
            是否更新成功
            
        Raises:
            UserNotFoundException: 用户不存在
            CurrentPasswordIncorrectException: 当前密码错误
            WeakPasswordException: 新密码强度不足
        """
        # CHANGED: 修复update_password方法，让异常正确传播而不是静默失败
        # 为什么出错：原方法捕获所有异常并返回False，导致密码更新失败但API返回成功
        # 为什么这样修复：让异常正确传播，这样change_password路由可以处理具体的错误
        await self.update_user_password(user_id, old_password, new_password)
        return True
    
    async def revoke_all_tokens(self, user_id: Union[int, UUID, str]) -> bool:
        """撤销用户的所有刷新令牌
        
        Args:
            user_id: 用户ID
            
        Returns:
            是否撤销成功
        """
        # CHANGED: 添加缺失的revoke_all_tokens方法，因为change_password路由调用了此方法
        # 为什么这样修复：密码修改后需要撤销所有现有令牌以确保安全
        try:
            # 删除该用户的所有刷新令牌
            from sqlalchemy import delete
            stmt = delete(RefreshToken).where(RefreshToken.user_id == user_id)
            await self.db.execute(stmt)
            await self.db.commit()
            return True
        except Exception:
            return False
    
    async def check_username_availability(self, username: str) -> bool:
        """检查用户名是否可用
        
        Args:
            username: 要检查的用户名
            
        Returns:
            用户名是否可用
        """
        user = await self.get_user_by_username(username)
        return user is None