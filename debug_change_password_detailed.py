#!/usr/bin/env python3
"""详细调试修改密码功能"""

import asyncio
import time
from httpx import AsyncClient
from app.main import app


async def debug_change_password():
    """调试修改密码功能"""
    timestamp = int(time.time())
    email = f"testuser{timestamp}@example.com"
    
    async with AsyncClient(app=app, base_url="http://localhost:8000") as client:
        print("=== 调试修改密码功能 ===")
        
        # 1. 注册用户
        print("\n1. 注册用户...")
        register_data = {
            "email": email,
            "username": f"testuser{timestamp}",
            "password": "TestPassword123!",
            "role": "student"
        }
        register_response = await client.post("/api/v1/auth/register", json=register_data)
        print(f"注册状态码: {register_response.status_code}")
        if register_response.status_code != 201:
            print(f"注册失败: {register_response.text}")
            return
        print("注册成功")
        
        # 2. 登录获取令牌
        print("\n2. 登录获取令牌...")
        login_data = {
            "email": email,
            "password": "TestPassword123!"
        }
        login_response = await client.post("/api/v1/auth/login", json=login_data)
        print(f"登录状态码: {login_response.status_code}")
        if login_response.status_code != 200:
            print(f"登录失败: {login_response.text}")
            return
        
        login_result = login_response.json()
        access_token = login_result["access_token"]
        print(f"获取到访问令牌: {access_token[:20]}...")
        
        # 3. 验证当前用户
        print("\n3. 验证当前用户...")
        headers = {"Authorization": f"Bearer {access_token}"}
        current_user_response = await client.get("/api/v1/auth/me", headers=headers)
        print(f"获取当前用户状态码: {current_user_response.status_code}")
        if current_user_response.status_code != 200:
            print(f"获取当前用户失败: {current_user_response.text}")
            return
        
        current_user = current_user_response.json()
        print(f"当前用户: {current_user['email']}")
        
        # 4. 修改密码
        print("\n4. 修改密码...")
        change_password_data = {
            "old_password": "TestPassword123!",
            "new_password": "NewPassword123!"
        }
        change_response = await client.put("/api/v1/auth/change-password", json=change_password_data, headers=headers)
        print(f"修改密码状态码: {change_response.status_code}")
        print(f"修改密码响应: {change_response.text}")
        
        if change_response.status_code != 200:
            print("修改密码失败")
            return
        
        change_result = change_response.json()
        print(f"修改密码成功: {change_result}")
        
        # 5. 使用新密码登录验证
        print("\n5. 使用新密码登录验证...")
        new_login_data = {
            "email": email,
            "password": "NewPassword123!"
        }
        new_login_response = await client.post("/api/v1/auth/login", json=new_login_data)
        print(f"新密码登录状态码: {new_login_response.status_code}")
        if new_login_response.status_code == 200:
            print("新密码登录成功")
        else:
            print(f"新密码登录失败: {new_login_response.text}")
        
        # 6. 验证旧密码不能登录
        print("\n6. 验证旧密码不能登录...")
        old_login_response = await client.post("/api/v1/auth/login", json=login_data)
        print(f"旧密码登录状态码: {old_login_response.status_code}")
        if old_login_response.status_code == 401:
            print("旧密码登录正确被拒绝")
        else:
            print(f"旧密码登录意外成功: {old_login_response.text}")


if __name__ == "__main__":
    asyncio.run(debug_change_password())