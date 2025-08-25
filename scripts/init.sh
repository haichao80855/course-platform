#!/bin/bash

# 在线课程平台项目初始化脚本
# 用于快速设置开发环境

set -e  # 遇到错误时退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查命令是否存在
check_command() {
    if ! command -v "$1" &> /dev/null; then
        log_error "$1 未安装，请先安装 $1"
        exit 1
    fi
}

# 检查系统要求
check_requirements() {
    log_info "检查系统要求..."
    
    # 检查 Python 版本
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version | cut -d" " -f2)
        PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d"." -f1)
        PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d"." -f2)
        
        if [ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -ge 11 ]; then
            log_success "Python $PYTHON_VERSION ✓"
        else
            log_error "需要 Python 3.11+，当前版本: $PYTHON_VERSION"
            exit 1
        fi
    else
        log_error "Python3 未安装"
        exit 1
    fi
    
    # 检查 Poetry
    check_command "poetry"
    POETRY_VERSION=$(poetry --version | cut -d" " -f3)
    log_success "Poetry $POETRY_VERSION ✓"
    
    # 检查 Docker
    check_command "docker"
    DOCKER_VERSION=$(docker --version | cut -d" " -f3 | sed 's/,//')
    log_success "Docker $DOCKER_VERSION ✓"
    
    # 检查 Docker Compose
    if docker compose version &> /dev/null; then
        COMPOSE_VERSION=$(docker compose version | cut -d" " -f4)
        log_success "Docker Compose $COMPOSE_VERSION ✓"
    else
        log_error "Docker Compose 未安装或版本过低"
        exit 1
    fi
}

# 设置环境变量
setup_env() {
    log_info "设置环境变量..."
    
    if [ ! -f ".env" ]; then
        if [ -f ".env.example" ]; then
            cp .env.example .env
            log_success "已创建 .env 文件"
        else
            log_error ".env.example 文件不存在"
            exit 1
        fi
    else
        log_warning ".env 文件已存在，跳过创建"
    fi
}

# 生成 JWT 密钥对
generate_jwt_keys() {
    log_info "生成 JWT 密钥对..."
    
    mkdir -p secrets
    
    if [ ! -f "secrets/jwt_private_key.pem" ]; then
        ssh-keygen -t rsa -b 4096 -m PEM -f secrets/jwt_private_key.pem -N ""
        openssl rsa -in secrets/jwt_private_key.pem -pubout -outform PEM -out secrets/jwt_public_key.pem
        
        # 设置正确的权限
        chmod 600 secrets/jwt_private_key.pem
        chmod 644 secrets/jwt_public_key.pem
        
        log_success "JWT 密钥对已生成"
    else
        log_warning "JWT 密钥对已存在，跳过生成"
    fi
}

# 安装 Python 依赖
install_dependencies() {
    log_info "安装 Python 依赖..."
    
    poetry install
    log_success "Python 依赖安装完成"
}

# 设置 Pre-commit 钩子
setup_precommit() {
    log_info "设置 Pre-commit 钩子..."
    
    poetry run pre-commit install
    log_success "Pre-commit 钩子设置完成"
}

# 启动数据库服务
start_database() {
    log_info "启动数据库服务..."
    
    docker compose up -d postgres redis-cache redis-broker
    
    # 等待数据库启动
    log_info "等待数据库启动..."
    sleep 10
    
    # 检查数据库连接
    if docker compose exec postgres pg_isready -U postgres &> /dev/null; then
        log_success "数据库服务启动成功"
    else
        log_error "数据库服务启动失败"
        exit 1
    fi
}

# 运行数据库迁移
run_migrations() {
    log_info "运行数据库迁移..."
    
    # 等待应用启动
    sleep 5
    
    poetry run alembic upgrade head
    log_success "数据库迁移完成"
}

# 创建必要的目录
create_directories() {
    log_info "创建必要的目录..."
    
    mkdir -p logs
    mkdir -p uploads
    mkdir -p tests/fixtures
    
    log_success "目录创建完成"
}

# 运行测试
run_tests() {
    log_info "运行测试..."
    
    poetry run pytest --cov=app --cov-report=term-missing
    
    if [ $? -eq 0 ]; then
        log_success "所有测试通过"
    else
        log_warning "部分测试失败，请检查代码"
    fi
}

# 显示帮助信息
show_help() {
    echo "在线课程平台项目初始化脚本"
    echo ""
    echo "用法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  --help, -h          显示帮助信息"
    echo "  --skip-deps         跳过依赖安装"
    echo "  --skip-db           跳过数据库启动"
    echo "  --skip-migration    跳过数据库迁移"
    echo "  --skip-test         跳过测试运行"
    echo "  --dev-only          仅设置开发环境（不启动服务）"
    echo ""
    echo "示例:"
    echo "  $0                  完整初始化"
    echo "  $0 --dev-only       仅设置开发环境"
    echo "  $0 --skip-test      跳过测试"
}

# 主函数
main() {
    local skip_deps=false
    local skip_db=false
    local skip_migration=false
    local skip_test=false
    local dev_only=false
    
    # 解析命令行参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            --help|-h)
                show_help
                exit 0
                ;;
            --skip-deps)
                skip_deps=true
                shift
                ;;
            --skip-db)
                skip_db=true
                shift
                ;;
            --skip-migration)
                skip_migration=true
                shift
                ;;
            --skip-test)
                skip_test=true
                shift
                ;;
            --dev-only)
                dev_only=true
                shift
                ;;
            *)
                log_error "未知选项: $1"
                show_help
                exit 1
                ;;
        esac
    done
    
    echo "🚀 开始初始化在线课程平台项目..."
    echo ""
    
    # 检查系统要求
    check_requirements
    
    # 创建必要的目录
    create_directories
    
    # 设置环境变量
    setup_env
    
    # 生成 JWT 密钥对
    generate_jwt_keys
    
    # 安装依赖
    if [ "$skip_deps" = false ]; then
        install_dependencies
        setup_precommit
    fi
    
    # 如果是仅开发环境模式，跳过服务启动
    if [ "$dev_only" = true ]; then
        echo ""
        log_success "开发环境设置完成！"
        echo ""
        echo "接下来你可以:"
        echo "  1. 启动数据库: docker compose up -d postgres redis-cache redis-broker"
        echo "  2. 运行迁移: poetry run alembic upgrade head"
        echo "  3. 启动应用: poetry run dev"
        echo "  4. 访问文档: http://localhost:8000/docs"
        exit 0
    fi
    
    # 启动数据库服务
    if [ "$skip_db" = false ]; then
        start_database
    fi
    
    # 运行数据库迁移
    if [ "$skip_migration" = false ]; then
        run_migrations
    fi
    
    # 运行测试
    if [ "$skip_test" = false ]; then
        run_tests
    fi
    
    echo ""
    log_success "🎉 项目初始化完成！"
    echo ""
    echo "接下来你可以:"
    echo "  1. 启动开发服务器: poetry run dev"
    echo "  2. 访问 API 文档: http://localhost:8000/docs"
    echo "  3. 查看健康检查: http://localhost:8000/api/v1/health/"
    echo "  4. 运行测试: poetry run pytest"
    echo "  5. 查看日志: docker compose logs -f api"
    echo ""
    echo "更多信息请查看 README.md"
}

# 运行主函数
main "$@"