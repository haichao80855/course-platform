# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

这是一个基于 FastAPI + PostgreSQL + Redis 构建的现代化在线课程平台后端服务。项目采用现代化的异步架构，包含完整的认证系统、课程管理、用户管理等功能。

## 核心架构

- **API 层**: FastAPI 路由 (`app/api/v1/`)
- **业务逻辑层**: Service 类 (`app/services/`)
- **数据模型层**: SQLAlchemy ORM 模型 (`app/models/`)
- **数据验证层**: Pydantic Schema (`app/schemas/`)
- **中间件**: 认证、限流、错误处理 (`app/middleware/`)
- **核心配置**: 应用设置、数据库、安全 (`app/core/`)

## 开发命令

### 环境设置
```bash
# 安装依赖
poetry install

# 激活虚拟环境
poetry shell

# 生成 JWT 密钥对
mkdir -p secrets
ssh-keygen -t rsa -b 4096 -m PEM -f secrets/jwt_private_key.pem -N ""
openssl rsa -in secrets/jwt_private_key.pem -pubout -outform PEM -out secrets/jwt_public_key.pem
```

### 开发服务器
```bash
# 使用 Docker Compose 启动所有服务
./scripts/dev.sh start

# 仅启动开发服务器 (需要先启动数据库)
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 使用 Poetry 脚本启动
poetry run dev
```

### 数据库管理
```bash
# 创建新迁移
poetry run alembic revision --autogenerate -m "migration_description"

# 应用迁移
poetry run alembic upgrade head

# 回滚迁移
poetry run alembic downgrade -1

# 查看迁移历史
poetry run alembic history
```

### 代码质量
```bash
# 代码格式化
poetry run black app tests
poetry run isort app tests

# 代码检查
poetry run flake8 app tests
poetry run mypy app

# 运行所有测试
poetry run pytest

# 运行特定测试
poetry run pytest tests/unit/test_user_service.py -v
poetry run pytest tests/integration/test_auth_api.py -v

# 测试覆盖率
poetry run pytest --cov=app --cov-report=html
```

### Docker 命令
```bash
# 启动所有服务
docker-compose up -d

# 停止服务
docker-compose down

# 查看日志
docker-compose logs -f api

# 构建镜像
docker build -t course-platform:latest .
```

## 测试标记

测试使用标记系统，常用标记：
- `unit`: 单元测试
- `integration`: 集成测试  
- `auth`: 认证相关测试
- `course`: 课程相关测试
- `user`: 用户相关测试

运行特定标记的测试：
```bash
poetry run pytest -m "unit"
poetry run pytest -m "integration"
```

## API 文档

启动服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 项目结构要点

- `app/api/v1/endpoints/`: API 路由端点
- `app/models/`: 数据库模型
- `app/schemas/`: Pydantic 请求/响应模型
- `app/services/`: 业务逻辑服务
- `app/core/`: 核心配置和工具
- `app/middleware/`: 自定义中间件
- `tests/`: 测试文件
- `alembic/versions/`: 数据库迁移文件

## 开发工作流

1. 创建数据库迁移: `poetry run alembic revision --autogenerate -m "description"`
2. 运行迁移: `poetry run alembic upgrade head`
3. 编写测试: 在 `tests/` 目录添加测试
4. 实现功能: 遵循现有模式
5. 运行测试: `poetry run pytest`
6. 代码格式化: `poetry run black app tests && poetry run isort app tests`
7. 代码检查: `poetry run flake8 app tests && poetry run mypy app`