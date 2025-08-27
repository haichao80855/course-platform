"""调试测试文件"""
import asyncio
import pytest
import traceback
from httpx import AsyncClient
from app.main import app
from tests.conftest import *

@pytest.mark.asyncio
async def test_debug_categories(async_client: AsyncClient):
    """调试分类API测试"""
    
    try:
        # 测试分类接口
        response = await async_client.get("/api/v1/courses/categories")
        print(f"\n=== Categories API Debug ===")
        print(f"Status: {response.status_code}")
        print(f"Content: {response.text}")
        print(f"Headers: {dict(response.headers)}")
        
        if response.status_code == 500:
            try:
                error_detail = response.json()
                print(f"Error Detail: {error_detail}")
            except:
                print("Could not parse error as JSON")
        
        # 测试根路径
        root_response = await async_client.get("/")
        print(f"\n=== Root API Debug ===")
        print(f"Status: {root_response.status_code}")
        print(f"Content: {root_response.text}")
        
        # 测试API根路径
        api_root_response = await async_client.get("/api/v1/")
        print(f"\n=== API Root Debug ===")
        print(f"Status: {api_root_response.status_code}")
        print(f"Content: {api_root_response.text}")
        
    except Exception as e:
        print(f"\n=== Exception occurred ===")
        print(f"Exception: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        raise
    
    assert response.status_code == 200

if __name__ == "__main__":
    pytest.main(["-v", "-s", __file__])