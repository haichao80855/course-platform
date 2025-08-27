"""课程模型单元测试"""

import pytest
from decimal import Decimal
from uuid import uuid4
from sqlalchemy.exc import IntegrityError

from app.models.course import Category, Course, Lecture
from app.models.user import User
from app.models.enrollment import Enrollment
from app.core.security import get_password_hash

pytestmark = pytest.mark.asyncio


class TestCategoryModel:
    """分类模型测试类"""

    async def test_create_category(self, db_session):
        """测试创建分类"""
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        assert category.id is not None
        assert category.name == "编程开发"
        assert category.slug.startswith("programming-")
        assert category.is_active is True

    async def test_category_slug_unique(self, db_session):
        """测试分类slug唯一性"""
        unique_slug = f"programming-{uuid4()}"
        category1 = Category(
            name="编程开发",
            slug=unique_slug,
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category1)
        await db_session.commit()
        
        category2 = Category(
            name="编程开发2",
            slug=unique_slug,  # 相同的slug
            description="编程相关课程2",
            is_active=True
        )
        db_session.add(category2)
        
        with pytest.raises(IntegrityError):
            await db_session.commit()

    async def test_category_repr(self, db_session):
        """测试分类字符串表示"""
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        assert "编程开发" in str(category)


class TestCourseModel:
    """课程模型测试类"""

    async def test_create_course(self, db_session):
        """测试创建课程"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        assert course.id is not None
        assert course.title == "Python基础教程"
        assert course.price == Decimal("99.00")
        assert course.status == "published"

    async def test_course_free_property(self, db_session):
        """测试课程免费属性"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 免费课程
        free_course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="免费Python教程",
            description="免费学习Python",
            price=Decimal("0.00"),
            status="published",
            duration_minutes=60
        )
        db_session.add(free_course)
        await db_session.commit()
        await db_session.refresh(free_course)
        
        assert free_course.is_free is True
        
        # 付费课程
        paid_course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="付费Python教程",
            description="深入学习Python",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(paid_course)
        await db_session.commit()
        await db_session.refresh(paid_course)
        
        assert paid_course.is_free is False

    async def test_course_relationships(self, db_session):
        """测试课程关联关系"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 验证关联关系
        assert course.instructor_id == instructor.id
        assert course.category_id == category.id


class TestLectureModel:
    """章节模型测试类"""

    async def test_create_lecture(self, db_session):
        """测试创建章节"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建章节
        lecture = Lecture(
            course_id=course.id,
            title="第一章：Python简介",
            description="介绍Python的历史和特点",
            video_url="https://example.com/video1.mp4",
            duration_seconds=1800,
            order_index=1,
            is_free=True
        )
        db_session.add(lecture)
        await db_session.commit()
        await db_session.refresh(lecture)
        
        assert lecture.id is not None
        assert lecture.title == "第一章：Python简介"
        assert lecture.duration_seconds == 1800
        assert lecture.order_index == 1
        assert lecture.is_free is True

    async def test_lecture_order_unique(self, db_session):
        """测试章节顺序唯一性"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建第一个章节
        lecture1 = Lecture(
            course_id=course.id,
            title="第一章：Python简介",
            description="介绍Python的历史和特点",
            video_url="https://example.com/video1.mp4",
            duration_seconds=1800,
            order_index=1,
            is_free=True
        )
        db_session.add(lecture1)
        await db_session.commit()
        
        # 创建第二个章节，相同的order_index
        lecture2 = Lecture(
            course_id=course.id,
            title="第二章：Python安装",
            description="如何安装Python",
            video_url="https://example.com/video2.mp4",
            duration_seconds=1200,
            order_index=1,  # 相同的order_index
            is_free=True
        )
        db_session.add(lecture2)
        
        with pytest.raises(IntegrityError):
            await db_session.commit()

    async def test_lecture_properties(self, db_session):
        """测试章节属性"""
        # 创建用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建章节
        lecture = Lecture(
            course_id=course.id,
            title="第一章：Python简介",
            description="介绍Python的历史和特点",
            video_url="https://example.com/video1.mp4",
            duration_seconds=3600,  # 1小时
            order_index=1,
            is_free=True
        )
        db_session.add(lecture)
        await db_session.commit()
        await db_session.refresh(lecture)
        
        # 测试时长格式化
        assert lecture.duration_minutes == 60  # 3600秒 = 60分钟


class TestEnrollmentModel:
    """报名模型测试类"""

    async def test_create_enrollment(self, db_session):
        """测试创建报名记录"""
        # 创建学生用户
        student = User(
            email=f"student-{uuid4()}@example.com",
            username=f"student-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Student User",
            is_active=True,
            role="student"
        )
        db_session.add(student)
        await db_session.commit()
        await db_session.refresh(student)
        
        # 创建讲师用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建报名记录
        enrollment = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        assert enrollment.id is not None
        assert enrollment.user_id == student.id
        assert enrollment.course_id == course.id
        assert enrollment.progress_percentage == 0
        assert enrollment.is_completed is False

    async def test_enrollment_unique_constraint(self, db_session):
        """测试报名唯一性约束"""
        # 创建学生用户
        student = User(
            email=f"student-{uuid4()}@example.com",
            username=f"student-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Student User",
            is_active=True,
            role="student"
        )
        db_session.add(student)
        await db_session.commit()
        await db_session.refresh(student)
        
        # 创建讲师用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建第一个报名记录
        enrollment1 = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment1)
        await db_session.commit()
        
        # 尝试创建重复的报名记录
        enrollment2 = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment2)
        
        with pytest.raises(IntegrityError):
            await db_session.commit()

    async def test_enrollment_progress_update(self, db_session):
        """测试报名进度更新"""
        # 创建学生用户
        student = User(
            email=f"student-{uuid4()}@example.com",
            username=f"student-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Student User",
            is_active=True,
            role="student"
        )
        db_session.add(student)
        await db_session.commit()
        await db_session.refresh(student)
        
        # 创建讲师用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建报名记录
        enrollment = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        # 更新进度
        enrollment.update_progress(50)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        assert enrollment.progress_percentage == 50
        assert enrollment.is_completed is False
        
        # 完成课程
        enrollment.update_progress(100)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        assert enrollment.progress_percentage == 100
        assert enrollment.is_completed is True

    async def test_enrollment_properties(self, db_session):
        """测试报名属性"""
        # 创建学生用户
        student = User(
            email=f"student-{uuid4()}@example.com",
            username=f"student-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Student User",
            is_active=True,
            role="student"
        )
        db_session.add(student)
        await db_session.commit()
        await db_session.refresh(student)
        
        # 创建讲师用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建报名记录
        enrollment = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        # 验证默认属性
        assert enrollment.progress_percentage == 0
        assert enrollment.is_completed is False
        assert enrollment.enrolled_at is not None
        assert enrollment.last_accessed_at is not None

    async def test_enrollment_activity_tracking(self, db_session):
        """测试报名活动跟踪"""
        # 创建学生用户
        student = User(
            email=f"student-{uuid4()}@example.com",
            username=f"student-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Student User",
            is_active=True,
            role="student"
        )
        db_session.add(student)
        await db_session.commit()
        await db_session.refresh(student)
        
        # 创建讲师用户
        instructor = User(
            email=f"instructor-{uuid4()}@example.com",
            username=f"instructor-{uuid4()}",
            hashed_password=get_password_hash("password123"),
            full_name="Instructor User",
            is_active=True,
            role="instructor"
        )
        db_session.add(instructor)
        await db_session.commit()
        await db_session.refresh(instructor)
        
        # 创建分类
        category = Category(
            name="编程开发",
            slug=f"programming-{uuid4()}",
            description="编程相关课程",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建课程
        course = Course(
            instructor_id=instructor.id,
            category_id=category.id,
            title="Python基础教程",
            description="从零开始学习Python编程",
            price=Decimal("99.00"),
            status="published",
            duration_minutes=120
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        # 创建报名记录
        enrollment = Enrollment(
            user_id=student.id,
            course_id=course.id
        )
        db_session.add(enrollment)
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        original_last_accessed = enrollment.last_accessed_at
        
        # 模拟用户访问课程（更新最后访问时间）
        import asyncio
        await asyncio.sleep(0.1)  # 确保时间差异
        
        enrollment.update_last_access()
        await db_session.commit()
        await db_session.refresh(enrollment)
        
        assert enrollment.last_accessed_at > original_last_accessed