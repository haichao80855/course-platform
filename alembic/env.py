"""Alembic环境配置文件

用于配置数据库连接和迁移执行环境
"""

import asyncio
import os
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# 导入应用的数据库模型
try:
    from app.core.database import Base
    from app.models import *  # 导入所有模型以确保它们被注册
except ImportError:
    # 如果模型还未创建，使用空的Base
    from sqlalchemy.ext.declarative import declarative_base
    Base = declarative_base()

# Alembic配置对象
config = context.config

# 解释日志配置文件
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 设置目标元数据
target_metadata = Base.metadata


def get_database_url() -> str:
    """获取数据库连接URL
    
    使用FastAPI应用的配置获取数据库连接字符串
    
    Returns:
        str: 数据库连接URL
    """
    try:
        from app.core.config import settings
        # 将异步URL转换为同步URL（Alembic使用同步连接）
        url = settings.DATABASE_URL
        if url.startswith("postgresql+asyncpg://"):
            url = url.replace("postgresql+asyncpg://", "postgresql://")
        return url
    except ImportError:
        # 如果无法导入配置，使用环境变量
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD", "password")
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "5432")
        db_name = os.getenv("DB_NAME", "course_platform")
        
        return f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"


def run_migrations_offline() -> None:
    """在离线模式下运行迁移
    
    这种模式下不需要创建Engine，只需要URL即可
    """
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """执行数据库迁移
    
    Args:
        connection: 数据库连接对象
    """
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """在异步模式下运行迁移
    
    使用异步引擎执行数据库迁移
    """
    configuration = config.get_section(config.config_ini_section)
    # 获取数据库URL并确保使用异步驱动
    db_url = get_database_url()
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://")
    configuration["sqlalchemy.url"] = db_url
    
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """在在线模式下运行迁移
    
    创建Engine并关联连接
    """
    asyncio.run(run_async_migrations())


# 根据上下文决定运行模式
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()