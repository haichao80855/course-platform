#!/bin/bash

# Docker环境持久化安装脚本
# 将Docker和Python环境配置永久添加到用户的shell配置文件中

set -e  # 遇到错误时退出

echo "🔧 Docker环境持久化安装脚本"
echo "================================"

# 检测用户使用的shell
USER_SHELL=$(basename "$SHELL")
echo "检测到您使用的shell: $USER_SHELL"

# 根据shell类型确定配置文件
case "$USER_SHELL" in
    "zsh")
        CONFIG_FILE="$HOME/.zshrc"
        ;;
    "bash")
        CONFIG_FILE="$HOME/.bashrc"
        if [[ "$OSTYPE" == "darwin"* ]]; then
            # macOS默认使用.bash_profile
            CONFIG_FILE="$HOME/.bash_profile"
        fi
        ;;
    *)
        echo "⚠️  未识别的shell类型: $USER_SHELL"
        echo "请手动将以下配置添加到您的shell配置文件中:"
        echo 'export PATH="/usr/local/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"'
        exit 1
        ;;
esac

echo "配置文件路径: $CONFIG_FILE"

# 检查配置文件是否存在
if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "📝 创建配置文件: $CONFIG_FILE"
    touch "$CONFIG_FILE"
fi

# 要添加的配置内容
DOCKER_PATH_CONFIG='# Docker环境配置 - 由course-platform项目自动添加'
DOCKER_PATH_EXPORT='export PATH="/usr/local/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"'

# 检查是否已经配置过
if grep -q "Docker环境配置 - 由course-platform项目自动添加" "$CONFIG_FILE"; then
    echo "✅ Docker环境配置已存在，无需重复添加"
else
    echo "📝 添加Docker环境配置到 $CONFIG_FILE"
    echo "" >> "$CONFIG_FILE"
    echo "$DOCKER_PATH_CONFIG" >> "$CONFIG_FILE"
    echo "$DOCKER_PATH_EXPORT" >> "$CONFIG_FILE"
    echo "✅ 配置已添加成功"
fi

echo ""
echo "🎉 安装完成！"
echo "================================"
echo "请执行以下命令之一来应用配置:"
echo "1. 重新打开终端"
echo "2. 或者执行: source $CONFIG_FILE"
echo ""
echo "之后您就可以在任何新终端中直接使用docker、python3等命令了！"

# 验证Docker是否可用
echo ""
echo "🔍 验证Docker安装..."
if command -v docker &> /dev/null; then
    echo "✅ Docker已可用: $(docker --version)"
else
    echo "❌ Docker未找到，请确保Docker Desktop已安装并启动"
fi