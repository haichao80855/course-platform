from typing import Callable
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.models.user import User
from app.models.course import Category, Course

# 测试课程搜索功能
@pytest.mark.asyncio
async def test_search_courses_by_keyword(
    async_client: AsyncClient,
    create_course
):
    """
    Test searching courses by keyword
    """
    # Create courses with specific keywords to test the search
    await create_course(title="Python Basics", description="A basic course for Python.")
    await create_course(title="Java Intro", description="An introductory course for Java.")

    # Search using the keyword 'Python'
    response = await async_client.get("/api/v1/courses/", params={"keyword": "Python"})

    # Validate the response
    assert response.status_code == 200
    response_data = response.json()

    # Validate the search results
    assert "courses" in response_data
    assert len(response_data["courses"]) == 1
    assert response_data["courses"][0]["title"] == "Python Basics"


# CHANGED: 为 create_course 调用添加 description 参数
# 为什么出错: create_course fixture 需要一个 description 参数，但在 test_filter_courses 中调用时被遗漏了，导致 TypeError。
# 为什么这样修复: 为每个 create_course 调用添加一个描述字符串，满足 fixture 的参数要求。
# CHANGED: 统一响应数据字段为 'courses'
# 为什么出错: 测试中断言使用的是 data['data'] 来访问课程列表，但这与 API 响应模型 CourseListResponse 中定义的字段 'courses' 不一致，导致 KeyError。
# 为什么这样修复: 将测试中所有访问课程列表的地方从 data['data'] 修改为 data['courses']，与 API 响应保持一致。
@pytest.mark.asyncio
async def test_filter_courses(
    async_client: AsyncClient, db_session: AsyncSession, create_course: Callable, instructor_user: User
):
    """测试课程搜索和筛选功能"""
    # 创建分类
    category = await create_category(db_session, name="编程语言")

    # 创建课程
    await create_course(
        title="Python入门",
        description="Python入门课程",
        instructor_id=instructor_user.id,
        category_id=category.id,
        price=Decimal("0"),
        level="beginner",
        status="published",
    )
    await create_course(
        title="Java高级编程",
        description="Java高级编程课程",
        instructor_id=instructor_user.id,
        category_id=category.id,
        price=Decimal("199"),
        level="advanced",
        status="published",
    )
    await create_course(
        title="Python数据分析",
        description="Python数据分析课程",
        instructor_id=instructor_user.id,
        category_id=category.id,
        price=Decimal("299"),
        level="intermediate",
        status="published",
    )
    await create_course(
        title="未发布的课程",
        description="一个未发布的课程",
        instructor_id=instructor_user.id,
        category_id=category.id,
        price=Decimal("99"),
        level="beginner",
        status="draft",
    )

    # 1. 无筛选条件 - 应返回所有已发布的课程
    response = await async_client.get("/api/v1/courses/")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert {item["title"] for item in data["courses"]} == {
        "Python入门",
        "Java高级编程",
        "Python数据分析",
    }

    # 2. 按关键词筛选
    response = await async_client.get("/api/v1/courses/", params={"keyword": "Python"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert {item["title"] for item in data["courses"]} == {"Python入门", "Python数据分析"}

    # 3. 按分类筛选
    response = await async_client.get("/api/v1/courses/", params={"category_slug": category.slug})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3

    # 4. 按难度级别筛选
    response = await async_client.get("/api/v1/courses/", params={"level": "beginner"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["courses"][0]["title"] == "Python入门"

    # 5. 按免费/付费筛选
    response = await async_client.get("/api/v1/courses/", params={"is_free": "true"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["courses"][0]["title"] == "Python入门"

    response = await async_client.get("/api/v1/courses/", params={"is_free": "false"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert {item["title"] for item in data["courses"]} == {"Java高级编程", "Python数据分析"}

    # 6. 组合筛选
    response = await async_client.get("/api/v1/courses/", params={"keyword": "Python", "level": "intermediate"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["courses"][0]["title"] == "Python数据分析"


# 保持函数级注释
async def create_category(db: AsyncSession, name: str):
    """
    Create a new category and commit to the database.
    """
    category = Category(name=name, slug=name.lower().replace(" ", "-"), is_active=True)
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category