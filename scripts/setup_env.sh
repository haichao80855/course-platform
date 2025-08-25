#!/bin/bash

# Docker环境配置脚本
# 用于在新终端中快速配置Docker和Python环境

echo "正在配置Docker和Python环境..."

# 添加Docker相关路径到PATH
export PATH="/usr/local/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"

# 验证Docker是否可用
if command -v docker &> /dev/null; then
    echo "✅ Docker已配置成功: $(docker --version)"
else
    echo "❌ Docker配置失败，请检查Docker Desktop是否已启动"
fi

# 验证Python是否可用
if command -v python3 &> /dev/null; then
    echo "✅ Python已配置成功: $(python3 --version)"
else
    echo "❌ Python配置失败"
fi

# 验证docker-compose是否可用
if command -v docker-compose &> /dev/null; then
    echo "✅ Docker Compose已配置成功: $(docker-compose --version)"
else
    echo "❌ Docker Compose配置失败"
fi

echo "环境配置完成！现在可以使用docker、python3等命令了。"
echo "提示：要在新终端中使用，请运行: source scripts/setup_env.sh"