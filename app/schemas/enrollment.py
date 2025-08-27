"""课程报名相关的Pydantic schemas"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, field_validator, ConfigDict


class EnrollmentBase(BaseModel):
    """报名基础模型"""
    progress_percentage: int = Field(default=0, ge=0, le=100, description="学习进度百分比")
    completed: bool = Field(default=False, description="是否已完成")


class EnrollmentCreate(BaseModel):
    """创建报名请求模型"""
    course_id: UUID = Field(..., description="课程ID")


class EnrollmentUpdate(BaseModel):
    """更新报名请求模型"""
    progress_percentage: Optional[int] = Field(None, ge=0, le=100, description="学习进度百分比")
    completed: Optional[bool] = Field(None, description="是否已完成")
    
    @field_validator('progress_percentage')
    def validate_progress(cls, v):
        """验证进度百分比"""
        if v is not None and not 0 <= v <= 100:
            raise ValueError('进度百分比必须在0-100之间')
        return v


class EnrollmentResponse(EnrollmentBase):
    """报名响应模型"""
    id: UUID = Field(..., description="报名记录ID")
    user_id: UUID = Field(..., description="用户ID")
    course_id: UUID = Field(..., description="课程ID")
    enrolled_at: datetime = Field(..., description="报名时间")
    last_accessed_at: datetime = Field(..., description="最后访问时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    
    model_config = ConfigDict(from_attributes=True)


class EnrollmentWithCourseInfo(EnrollmentResponse):
    """包含课程信息的报名响应模型"""
    course_title: str = Field(..., description="课程标题")
    course_description: Optional[str] = Field(None, description="课程描述")
    course_price: float = Field(..., description="课程价格")
    course_duration_minutes: Optional[int] = Field(None, description="课程时长（分钟）")
    course_rating: Optional[float] = Field(None, description="课程评分")
    instructor_name: str = Field(..., description="讲师姓名")
    category_name: str = Field(..., description="分类名称")


class EnrollmentWithUserInfo(EnrollmentResponse):
    """包含用户信息的报名响应模型"""
    user_full_name: str = Field(..., description="用户姓名")
    user_email: str = Field(..., description="用户邮箱")
    user_username: str = Field(..., description="用户名")


class EnrollmentListResponse(BaseModel):
    """报名列表响应模型"""
    items: List[EnrollmentResponse] = Field(..., description="报名记录列表")
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    size: int = Field(..., description="每页大小")
    pages: int = Field(..., description="总页数")


class EnrollmentSearchRequest(BaseModel):
    """报名搜索请求模型"""
    user_id: Optional[UUID] = Field(None, description="用户ID")
    course_id: Optional[UUID] = Field(None, description="课程ID")
    completed: Optional[bool] = Field(None, description="是否已完成")
    progress_min: Optional[int] = Field(None, ge=0, le=100, description="最小进度百分比")
    progress_max: Optional[int] = Field(None, ge=0, le=100, description="最大进度百分比")
    enrolled_after: Optional[datetime] = Field(None, description="报名时间起始")
    enrolled_before: Optional[datetime] = Field(None, description="报名时间结束")
    last_accessed_after: Optional[datetime] = Field(None, description="最后访问时间起始")
    last_accessed_before: Optional[datetime] = Field(None, description="最后访问时间结束")
    
    @field_validator('progress_max')
    def validate_progress_range(cls, v, values):
        """验证进度范围"""
        if v is not None and 'progress_min' in values.data and values.data['progress_min'] is not None:
            if v < values.data['progress_min']:
                raise ValueError('最大进度必须大于等于最小进度')
        return v
    
    @field_validator('enrolled_before')
    def validate_enrolled_date_range(cls, v, values):
        """验证报名时间范围"""
        if v is not None and 'enrolled_after' in values.data and values.data['enrolled_after'] is not None:
            if v < values.data['enrolled_after']:
                raise ValueError('结束时间必须大于等于开始时间')
        return v
    
    @field_validator('last_accessed_before')
    def validate_last_accessed_date_range(cls, v, values):
        """验证最后访问时间范围"""
        if v is not None and 'last_accessed_after' in values.data and values.data['last_accessed_after'] is not None:
            if v < values.data['last_accessed_after']:
                raise ValueError('结束时间必须大于等于开始时间')
        return v


class ProgressUpdateRequest(BaseModel):
    """进度更新请求模型"""
    progress_percentage: int = Field(..., ge=0, le=100, description="学习进度百分比")
    
    @field_validator('progress_percentage')
    def validate_progress(cls, v):
        """验证进度百分比"""
        if not 0 <= v <= 100:
            raise ValueError('进度百分比必须在0-100之间')
        return v


class BulkEnrollmentRequest(BaseModel):
    """批量报名请求模型"""
    user_ids: List[UUID] = Field(..., min_length=1, max_length=100, description="用户ID列表")
    course_id: UUID = Field(..., description="课程ID")
    
    @field_validator('user_ids')
    def validate_user_ids(cls, v):
        """验证用户ID列表"""
        if len(v) != len(set(v)):
            raise ValueError('用户ID列表中不能有重复项')
        return v


class BulkEnrollmentResponse(BaseModel):
    """批量报名响应模型"""
    success_count: int = Field(..., description="成功报名数量")
    failed_count: int = Field(..., description="失败报名数量")
    enrollments: List[EnrollmentResponse] = Field(..., description="成功创建的报名记录")
    errors: List[str] = Field(default_factory=list, description="错误信息列表")


class EnrollmentStatistics(BaseModel):
    """报名统计模型"""
    total_enrollments: int = Field(..., description="总报名数")
    completed_enrollments: int = Field(..., description="已完成报名数")
    in_progress_enrollments: int = Field(..., description="学习中报名数")
    not_started_enrollments: int = Field(..., description="未开始报名数")
    completion_rate: float = Field(..., description="完成率")
    average_progress: float = Field(..., description="平均进度")


class RecentEnrollmentResponse(BaseModel):
    """最近报名响应模型"""
    enrollments: List[EnrollmentWithCourseInfo] = Field(..., description="最近报名记录")
    total_count: int = Field(..., description="总数量")


class ActiveLearnerResponse(BaseModel):
    """活跃学习者响应模型"""
    enrollments: List[EnrollmentWithUserInfo] = Field(..., description="活跃学习者记录")
    total_count: int = Field(..., description="总数量")


class EnrollmentCheckResponse(BaseModel):
    """报名检查响应模型"""
    is_enrolled: bool = Field(..., description="是否已报名")
    enrollment: Optional[EnrollmentResponse] = Field(None, description="报名记录（如果存在）")