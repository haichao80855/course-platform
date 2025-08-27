#!/usr/bin/env python3
"""
调试测试修改密码功能 - 模拟测试环境
"""

import asyncio
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.user import User
from app.services.user import UserService
from app.core.security import get_password_hash
import uuid
import time

async def debug_test_change_password():
    """调试测试修改密码功能"""
    
    base_url = "http://localhost:8000"
    
    # 创建测试用户（模拟test_user fixture）
    timestamp = int(time.time())
    test_email = f"test{timestamp}@example.com"
    test_username = f"testuser{timestamp}"
    
    async for session in get_db():
        # 创建新的测试用户
        test_user_data = {
            "username": test_username,
            "email": test_email,
            "hashed_password": get_password_hash("testpassword123"),
            "is_active": True
        }
        
        test_user = User(**test_user_data)
        session.add(test_user)
        await session.commit()
        await session.refresh(test_user)
        
        print(f"创建测试用户: {test_user.email}, ID: {test_user.id}")
        break
    
    async with httpx.AsyncClient() as client:
        # 1. 登录获取令牌（模拟测试中的登录流程）
        login_data = {
            "email": test_email,
            "password": "testpassword123"
        }
        
        print("\n1. 登录获取令牌...")
        login_response = await client.post(f"{base_url}/api/v1/auth/login", json=login_data)
        print(f"登录状态码: {login_response.status_code}")
        print(f"登录响应: {login_response.text}")
        
        if login_response.status_code != 200:
            print("登录失败，停止测试")
            return
        
        login_result = login_response.json()
        print(f"登录响应结构: {login_result}")
        
        # 根据实际响应结构获取access_token
        if "data" in login_result:
            access_token = login_result["data"]["access_token"]
        else:
            access_token = login_result["access_token"]
        print(f"获取到访问令牌: {access_token[:50]}...")
        
        # 2. 验证当前用户（确保令牌有效）
        print("\n2. 验证当前用户...")
        headers = {"Authorization": f"Bearer {access_token}"}
        current_user_response = await client.get(f"{base_url}/api/v1/auth/me", headers=headers)
        print(f"当前用户状态码: {current_user_response.status_code}")
        print(f"当前用户响应: {current_user_response.text}")
        
        if current_user_response.status_code != 200:
            print("获取当前用户失败，令牌可能无效")
            return
        
        # 3. 修改密码（模拟测试中的修改密码流程）
        print("\n3. 修改密码...")
        change_password_data = {
            "old_password": "testpassword123",
            "new_password": "NewPassword123!"
        }
        
        change_response = await client.put(
            f"{base_url}/api/v1/auth/change-password", 
            json=change_password_data, 
            headers=headers
        )
        print(f"修改密码状态码: {change_response.status_code}")
        print(f"修改密码响应: {change_response.text}")
        
        if change_response.status_code == 401:
            print("\n❌ 修改密码返回401未授权错误！")
            print("这与测试失败的情况一致")
            
            # 检查令牌是否仍然有效
            print("\n4. 再次验证当前用户（检查令牌状态）...")
            recheck_response = await client.get(f"{base_url}/api/v1/auth/me", headers=headers)
            print(f"重新检查用户状态码: {recheck_response.status_code}")
            print(f"重新检查用户响应: {recheck_response.text}")
            
        elif change_response.status_code == 200:
            print("\n✅ 修改密码成功！")
            
            # 4. 使用新密码登录验证
            print("\n4. 使用新密码登录验证...")
            new_login_data = {
                "email": test_email,
                "password": "NewPassword123!"
            }
            
            new_login_response = await client.post(f"{base_url}/api/v1/auth/login", json=new_login_data)
            print(f"新密码登录状态码: {new_login_response.status_code}")
            print(f"新密码登录响应: {new_login_response.text}")
        else:
            print(f"\n❌ 修改密码失败，状态码: {change_response.status_code}")

if __name__ == "__main__":
    asyncio.run(debug_test_change_password())