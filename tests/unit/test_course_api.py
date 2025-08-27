"""课程API测试"""

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4
from decimal import Decimal

from app.models.user import User
from app.models.course import Category, Course, Lecture
from app.core.security import create_access_token


class TestCategoryAPI:
    """分类API测试"""
    
    @pytest.mark.asyncio
    async def test_get_categories(self, async_client: AsyncClient, db_session: AsyncSession):
        """测试获取分类列表"""
        # CHANGED: 移除test_category fixture参数，直接在测试中创建分类
        # 为什么出错: test_category fixture创建的对象没有保存到数据库，但测试中又创建了另一个Category对象，可能导致冲突
        # 为什么这样修复: 直接在测试中创建并保存分类到数据库，避免fixture冲突
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-get-courses",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        
        response = await async_client.get("/api/v1/courses/categories")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "编程"
        assert data[0]["is_active"] is True
    
    @pytest.mark.asyncio
    async def test_get_category_by_id(self, async_client: AsyncClient, db_session: AsyncSession):
        """测试根据ID获取分类"""
        category = Category(
            name="设计",
            description="设计相关课程",
            slug="design",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        response = await async_client.get(f"/api/v1/courses/categories/{category.id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "设计"
        assert data["id"] == str(category.id)
    
    @pytest.mark.asyncio
    async def test_get_category_not_found(self, async_client: AsyncClient):
        """测试获取不存在的分类"""
        fake_id = uuid4()
        response = await async_client.get(f"/api/v1/courses/categories/{fake_id}")
        assert response.status_code == 404
        assert "分类不存在" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_create_category_as_admin(self, async_client: AsyncClient, db_session: AsyncSession, admin_user):
        """测试管理员创建分类"""
        # 先保存管理员用户到数据库
        db_session.add(admin_user)
        await db_session.commit()
        await db_session.refresh(admin_user)
        
        token = create_access_token(subject=str(admin_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        category_data = {
            "name": "商业",
            "description": "商业相关课程",
            "is_active": True
        }
        
        response = await async_client.post(
            "/api/v1/courses/categories",
            json=category_data,
            headers=headers
        )
        # 添加调试信息
        print(f"Response status: {response.status_code}")
        print(f"Response content: {response.text}")
        assert response.status_code == 201
        
        data = response.json()
        assert data["name"] == "商业"
        assert data["slug"].startswith("business-")
    
    @pytest.mark.asyncio
    async def test_create_category_forbidden(self, async_client: AsyncClient, db_session: AsyncSession, test_user):
        """测试普通用户创建分类被禁止"""
        # 先保存测试用户到数据库
        db_session.add(test_user)
        await db_session.commit()
        await db_session.refresh(test_user)
        
        token = create_access_token(subject=str(test_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        category_data = {
            "name": "测试分类",
            "description": "测试描述",
            "is_active": True
        }
        
        response = await async_client.post(
            "/api/v1/courses/categories",
            json=category_data,
            headers=headers
        )
        assert response.status_code == 403
        assert "无权限创建分类" in response.json()["detail"]


class TestCourseAPI:
    """课程API测试"""
    
    @pytest.mark.asyncio
    async def test_get_courses(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试获取课程列表"""
        # CHANGED: 移除test_course fixture依赖，使用instructor_user创建独立的测试数据
        # 为什么出错：test_course fixture会创建一个课程，测试本身又创建另一个课程，导致总数为2而不是期望的1
        # 为什么这样修复：测试应该是独立的，不依赖其他fixture创建的数据
        
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        # 创建测试分类
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-get-courses",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        # 创建测试课程
        course = Course(
            title="Python基础",
            description="Python编程基础课程",
            price=99.0,
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id,
            level="beginner"
        )
        db_session.add(course)
        await db_session.commit()
        
        response = await async_client.get("/api/v1/courses/")
        # CHANGED: 添加调试信息查看500错误的具体内容
        print(f"Response status: {response.status_code}")
        print(f"Response content: {response.text}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 1
        assert len(data["courses"]) == 1
        assert data["courses"][0]["title"] == "Python基础"
    
    @pytest.mark.asyncio
    async def test_get_course_by_id(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试根据ID获取课程"""
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-get-course-by-id",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        course = Course(
            title="Java进阶",
            description="Java高级编程",
            price=199.0,
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        response = await async_client.get(f"/api/v1/courses/{course.id}")
        # CHANGED: 添加调试信息查看500错误的具体内容
        print(f"Response status: {response.status_code}")
        print(f"Response content: {response.text}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["title"] == "Java进阶"
        assert data["id"] == str(course.id)
    
    @pytest.mark.asyncio
    async def test_create_course_as_instructor(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试讲师创建课程"""
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-create-course",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        token = create_access_token(subject=str(instructor_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        course_data = {
            "title": "React开发",
            "description": "React前端开发课程",
            "price": 299.0,
            "level": "intermediate",
            "status": "draft",
            "category_id": str(category.id)
        }
        
        response = await async_client.post(
            "/api/v1/courses/",
            json=course_data,
            headers=headers
        )
        print(f"Create course response status: {response.status_code}")
        print(f"Create course response content: {response.text}")
        assert response.status_code == 201
        
        data = response.json()
        assert data["title"] == "React开发"
        assert data["instructor_id"] == str(instructor_user.id)
        assert data["category_id"] == str(category.id)
    
    @pytest.mark.asyncio
    async def test_create_course_forbidden(self, async_client: AsyncClient, db_session: AsyncSession, test_user):
        """测试普通用户创建课程被禁止"""
        # 先保存用户到数据库
        db_session.add(test_user)
        await db_session.commit()
        await db_session.refresh(test_user)
        
        token = create_access_token(subject=str(test_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        course_data = {
            "title": "测试课程",
            "description": "测试描述",
            "price": 99.0,
            "level": "beginner",
            "category_id": str(uuid4())
        }
        
        response = await async_client.post(
            "/api/v1/courses/",
            json=course_data,
            headers=headers
        )
        assert response.status_code == 403
        assert "无权限创建课程" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_get_my_courses(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试获取我的课程"""
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-my-courses",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        course = Course(
            title="我的课程",
            description="我创建的课程",
            price=99.0,
            level="intermediate",
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id
        )
        db_session.add(course)
        await db_session.commit()
        
        token = create_access_token(subject=str(instructor_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        response = await async_client.get("/api/v1/courses/my", headers=headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 1
        assert data["courses"][0]["title"] == "我的课程"


class TestLectureAPI:
    """讲座API测试"""
    
    @pytest.mark.asyncio
    async def test_get_course_lectures(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试获取课程讲座列表"""
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-lectures",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        course = Course(
            title="Python基础",
            description="Python编程基础课程",
            price=99.0,
            level="beginner",
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        lecture = Lecture(
            title="第一讲：Python简介",
            description="Python语言介绍",
            duration_seconds=1800,
            order_index=1,
            is_free=True,
            course_id=course.id
        )
        db_session.add(lecture)
        await db_session.commit()
        
        response = await async_client.get(f"/api/v1/courses/{course.id}/lectures")
        if response.status_code != 200:
            print(f"Response status: {response.status_code}")
            print(f"Response content: {response.text}")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["title"] == "第一讲：Python简介"
        assert data[0]["is_free"] is True
    
    @pytest.mark.asyncio
    async def test_create_lecture_as_instructor(self, async_client: AsyncClient, db_session: AsyncSession, instructor_user):
        """测试讲师创建讲座"""
        # 先保存用户到数据库
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-create-lecture",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        course = Course(
            title="Python基础",
            description="Python编程基础课程",
            price=99.0,
            level="beginner",
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        token = create_access_token(subject=str(instructor_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        lecture_data = {
            "title": "第二讲：变量和数据类型",
            "description": "学习Python变量和基本数据类型",
            "duration_seconds": 2400,
            "order_index": 2,
            "is_free": False,
            "course_id": str(course.id)
        }
        
        response = await async_client.post(
            "/api/v1/courses/lectures",
            json=lecture_data,
            headers=headers
        )
        # 添加调试输出
        print(f"Create lecture response status: {response.status_code}")
        print(f"Create lecture response content: {response.text}")
        assert response.status_code == 201
        
        data = response.json()
        assert data["title"] == "第二讲：变量和数据类型"
        assert data["course_id"] == str(course.id)
        assert data["is_free"] is False
    
    @pytest.mark.asyncio
    async def test_create_lecture_forbidden(self, async_client: AsyncClient, db_session: AsyncSession, test_user, instructor_user):
        """测试普通用户创建讲座被禁止"""
        # 先保存用户到数据库
        db_session.add(test_user)
        db_session.add(instructor_user)
        await db_session.commit()
        await db_session.refresh(test_user)
        await db_session.refresh(instructor_user)
        
        category = Category(
            name="编程",
            description="编程相关课程",
            slug="programming-lecture-forbidden",
            is_active=True
        )
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)
        
        course = Course(
            title="Python基础",
            description="Python编程基础课程",
            price=99.0,
            level="beginner",
            status="published",
            instructor_id=instructor_user.id,
            category_id=category.id
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        
        token = create_access_token(subject=str(test_user.id))
        headers = {"Authorization": f"Bearer {token}"}
        
        lecture_data = {
            "title": "测试讲座",
            "description": "测试描述",
            "duration_seconds": 1800,
            "order_index": 1,
            "is_free": True,
            "course_id": str(course.id)
        }
        
        response = await async_client.post(
            "/api/v1/courses/lectures",
            json=lecture_data,
            headers=headers
        )
        assert response.status_code == 403
        assert "无权限创建讲座" in response.json()["detail"]