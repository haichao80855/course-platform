"""Redis配置模块"""

import json
from typing import Any, Optional, Union

import redis.asyncio as redis
from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Redis客户端封装类"""
    
    def __init__(self, url: str):
        self.url = url
        self._client: Optional[Redis] = None
    
    async def connect(self) -> None:
        """连接Redis"""
        try:
            self._client = redis.from_url(
                self.url,
                encoding="utf-8",
                decode_responses=True,
                socket_keepalive=True,
                socket_keepalive_options={},
                health_check_interval=30,
            )
            # 测试连接
            await self._client.ping()
            logger.info("Redis连接成功", url=self.url)
        except Exception as e:
            logger.error("Redis连接失败", url=self.url, error=str(e))
            raise
    
    async def disconnect(self) -> None:
        """断开Redis连接"""
        if self._client:
            await self._client.close()
            logger.info("Redis连接已断开")
    
    @property
    def client(self) -> Redis:
        """获取Redis客户端"""
        if not self._client:
            raise RuntimeError("Redis客户端未连接")
        return self._client
    
    async def get(self, key: str) -> Optional[str]:
        """获取缓存值"""
        try:
            return await self.client.get(key)
        except Exception as e:
            logger.error("Redis GET操作失败", key=key, error=str(e))
            return None
    
    async def set(
        self,
        key: str,
        value: Union[str, int, float, dict, list],
        ttl: Optional[int] = None,
    ) -> bool:
        """设置缓存值"""
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            elif not isinstance(value, str):
                value = str(value)
            
            if ttl:
                return await self.client.setex(key, ttl, value)
            else:
                return await self.client.set(key, value)
        except Exception as e:
            logger.error("Redis SET操作失败", key=key, error=str(e))
            return False
    
    async def delete(self, key: str) -> bool:
        """删除缓存"""
        try:
            result = await self.client.delete(key)
            return result > 0
        except Exception as e:
            logger.error("Redis DELETE操作失败", key=key, error=str(e))
            return False
    
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            logger.error("Redis EXISTS操作失败", key=key, error=str(e))
            return False
    
    async def expire(self, key: str, ttl: int) -> bool:
        """设置键的过期时间"""
        try:
            return await self.client.expire(key, ttl)
        except Exception as e:
            logger.error("Redis EXPIRE操作失败", key=key, ttl=ttl, error=str(e))
            return False
    
    async def get_json(self, key: str) -> Optional[Union[dict, list]]:
        """获取JSON格式的缓存值"""
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError as e:
                logger.error("JSON解析失败", key=key, value=value, error=str(e))
        return None
    
    async def set_json(
        self,
        key: str,
        value: Union[dict, list],
        ttl: Optional[int] = None,
    ) -> bool:
        """设置JSON格式的缓存值"""
        return await self.set(key, value, ttl)


# 创建Redis客户端实例
cache_client = RedisClient(settings.REDIS_CACHE_URL)
broker_client = RedisClient(settings.REDIS_BROKER_URL)


async def get_cache_client() -> RedisClient:
    """获取缓存Redis客户端"""
    if not cache_client._client:
        await cache_client.connect()
    return cache_client


async def get_broker_client() -> RedisClient:
    """获取消息代理Redis客户端"""
    if not broker_client._client:
        await broker_client.connect()
    return broker_client