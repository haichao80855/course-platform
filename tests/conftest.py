"""测试配置和共享fixture"""

import asyncio
import os
from typing import AsyncGenerator, Generator
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.user import User, RefreshToken
from app.models.course import Category, Course, Lecture
from app.models.enrollment import Enrollment
from app.core.security import get_password_hash
from decimal import Decimal


# 测试数据库配置
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"
TEST_DATABASE_URL_SYNC = "sqlite:///./test.db"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """创建事件循环"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_engine():
    """创建测试数据库引擎"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=StaticPool,
        connect_args={
            "check_same_thread": False,
        },
        echo=False,
    )

    return engine


@pytest_asyncio.fixture
async def db_session(test_engine):
    """创建数据库会话"""
    # 创建所有表
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session_factory = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    session = async_session_factory()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()
        # 清理所有表数据
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)


# CHANGED: 修复数据库依赖覆盖问题
# 为什么出错: override_get_db是同步fixture但依赖异步的db_session，导致依赖注入失败
# 为什么这样修复: 直接在async_client中处理数据库依赖覆盖，避免同步异步fixture混用
# CHANGED: 修复同步TestClient的数据库依赖覆盖问题
# 为什么出错: 同步TestClient没有正确的数据库依赖覆盖，导致使用真实数据库而不是测试数据库
# 为什么这样修复: 使用同步数据库引擎和会话，避免异步同步混用问题
@pytest.fixture
def sync_db_session():
    """创建同步数据库会话"""
    # 创建同步引擎
    sync_engine = create_engine(
        TEST_DATABASE_URL_SYNC,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    # 创建所有表
    Base.metadata.create_all(bind=sync_engine)

    # 创建会话
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()
        # 清理所有表数据
        Base.metadata.drop_all(bind=sync_engine)
        sync_engine.dispose()


# CHANGED: 修复同步TestClient与异步服务的兼容性问题
# 为什么出错: UserService期望AsyncSession，但同步TestClient提供的是同步会话，导致"ChunkedIteratorResult can't be used in 'await' expression"错误
# 为什么这样修复: 让同步TestClient也使用异步数据库会话，确保与异步服务兼容
# CHANGED: 修复同步TestClient与异步服务的兼容性问题
# 为什么出错: UserService期望AsyncSession，但同步TestClient提供的是同步会话，导致"ChunkedIteratorResult can't be used in 'await' expression"错误
# 为什么这样修复: 让同步TestClient也使用异步数据库会话，确保与异步服务兼容
# CHANGED: 统一测试应用与主应用的创建逻辑
# 为什么出错: client fixture 手动创建 FastAPI 实例并逐一添加中间件，与 app.main.py 中的应用配置存在差异，特别是缺少 lifespan 管理，可能导致在测试环境中某些依赖未正确初始化或关闭，从而引发 500 错误。
# 为什么这样修复: 直接调用 app.main.create_app() 来创建测试应用，确保测试环境与主应用具有完全相同的配置（包括中间件和 lifespan），然后仅覆盖数据库依赖。这消除了环境不一致性，确保了测试的准确性。
# CHANGED: 修复测试客户端主机验证问题
# 为什么出错: client fixture 使用 "http://testserver" 作为 base_url，但主应用配置中的 TrustedHostMiddleware 只允许 "localhost" 和 "127.0.0.1"。这导致请求被拒绝，并意外地引发了 500 错误，而不是预期的 400 错误。
# 为什么这样修复: 将 base_url 更改为 "http://localhost"，使其与允许的主机列表匹配，从而通过主机验证。
@pytest.fixture
def client(db_session) -> Generator[TestClient, None, None]:
    """创建测试客户端"""
    from app.main import create_app

    # 使用与主应用相同的创建逻辑
    test_app = create_app()

    # 覆盖数据库依赖
    def override_get_db():
        return db_session

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app, base_url="http://localhost") as test_client:
        yield test_client

    # 清理依赖覆盖
    test_app.dependency_overrides.clear()


# CHANGED: 修复异步客户端的应用实例创建方式
# 为什么出错: async_client fixture 直接使用了从 app.main 导入的全局 app 实例。这种方式破坏了测试的隔离性，如果其他测试修改了全局 app 状态，就会导致当前测试出现意外的 500 错误。
# 为什么这样修复: 修改 async_client，使其与 client fixture 保持一致，通过调用 create_app() 创建一个全新的、干净的应用实例。这确保了每个测试都在独立、一致的环境中运行，消除了状态污染的风险。
@pytest_asyncio.fixture
async def async_client(db_session) -> AsyncGenerator[AsyncClient, None]:
    """创建异步测试客户端"""
    from app.main import create_app

    test_app = create_app()

    def override_get_db():
        return db_session

    test_app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=test_app, base_url="http://localhost") as ac:
        yield ac

    test_app.dependency_overrides.clear()


# CHANGED: 修复test_user fixture的数据库保存问题
# 为什么出错: test_user只是创建了Python对象，但没有保存到数据库，导致登录时找不到用户
# 为什么这样修复: 创建一个异步fixture，将test_user保存到数据库中
@pytest_asyncio.fixture
async def test_user(db_session):
    """创建并保存测试用户到数据库"""
    user = User(
        email="test@example.com",
        username="testuser",
        hashed_password=get_password_hash("TestPassword123!"),
        full_name="Test User",
        is_active=True,
        role="student"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# CHANGED: 修复admin_user fixture的数据库保存问题
# 为什么出错: admin_user只是创建了Python对象，但没有保存到数据库
# 为什么这样修复: 创建一个异步fixture，将admin_user保存到数据库中
@pytest_asyncio.fixture
async def admin_user(db_session):
    """创建并保存管理员用户到数据库"""
    user = User(
        email="admin@example.com",
        username="admin",
        hashed_password=get_password_hash("AdminPassword123!"),
        full_name="Admin User",
        is_active=True,
        role="admin"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# CHANGED: 修复inactive_user fixture的数据库保存问题
# 为什么出错: inactive_user只是创建了Python对象，但没有保存到数据库
# 为什么这样修复: 创建一个异步fixture，将inactive_user保存到数据库中
@pytest_asyncio.fixture
async def inactive_user(db_session):
    """创建并保存未激活用户到数据库"""
    user = User(
        email="inactive@example.com",
        username="inactive",
        hashed_password=get_password_hash("InactivePassword123!"),
        full_name="Inactive User",
        is_active=False,
        role="student"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# CHANGED: 添加同步版本的inactive_user fixture
# 为什么出错: test_login_inactive_user使用同步TestClient但依赖异步inactive_user fixture，导致异步同步混用问题
# 为什么这样修复: 创建同步版本的inactive_user fixture，与同步TestClient兼容
@pytest.fixture
def sync_inactive_user(sync_db_session):
    """创建并保存未激活用户到数据库（同步版本）"""
    user = User(
        email="inactive@example.com",
        username="inactive",
        hashed_password=get_password_hash("InactivePassword123!"),
        full_name="Inactive User",
        is_active=False,
        role="student"
    )
    sync_db_session.add(user)
    sync_db_session.commit()
    sync_db_session.refresh(user)
    return user


@pytest.fixture
def user_data():
    """用户测试数据"""
    import uuid
    unique_id = str(uuid.uuid4())[:8]
    return {
        "email": f"newuser{unique_id}@example.com",
        "username": f"newuser{unique_id}",
        "password": "NewPassword123!",  # 符合强度要求：大写字母、小写字母、数字、特殊字符
        "role": "student"
    }


@pytest.fixture
def login_data():
    """登录测试数据"""
    return {
        "email": "test@example.com",
        "password": "TestPassword123!"  # 与 test_user 的密码匹配
    }


# REMOVED: test_category fixture已不再需要
# 原因: test_course现在在内部创建自己的category并保存到数据库


# CHANGED: 修复instructor_user fixture的数据库保存问题
# 为什么出错: instructor_user只是创建了Python对象，但没有保存到数据库
# 为什么这样修复: 创建一个异步fixture，将instructor_user保存到数据库中
@pytest_asyncio.fixture
async def instructor_user(db_session):
    """创建并保存讲师用户到数据库"""
    user = User(
        email="instructor@example.com",
        username="instructor",
        hashed_password=get_password_hash("InstructorPassword123!"),
        full_name="Instructor User",
        is_active=True,
        role="instructor"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# CHANGED: 修复test_course fixture的异步依赖问题
# 为什么出错: test_course是同步fixture但依赖于异步的instructor_user fixture，导致UUID类型错误
# 为什么这样修复: 将test_course改为异步fixture，并保存到数据库中
@pytest_asyncio.fixture
async def test_course(db_session, instructor_user):
    """创建并保存测试课程到数据库"""
    # 创建测试分类
    category = Category(
        name="编程开发",
        slug="programming-test-course",
        description="编程相关课程",
        is_active=True
    )
    db_session.add(category)
    await db_session.commit()
    await db_session.refresh(category)

    # 创建测试课程
    course = Course(
        instructor_id=instructor_user.id,
        category_id=category.id,
        title="Python基础教程",
        description="从零开始学习Python编程",
        price=Decimal("99.00"),
        status="published",
        duration_minutes=120,
        level="beginner"  # 添加必需的level字段
    )
    db_session.add(course)
    await db_session.commit()
    await db_session.refresh(course)
    return course


# CHANGED: 修复test_lecture fixture的异步依赖问题
# 为什么出错: test_lecture依赖于异步的test_course fixture
# 为什么这样修复: 将test_lecture改为异步fixture，并保存到数据库中
@pytest_asyncio.fixture
async def test_lecture(db_session, test_course):
    """创建并保存测试章节到数据库"""
    lecture = Lecture(
        course_id=test_course.id,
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
    return lecture


# CHANGED: 修复test_enrollment fixture的异步依赖问题
# 为什么出错: test_enrollment依赖于异步的test_user和test_course fixtures
# 为什么这样修复: 将test_enrollment改为异步fixture，并保存到数据库中
@pytest_asyncio.fixture
async def test_enrollment(db_session, test_user, test_course):
    """创建并保存测试报名记录到数据库"""
    enrollment = Enrollment(
        user_id=test_user.id,
        course_id=test_course.id
    )
    db_session.add(enrollment)
    await db_session.commit()
    await db_session.refresh(enrollment)
    return enrollment


# CHANGED: 修复create_course fixture的异步定义问题
# 为什么出错: 使用了@pytest_asyncio.fixture装饰器但函数没有async关键字，导致fixture定义错误
# 为什么这样修复: 添加async关键字使其成为正确的异步fixture
@pytest_asyncio.fixture
async def create_course(db_session, instructor_user):
    """
    Factory for creating courses.
    """
    async def _create_course(
        title: str,
        description: str,
        price: Decimal = Decimal("99.00"),
        status: str = "published",
        level: str = "beginner",
        category_id: str = None,
        instructor_id: str = None,
    ):
        from uuid import uuid4

        # CHANGED: 支持可选的category_id和instructor_id参数
        # 为什么出错: 原来的函数不支持自定义分类和讲师，导致测试无法使用预创建的对象
        # 为什么这样修复: 添加条件逻辑，允许使用传入的参数或创建默认对象
        if category_id is None:
            category = Category(
                name=f"Category for {title}",
                slug=f"slug-for-{title.lower().replace(' ', '-')}-{uuid4()}",
                description=f"Description for category of {title}",
                is_active=True,
            )
            db_session.add(category)
            await db_session.commit()
            await db_session.refresh(category)
            category_id = category.id

        if instructor_id is None:
            instructor_id = instructor_user.id

        course = Course(
            instructor_id=instructor_id,
            category_id=category_id,
            title=title,
            description=description,
            price=price,
            status=status,
            level=level,
        )
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)
        return course

    return _create_course