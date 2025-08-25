"""健康检查API端点"""

import asyncio
from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.database import get_db
from app.core.redis import get_cache_client, RedisClient
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get("/")
async def health_check() -> Dict[str, Any]:
    """基础健康检查"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get("/detailed")
async def detailed_health_check(
    db: AsyncSession = Depends(get_db),
    cache: RedisClient = Depends(get_cache_client),
) -> Dict[str, Any]:
    """详细健康检查，包含依赖服务状态"""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "checks": {},
    }
    
    # 检查数据库连接
    try:
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        health_status["checks"]["database"] = {
            "status": "healthy",
            "message": "数据库连接正常",
        }
    except Exception as e:
        logger.error("数据库健康检查失败", error=str(e))
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "message": f"数据库连接失败: {str(e)}",
        }
        health_status["status"] = "unhealthy"
    
    # 检查Redis缓存连接
    try:
        await cache.client.ping()
        health_status["checks"]["redis_cache"] = {
            "status": "healthy",
            "message": "Redis缓存连接正常",
        }
    except Exception as e:
        logger.error("Redis缓存健康检查失败", error=str(e))
        health_status["checks"]["redis_cache"] = {
            "status": "unhealthy",
            "message": f"Redis缓存连接失败: {str(e)}",
        }
        health_status["status"] = "unhealthy"
    
    # 如果有任何检查失败，返回503状态码
    if health_status["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status,
        )
    
    return health_status


@router.get("/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_db),
    cache: RedisClient = Depends(get_cache_client),
) -> Dict[str, str]:
    """就绪检查，用于Kubernetes readiness probe"""
    try:
        # 快速检查关键依赖
        await asyncio.gather(
            db.execute(text("SELECT 1")),
            cache.client.ping(),
        )
        return {"status": "ready"}
    except Exception as e:
        logger.error("就绪检查失败", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not ready", "error": str(e)},
        )


@router.get("/live")
async def liveness_check() -> Dict[str, str]:
    """存活检查，用于Kubernetes liveness probe"""
    return {"status": "alive"}