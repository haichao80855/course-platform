"""课程相关数据模型"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text, ForeignKey, 
    Numeric, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Category(Base):
    """课程分类模型
    
    存储课程分类信息，支持课程的分类管理
    """
    __tablename__ = "categories"

    # CHANGED: 将id字段从Integer改为UUID类型，因为CategoryResponse模型期望UUID类型的id
    # 为什么出错：数据库模型使用Integer类型但API响应模型期望UUID类型，导致序列化失败
    # 为什么这样修复：统一使用UUID类型保持数据模型和响应模型的一致性
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(100), nullable=False, comment="分类名称")
    slug = Column(String(100), unique=True, nullable=False, index=True, comment="分类标识符")
    description = Column(Text, nullable=True, comment="分类描述")
    is_active = Column(Boolean, default=True, nullable=False, comment="是否激活")
    
    # CHANGED: 添加缺失的时间戳字段，因为CategoryResponse模型期望这些字段
    # 为什么出错：数据库模型缺少created_at和updated_at字段但API响应模型期望这些字段
    # 为什么这样修复：添加标准的时间戳字段以满足API响应模型的要求
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    
    # 关联关系
    courses = relationship("Course", back_populates="category")
    
    def __repr__(self) -> str:
        return f"<Category(id={self.id}, name='{self.name}', slug='{self.slug}')>"
    
    @property
    def course_count(self) -> int:
        """获取该分类下的课程数量"""
        return len(self.courses) if self.courses else 0


class Course(Base):
    """课程模型
    
    存储课程的基本信息，包括标题、描述、价格、状态等
    """
    __tablename__ = "courses"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('status IN (\'draft\', \'published\', \'archived\')', name='check_course_status'),
        CheckConstraint('price >= 0', name='check_course_price'),
        CheckConstraint('rating >= 0 AND rating <= 5', name='check_course_rating'),
        CheckConstraint('review_count >= 0', name='check_review_count'),
        CheckConstraint('duration_minutes >= 0', name='check_duration_minutes'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    # CHANGED: 将instructor_id从Integer改为UUID类型，因为User模型的id是UUID类型
    # 为什么出错：外键类型与引用表的主键类型不匹配，导致Pydantic验证失败
    # 为什么这样修复：保持外键类型与引用表主键类型的一致性
    instructor_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, comment="讲师ID")
    # CHANGED: 将category_id从Integer改为UUID类型，因为Category模型的id现在是UUID类型
    # 为什么出错：外键类型与引用表的主键类型不匹配
    # 为什么这样修复：保持外键类型与引用表主键类型的一致性
    category_id = Column(UUID(as_uuid=True), ForeignKey("categories.id"), nullable=False, comment="分类ID")
    
    # 课程基本信息
    title = Column(String(255), nullable=False, comment="课程标题")
    description = Column(Text, nullable=True, comment="课程描述")
    price = Column(Numeric(10, 2), nullable=False, default=0.00, comment="课程价格")
    cover_image_url = Column(Text, nullable=True, comment="封面图片URL")
    
    # 课程状态和统计
    status = Column(String(20), default="draft", nullable=False, comment="课程状态")
    # CHANGED: 添加level字段，因为CourseResponse模型期望此字段
    # 为什么出错：数据库模型缺少level字段但API响应模型期望此字段，导致Pydantic验证失败
    # 为什么这样修复：添加level字段以满足API响应模型的要求
    level = Column(String(20), default="beginner", nullable=False, comment="课程难度级别")
    duration_minutes = Column(Integer, default=0, nullable=False, comment="课程时长（分钟）")
    rating = Column(Numeric(3, 2), default=0.00, nullable=False, comment="课程评分")
    review_count = Column(Integer, default=0, nullable=False, comment="评价数量")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    
    # 关联关系
    instructor = relationship("User", foreign_keys=[instructor_id])
    category = relationship("Category", back_populates="courses")
    # CHANGED: 添加lazy='select'以避免在序列化时出现MissingGreenlet错误
    # 当没有显式预加载lectures时，防止Pydantic在序列化过程中触发懒加载
    lectures = relationship("Lecture", back_populates="course", cascade="all, delete-orphan", order_by="Lecture.order_index", lazy='select')
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Course(id={self.id}, title='{self.title}', status='{self.status}')>"
    
    @property
    def is_published(self) -> bool:
        """检查课程是否已发布"""
        return self.status == "published"
    
    @property
    def is_draft(self) -> bool:
        """检查课程是否为草稿状态"""
        return self.status == "draft"
    
    @property
    def is_archived(self) -> bool:
        """检查课程是否已归档"""
        return self.status == "archived"
    
    @property
    def is_free(self) -> bool:
        """检查课程是否免费"""
        return self.price == 0
    
    @property
    def lecture_count(self) -> int:
        """获取课程章节数量"""
        return len(self.lectures) if self.lectures else 0
    
    @property
    def enrollment_count(self) -> int:
        """获取课程报名人数"""
        return len(self.enrollments) if self.enrollments else 0
    
    def can_be_edited_by(self, user_id: uuid.UUID) -> bool:
        """检查指定用户是否可以编辑此课程"""
        # CHANGED: 现在instructor_id是UUID类型，可以直接比较
        return self.instructor_id == user_id
    
    def update_rating(self, new_rating: float, review_count: int) -> None:
        """更新课程评分和评价数量"""
        self.rating = round(new_rating, 2)
        self.review_count = review_count


class Lecture(Base):
    """课程章节模型
    
    存储课程的具体章节内容，包括视频、时长等信息
    """
    __tablename__ = "lectures"
    
    # 添加表级约束
    __table_args__ = (
        CheckConstraint('duration_seconds >= 0', name='check_lecture_duration'),
        CheckConstraint('order_index >= 0', name='check_lecture_order'),
        UniqueConstraint('course_id', 'order_index', name='uq_course_lecture_order'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, comment="课程ID")
    
    # 章节基本信息
    title = Column(String(255), nullable=False, comment="章节标题")
    description = Column(Text, nullable=True, comment="章节描述")
    video_url = Column(Text, nullable=True, comment="视频URL")
    duration_seconds = Column(Integer, default=0, nullable=False, comment="视频时长（秒）")
    order_index = Column(Integer, nullable=False, comment="章节顺序")
    is_free = Column(Boolean, default=False, nullable=False, comment="是否免费试看")
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")
    
    # 关联关系
    course = relationship("Course", back_populates="lectures")
    
    def __repr__(self) -> str:
        return f"<Lecture(id={self.id}, title='{self.title}', order_index={self.order_index})>"
    
    @property
    def duration_minutes(self) -> float:
        """获取章节时长（分钟）"""
        return round(self.duration_seconds / 60, 2) if self.duration_seconds else 0
    
    @property
    def formatted_duration(self) -> str:
        """获取格式化的时长显示"""
        if not self.duration_seconds:
            return "0:00"
        
        minutes = self.duration_seconds // 60
        seconds = self.duration_seconds % 60
        return f"{minutes}:{seconds:02d}"
    
    def can_be_accessed_by(self, user_id: Optional[uuid.UUID], is_enrolled: bool = False) -> bool:
        """检查指定用户是否可以访问此章节"""
        # 免费章节所有人都可以访问
        if self.is_free:
            return True
        
        # 未登录用户只能访问免费章节
        if not user_id:
            return False
        
        # 课程讲师可以访问所有章节
        # CHANGED: 现在instructor_id是UUID类型，可以直接比较
        if self.course and self.course.instructor_id == user_id:
            return True
        
        # 已报名学员可以访问
        return is_enrolled