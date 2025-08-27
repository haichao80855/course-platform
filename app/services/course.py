"""课程服务层"""

from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.course import Course, Category, Lecture
from app.models.enrollment import Enrollment
from app.models.user import User
from app.schemas.course import (
    CourseCreate, CourseUpdate, CourseSearchRequest,
    CategoryCreate, CategoryUpdate,
    LectureCreate, LectureUpdate
)


class CategoryService:
    """分类服务类"""

    def __init__(self, db: AsyncSession):
        """初始化分类服务

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get_category_by_id(self, category_id: UUID) -> Optional[Category]:
        """根据ID获取分类

        Args:
            category_id: 分类ID

        Returns:
            分类对象或None
        """
        result = await self.db.execute(
            select(Category).where(Category.id == category_id)
        )
        return result.scalar_one_or_none()

    async def get_category_by_slug(self, slug: str) -> Optional[Category]:
        """根据slug获取分类

        Args:
            slug: 分类标识符

        Returns:
            分类对象或None
        """
        result = await self.db.execute(
            select(Category).where(Category.slug == slug)
        )
        return result.scalar_one_or_none()

    async def get_categories(self, active_only: bool = True) -> List[Category]:
        """获取分类列表

        Args:
            active_only: 是否只获取激活的分类

        Returns:
            分类列表
        """
        query = select(Category)
        if active_only:
            query = query.where(Category.is_active == True)

        query = query.order_by(Category.name)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_category(self, category_data: CategoryCreate) -> Category:
        """创建分类

        Args:
            category_data: 分类创建数据

        Returns:
            创建的分类对象

        Raises:
            HTTPException: 分类名称或slug已存在
        """
        # 生成slug
        if not category_data.slug:
            slug = self._generate_slug(category_data.name)
        else:
            slug = category_data.slug

        # 检查slug是否已存在
        existing_category = await self.get_category_by_slug(slug)
        if existing_category:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="分类标识符已存在"
            )

        category = Category(
            name=category_data.name,
            description=category_data.description,
            slug=slug,
            is_active=category_data.is_active
        )

        self.db.add(category)
        await self.db.commit()
        await self.db.refresh(category)

        return category

    async def update_category(self, category_id: UUID, category_data: CategoryUpdate) -> Optional[Category]:
        """更新分类

        Args:
            category_id: 分类ID
            category_data: 分类更新数据

        Returns:
            更新的分类对象或None
        """
        category = await self.get_category_by_id(category_id)
        if not category:
            return None

        # 更新字段
        if category_data.name is not None:
            category.name = category_data.name
        if category_data.description is not None:
            category.description = category_data.description
        if category_data.is_active is not None:
            category.is_active = category_data.is_active

        await self.db.commit()
        await self.db.refresh(category)

        return category

    async def delete_category(self, category_id: UUID) -> bool:
        """删除分类

        Args:
            category_id: 分类ID

        Returns:
            是否删除成功

        Raises:
            HTTPException: 分类下有课程时不能删除
        """
        category = await self.get_category_by_id(category_id)
        if not category:
            return False

        # 检查是否有关联的课程
        course_count = await self.db.scalar(
            select(func.count(Course.id)).where(Course.category_id == category_id)
        )

        if course_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="分类下有课程，无法删除"
            )

        await self.db.delete(category)
        await self.db.commit()

        return True

    def _generate_slug(self, name: str) -> str:
        """生成slug

        Args:
            name: 分类名称

        Returns:
            生成的slug
        """
        import re
        import uuid

        # 中文到英文的映射
        chinese_to_english = {
            '商业': 'business',
            '编程': 'programming',
            '设计': 'design',
            '营销': 'marketing',
            '技术': 'technology',
            '艺术': 'art',
            '音乐': 'music',
            '语言': 'language',
            '科学': 'science',
            '数学': 'math'
        }

        # 如果是中文名称，使用映射
        if name in chinese_to_english:
            base_slug = chinese_to_english[name]
        else:
            # 简单的slug生成逻辑
            slug = re.sub(r'[^\w\s-]', '', name.lower())
            slug = re.sub(r'[-\s]+', '-', slug)
            base_slug = slug.strip('-')

            # 如果处理后为空，使用默认值
            if not base_slug:
                base_slug = 'category'

        # 添加UUID确保唯一性
        slug = f"{base_slug}-{str(uuid.uuid4())[:8]}"

        return slug


class CourseService:
    """课程服务类"""

    def __init__(self, db: AsyncSession):
        """初始化课程服务

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get_course_by_id(self, course_id: UUID, include_lectures: bool = False) -> Optional[Course]:
        """根据ID获取课程

        Args:
            course_id: 课程ID
            include_lectures: 是否包含讲座信息

        Returns:
            课程对象或None
        """
        query = select(Course).where(Course.id == course_id)

        # 总是预加载category关系，避免懒加载问题
        # 根据include_lectures参数决定是否预加载lectures关系
        if include_lectures:
            query = query.options(
                selectinload(Course.lectures),
                selectinload(Course.category),
                selectinload(Course.instructor)  # 预加载讲师信息
            )
        else:
            query = query.options(
                selectinload(Course.category),
                selectinload(Course.instructor)  # 预加载讲师信息
            )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_courses(
        self,
        search_params: CourseSearchRequest,
        instructor_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """获取课程列表

        Args:
            search_params: 搜索参数
            instructor_id: 讲师ID（用于权限控制）

        Returns:
            包含课程列表和分页信息的字典
        """
        query = select(Course).options(
            selectinload(Course.category),
            selectinload(Course.lectures),
            selectinload(Course.instructor)  # 预加载讲师信息
        )

        # 构建查询条件
        conditions = []

        if search_params.keyword:
            conditions.append(
                or_(
                    Course.title.ilike(f"%{search_params.keyword}%"),
                    Course.description.ilike(f"%{search_params.keyword}%")
                )
            )

        if search_params.category_id:
            conditions.append(Course.category_id == search_params.category_id)

        if search_params.level:
            conditions.append(Course.level == search_params.level)

        # CHANGED: 默认筛选已发布的课程
        # 为什么出错: 如果调用者没有提供课程状态，查询不会默认过滤掉“草稿”等非公开状态的课程，导致返回了不应公开的课程。
        # 为什么这样修复: 添加一个else块，在search_params.status未提供时，默认添加一个条件，只选择状态为“published”的课程。
        if search_params.status:
            conditions.append(Course.status == search_params.status)
        else:
            conditions.append(Course.status == "published")

        if search_params.is_free is not None:
            if search_params.is_free:
                conditions.append(Course.price == 0)
            else:
                conditions.append(Course.price > 0)

        if search_params.instructor_id:
            conditions.append(Course.instructor_id == search_params.instructor_id)

        if instructor_id:
            conditions.append(Course.instructor_id == instructor_id)

        if conditions:
            query = query.where(and_(*conditions))

        # 排序
        if search_params.sort_by == "title":
            sort_column = Course.title
        elif search_params.sort_by == "price":
            sort_column = Course.price
        elif search_params.sort_by == "updated_at":
            sort_column = Course.updated_at
        else:
            sort_column = Course.created_at

        if search_params.sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        # 计算总数
        count_query = select(func.count(Course.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))

        total = await self.db.scalar(count_query)

        # 分页
        offset = (search_params.page - 1) * search_params.size
        query = query.offset(offset).limit(search_params.size)

        result = await self.db.execute(query)
        courses = result.scalars().all()

        # 计算页数
        pages = (total + search_params.size - 1) // search_params.size

        return {
            "courses": courses,
            "total": total,
            "page": search_params.page,
            "size": search_params.size,
            "pages": pages
        }

    async def create_course(self, course_data: CourseCreate, instructor_id: UUID) -> Course:
        """创建课程

        Args:
            course_data: 课程创建数据
            instructor_id: 讲师ID

        Returns:
            创建的课程对象

        Raises:
            HTTPException: 分类不存在或讲师无权限
        """
        # 验证分类是否存在
        category_service = CategoryService(self.db)
        category = await category_service.get_category_by_id(course_data.category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="分类不存在"
            )

        # 验证讲师权限
        instructor = await self.db.scalar(
            select(User).where(
                and_(
                    User.id == instructor_id,
                    User.role.in_(["instructor", "admin"])
                )
            )
        )

        if not instructor:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权限创建课程"
            )

        course = Course(
            title=course_data.title,
            description=course_data.description,
            price=course_data.price,
            cover_image_url=course_data.thumbnail_url,
            level=course_data.level,
            status=course_data.status,
            instructor_id=instructor_id,
            category_id=course_data.category_id
        )

        self.db.add(course)
        await self.db.commit()
        await self.db.refresh(course)

        return course

    async def update_course(
        self,
        course_id: UUID,
        course_data: CourseUpdate,
        instructor_id: UUID
    ) -> Optional[Course]:
        """更新课程

        Args:
            course_id: 课程ID
            course_data: 课程更新数据
            instructor_id: 讲师ID

        Returns:
            更新的课程对象或None

        Raises:
            HTTPException: 无权限或分类不存在
        """
        course = await self.get_course_by_id(course_id)
        if not course:
            return None

        # 检查权限
        if course.instructor_id != instructor_id:
            # 检查是否是管理员
            instructor = await self.db.scalar(
                select(User).where(
                    and_(
                        User.id == instructor_id,
                        User.role == "admin"
                    )
                )
            )
            if not instructor:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权限修改此课程"
                )

        # 验证分类
        if course_data.category_id:
            category_service = CategoryService(self.db)
            category = await category_service.get_category_by_id(course_data.category_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="分类不存在"
                )

        # 更新字段
        if course_data.title is not None:
            course.title = course_data.title
        if course_data.description is not None:
            course.description = course_data.description
        if course_data.price is not None:
            course.price = course_data.price
        if course_data.thumbnail_url is not None:
            course.cover_image_url = course_data.thumbnail_url
        if course_data.level is not None:
            course.level = course_data.level
        if course_data.status is not None:
            course.status = course_data.status
        if course_data.category_id is not None:
            course.category_id = course_data.category_id

        await self.db.commit()
        await self.db.refresh(course)

        return course

    async def delete_course(self, course_id: UUID, instructor_id: UUID) -> bool:
        """删除课程

        Args:
            course_id: 课程ID
            instructor_id: 讲师ID

        Returns:
            是否删除成功

        Raises:
            HTTPException: 无权限或课程有学员
        """
        course = await self.get_course_by_id(course_id)
        if not course:
            return False

        # 检查权限
        if course.instructor_id != instructor_id:
            # 检查是否是管理员
            instructor = await self.db.scalar(
                select(User).where(
                    and_(
                        User.id == instructor_id,
                        User.role == "admin"
                    )
                )
            )
            if not instructor:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权限删除此课程"
                )

        # 检查是否有学员
        enrollment_count = await self.db.scalar(
            select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)
        )

        if enrollment_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="课程有学员，无法删除"
            )

        await self.db.delete(course)
        await self.db.commit()

        return True


class LectureService:
    """讲座服务类"""

    def __init__(self, db: AsyncSession):
        """初始化讲座服务

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get_lecture_by_id(self, lecture_id: UUID) -> Optional[Lecture]:
        """根据ID获取讲座

        Args:
            lecture_id: 讲座ID

        Returns:
            讲座对象或None
        """
        result = await self.db.execute(
            select(Lecture).where(Lecture.id == lecture_id)
        )
        return result.scalar_one_or_none()

    async def get_course_lectures(self, course_id: UUID) -> List[Lecture]:
        """获取课程的讲座列表

        Args:
            course_id: 课程ID

        Returns:
            讲座列表
        """
        result = await self.db.execute(
            select(Lecture)
            .where(Lecture.course_id == course_id)
            .order_by(Lecture.order_index)
        )
        return result.scalars().all()

    async def create_lecture(self, lecture_data: LectureCreate, instructor_id: UUID) -> Lecture:
        """创建讲座

        Args:
            lecture_data: 讲座创建数据
            instructor_id: 讲师ID

        Returns:
            创建的讲座对象

        Raises:
            HTTPException: 课程不存在或无权限
        """
        # 验证课程是否存在且有权限
        course_service = CourseService(self.db)
        course = await course_service.get_course_by_id(lecture_data.course_id)

        if not course:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="课程不存在"
            )

        if course.instructor_id != instructor_id:
            # 检查是否是管理员
            instructor = await self.db.scalar(
                select(User).where(
                    and_(
                        User.id == instructor_id,
                        User.role == "admin"
                    )
                )
            )
            if not instructor:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权限在此课程下创建讲座"
                )

        # CHANGED: 修复字段映射问题，将schema中的duration映射到模型中的duration_seconds
        # 为什么出错：schema中使用duration字段，但Lecture模型中字段名为duration_seconds，导致创建时传入无效参数
        # 为什么这样修复：正确映射字段名，确保schema和模型之间的字段对应关系
        lecture = Lecture(
            title=lecture_data.title,
            description=lecture_data.description,
            video_url=lecture_data.video_url,
            duration_seconds=lecture_data.duration,  # 映射duration到duration_seconds
            order_index=lecture_data.order_index,
            is_free=lecture_data.is_free,
            course_id=lecture_data.course_id
        )

        self.db.add(lecture)
        await self.db.commit()
        await self.db.refresh(lecture)

        return lecture

    async def update_lecture(
        self,
        lecture_id: UUID,
        lecture_data: LectureUpdate,
        instructor_id: UUID
    ) -> Optional[Lecture]:
        """更新讲座

        Args:
            lecture_id: 讲座ID
            lecture_data: 讲座更新数据
            instructor_id: 讲师ID

        Returns:
            更新的讲座对象或None

        Raises:
            HTTPException: 无权限
        """
        lecture = await self.get_lecture_by_id(lecture_id)
        if not lecture:
            return None

        # 检查权限
        course_service = CourseService(self.db)
        course = await course_service.get_course_by_id(lecture.course_id)

        if course.instructor_id != instructor_id:
            # 检查是否是管理员
            instructor = await self.db.scalar(
                select(User).where(
                    and_(
                        User.id == instructor_id,
                        User.role == "admin"
                    )
                )
            )
            if not instructor:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权限修改此讲座"
                )

        # CHANGED: 修复字段映射问题，将schema中的duration映射到模型中的duration_seconds
        # 为什么出错：更新时也存在同样的字段映射问题
        # 为什么这样修复：保持字段映射的一致性
        if lecture_data.title is not None:
            lecture.title = lecture_data.title
        if lecture_data.description is not None:
            lecture.description = lecture_data.description
        if lecture_data.video_url is not None:
            lecture.video_url = lecture_data.video_url
        if lecture_data.duration is not None:
            lecture.duration_seconds = lecture_data.duration  # 映射duration到duration_seconds
        if lecture_data.order_index is not None:
            lecture.order_index = lecture_data.order_index
        if lecture_data.is_free is not None:
            lecture.is_free = lecture_data.is_free

        await self.db.commit()
        await self.db.refresh(lecture)

        return lecture

    async def delete_lecture(self, lecture_id: UUID, instructor_id: UUID) -> bool:
        """删除讲座

        Args:
            lecture_id: 讲座ID
            instructor_id: 讲师ID

        Returns:
            是否删除成功

        Raises:
            HTTPException: 无权限
        """
        lecture = await self.get_lecture_by_id(lecture_id)
        if not lecture:
            return False

        # 检查权限
        course_service = CourseService(self.db)
        course = await course_service.get_course_by_id(lecture.course_id)

        if course.instructor_id != instructor_id:
            # 检查是否是管理员
            instructor = await self.db.scalar(
                select(User).where(
                    and_(
                        User.id == instructor_id,
                        User.role == "admin"
                    )
                )
            )
            if not instructor:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权限删除此讲座"
                )

        await self.db.delete(lecture)
        await self.db.commit()

        return True