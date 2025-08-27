#!/usr/bin/env python3
"""
调试登出流程
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from httpx import AsyncClient
from app.main import app

async def debug_logout():
    """调试登出流程"""
    async with AsyncClient(app=app, base_url="http://localhost:8000") as client:
        # 1. 注册用户
        import time
        timestamp = int(time.time())
        user_data = {
            "email": f"test{timestamp}@example.com",
            "username": f"testuser{timestamp}",
            "password": "TestPassword123!",
            "role": "student"
        }
        
        print("1. 注册用户...")
        register_response = await client.post("/api/v1/auth/register", json=user_data)
        print(f"注册状态码: {register_response.status_code}")
        if register_response.status_code != 201:
            print(f"注册失败: {register_response.text}")
            return
        
        # 2. 登录获取令牌
        login_data = {
            "email": f"test{timestamp}@example.com",
            "password": "TestPassword123!"
        }
        
        print("\n2. 登录获取令牌...")
        login_response = await client.post("/api/v1/auth/login", json=login_data)
        print(f"登录状态码: {login_response.status_code}")
        if login_response.status_code != 200:
            print(f"登录失败: {login_response.text}")
            return
        
        login_result = login_response.json()
        access_token = login_result["access_token"]
        refresh_token = login_result["refresh_token"]
        print(f"获取到访问令牌: {access_token[:50]}...")
        print(f"获取到刷新令牌: {refresh_token[:50]}...")
        
        # 3. 测试获取当前用户（验证令牌有效）
        print("\n3. 测试获取当前用户...")
        headers = {"Authorization": f"Bearer {access_token}"}
        user_response = await client.get("/api/v1/auth/me", headers=headers)
        print(f"获取用户状态码: {user_response.status_code}")
        if user_response.status_code == 200:
            user_info = user_response.json()
            print(f"用户信息: {user_info}")
        else:
            print(f"获取用户失败: {user_response.text}")
            return
        
        # 4. 测试登出
        print("\n4. 测试登出...")
        logout_data = {"refresh_token": refresh_token}
        logout_response = await client.post("/api/v1/auth/logout", json=logout_data, headers=headers)
        print(f"登出状态码: {logout_response.status_code}")
        print(f"登出响应: {logout_response.text}")
        
        if logout_response.status_code == 200:
            print("登出成功！")
            
            # 5. 验证刷新令牌已被撤销
            print("\n5. 验证刷新令牌已被撤销...")
            refresh_data = {"refresh_token": refresh_token}
            refresh_response = await client.post("/api/v1/auth/refresh", json=refresh_data)
            print(f"刷新令牌状态码: {refresh_response.status_code}")
            if refresh_response.status_code == 401:
                print("刷新令牌已正确撤销")
            else:
                print(f"刷新令牌撤销失败: {refresh_response.text}")
        else:
            print(f"登出失败: {logout_response.text}")

if __name__ == "__main__":
    asyncio.run(debug_logout())