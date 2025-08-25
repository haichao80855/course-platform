#!/bin/bash

# 开发环境快速启动脚本
# 用于快速启动开发服务器和相关服务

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

# 检查端口是否被占用
check_port() {
    local port=$1
    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1; then
        return 0  # 端口被占用
    else
        return 1  # 端口空闲
    fi
}

# 杀死占用端口的进程
kill_port() {
    local port=$1
    local pids=$(lsof -Pi :$port -sTCP:LISTEN -t 2>/dev/null)
    
    if [ -n "$pids" ]; then
        log_warning "端口 $port 被占用，正在终止相关进程..."
        echo $pids | xargs kill -9
        sleep 2
        
        if check_port $port; then
            log_error "无法释放端口 $port"
            return 1
        else
            log_success "端口 $port 已释放"
            return 0
        fi
    else
        log_info "端口 $port 空闲"
        return 0
    fi
}

# 检查 Docker 服务状态
check_docker() {
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker 服务未运行，请启动 Docker"
        exit 1
    fi
}

# 检查必要的文件
check_files() {
    local required_files=(".env" "pyproject.toml" "docker-compose.yml")
    
    for file in "${required_files[@]}"; do
        if [ ! -f "$file" ]; then
            log_error "缺少必要文件: $file"
            log_info "请先运行初始化脚本: ./scripts/init.sh"
            exit 1
        fi
    done
}

# 启动数据库服务
start_database() {
    log_info "启动数据库服务..."
    
    docker compose up -d postgres redis-cache redis-broker
    
    # 等待服务启动
    log_info "等待数据库服务启动..."
    local max_attempts=30
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if docker compose exec postgres pg_isready -U postgres >/dev/null 2>&1; then
            log_success "数据库服务已就绪"
            break
        fi
        
        if [ $attempt -eq $max_attempts ]; then
            log_error "数据库服务启动超时"
            exit 1
        fi
        
        echo -n "."
        sleep 2
        ((attempt++))
    done
    echo
}

# 运行数据库迁移
run_migrations() {
    log_info "检查数据库迁移..."
    
    if poetry run alembic current >/dev/null 2>&1; then
        local current=$(poetry run alembic current 2>/dev/null | grep -o '[a-f0-9]\{12\}' | head -1)
        local head=$(poetry run alembic heads 2>/dev/null | grep -o '[a-f0-9]\{12\}' | head -1)
        
        if [ "$current" != "$head" ]; then
            log_info "运行数据库迁移..."
            poetry run alembic upgrade head
            log_success "数据库迁移完成"
        else
            log_info "数据库已是最新版本"
        fi
    else
        log_info "初始化数据库..."
        poetry run alembic upgrade head
        log_success "数据库初始化完成"
    fi
}

# 启动开发服务器
start_dev_server() {
    log_info "启动开发服务器..."
    
    # 检查并释放端口 8000
    kill_port 8000
    
    # 启动开发服务器
    log_success "开发服务器启动中..."
    echo ""
    echo "🚀 服务地址:"
    echo "  - API 服务: http://localhost:8000"
    echo "  - API 文档: http://localhost:8000/docs"
    echo "  - ReDoc: http://localhost:8000/redoc"
    echo "  - 健康检查: http://localhost:8000/api/v1/health/"
    echo ""
    echo "按 Ctrl+C 停止服务器"
    echo ""
    
    poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
}

# 启动后台任务处理器
start_worker() {
    log_info "启动后台任务处理器..."
    
    poetry run dramatiq app.tasks
}

# 显示服务状态
show_status() {
    echo "📊 服务状态:"
    echo ""
    
    # Docker 服务状态
    echo "Docker 服务:"
    docker compose ps
    echo ""
    
    # 端口占用情况
    echo "端口占用:"
    echo "  - 8000 (API): $(check_port 8000 && echo '占用' || echo '空闲')"
    echo "  - 5432 (PostgreSQL): $(check_port 5432 && echo '占用' || echo '空闲')"
    echo "  - 6379 (Redis Cache): $(check_port 6379 && echo '占用' || echo '空闲')"
    echo "  - 6380 (Redis Broker): $(check_port 6380 && echo '占用' || echo '空闲')"
    echo ""
    
    # 数据库连接测试
    if docker compose exec postgres pg_isready -U postgres >/dev/null 2>&1; then
        echo "✅ PostgreSQL 连接正常"
    else
        echo "❌ PostgreSQL 连接失败"
    fi
    
    # Redis 连接测试
    if docker compose exec redis-cache redis-cli ping >/dev/null 2>&1; then
        echo "✅ Redis Cache 连接正常"
    else
        echo "❌ Redis Cache 连接失败"
    fi
    
    if docker compose exec redis-broker redis-cli -p 6380 ping >/dev/null 2>&1; then
        echo "✅ Redis Broker 连接正常"
    else
        echo "❌ Redis Broker 连接失败"
    fi
}

# 停止所有服务
stop_services() {
    log_info "停止所有服务..."
    
    # 停止 Docker 服务
    docker compose down
    
    # 释放端口
    kill_port 8000
    
    log_success "所有服务已停止"
}

# 重启服务
restart_services() {
    log_info "重启服务..."
    
    stop_services
    sleep 2
    start_database
    run_migrations
    start_dev_server
}

# 显示日志
show_logs() {
    local service=${1:-"api"}
    
    log_info "显示 $service 服务日志..."
    docker compose logs -f "$service"
}

# 显示帮助信息
show_help() {
    echo "开发环境管理脚本"
    echo ""
    echo "用法: $0 [命令] [选项]"
    echo ""
    echo "命令:"
    echo "  start, s        启动开发环境（默认）"
    echo "  stop            停止所有服务"
    echo "  restart, r      重启服务"
    echo "  status          显示服务状态"
    echo "  logs [service]  显示服务日志"
    echo "  worker          启动后台任务处理器"
    echo "  db              仅启动数据库服务"
    echo "  migrate         运行数据库迁移"
    echo "  help, h         显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0              启动完整开发环境"
    echo "  $0 start        启动完整开发环境"
    echo "  $0 stop         停止所有服务"
    echo "  $0 status       查看服务状态"
    echo "  $0 logs api     查看 API 服务日志"
    echo "  $0 worker       启动后台任务处理器"
}

# 主函数
main() {
    local command=${1:-"start"}
    
    case $command in
        start|s)
            echo "🚀 启动开发环境..."
            check_docker
            check_files
            start_database
            run_migrations
            start_dev_server
            ;;
        stop)
            stop_services
            ;;
        restart|r)
            restart_services
            ;;
        status)
            show_status
            ;;
        logs)
            show_logs "$2"
            ;;
        worker)
            check_docker
            check_files
            start_worker
            ;;
        db)
            check_docker
            check_files
            start_database
            ;;
        migrate)
            run_migrations
            ;;
        help|h)
            show_help
            ;;
        *)
            log_error "未知命令: $command"
            show_help
            exit 1
            ;;
    esac
}

# 捕获 Ctrl+C 信号
trap 'echo ""; log_info "正在停止服务..."; kill_port 8000; exit 0' INT

# 运行主函数
main "$@"