"""用户认证相关的API端点"""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.database import get_db
from app.core.security import (
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token
)
from app.middleware.auth import (
    get_current_active_user_dependency,
    get_current_user,
    verify_refresh_token,
    security
)
from app.models.user import User, RefreshToken
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    PasswordChangeRequest,
    LogoutRequest,
    UserUpdate,
    UserRegisterResponse,
    TokenVerificationResponse
)
from app.schemas.common import MessageResponse
# CHANGED: 修复导入路径 - 删除了重复的user_service.py文件，统一使用user.py中的UserService实现
from app.services.user import UserService


router = APIRouter()


@router.post("/register", response_model=UserRegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_data: UserCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    用户注册
    
    Args:
        user_data: 用户注册数据
        background_tasks: 后台任务
        db: 数据库会话
        
    Returns:
        创建的用户信息
        
    Raises:
        HTTPException: 注册失败时抛出
    """
    user_service = UserService(db)
    
    try:
        # 创建用户
        user = await user_service.create_user(user_data)
        
        # TODO: 添加发送验证邮件的后台任务
        # background_tasks.add_task(send_verification_email, user.email, user.id)
        
        return UserRegisterResponse(
            user=UserResponse.model_validate(user),
            message="用户注册成功"
        )
        
    except HTTPException:
        # CHANGED: 修复异常处理逻辑
        # 为什么出错: WeakPasswordException等自定义异常继承自HTTPException，但被通用Exception捕获并重新包装为500错误
        # 为什么这样修复: 让HTTPException直接抛出，保持原有的状态码和错误信息
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        # 临时调试：输出具体错误信息
        import traceback
        print(f"用户注册失败: {str(e)}")
        print(f"详细错误信息: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"注册失败: {str(e)}"  # 临时显示具体错误
        )


@router.post("/login", response_model=TokenResponse)
async def login(
    user_data: UserLogin,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    用户登录
    
    Args:
        user_data: 用户登录数据
        db: 数据库会话
        
    Returns:
        JWT令牌和用户信息
        
    Raises:
        HTTPException: 登录失败时抛出
    """
    user_service = UserService(db)
    
    try:
        # 验证用户凭据
        user = await user_service.authenticate_user(
            email=user_data.email,
            password=user_data.password
        )
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="邮箱或密码错误",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # 检查用户状态
        # CHANGED: 修复非活跃用户登录的状态码，从401改为403
        # 为什么出错：测试期望非活跃用户登录返回403状态码，但实际返回401
        # 为什么这样修复：403 Forbidden更准确地表示用户身份验证成功但没有权限（账户未激活）
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="用户账户未激活",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # 生成令牌
        tokens = await user_service.generate_tokens(user.id)
        
        # 更新最后登录时间
        await db.execute(
            update(User)
            .where(User.id == user.id)
            .values(last_login_at=datetime.utcnow())
        )
        
        # 提交所有事务（包括令牌生成和最后登录时间更新）
        await db.commit()
        
        # 重新获取用户信息以确保所有字段都可访问
        await db.refresh(user)
        
        return TokenResponse(
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            token_type="bearer",
            expires_in=tokens["expires_in"],
            user=UserResponse.model_validate(user)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # 添加详细的错误日志记录
        import traceback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"登录过程中发生异常: {str(e)}")
        logger.error(f"异常堆栈: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登录失败，请稍后重试"
        )


@router.post("/refresh", response_model=RefreshTokenResponse)
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    刷新访问令牌
    
    Args:
        refresh_data: 刷新令牌请求数据
        db: 数据库会话
        
    Returns:
        新的访问令牌
        
    Raises:
        HTTPException: 刷新失败时抛出
    """
    user_service = UserService(db)
    
    try:
        # CHANGED: 修复刷新令牌逻辑
        # 为什么出错: verify_refresh_token返回User对象，但代码期望有user_id属性的对象
        # 为什么这样修复: 直接使用verify_refresh_token返回的User对象，无需重复查询
        user = await verify_refresh_token(
            refresh_data.refresh_token, db
        )
        
        # verify_refresh_token已经验证了用户存在且活跃，无需重复检查
        
        # 生成新的访问令牌
        new_tokens = await user_service.generate_tokens(user.id)
        
        # 提交事务
        await db.commit()
        
        return RefreshTokenResponse(
            access_token=new_tokens["access_token"],
            token_type="bearer",
            expires_in=new_tokens["expires_in"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="令牌刷新失败，请重新登录"
        )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    logout_data: LogoutRequest,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    用户登出
    
    Args:
        logout_data: 登出请求数据
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        操作结果消息
    """
    user_service = UserService(db)
    
    try:
        if logout_data.logout_all:
            # 撤销用户所有令牌
            await user_service.revoke_all_tokens(current_user.id)
        elif logout_data.refresh_token:
            # 撤销指定的刷新令牌
            await user_service.revoke_refresh_token(logout_data.refresh_token)
        
        return MessageResponse(
            message="登出成功",
            success=True
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登出失败，请稍后重试"
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user_dependency)
) -> Any:
    """
    获取当前用户信息
    
    Args:
        current_user: 当前用户
        
    Returns:
        用户信息
    """
    return UserResponse.model_validate(current_user)


@router.put("/change-password", response_model=MessageResponse)
async def change_password(
    password_data: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    修改密码
    
    Args:
        password_data: 密码修改数据
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        操作结果消息
        
    Raises:
        HTTPException: 修改失败时抛出
    """
    user_service = UserService(db)
    
    try:
        # 验证旧密码
        if not verify_password(password_data.old_password, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="旧密码错误"
            )
        
        # 更新密码
        await user_service.update_password(
            current_user.id,
            password_data.old_password,
            password_data.new_password
        )
        
        # 撤销所有现有令牌（强制重新登录）
        await user_service.revoke_all_tokens(current_user.id)
        
        return MessageResponse(
            message="密码修改成功，请重新登录",
            success=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码修改失败，请稍后重试"
        )


@router.post("/verify-token", response_model=TokenVerificationResponse)
async def verify_access_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    验证访问令牌
    
    Args:
        credentials: HTTP认证凭据
        db: 数据库会话
        
    Returns:
        令牌验证结果
        
    Raises:
        HTTPException: 验证失败时抛出
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证令牌",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    try:
        # 验证令牌
        payload = verify_token(credentials.credentials)
        user_id = payload.get("sub")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的令牌格式",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # 查询用户
        result = await db.execute(
            select(User).where(User.id == UUID(user_id))
        )
        user = result.scalar_one_or_none()
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在或已被禁用",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        return TokenVerificationResponse(
            valid=True,
            user_id=user.id,
            user=UserResponse.model_validate(user)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌验证失败",
            headers={"WWW-Authenticate": "Bearer"}
        )


@router.get("/check-email/{email}")
async def check_email_availability(
    email: str,
    db: AsyncSession = Depends(get_db)
) -> dict[str, bool]:
    """
    检查邮箱是否可用
    
    Args:
        email: 邮箱地址
        db: 数据库会话
        
    Returns:
        邮箱可用性信息
    """
    result = await db.execute(
        select(User).where(User.email == email)
    )
    user = result.scalar_one_or_none()
    
    return {
        "available": user is None
    }


@router.get("/check-username/{username}")
async def check_username_availability(
    username: str,
    db: AsyncSession = Depends(get_db)
) -> dict[str, bool]:
    """
    检查用户名是否可用
    
    Args:
        username: 用户名
        db: 数据库会话
        
    Returns:
        用户名可用性信息
    """
    result = await db.execute(
        select(User).where(User.username == username)
    )
    user = result.scalar_one_or_none()
    
    return {
        "available": user is None
    }