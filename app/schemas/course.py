"""课程相关的数据模式定义"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, field_validator, ConfigDict


class CourseLevel(str, Enum):
    """课程难度级别"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class CourseStatus(str, Enum):
    """课程状态"""
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class CategoryBase(BaseModel):
    """分类基础模型"""
    name: str = Field(..., min_length=1, max_length=100, description="分类名称")
    description: Optional[str] = Field(None, max_length=500, description="分类描述")
    is_active: bool = Field(True, description="是否激活")


class CategoryCreate(CategoryBase):
    """创建分类模型"""
    slug: Optional[str] = Field(None, max_length=100, description="分类标识符")


class CategoryUpdate(BaseModel):
    """更新分类模型"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="分类名称")
    description: Optional[str] = Field(None, max_length=500, description="分类描述")
    is_active: Optional[bool] = Field(None, description="是否激活")


class CategoryResponse(CategoryBase):
    """分类响应模型"""
    id: UUID
    slug: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LectureBase(BaseModel):
    """讲座基础模型"""
    title: str = Field(..., min_length=1, max_length=200, description="讲座标题")
    description: Optional[str] = Field(None, max_length=1000, description="讲座描述")
    video_url: Optional[str] = Field(None, description="视频URL")
    duration: Optional[int] = Field(None, ge=0, description="时长（秒）")
    order_index: int = Field(..., ge=0, description="排序索引")
    is_free: bool = Field(False, description="是否免费")


class LectureCreate(LectureBase):
    """创建讲座模型"""
    course_id: UUID = Field(..., description="课程ID")


class LectureUpdate(BaseModel):
    """更新讲座模型"""
    title: Optional[str] = Field(None, min_length=1, max_length=200, description="讲座标题")
    description: Optional[str] = Field(None, max_length=1000, description="讲座描述")
    video_url: Optional[str] = Field(None, description="视频URL")
    duration: Optional[int] = Field(None, ge=0, description="时长（秒）")
    order_index: Optional[int] = Field(None, ge=0, description="排序索引")
    is_free: Optional[bool] = Field(None, description="是否免费")


class LectureResponse(LectureBase):
    """讲座响应模型"""
    id: UUID
    course_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CourseBase(BaseModel):
    """课程基础模型"""
    title: str = Field(..., min_length=1, max_length=200, description="课程标题")
    description: Optional[str] = Field(None, max_length=2000, description="课程描述")
    price: float = Field(..., ge=0, description="课程价格")
    thumbnail_url: Optional[str] = Field(None, description="缩略图URL")
    level: CourseLevel = Field(..., description="课程难度")
    status: CourseStatus = Field(CourseStatus.DRAFT, description="课程状态")


class CourseCreate(CourseBase):
    """创建课程模型"""
    category_id: UUID = Field(..., description="分类ID")


class CourseUpdate(BaseModel):
    """更新课程模型"""
    title: Optional[str] = Field(None, min_length=1, max_length=200, description="课程标题")
    description: Optional[str] = Field(None, max_length=2000, description="课程描述")
    price: Optional[float] = Field(None, ge=0, description="课程价格")
    thumbnail_url: Optional[str] = Field(None, description="缩略图URL")
    level: Optional[CourseLevel] = Field(None, description="课程难度")
    status: Optional[CourseStatus] = Field(None, description="课程状态")
    category_id: Optional[UUID] = Field(None, description="分类ID")


class CourseResponse(CourseBase):
    """课程响应模型"""
    id: UUID
    title: str
    description: Optional[str] = None
    price: Decimal
    level: CourseLevel
    status: CourseStatus
    instructor_id: UUID
    category_id: UUID
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryResponse] = None
    lectures: Optional[List[LectureResponse]] = None

    # CHANGED: 修复 pydantic v2 orm_mode
    # 为什么出错: CourseService返回的是ORM模型列表，而CourseListResponse期望的是CourseResponse模型列表。
    #             Pydantic V2需要显式配置才能从ORM模型创建Schema实例。
    # 为什么这样修复: 在Config中添加 from_attributes = True (等同于旧版的 orm_mode = True)，
    #               允许Pydantic从ORM对象的属性中读取数据来填充模型字段。
    model_config = ConfigDict(from_attributes=True)


class CourseListResponse(BaseModel):
    """课程列表响应模型"""
    courses: List[CourseResponse]
    total: int
    page: int
    size: int
    pages: int


class CourseSearchRequest(BaseModel):
    """课程搜索请求模型"""
    keyword: Optional[str] = Field(None, description="关键词")
    category_id: Optional[UUID] = Field(None, description="分类ID")
    level: Optional[CourseLevel] = Field(None, description="课程难度")
    status: Optional[CourseStatus] = Field(None, description="课程状态")
    is_free: Optional[bool] = Field(None, description="是否免费")
    instructor_id: Optional[UUID] = Field(None, description="讲师ID")
    page: int = Field(1, ge=1, description="页码")
    size: int = Field(10, ge=1, le=100, description="每页数量")
    sort_by: str = Field("created_at", description="排序字段")
    sort_order: str = Field("desc", description="排序方向")

    @field_validator('sort_by')
    @classmethod
    def validate_sort_by(cls, v):
        allowed_fields = ['title', 'price', 'created_at', 'updated_at']
        if v not in allowed_fields:
            raise ValueError(f'sort_by must be one of {allowed_fields}')
        return v

    @field_validator('sort_order')
    @classmethod
    def validate_sort_order(cls, v):
        if v not in ['asc', 'desc']:
            raise ValueError('sort_order must be "asc" or "desc"')
        return v


class EnrollmentResponse(BaseModel):
    """报名响应模型"""
    id: UUID
    user_id: UUID
    course_id: UUID
    enrolled_at: datetime
    progress_percentage: float
    is_completed: bool
    last_accessed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)