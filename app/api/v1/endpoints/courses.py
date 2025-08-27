"""课程管理相关API端点"""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
# CHANGED: 修复导入路径和依赖函数
# 为什么出错: get_current_user函数现在需要两个参数，不能直接作为FastAPI依赖使用
# 为什么这样修复: 使用专门的依赖函数get_current_active_user_dependency
from app.middleware.auth import get_current_active_user_dependency
from app.models.user import User
from app.services.course import CourseService, CategoryService, LectureService
from app.schemas.course import (
    CourseCreate, CourseUpdate, CourseResponse, CourseListResponse, CourseSearchRequest,
    CategoryCreate, CategoryUpdate, CategoryResponse,
    LectureCreate, LectureUpdate, LectureResponse
)

router = APIRouter()


# 分类管理端点
@router.get("/categories", response_model=List[CategoryResponse])
async def get_categories(
    active_only: bool = Query(True, description="是否只获取激活的分类"),
    db: AsyncSession = Depends(get_db)
):
    """获取分类列表"""
    category_service = CategoryService(db)
    categories = await category_service.get_categories(active_only=active_only)
    return categories


@router.get("/categories/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """获取分类详情"""
    category_service = CategoryService(db)
    category = await category_service.get_category_by_id(category_id)
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="分类不存在"
        )
    
    return category


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    category_data: CategoryCreate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """创建分类（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限创建分类"
        )
    
    category_service = CategoryService(db)
    return await category_service.create_category(category_data)


@router.put("/categories/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: UUID,
    category_data: CategoryUpdate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """更新分类（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限修改分类"
        )
    
    category_service = CategoryService(db)
    category = await category_service.update_category(category_id, category_data)
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="分类不存在"
        )
    
    return category


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: UUID,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """删除分类（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限删除分类"
        )
    
    category_service = CategoryService(db)
    success = await category_service.delete_category(category_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="分类不存在"
        )


# 课程管理端点
@router.get("/", response_model=CourseListResponse)
async def get_courses(
    keyword: str = Query(None, description="关键词"),
    category_id: UUID = Query(None, description="分类ID"),
    level: str = Query(None, description="课程难度"),
    status: str = Query(None, description="课程状态"),
    is_free: bool = Query(None, description="是否免费"),
    instructor_id: UUID = Query(None, description="讲师ID"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页数量"),
    sort_by: str = Query("created_at", description="排序字段"),
    sort_order: str = Query("desc", description="排序方向"),
    db: AsyncSession = Depends(get_db)
):
    """获取课程列表"""
    search_params = CourseSearchRequest(
        keyword=keyword,
        category_id=category_id,
        level=level,
        status=status,
        is_free=is_free,
        instructor_id=instructor_id,
        page=page,
        size=size,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    course_service = CourseService(db)
    result = await course_service.get_courses(search_params)
    
    return CourseListResponse(**result)


@router.get("/my", response_model=CourseListResponse)
async def get_my_courses(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """获取我的课程（讲师）"""
    if current_user.role not in ["instructor", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限查看课程"
        )
    
    search_params = CourseSearchRequest(
        page=page,
        size=size,
        sort_by="updated_at",
        sort_order="desc"
    )
    
    course_service = CourseService(db)
    result = await course_service.get_courses(search_params, instructor_id=current_user.id)
    
    return CourseListResponse(**result)


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: UUID,
    include_lectures: bool = Query(False, description="是否包含讲座信息"),
    db: AsyncSession = Depends(get_db)
):
    """获取课程详情"""
    course_service = CourseService(db)
    course = await course_service.get_course_by_id(course_id, include_lectures=include_lectures)
    
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="课程不存在"
        )
    
    # 创建响应数据，根据include_lectures参数决定是否包含lectures
    response_data = {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "price": course.price,
        "thumbnail_url": getattr(course, 'cover_image_url', None),  # 映射字段名
        "level": course.level,
        "status": course.status,
        "instructor_id": course.instructor_id,
        "category_id": course.category_id,
        "created_at": course.created_at,
        "updated_at": course.updated_at,
        "category": course.category,
        "lectures": course.lectures if include_lectures else None
    }
    
    return CourseResponse(**response_data)


@router.post("/", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    course_data: CourseCreate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """创建课程（讲师和管理员）"""
    if current_user.role not in ["instructor", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限创建课程"
        )
    
    course_service = CourseService(db)
    course = await course_service.create_course(course_data, current_user.id)
    
    # 手动构建响应数据，避免MissingGreenlet错误
    response_data = {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "price": course.price,
        "thumbnail_url": getattr(course, 'cover_image_url', None),  # 映射字段名
        "level": course.level,
        "status": course.status,
        "instructor_id": course.instructor_id,
        "category_id": course.category_id,
        "created_at": course.created_at,
        "updated_at": course.updated_at,
        "category": course.category,
        "lectures": None  # 新创建的课程没有讲座
    }
    
    return CourseResponse(**response_data)


@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: UUID,
    course_data: CourseUpdate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """更新课程"""
    course_service = CourseService(db)
    course = await course_service.update_course(course_id, course_data, current_user.id)
    
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="课程不存在"
        )
    
    # 手动构建响应数据，避免MissingGreenlet错误
    response_data = {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "price": course.price,
        "thumbnail_url": getattr(course, 'cover_image_url', None),  # 映射字段名
        "level": course.level,
        "status": course.status,
        "instructor_id": course.instructor_id,
        "category_id": course.category_id,
        "created_at": course.created_at,
        "updated_at": course.updated_at,
        "category": course.category,
        "lectures": None  # 更新时不包含讲座信息
    }
    
    return CourseResponse(**response_data)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: UUID,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """删除课程"""
    course_service = CourseService(db)
    success = await course_service.delete_course(course_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="课程不存在"
        )


# 讲座管理端点
@router.get("/{course_id}/lectures", response_model=List[LectureResponse])
async def get_course_lectures(
    course_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """获取课程讲座列表"""
    lecture_service = LectureService(db)
    lectures = await lecture_service.get_course_lectures(course_id)
    return lectures


@router.get("/lectures/{lecture_id}", response_model=LectureResponse)
async def get_lecture(
    lecture_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """获取讲座详情"""
    lecture_service = LectureService(db)
    lecture = await lecture_service.get_lecture_by_id(lecture_id)
    
    if not lecture:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="讲座不存在"
        )
    
    return lecture


@router.post("/lectures", response_model=LectureResponse, status_code=status.HTTP_201_CREATED)
async def create_lecture(
    lecture_data: LectureCreate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """创建讲座"""
    if current_user.role not in ["instructor", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限创建讲座"
        )
    
    lecture_service = LectureService(db)
    return await lecture_service.create_lecture(lecture_data, current_user.id)


@router.put("/lectures/{lecture_id}", response_model=LectureResponse)
async def update_lecture(
    lecture_id: UUID,
    lecture_data: LectureUpdate,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """更新讲座"""
    lecture_service = LectureService(db)
    lecture = await lecture_service.update_lecture(lecture_id, lecture_data, current_user.id)
    
    if not lecture:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="讲座不存在"
        )
    
    return lecture


@router.delete("/lectures/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lecture(
    lecture_id: UUID,
    current_user: User = Depends(get_current_active_user_dependency),
    db: AsyncSession = Depends(get_db)
):
    """删除讲座"""
    lecture_service = LectureService(db)
    success = await lecture_service.delete_lecture(lecture_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="讲座不存在"
        )