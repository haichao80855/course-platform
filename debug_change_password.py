import asyncio
from httpx import AsyncClient
from app.main import app

async def test_change_password():
    """测试修改密码功能"""
    async with AsyncClient(app=app, base_url="http://localhost:8000") as client:
        # 1. 注册用户
        print("1. 注册用户...")
        import time
        timestamp = int(time.time())
        register_data = {
            "email": f"test{timestamp}@example.com",
            "username": f"testuser{timestamp}",
            "password": "TestPassword123!",
            "role": "student"
        }
        register_response = await client.post("/api/v1/auth/register", json=register_data)
        print(f"注册状态码: {register_response.status_code}")
        if register_response.status_code != 201:
            print(f"注册失败: {register_response.text}")
            return
        
        # 2. 登录获取令牌
        print("\n2. 登录获取令牌...")
        login_data = {
            "email": f"test{timestamp}@example.com",
            "password": "TestPassword123!"
        }
        login_response = await client.post("/api/v1/auth/login", json=login_data)
        print(f"登录状态码: {login_response.status_code}")
        if login_response.status_code != 200:
            print(f"登录失败: {login_response.text}")
            return
        
        login_result = login_response.json()
        access_token = login_result["access_token"]
        print(f"获取到访问令牌: {access_token[:50]}...")
        
        # 3. 测试修改密码
        print("\n3. 测试修改密码...")
        change_password_data = {
            "old_password": "TestPassword123!",
            "new_password": "NewPassword123!"
        }
        headers = {"Authorization": f"Bearer {access_token}"}
        change_response = await client.put("/api/v1/auth/change-password", json=change_password_data, headers=headers)
        print(f"修改密码状态码: {change_response.status_code}")
        print(f"修改密码响应: {change_response.text}")
        
        if change_response.status_code == 200:
            print("密码修改成功！")
            
            # 4. 使用新密码登录验证
            print("\n4. 使用新密码登录验证...")
            new_login_data = {
                "email": f"test{timestamp}@example.com",
                "password": "NewPassword123!"
            }
            new_login_response = await client.post("/api/v1/auth/login", json=new_login_data)
            print(f"新密码登录状态码: {new_login_response.status_code}")
            if new_login_response.status_code == 200:
                print("新密码登录成功！")
            else:
                print(f"新密码登录失败: {new_login_response.text}")
        else:
            print("密码修改失败")

if __name__ == "__main__":
    asyncio.run(test_change_password())