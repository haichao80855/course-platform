#!/usr/bin/env python3
"""调试认证流程"""

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import create_access_token, verify_token
from app.middleware.auth import AuthMiddleware
from app.models.user import User
from sqlalchemy import select

async def debug_auth():
    """调试认证流程"""
    # 获取数据库会话
    async for db in get_db():
        try:
            # 查找一个测试用户
            result = await db.execute(select(User).limit(1))
            user = result.scalar_one_or_none()
            
            if not user:
                print("没有找到用户")
                return
                
            print(f"找到用户: ID={user.id}, Email={user.email}")
            
            # 生成访问令牌
            access_token = create_access_token(user.id)
            print(f"生成的访问令牌: {access_token[:50]}...")
            
            # 验证令牌
            payload = verify_token(access_token)
            print(f"令牌载荷: {payload}")
            
            # 从载荷中提取用户ID
            user_id_str = payload.get("sub")
            print(f"提取的用户ID字符串: {user_id_str}")
            
            # 转换为整数
            user_id_int = int(user_id_str)
            print(f"转换后的用户ID整数: {user_id_int}")
            
            # 使用AuthMiddleware查找用户
            auth_middleware = AuthMiddleware(db=db, required=True)
            found_user = await auth_middleware._get_user_by_id(user_id_int)
            
            if found_user:
                print(f"通过AuthMiddleware找到用户: ID={found_user.id}, Email={found_user.email}")
            else:
                print("AuthMiddleware未找到用户")
                
        except Exception as e:
            print(f"错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            break

if __name__ == "__main__":
    asyncio.run(debug_auth())