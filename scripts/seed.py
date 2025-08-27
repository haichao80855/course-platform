#!/usr/bin/env python3
"""
数据库种子数据脚本
用于初始化测试数据和基础数据
"""

import asyncio
import sys
from pathlib import Path
from typing import List

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import get_settings
from app.core.logging import setup_logging
import structlog

# 设置日志
setup_logging()
logger = structlog.get_logger(__name__)

settings = get_settings()


class DatabaseSeeder:
    """
    数据库种子数据管理器
    """
    
    def __init__(self):
        self.logger = logger.bind(component="seeder")
    
    async def seed_all(self, db: AsyncSession) -> None:
        """
        执行所有种子数据创建
        
        Args:
            db: 数据库会话
        """
        self.logger.info("开始创建种子数据")
        
        try:
            # 创建基础数据
            await self.create_basic_data(db)
            
            # 创建测试用户
            await self.create_test_users(db)
            
            # 创建测试课程
            await self.create_test_courses(db)
            
            # 创建测试订单
            await self.create_test_orders(db)
            
            # 提交事务
            await db.commit()
            
            self.logger.info("种子数据创建完成")
            
        except Exception as e:
            await db.rollback()
            self.logger.error("种子数据创建失败", error=str(e))
            raise
    
    async def create_basic_data(self, db: AsyncSession) -> None:
        """
        创建基础数据（分类、标签等）
        
        Args:
            db: 数据库会话
        """
        self.logger.info("创建基础数据")
        
        # CHANGED: 实现基础分类数据创建
        # 为什么出错: 数据库中没有初始分类数据，导致API返回空数组
        # 为什么这样修复: 创建一些基础的课程分类数据供测试和演示使用
        from app.models.course import Category
        
        # 检查是否已存在分类数据
        from sqlalchemy import select
        result = await db.execute(select(Category))
        existing_categories = result.scalars().all()
        
        if existing_categories:
            self.logger.info(f"已存在 {len(existing_categories)} 个分类，跳过创建")
            return
        
        categories = [
            {
                "name": "编程开发",
                "slug": "programming",
                "description": "编程和软件开发相关课程，包括Python、Java、JavaScript等",
                "is_active": True
            },
            {
                "name": "数据科学",
                "slug": "data-science",
                "description": "数据分析、机器学习和人工智能相关课程",
                "is_active": True
            },
            {
                "name": "设计创意",
                "slug": "design",
                "description": "UI/UX设计、平面设计和创意相关课程",
                "is_active": True
            },
            {
                "name": "商业管理",
                "slug": "business",
                "description": "商业管理、市场营销和创业相关课程",
                "is_active": True
            },
            {
                "name": "语言学习",
                "slug": "language",
                "description": "外语学习和语言技能提升课程",
                "is_active": True
            }
        ]
        
        for category_data in categories:
            category = Category(**category_data)
            db.add(category)
            self.logger.info(f"创建分类: {category_data['name']}")
        
        await db.flush()  # 确保数据写入数据库
        self.logger.info(f"成功创建 {len(categories)} 个基础分类")
    
    async def create_test_users(self, db: AsyncSession) -> None:
        """
        创建测试用户
        
        Args:
            db: 数据库会话
        """
        self.logger.info("创建测试用户")
        
        # TODO: 实现测试用户创建
        # 需要根据实际的用户模型和认证系统调整
        
        # 示例代码:
        # from app.models.user import User
        # from app.core.security import get_password_hash
        # 
        # test_users = [
        #     {
        #         "email": "admin@example.com",
        #         "username": "admin",
        #         "full_name": "系统管理员",
        #         "password": get_password_hash("admin123"),
        #         "is_active": True,
        #         "is_superuser": True,
        #     },
        #     {
        #         "email": "teacher@example.com",
        #         "username": "teacher",
        #         "full_name": "测试讲师",
        #         "password": get_password_hash("teacher123"),
        #         "is_active": True,
        #         "is_teacher": True,
        #     },
        #     {
        #         "email": "student@example.com",
        #         "username": "student",
        #         "full_name": "测试学生",
        #         "password": get_password_hash("student123"),
        #         "is_active": True,
        #     },
        # ]
        # 
        # for user_data in test_users:
        #     user = User(**user_data)
        #     db.add(user)
        
        pass
    
    async def create_test_courses(self, db: AsyncSession) -> None:
        """
        创建测试课程
        
        Args:
            db: 数据库会话
        """
        self.logger.info("创建测试课程")
        
        # TODO: 实现测试课程创建
        # 需要根据实际的课程模型调整
        
        # 示例代码:
        # from app.models.course import Course, Chapter, Lesson
        # 
        # test_courses = [
        #     {
        #         "title": "Python 基础编程",
        #         "description": "从零开始学习 Python 编程语言",
        #         "price": 199.00,
        #         "is_published": True,
        #         "instructor_id": 2,  # teacher 用户 ID
        #     },
        #     {
        #         "title": "Web 开发实战",
        #         "description": "使用 FastAPI 和 React 构建现代 Web 应用",
        #         "price": 299.00,
        #         "is_published": True,
        #         "instructor_id": 2,
        #     },
        # ]
        # 
        # for course_data in test_courses:
        #     course = Course(**course_data)
        #     db.add(course)
        #     await db.flush()  # 获取课程 ID
        #     
        #     # 创建章节和课时
        #     chapters = [
        #         {"title": "第一章：基础概念", "order": 1, "course_id": course.id},
        #         {"title": "第二章：实践应用", "order": 2, "course_id": course.id},
        #     ]
        #     
        #     for chapter_data in chapters:
        #         chapter = Chapter(**chapter_data)
        #         db.add(chapter)
        
        pass
    
    async def create_test_orders(self, db: AsyncSession) -> None:
        """
        创建测试订单
        
        Args:
            db: 数据库会话
        """
        self.logger.info("创建测试订单")
        
        # TODO: 实现测试订单创建
        # 需要根据实际的订单模型调整
        
        # 示例代码:
        # from app.models.order import Order, OrderItem
        # 
        # test_orders = [
        #     {
        #         "user_id": 3,  # student 用户 ID
        #         "total_amount": 199.00,
        #         "status": "completed",
        #     },
        # ]
        # 
        # for order_data in test_orders:
        #     order = Order(**order_data)
        #     db.add(order)
        #     await db.flush()
        #     
        #     # 创建订单项
        #     order_item = OrderItem(
        #         order_id=order.id,
        #         course_id=1,  # 第一个课程
        #         price=199.00,
        #         quantity=1,
        #     )
        #     db.add(order_item)
        
        pass
    
    async def clear_data(self, db: AsyncSession) -> None:
        """
        清除所有测试数据
        
        Args:
            db: 数据库会话
        """
        self.logger.info("清除测试数据")
        
        try:
            # TODO: 实现数据清除逻辑
            # 注意：需要按照外键依赖关系的逆序删除
            
            # 示例代码:
            # await db.execute(text("DELETE FROM order_items"))
            # await db.execute(text("DELETE FROM orders"))
            # await db.execute(text("DELETE FROM lessons"))
            # await db.execute(text("DELETE FROM chapters"))
            # await db.execute(text("DELETE FROM courses"))
            # await db.execute(text("DELETE FROM users WHERE email LIKE '%@example.com'"))
            # await db.execute(text("DELETE FROM categories"))
            
            await db.commit()
            self.logger.info("测试数据清除完成")
            
        except Exception as e:
            await db.rollback()
            self.logger.error("测试数据清除失败", error=str(e))
            raise


async def main():
    """
    主函数
    """
    import argparse
    
    parser = argparse.ArgumentParser(description="数据库种子数据管理")
    parser.add_argument(
        "action",
        choices=["seed", "clear"],
        help="执行的操作：seed（创建种子数据）或 clear（清除测试数据）"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制执行操作（跳过确认）"
    )
    
    args = parser.parse_args()
    
    # 生产环境保护
    if settings.ENVIRONMENT == "production" and not args.force:
        logger.error("生产环境下不允许执行种子数据操作，使用 --force 参数强制执行")
        sys.exit(1)
    
    # 确认操作
    if not args.force:
        if args.action == "seed":
            confirm = input("确定要创建种子数据吗？这可能会影响现有数据。(y/N): ")
        else:
            confirm = input("确定要清除测试数据吗？此操作不可逆。(y/N): ")
        
        if confirm.lower() != 'y':
            logger.info("操作已取消")
            sys.exit(0)
    
    # 获取数据库会话
    async for db in get_db():
        seeder = DatabaseSeeder()
        
        try:
            if args.action == "seed":
                await seeder.seed_all(db)
                logger.info("种子数据创建成功")
            else:
                await seeder.clear_data(db)
                logger.info("测试数据清除成功")
                
        except Exception as e:
            logger.error(f"操作失败: {e}")
            sys.exit(1)
        
        break  # 只使用第一个会话


if __name__ == "__main__":
    asyncio.run(main())