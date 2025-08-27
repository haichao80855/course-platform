"""用户相关数据模型"""

from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class User(Base):
    """用户模型
    
    存储用户基本信息和认证相关数据
    """
    __tablename__ = "users"

    # CHANGED: 将id字段从Integer改为UUID类型，保持与Course模型instructor_id的类型一致
    # 为什么出错：Course模型的instructor_id是UUID类型但User模型的id是Integer类型，导致外键类型不匹配
    # 为什么这样修复：统一使用UUID类型保持数据模型的一致性
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False, comment="用户邮箱")
    username = Column(String(50), unique=True, index=True, nullable=False, comment="用户名")
    hashed_password = Column(String(255), nullable=False, comment="加密后的密码")
    full_name = Column(String(100), nullable=True, comment="用户全名")
    avatar_url = Column(String(500), nullable=True, comment="头像URL")
    bio = Column(Text, nullable=True, comment="个人简介")
    
    # 用户状态
    is_active = Column(Boolean, default=True, nullable=False, comment="是否激活")
    is_verified = Column(Boolean, default=False, nullable=False, comment="是否已验证邮箱")
    is_superuser = Column(Boolean, default=False, nullable=False, comment="是否为超级用户")
    
    # 用户角色 (student, instructor, admin)
    role = Column(String(20), default="student", nullable=False, comment="用户角色")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    last_login_at = Column(DateTime(timezone=True), nullable=True, comment="最后登录时间")
    
    # 关联关系
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', username='{self.username}')>"
    
    @property
    def is_instructor(self) -> bool:
        """检查用户是否为讲师"""
        return self.role == "instructor"
    
    @property
    def is_admin(self) -> bool:
        """检查用户是否为管理员"""
        return self.role == "admin" or self.is_superuser
    
    @property
    def is_student(self) -> bool:
        """检查用户是否为学生"""
        return self.role == "student"


class RefreshToken(Base):
    """刷新令牌模型
    
    存储用户的刷新令牌信息，用于JWT令牌刷新
    """
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    # CHANGED: 将token字段从String(255)改为Text类型
    # 为什么出错：JWT刷新令牌长度通常超过255字符，特别是使用RS256算法时
    # 为什么这样修复：Text类型可以存储更长的字符串，足以容纳JWT令牌
    token = Column(Text, unique=True, index=True, nullable=False, comment="刷新令牌")
    # CHANGED: 将user_id从Integer改为UUID类型，因为User模型的id现在是UUID类型
    # 为什么出错：外键类型与引用表的主键类型不匹配
    # 为什么这样修复：保持外键类型与引用表主键类型的一致性
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    
    # 令牌状态
    is_revoked = Column(Boolean, default=False, nullable=False, comment="是否已撤销")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    expires_at = Column(DateTime(timezone=True), nullable=False, comment="过期时间")
    
    # 关联关系
    user = relationship("User", back_populates="refresh_tokens")
    
    def __repr__(self) -> str:
        return f"<RefreshToken(id={self.id}, user_id={self.user_id}, is_revoked={self.is_revoked})>"
    
    @property
    def is_expired(self) -> bool:
        """检查令牌是否已过期"""
        return datetime.utcnow() > self.expires_at
    
    @property
    def is_valid(self) -> bool:
        """检查令牌是否有效（未撤销且未过期）"""
        return not self.is_revoked and not self.is_expired
    
    def revoke(self) -> None:
        """撤销令牌"""
        self.is_revoked = True