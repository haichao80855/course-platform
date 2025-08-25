#!/bin/bash

# Homebrew Python永久配置安装脚本
# 作者: AI助手
# 功能: 将Homebrew Python永久设置为默认版本

echo "🔧 开始配置Homebrew Python为默认版本..."

# 检查Homebrew Python是否存在
if [ ! -f "/opt/homebrew/bin/python3" ]; then
    echo "❌ 错误: 未找到Homebrew Python (/opt/homebrew/bin/python3)"
    echo "请先通过以下命令安装Python:"
    echo "brew install python@3.11"
    exit 1
fi

# 显示Homebrew Python版本
echo "📍 找到Homebrew Python版本:"
/opt/homebrew/bin/python3 --version

# 检测用户使用的shell
USER_SHELL=$(basename "$SHELL")
echo "🐚 检测到shell类型: $USER_SHELL"

# 根据shell类型确定配置文件
if [ "$USER_SHELL" = "zsh" ]; then
    CONFIG_FILE="$HOME/.zshrc"
elif [ "$USER_SHELL" = "bash" ]; then
    if [ "$(uname)" = "Darwin" ]; then
        CONFIG_FILE="$HOME/.bash_profile"
    else
        CONFIG_FILE="$HOME/.bashrc"
    fi
else
    echo "⚠️  警告: 未识别的shell类型 ($USER_SHELL)"
    echo "请手动将以下内容添加到您的shell配置文件中:"
    echo 'export PATH="/opt/homebrew/bin:$PATH"'
    exit 1
fi

echo "📝 配置文件: $CONFIG_FILE"

# 检查是否已经配置过
if grep -q "export PATH=\"/opt/homebrew/bin:\$PATH\"" "$CONFIG_FILE" 2>/dev/null; then
    echo "✅ Homebrew路径已存在于配置文件中"
else
    echo "➕ 添加Homebrew路径到配置文件..."
    echo "" >> "$CONFIG_FILE"
    echo "# Homebrew Python配置 - 设置为默认Python版本" >> "$CONFIG_FILE"
    echo 'export PATH="/opt/homebrew/bin:$PATH"' >> "$CONFIG_FILE"
    echo "✅ 配置已添加到 $CONFIG_FILE"
fi

# 在当前会话中应用配置
export PATH="/opt/homebrew/bin:$PATH"

echo "\n🔍 验证配置结果:"
echo "当前python3路径: $(which python3)"
echo "当前python3版本: $(python3 --version)"

echo "\n🎉 配置完成!"
echo "📋 下一步操作:"
echo "1. 重新打开终端，或者运行: source $CONFIG_FILE"
echo "2. 验证配置: python3 --version"
echo "3. 应该显示: Python 3.11.6"

echo "\n💡 提示:"
echo "- 如果需要临时使用其他Python版本，可以使用完整路径"
echo "- 系统Python: /usr/bin/python3"
echo "- 用户安装Python: /usr/local/bin/python3"
echo "- Conda Python: /opt/miniconda3/bin/python3"