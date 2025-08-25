#!/bin/bash

# 设置Homebrew Python为默认版本的配置脚本
# 作者: AI助手
# 功能: 将Homebrew安装的Python 3.11.6设置为命令行默认版本

echo "正在配置Homebrew Python为默认版本..."

# 检查Homebrew Python是否存在
if [ ! -f "/opt/homebrew/bin/python3" ]; then
    echo "错误: 未找到Homebrew Python (/opt/homebrew/bin/python3)"
    echo "请确保已通过Homebrew安装Python"
    exit 1
fi

# 显示当前Python版本
echo "当前默认Python版本:"
which python3 2>/dev/null && python3 --version 2>/dev/null || echo "python3命令未找到"

# 将Homebrew bin目录添加到PATH最前面
export PATH="/opt/homebrew/bin:$PATH"

# 验证配置
echo "\n配置后的Python版本:"
which python3
python3 --version

# 显示PATH中的Python相关路径
echo "\nPATH中的Python相关路径:"
echo $PATH | tr ':' '\n' | grep -E '(python|bin)' | head -5

echo "\n✅ Homebrew Python配置完成!"
echo "注意: 这是临时配置，仅在当前终端会话有效"
echo "要永久配置，请运行: source scripts/install_homebrew_python.sh"