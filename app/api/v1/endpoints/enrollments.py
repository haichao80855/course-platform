"""课程报名相关的API端点"""

# CHANGED: 修复导入错误
# 为什么出错: app.core.auth 模块不存在，应该从 app.middleware.auth 导入
# 为什么这样修复: 根据项目结构，认证相关函数在 app.middleware.auth 模块中

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import get_current_active_user_dependency, get_current_admin_user_dependency
from app.models.user import User
from app.services.enrollment import EnrollmentService
from app.schemas.enrollment import (
    EnrollmentCreate, EnrollmentUpdate, EnrollmentResponse,
    EnrollmentListResponse, EnrollmentSearchRequest,
    ProgressUpdateRequest, BulkEnrollmentRequest, BulkEnrollmentResponse,
    EnrollmentStatistics, RecentEnrollmentResponse, ActiveLearnerResponse,
    EnrollmentCheckResponse
)
from app.schemas.common import MessageResponse

router = APIRouter()

# 获取当前用户的依赖
get_current_user = get_current_active_user_dependency
get_current_admin_user = get_current_admin_user_dependency


@router.post("/", response_model=EnrollmentResponse, status_code=status.HTTP_201_CREATED)
def create_enrollment(
    enrollment_data: EnrollmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """用户报名课程
    
    Args:
        enrollment_data: 报名数据
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        创建的报名记录
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.enroll_course(
        user_id=current_user.id,
        course_id=enrollment_data.course_id
    )
    return enrollment


@router.get("/my", response_model=List[EnrollmentResponse])
async def get_my_enrollments(
    skip: int = Query(0, ge=0, description="跳过的记录数"),
    limit: int = Query(100, ge=1, le=100, description="返回的记录数限制"),
    completed: Optional[bool] = Query(None, description="是否只返回已完成的课程"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取当前用户的报名记录
    
    Args:
        skip: 跳过的记录数
        limit: 返回的记录数限制
        completed: 是否只返回已完成的课程
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        用户的报名记录列表
    """
    enrollment_service = EnrollmentService(db)
    enrollments = await enrollment_service.get_user_enrollments(
        user_id=current_user.id,
        skip=skip,
        limit=limit,
        completed=completed
    )
    return enrollments


@router.get("/my/statistics", response_model=EnrollmentStatistics)
def get_my_enrollment_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取当前用户的报名统计信息
    
    Args:
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        用户的报名统计信息
    """
    enrollment_service = EnrollmentService(db)
    statistics = enrollment_service.get_enrollment_statistics(user_id=current_user.id)
    return statistics


@router.get("/check/{course_id}", response_model=EnrollmentCheckResponse)
def check_enrollment(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """检查用户是否已报名指定课程
    
    Args:
        course_id: 课程ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        报名检查结果
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.get_user_enrollment(
        user_id=current_user.id,
        course_id=course_id
    )
    
    return EnrollmentCheckResponse(
        is_enrolled=enrollment is not None,
        enrollment=enrollment
    )


@router.get("/{enrollment_id}", response_model=EnrollmentResponse)
def get_enrollment(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """根据ID获取报名记录
    
    Args:
        enrollment_id: 报名记录ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        报名记录
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.get_enrollment_by_id(enrollment_id)
    
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="报名记录不存在"
        )
    
    # 检查权限：只有报名用户本人或管理员可以查看
    if enrollment.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此报名记录"
        )
    
    return enrollment


@router.put("/progress/{course_id}", response_model=EnrollmentResponse)
def update_progress(
    course_id: UUID,
    progress_data: ProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """更新学习进度
    
    Args:
        course_id: 课程ID
        progress_data: 进度更新数据
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        更新后的报名记录
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.update_progress(
        user_id=current_user.id,
        course_id=course_id,
        progress_percentage=progress_data.progress_percentage
    )
    return enrollment


@router.post("/complete/{course_id}", response_model=EnrollmentResponse)
def mark_course_completed(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """标记课程为已完成
    
    Args:
        course_id: 课程ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        更新后的报名记录
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.mark_as_completed(
        user_id=current_user.id,
        course_id=course_id
    )
    return enrollment


@router.delete("/{course_id}", response_model=MessageResponse)
def unenroll_course(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """取消报名课程
    
    Args:
        course_id: 课程ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        操作结果消息
    """
    enrollment_service = EnrollmentService(db)
    success = enrollment_service.unenroll_course(
        user_id=current_user.id,
        course_id=course_id
    )
    
    if success:
        return MessageResponse(message="成功取消报名")
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="取消报名失败"
        )


# 管理员专用端点
@router.get("/admin/all", response_model=List[EnrollmentResponse])
def get_all_enrollments(
    skip: int = Query(0, ge=0, description="跳过的记录数"),
    limit: int = Query(100, ge=1, le=100, description="返回的记录数限制"),
    user_id: Optional[UUID] = Query(None, description="用户ID"),
    course_id: Optional[UUID] = Query(None, description="课程ID"),
    completed: Optional[bool] = Query(None, description="是否已完成"),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员获取所有报名记录
    
    Args:
        skip: 跳过的记录数
        limit: 返回的记录数限制
        user_id: 用户ID过滤
        course_id: 课程ID过滤
        completed: 完成状态过滤
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        报名记录列表
    """
    enrollment_service = EnrollmentService(db)
    
    if user_id:
        enrollments = enrollment_service.get_user_enrollments(
            user_id=user_id,
            skip=skip,
            limit=limit,
            completed=completed
        )
    elif course_id:
        enrollments = enrollment_service.get_course_enrollments(
            course_id=course_id,
            skip=skip,
            limit=limit
        )
    else:
        # 这里需要实现获取所有报名记录的方法
        # 暂时返回空列表
        enrollments = []
    
    return enrollments


@router.get("/admin/statistics", response_model=EnrollmentStatistics)
def get_enrollment_statistics(
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员获取全局报名统计信息
    
    Args:
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        全局报名统计信息
    """
    enrollment_service = EnrollmentService(db)
    statistics = enrollment_service.get_enrollment_statistics()
    return statistics


@router.get("/admin/recent", response_model=List[EnrollmentResponse])
def get_recent_enrollments(
    days: int = Query(7, ge=1, le=30, description="天数范围"),
    limit: int = Query(10, ge=1, le=50, description="返回记录数限制"),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员获取最近报名记录
    
    Args:
        days: 天数范围
        limit: 返回记录数限制
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        最近报名记录列表
    """
    enrollment_service = EnrollmentService(db)
    enrollments = enrollment_service.get_recently_enrolled(days=days, limit=limit)
    return enrollments


@router.get("/admin/active-learners", response_model=List[EnrollmentResponse])
def get_active_learners(
    course_id: Optional[UUID] = Query(None, description="课程ID"),
    days: int = Query(7, ge=1, le=30, description="活跃天数范围"),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员获取活跃学习者
    
    Args:
        course_id: 课程ID（可选）
        days: 活跃天数范围
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        活跃学习者列表
    """
    enrollment_service = EnrollmentService(db)
    enrollments = enrollment_service.get_active_learners(
        course_id=course_id,
        days=days
    )
    return enrollments


@router.post("/admin/bulk-enroll", response_model=BulkEnrollmentResponse)
def bulk_enroll_users(
    bulk_data: BulkEnrollmentRequest,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员批量报名用户
    
    Args:
        bulk_data: 批量报名数据
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        批量报名结果
    """
    enrollment_service = EnrollmentService(db)
    
    try:
        enrollments = enrollment_service.bulk_enroll_users(
            user_ids=bulk_data.user_ids,
            course_id=bulk_data.course_id
        )
        
        return BulkEnrollmentResponse(
            success_count=len(enrollments),
            failed_count=len(bulk_data.user_ids) - len(enrollments),
            enrollments=enrollments,
            errors=[]
        )
    except Exception as e:
        return BulkEnrollmentResponse(
            success_count=0,
            failed_count=len(bulk_data.user_ids),
            enrollments=[],
            errors=[str(e)]
        )


@router.delete("/admin/{enrollment_id}", response_model=MessageResponse)
def admin_delete_enrollment(
    enrollment_id: UUID,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """管理员删除报名记录
    
    Args:
        enrollment_id: 报名记录ID
        current_admin: 当前管理员用户
        db: 数据库会话
        
    Returns:
        操作结果消息
    """
    enrollment_service = EnrollmentService(db)
    enrollment = enrollment_service.get_enrollment_by_id(enrollment_id)
    
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="报名记录不存在"
        )
    
    success = enrollment_service.unenroll_course(
        user_id=enrollment.user_id,
        course_id=enrollment.course_id
    )
    
    if success:
        return MessageResponse(message="成功删除报名记录")
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="删除报名记录失败"
        )