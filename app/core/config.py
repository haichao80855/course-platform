"""应用配置模块"""
# CHANGED: 修复pydantic v2导入问题
# 为什么出错: pydantic v2中BaseSettings已移动到pydantic-settings包
# 为什么这样修复: 按照官方迁移指南，从pydantic_settings导入BaseSettings

import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类"""
    
    # 应用基础配置
    APP_NAME: str = "Course Platform API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    
    # 数据库配置
    DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/course_platform"
    DATABASE_ECHO: bool = False
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 30
    
    # Redis配置
    REDIS_CACHE_URL: str = "redis://localhost:6379/0"
    REDIS_BROKER_URL: str = "redis://localhost:6380/0"
    REDIS_CACHE_TTL: int = 3600
    
    # JWT配置
    JWT_SECRET_KEY_PATH: str = "./secrets/jwt_private_key.pem"
    JWT_PUBLIC_KEY_PATH: str = "./secrets/jwt_public_key.pem"
    JWT_ALGORITHM: str = "RS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    
    # 兼容性配置（用于security.py）
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    ALGORITHM: str = "RS256"
    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48
    
    # 安全配置
    SECRET_KEY: str = "your-super-secret-key-change-in-production"
    # CHANGED: 修复CORS_ORIGINS默认值与.env不匹配问题
    # 为什么出错: .env中有3个值但默认值只有2个，导致类型验证失败
    # 为什么这样修复: 更新默认值匹配.env文件中的配置
    CORS_ORIGINS: Union[str, List[str]] = ["http://localhost:3000", "http://localhost:8080", "http://127.0.0.1:3000"]
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1", "0.0.0.0"]
    
    # 限流配置
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60
    
    # 文件上传配置
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE: int = 10485760  # 10MB
    ALLOWED_EXTENSIONS: List[str] = ["jpg", "jpeg", "png", "gif", "pdf", "mp4", "mov"]
    
    # 邮件配置
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    
    # 支付配置
    STRIPE_SECRET_KEY: Optional[str] = None
    STRIPE_PUBLISHABLE_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = None
    STRIPE_CURRENCY: str = "usd"
    PAYMENT_SUCCESS_URL: str = "http://localhost:3000/payment/success"
    PAYMENT_CANCEL_URL: str = "http://localhost:3000/payment/cancel"
    
    # 监控配置
    SENTRY_DSN: Optional[str] = None
    OTEL_SERVICE_NAME: str = "course-platform-api"
    OTEL_EXPORTER_PROMETHEUS_HOST: str = "0.0.0.0"
    OTEL_EXPORTER_PROMETHEUS_PORT: int = 8001
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_FILE: str = "./logs/app.log"
    
    # CHANGED: 更新pydantic v2 validator语法
    # 为什么出错: pydantic v2中@validator已被@field_validator替代
    # 为什么这样修复: 按照pydantic v2迁移指南，使用@field_validator并调整参数
    
    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        """解析CORS origins"""
        # 添加调试信息
        print(f"DEBUG: CORS_ORIGINS input value: {repr(v)}, type: {type(v)}")
        
        # 处理None或空值
        if v is None or v == "":
            print("DEBUG: CORS_ORIGINS is None or empty, using default")
            return ["http://localhost:3000", "http://localhost:8080", "http://127.0.0.1:3000"]
        
        # 处理字符串
        if isinstance(v, str):
            # 检查是否是JSON格式
            if v.startswith("[") and v.endswith("]"):
                try:
                    import json
                    return json.loads(v)
                except json.JSONDecodeError:
                    print(f"DEBUG: Failed to parse JSON: {v}")
                    pass
            # 处理逗号分隔的字符串
            result = [i.strip() for i in v.split(",") if i.strip()]
            print(f"DEBUG: Parsed comma-separated string to: {result}")
            return result
        
        # 处理列表
        elif isinstance(v, list):
            print(f"DEBUG: Input is already a list: {v}")
            return v
        
        # 其他情况
        print(f"DEBUG: Unexpected type for CORS_ORIGINS: {type(v)}, value: {repr(v)}")
        raise ValueError(f"Invalid CORS_ORIGINS value: {repr(v)} (type: {type(v)})")
    
    @field_validator("ALLOWED_HOSTS", mode="before")
    @classmethod
    def assemble_allowed_hosts(cls, v):
        """解析允许的主机"""
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    @field_validator("ALLOWED_EXTENSIONS", mode="before")
    @classmethod
    def assemble_allowed_extensions(cls, v):
        """解析允许的文件扩展名"""
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    @property
    def jwt_private_key(self) -> str:
        """读取JWT私钥"""
        try:
            with open(self.JWT_SECRET_KEY_PATH, "r") as f:
                return f.read()
        except FileNotFoundError:
            raise ValueError(f"JWT private key file not found: {self.JWT_SECRET_KEY_PATH}")
    
    @property
    def jwt_public_key(self) -> str:
        """读取JWT公钥"""
        try:
            with open(self.JWT_PUBLIC_KEY_PATH, "r") as f:
                return f.read()
        except FileNotFoundError:
            raise ValueError(f"JWT public key file not found: {self.JWT_PUBLIC_KEY_PATH}")
    
    # CHANGED: 更新pydantic v2 Config语法
    # 为什么出错: pydantic v2中Config类已被model_config替代
    # 为什么这样修复: 按照pydantic v2迁移指南，使用SettingsConfigDict
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        # 禁用JSON解析，避免pydantic_settings尝试将字符串解析为JSON
        env_parse_none_str=None,
        # 确保使用字符串解析而不是JSON解析
        json_schema_extra={"env_parse_enums": False}
    )


@lru_cache()
def get_settings() -> Settings:
    """获取配置实例（单例模式）"""
    return Settings()


# 全局配置实例
settings = get_settings()