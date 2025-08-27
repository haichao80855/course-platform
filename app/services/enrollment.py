"""课程报名服务层"""

from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, func, select
from fastapi import HTTPException, status

from app.models.enrollment import Enrollment
from app.models.course import Course
from app.models.user import User
from app.schemas.enrollment import (
    EnrollmentCreate, EnrollmentUpdate, EnrollmentResponse,
    EnrollmentListResponse, EnrollmentSearchRequest
)


class EnrollmentService:
    """课程报名服务类

    处理课程报名相关的业务逻辑，包括报名、取消报名、进度更新等
    """

    def __init__(self, db: AsyncSession):
        """初始化报名服务

        Args:
            db: 数据库会话
        """
        self.db = db

    async def enroll_course(self, user_id: UUID, course_id: UUID) -> Enrollment:
        """用户报名课程

        Args:
            user_id: 用户ID
            course_id: 课程ID

        Returns:
            报名记录

        Raises:
            HTTPException: 当用户或课程不存在，或已经报名时
        """
        # 检查用户是否存在
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        # 检查课程是否存在且已发布
        result = await self.db.execute(
            select(Course).where(
                and_(Course.id == course_id, Course.status == "published")
            )
        )
        course = result.scalar_one_or_none()
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在或未发布"
            )

        # 检查是否已经报名
        result = await self.db.execute(
            select(Enrollment).where(
                and_(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
            )
        )
        existing_enrollment = result.scalar_one_or_none()
        if existing_enrollment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="您已经报名了这门课程"
            )

        # 创建报名记录
        enrollment = Enrollment(
            user_id=user_id,
            course_id=course_id
        )

        self.db.add(enrollment)
        await self.db.commit()
        await self.db.refresh(enrollment)

        return enrollment

    async def unenroll_course(self, user_id: UUID, course_id: UUID) -> bool:
        """用户取消报名课程

        Args:
            user_id: 用户ID
            course_id: 课程ID

        Returns:
            是否成功取消报名

        Raises:
            HTTPException: 当报名记录不存在时
        """
        result = await self.db.execute(
            select(Enrollment).where(
                and_(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
            )
        )
        enrollment = result.scalar_one_or_none()

        if not enrollment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="报名记录不存在"
            )

        await self.db.delete(enrollment)
        await self.db.commit()

        return True

    async def get_enrollment_by_id(self, enrollment_id: UUID) -> Optional[Enrollment]:
        """根据ID获取报名记录

        Args:
            enrollment_id: 报名记录ID

        Returns:
            报名记录或None
        """
        result = await self.db.execute(select(Enrollment).where(Enrollment.id == enrollment_id))
        return result.scalar_one_or_none()

    async def get_user_enrollment(self, user_id: UUID, course_id: UUID) -> Optional[Enrollment]:
        """获取用户的课程报名记录

        Args:
            user_id: 用户ID
            course_id: 课程ID

        Returns:
            报名记录或None
        """
        result = await self.db.execute(
            select(Enrollment).where(
                and_(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
            )
        )
        return result.scalar_one_or_none()

    async def get_user_enrollments(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 100,
        completed: Optional[bool] = None
    ) -> List[Enrollment]:
        """获取用户的所有报名记录

        Args:
            user_id: 用户ID
            skip: 跳过的记录数
            limit: 返回的记录数限制
            completed: 是否只返回已完成的课程

        Returns:
            报名记录列表
        """
        stmt = select(Enrollment).where(Enrollment.user_id == user_id)

        if completed is not None:
            stmt = stmt.where(Enrollment.completed == completed)

        stmt = stmt.offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_course_enrollments(
        self,
        course_id: UUID,
        skip: int = 0,
        limit: int = 100
    ) -> List[Enrollment]:
        """获取课程的所有报名记录

        Args:
            course_id: 课程ID
            skip: 跳过的记录数
            limit: 返回的记录数限制

        Returns:
            报名记录列表
        """
        stmt = select(Enrollment).where(
            Enrollment.course_id == course_id
        ).offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def update_progress(
        self,
        user_id: UUID,
        course_id: UUID,
        progress_percentage: int
    ) -> Enrollment:
        """更新学习进度

        Args:
            user_id: 用户ID
            course_id: 课程ID
            progress_percentage: 进度百分比 (0-100)

        Returns:
            更新后的报名记录

        Raises:
            HTTPException: 当报名记录不存在或进度值无效时
        """
        enrollment = await self.get_user_enrollment(user_id, course_id)
        if not enrollment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="报名记录不存在"
            )

        if not 0 <= progress_percentage <= 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="进度百分比必须在0-100之间"
            )

        enrollment.update_progress(progress_percentage)
        await self.db.commit()
        await self.db.refresh(enrollment)

        return enrollment

    async def mark_as_completed(self, user_id: UUID, course_id: UUID) -> Enrollment:
        """标记课程为已完成

        Args:
            user_id: 用户ID
            course_id: 课程ID

        Returns:
            更新后的报名记录

        Raises:
            HTTPException: 当报名记录不存在时
        """
        enrollment = await self.get_user_enrollment(user_id, course_id)
        if not enrollment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="报名记录不存在"
            )

        enrollment.mark_as_completed()
        await self.db.commit()
        await self.db.refresh(enrollment)

        return enrollment

    async def get_enrollment_statistics(self, user_id: Optional[UUID] = None) -> Dict[str, Any]:
        """获取报名统计信息

        Args:
            user_id: 用户ID，如果提供则返回该用户的统计信息

        Returns:
            统计信息字典
        """
        base_stmt = select(Enrollment)
        if user_id:
            base_stmt = base_stmt.where(Enrollment.user_id == user_id)

        # 总报名数
        total_result = await self.db.execute(select(func.count()).select_from(base_stmt.subquery()))
        total_enrollments = total_result.scalar()

        # 已完成数
        completed_stmt = base_stmt.where(Enrollment.completed == True)
        completed_result = await self.db.execute(select(func.count()).select_from(completed_stmt.subquery()))
        completed_enrollments = completed_result.scalar()

        # 进行中数
        in_progress_stmt = base_stmt.where(
            and_(Enrollment.progress_percentage > 0, Enrollment.completed == False)
        )
        in_progress_result = await self.db.execute(select(func.count()).select_from(in_progress_stmt.subquery()))
        in_progress_enrollments = in_progress_result.scalar()

        # 未开始数
        not_started_stmt = base_stmt.where(
            and_(Enrollment.progress_percentage == 0, Enrollment.completed == False)
        )
        not_started_result = await self.db.execute(select(func.count()).select_from(not_started_stmt.subquery()))
        not_started_enrollments = not_started_result.scalar()

        # 计算平均进度
        avg_stmt = select(func.avg(Enrollment.progress_percentage))
        if user_id:
            avg_stmt = avg_stmt.where(Enrollment.user_id == user_id)
        avg_result = await self.db.execute(avg_stmt)
        avg_progress = avg_result.scalar() or 0

        return {
            "total_enrollments": total_enrollments,
            "completed_enrollments": completed_enrollments,
            "in_progress_enrollments": in_progress_enrollments,
            "not_started_enrollments": not_started_enrollments,
            "completion_rate": completed_enrollments / total_enrollments if total_enrollments > 0 else 0,
            "average_progress": round(float(avg_progress), 2)
        }

    async def get_recently_enrolled(
        self,
        days: int = 7,
        limit: int = 10
    ) -> List[Enrollment]:
        """获取最近报名的记录

        Args:
            days: 天数范围
            limit: 返回记录数限制

        Returns:
            最近报名的记录列表
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)

        stmt = select(Enrollment).where(
            Enrollment.enrolled_at >= cutoff_date
        ).order_by(Enrollment.enrolled_at.desc()).limit(limit)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_active_learners(
        self,
        course_id: Optional[UUID] = None,
        days: int = 7
    ) -> List[Enrollment]:
        """获取活跃学习者

        Args:
            course_id: 课程ID，如果提供则只返回该课程的活跃学习者
            days: 活跃天数范围

        Returns:
            活跃学习者列表
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)

        stmt = select(Enrollment).where(
            Enrollment.last_accessed_at >= cutoff_date
        )

        if course_id:
            stmt = stmt.where(Enrollment.course_id == course_id)

        stmt = stmt.order_by(Enrollment.last_accessed_at.desc())
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def check_enrollment_exists(self, user_id: UUID, course_id: UUID) -> bool:
        """检查用户是否已报名课程

        Args:
            user_id: 用户ID
            course_id: 课程ID

        Returns:
            是否已报名
        """
        result = await self.db.execute(
            select(Enrollment).where(
                and_(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
            )
        )
        return result.scalar_one_or_none() is not None

    async def bulk_enroll_users(
        self,
        user_ids: List[UUID],
        course_id: UUID
    ) -> List[Enrollment]:
        """批量报名用户

        Args:
            user_ids: 用户ID列表
            course_id: 课程ID

        Returns:
            创建的报名记录列表

        Raises:
            HTTPException: 当课程不存在时
        """
        # 检查课程是否存在
        result = await self.db.execute(
            select(Course).where(
                and_(Course.id == course_id, Course.status == "published")
            )
        )
        course = result.scalar_one_or_none()
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在或未发布"
            )

        # 获取已存在的报名记录
        result = await self.db.execute(
            select(Enrollment).where(
                and_(Enrollment.course_id == course_id, Enrollment.user_id.in_(user_ids))
            )
        )
        existing_enrollments = result.scalars().all()
        existing_user_ids = {e.user_id for e in existing_enrollments}

        # 创建新的报名记录
        new_enrollments = []
        for user_id in user_ids:
            if user_id not in existing_user_ids:
                enrollment = Enrollment(
                    user_id=user_id,
                    course_id=course_id
                )
                new_enrollments.append(enrollment)

        if new_enrollments:
            self.db.add_all(new_enrollments)
            await self.db.commit()

            # 刷新所有新创建的记录
            for enrollment in new_enrollments:
                await self.db.refresh(enrollment)

        return new_enrollments