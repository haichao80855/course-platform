"""课程报名相关数据模型"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Boolean, Column, DateTime, Integer, ForeignKey, 
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Enrollment(Base):
    """课程报名模型
    
    存储用户的课程报名信息和学习进度
    """
    __tablename__ = "enrollments"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('progress_percentage >= 0 AND progress_percentage <= 100', name='check_progress_percentage'),
        UniqueConstraint('user_id', 'course_id', name='uq_user_course_enrollment'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    # CHANGED: 将user_id从Integer改为UUID类型，因为User模型的id现在是UUID类型
    # 为什么出错：外键类型与引用表的主键类型不匹配
    # 为什么这样修复：保持外键类型与引用表主键类型的一致性
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="用户ID")
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, comment="课程ID")
    
    # 报名信息
    enrolled_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="报名时间")
    progress_percentage = Column(Integer, default=0, nullable=False, comment="学习进度百分比")
    last_accessed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="最后访问时间")
    
    # 完成状态
    completed = Column(Boolean, default=False, nullable=False, comment="是否已完成")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")
    
    # 关联关系
    user = relationship("User", foreign_keys=[user_id])
    course = relationship("Course", back_populates="enrollments")
    
    def __repr__(self) -> str:
        return f"<Enrollment(id={self.id}, user_id={self.user_id}, course_id={self.course_id}, progress={self.progress_percentage}%)>"
    
    @property
    def is_completed(self) -> bool:
        """检查课程是否已完成"""
        return self.completed
    
    @property
    def is_in_progress(self) -> bool:
        """检查课程是否正在学习中"""
        return self.progress_percentage > 0 and not self.completed
    
    @property
    def is_not_started(self) -> bool:
        """检查课程是否尚未开始"""
        return self.progress_percentage == 0
    
    @property
    def days_since_enrollment(self) -> int:
        """获取报名天数"""
        if not self.enrolled_at:
            return 0
        return (datetime.utcnow() - self.enrolled_at.replace(tzinfo=None)).days
    
    @property
    def days_since_last_access(self) -> Optional[int]:
        """获取距离最后访问的天数"""
        if not self.last_accessed_at:
            return None
        return (datetime.utcnow() - self.last_accessed_at.replace(tzinfo=None)).days
    
    def update_progress(self, percentage: int) -> None:
        """更新学习进度
        
        Args:
            percentage: 进度百分比 (0-100)
        """
        if not 0 <= percentage <= 100:
            raise ValueError("进度百分比必须在0-100之间")
        
        self.progress_percentage = percentage
        self.last_accessed_at = datetime.utcnow()
        
        # 如果进度达到100%，标记为完成
        if percentage == 100 and not self.completed:
            self.completed = True
            self.completed_at = datetime.utcnow()
    
    def mark_as_completed(self) -> None:
        """标记课程为已完成"""
        self.completed = True
        self.completed_at = datetime.utcnow()
        self.progress_percentage = 100
        self.last_accessed_at = datetime.utcnow()
    
    def update_last_access(self) -> None:
        """更新最后访问时间"""
        self.last_accessed_at = datetime.utcnow()
    
    def get_completion_rate(self) -> float:
        """获取完成率（0.0-1.0）"""
        return self.progress_percentage / 100.0
    
    def is_recently_active(self, days: int = 7) -> bool:
        """检查是否在指定天数内有活动
        
        Args:
            days: 天数阈值，默认7天
            
        Returns:
            bool: 是否在指定天数内有活动
        """
        if not self.last_accessed_at:
            return False
        
        days_since_access = self.days_since_last_access
        return days_since_access is not None and days_since_access <= days