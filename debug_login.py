#!/usr/bin/env python3

import asyncio
import httpx
import traceback

async def test_login():
    """测试登录API"""
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        try:
            # 使用新的邮箱注册用户
            import time
            timestamp = int(time.time())
            email = f"test{timestamp}@example.com"
            username = f"testuser{timestamp}"
            
            register_data = {
                "email": email,
                "username": username,
                "password": "TestPassword123!",
                "confirm_password": "TestPassword123!"
            }
            
            print("注册用户...")
            register_response = await client.post("/api/v1/auth/register", json=register_data)
            print(f"注册响应状态码: {register_response.status_code}")
            if register_response.status_code != 201:
                print(f"注册失败: {register_response.text}")
                return
            
            # 登录
            login_data = {
                "email": email,
                "password": "TestPassword123!"
            }
            
            print("\n登录用户...")
            login_response = await client.post("/api/v1/auth/login", json=login_data)
            print(f"登录响应状态码: {login_response.status_code}")
            print(f"登录响应内容: {login_response.text}")
            
            if login_response.status_code != 200:
                print(f"登录失败，状态码: {login_response.status_code}")
                return
            
            if login_response.status_code == 200:
                tokens = login_response.json()
                print(f"获取到令牌: {tokens.keys()}")
                
                # 测试刷新令牌
                refresh_data = {
                    "refresh_token": tokens["refresh_token"]
                }
                
                print("\n刷新令牌...")
                refresh_response = await client.post("/api/v1/auth/refresh", json=refresh_data)
                print(f"刷新响应状态码: {refresh_response.status_code}")
                print(f"刷新响应内容: {refresh_response.text}")
            
        except Exception as e:
            print(f"发生异常: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_login())