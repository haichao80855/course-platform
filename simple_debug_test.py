"""简单的调试测试"""

import asyncio
from httpx import AsyncClient
from app.main import app
from app.core.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base
from app.models.course import Category

# 测试数据库配置
TEST_DATABASE_URL = "sqlite+aiosqlite:///./simple_test.db"

async def test_simple_api():
    """简单的API测试"""
    # 创建测试数据库引擎
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
        echo=True,  # 启用SQL日志
    )
    
    # 创建所有表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # 创建会话
    async_session_factory = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    session = async_session_factory()
    
    try:
        # 创建测试分类
        category = Category(
            name="测试分类",
            description="测试描述",
            slug="test-category",
            is_active=True
        )
        session.add(category)
        await session.commit()
        print(f"创建分类成功: {category.id}")
        
        # 覆盖数据库依赖
        def override_get_db():
            return session
        
        app.dependency_overrides[get_db] = override_get_db
        
        # 测试API
        async with AsyncClient(app=app, base_url="http://localhost") as client:
            response = await client.get("/api/v1/courses/categories")
            print(f"API响应状态码: {response.status_code}")
            print(f"API响应内容: {response.text}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"分类数据: {data}")
            else:
                print(f"API错误: {response.status_code} - {response.text}")
                
    except Exception as e:
        print(f"测试异常: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await session.close()
        app.dependency_overrides.clear()

if __name__ == "__main__":
    asyncio.run(test_simple_api())