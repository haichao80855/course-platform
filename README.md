# 在线课程平台 API

基于 FastAPI + PostgreSQL + Redis 构建的现代化在线课程平台后端服务。

## 🚀 项目特性

- **现代化架构**: 基于 FastAPI 的异步 Web 框架
- **类型安全**: 完整的 TypeScript 风格类型注解
- **高性能**: 异步数据库操作和 Redis 缓存
- **容器化**: Docker 多阶段构建和 Docker Compose 编排
- **代码质量**: 集成 Black、Flake8、MyPy、Pytest 等工具
- **安全性**: JWT 认证、CORS 配置、速率限制
- **监控**: 结构化日志、健康检查、OpenTelemetry 支持
- **开发友好**: 热重载、API 文档、Pre-commit 钩子

## 🛠️ 技术栈

### 核心技术
- **Web 框架**: FastAPI 0.104+
- **数据库**: PostgreSQL 15+ with SQLAlchemy 2.0
- **缓存**: Redis 7+
- **任务队列**: Dramatiq
- **认证**: JWT with PyJWT
- **密码加密**: Passlib with bcrypt

### 开发工具
- **包管理**: Poetry
- **代码格式化**: Black + isort
- **代码检查**: Flake8 + MyPy
- **测试**: Pytest + Coverage
- **容器化**: Docker + Docker Compose
- **CI/CD**: Pre-commit hooks

## 📋 系统要求

- Python 3.11+
- Poetry 1.6+
- Docker 24.0+
- Docker Compose 2.20+
- PostgreSQL 15+ (如果本地运行)
- Redis 7+ (如果本地运行)

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone <repository-url>
cd course-platform
```

### 2. 环境配置

```bash
# 复制环境变量文件
cp .env.example .env

# 编辑环境变量（根据需要修改）
vim .env
```

### 3. 使用 Docker Compose（推荐）

```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f api
```

### 4. 本地开发环境

```bash
# 安装依赖
poetry install

# 激活虚拟环境
poetry shell

# 生成 JWT 密钥对
mkdir -p secrets
ssh-keygen -t rsa -b 4096 -m PEM -f secrets/jwt_private_key.pem -N ""
openssl rsa -in secrets/jwt_private_key.pem -pubout -outform PEM -out secrets/jwt_public_key.pem

# 启动数据库和 Redis（如果使用 Docker）
docker-compose up -d postgres redis-cache redis-broker

# 运行数据库迁移
poetry run alembic upgrade head

# 启动开发服务器
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 📚 API 文档

启动服务后，可以访问以下地址查看 API 文档：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## 🔧 开发命令

### Poetry 脚本

```bash
# 启动开发服务器
poetry run dev

# 运行数据库迁移
poetry run migrate

# 填充测试数据
poetry run seed
```

### 代码质量检查

```bash
# 代码格式化
poetry run black app tests
poetry run isort app tests

# 代码检查
poetry run flake8 app tests
poetry run mypy app

# 运行测试
poetry run pytest

# 测试覆盖率
poetry run pytest --cov=app --cov-report=html
```

### Pre-commit 钩子

```bash
# 安装 pre-commit 钩子
poetry run pre-commit install

# 手动运行所有钩子
poetry run pre-commit run --all-files
```

## 🗄️ 数据库管理

### Alembic 迁移

```bash
# 创建新迁移
poetry run alembic revision --autogenerate -m "描述变更"

# 应用迁移
poetry run alembic upgrade head

# 回滚迁移
poetry run alembic downgrade -1

# 查看迁移历史
poetry run alembic history
```

## 🧪 测试

### 运行测试

```bash
# 运行所有测试
poetry run pytest

# 运行特定测试文件
poetry run pytest tests/test_auth.py

# 运行特定测试标记
poetry run pytest -m "unit"
poetry run pytest -m "integration"

# 并行测试
poetry run pytest -n auto

# 详细输出
poetry run pytest -v -s
```

### 测试覆盖率

```bash
# 生成覆盖率报告
poetry run pytest --cov=app --cov-report=html --cov-report=term

# 查看 HTML 报告
open htmlcov/index.html
```

## 🐳 Docker 部署

### 构建镜像

```bash
# 构建生产镜像
docker build -t course-platform:latest .

# 构建开发镜像
docker build --target development -t course-platform:dev .
```

### 生产部署

```bash
# 使用生产配置
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# 包含 Nginx 反向代理
docker-compose --profile production up -d
```

## 📊 监控和日志

### 健康检查

```bash
# 基础健康检查
curl http://localhost:8000/api/v1/health/

# 详细健康检查
curl http://localhost:8000/api/v1/health/detailed

# 就绪检查
curl http://localhost:8000/api/v1/health/ready

# 存活检查
curl http://localhost:8000/api/v1/health/live
```

### 日志查看

```bash
# Docker Compose 日志
docker-compose logs -f api
docker-compose logs -f worker

# 本地日志文件
tail -f logs/app.log
```

## 🔒 安全配置

### JWT 密钥生成

```bash
# 生成 RSA 密钥对
mkdir -p secrets
ssh-keygen -t rsa -b 4096 -m PEM -f secrets/jwt_private_key.pem -N ""
openssl rsa -in secrets/jwt_private_key.pem -pubout -outform PEM -out secrets/jwt_public_key.pem

# 设置正确的权限
chmod 600 secrets/jwt_private_key.pem
chmod 644 secrets/jwt_public_key.pem
```

### 环境变量安全

- 生产环境中务必修改所有默认密码和密钥
- 使用强密码和随机生成的密钥
- 定期轮换敏感凭据
- 不要将 `.env` 文件提交到版本控制

## 📁 项目结构

```
.
├── app/                    # 应用源码
│   ├── api/               # API 路由
│   │   └── v1/           # API v1 版本
│   ├── core/             # 核心配置
│   ├── middleware/       # 中间件
│   ├── models/           # 数据模型
│   ├── schemas/          # Pydantic 模式
│   ├── services/         # 业务逻辑
│   ├── tasks/            # 异步任务
│   └── utils/            # 工具函数
├── tests/                 # 测试文件
├── alembic/              # 数据库迁移
├── scripts/              # 脚本文件
├── logs/                 # 日志文件
├── uploads/              # 上传文件
├── secrets/              # 密钥文件
├── docker-compose.yml    # Docker 编排
├── Dockerfile           # Docker 镜像
├── pyproject.toml       # Poetry 配置
└── README.md           # 项目文档
```

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交变更 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建 Pull Request

### 代码规范

- 遵循 PEP 8 代码风格
- 使用 Black 进行代码格式化
- 编写完整的类型注解
- 为新功能编写测试
- 更新相关文档

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 支持

如果您遇到问题或有疑问，请：

1. 查看 [FAQ](docs/FAQ.md)
2. 搜索现有的 [Issues](../../issues)
3. 创建新的 [Issue](../../issues/new)

## 🔄 更新日志

查看 [CHANGELOG.md](CHANGELOG.md) 了解版本更新历史。