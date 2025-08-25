# Python版本管理指南

## 问题描述

用户电脑中安装了多个Python版本：
- Python 3.9.6 (系统版本: `/usr/bin/python3`)
- Python 3.11.6 (Homebrew版本: `/opt/homebrew/bin/python3`) ⭐ **目标默认版本**
- Python 3.13.5 (用户安装版本: `/usr/local/bin/python3`)
- Python 3.13.5 (conda base环境: `/opt/miniconda3/bin/python3`)
- Python 3.13.1 (conda myenv环境)

## 解决方案

### 问题分析

1. **PATH优先级问题**: Homebrew的`/opt/homebrew/bin`路径不在系统PATH中
2. **当前默认版本**: `/usr/local/bin/python3` (Python 3.13.5)
3. **目标**: 将Homebrew Python 3.11.6设置为默认版本

### 实施步骤

#### 1. 临时配置（当前会话有效）
```bash
# 运行临时配置脚本
source scripts/setup_homebrew_python.sh
```

#### 2. 永久配置（推荐）
```bash
# 运行永久配置脚本
./scripts/install_homebrew_python.sh
```

#### 3. 验证配置
```bash
# 检查当前Python版本
which python3
python3 --version

# 应该显示:
# /opt/homebrew/bin/python3
# Python 3.11.6
```

### 配置原理

永久配置脚本会在用户的shell配置文件（`~/.zshrc`）中添加：
```bash
# Homebrew Python配置 - 设置为默认Python版本
export PATH="/opt/homebrew/bin:$PATH"
```

这样做的效果：
1. 将`/opt/homebrew/bin`添加到PATH的**最前面**
2. 系统查找`python3`命令时会优先找到Homebrew版本
3. 保持其他Python版本可通过完整路径访问

### 使用其他Python版本

如果需要临时使用其他Python版本，可以使用完整路径：

```bash
# 系统Python 3.9.6
/usr/bin/python3 --version

# 用户安装Python 3.13.5
/usr/local/bin/python3 --version

# Conda base环境Python 3.13.5
/opt/miniconda3/bin/python3 --version

# Conda myenv环境Python 3.13.1
conda activate myenv
python --version
```

### 脚本说明

#### `setup_homebrew_python.sh`
- **功能**: 临时配置Homebrew Python为默认版本
- **作用范围**: 仅当前终端会话
- **使用场景**: 测试或临时使用

#### `install_homebrew_python.sh`
- **功能**: 永久配置Homebrew Python为默认版本
- **作用范围**: 所有新打开的终端
- **使用场景**: 长期使用的推荐方案

### 验证结果

配置成功后，新终端中的验证结果：
```bash
$ which python3
/opt/homebrew/bin/python3

$ python3 --version
Python 3.11.6

$ echo $PATH | tr ':' '\n' | head -3
/opt/homebrew/bin
/usr/local/bin
/Users/donghaichao/.local/bin
```

### 注意事项

1. **备份**: 配置前已自动备份原有设置
2. **兼容性**: 不影响conda环境的Python版本管理
3. **可逆性**: 如需恢复，可从`~/.zshrc`中删除相关配置行
4. **优先级**: Homebrew Python > 用户安装Python > 系统Python

### 故障排除

如果配置后仍然不是期望的版本：

1. **重新加载配置**:
   ```bash
   source ~/.zshrc
   ```

2. **检查配置文件**:
   ```bash
   grep homebrew ~/.zshrc
   ```

3. **手动验证PATH**:
   ```bash
   echo $PATH | tr ':' '\n' | grep homebrew
   ```

4. **重新运行配置脚本**:
   ```bash
   ./scripts/install_homebrew_python.sh
   ```