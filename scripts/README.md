# 环境配置脚本说明

本目录包含用于配置Docker和Python开发环境的脚本。

## 脚本说明

### 1. setup_env.sh - 临时环境配置

**用途**: 在当前终端会话中临时配置Docker和Python环境

**使用方法**:
```bash
source scripts/setup_env.sh
```

**特点**:
- ✅ 立即生效
- ❌ 仅在当前会话有效
- ❌ 新终端需要重新执行

### 2. install_env.sh - 持久化环境配置

**用途**: 将Docker和Python环境配置永久添加到用户的shell配置文件中

**使用方法**:
```bash
./scripts/install_env.sh
```

**特点**:
- ✅ 永久生效
- ✅ 所有新终端自动配置
- ✅ 智能检测shell类型(zsh/bash)
- ✅ 防止重复配置

## 推荐使用流程

### 首次设置(推荐)

1. **执行持久化安装**:
   ```bash
   ./scripts/install_env.sh
   ```

2. **应用配置**(选择其一):
   ```bash
   # 方法1: 重新打开终端
   # 或
   # 方法2: 重新加载配置文件
   source ~/.zshrc  # 如果使用zsh
   source ~/.bashrc # 如果使用bash
   ```

3. **验证配置**:
   ```bash
   docker --version
   python3 --version
   docker-compose --version
   ```

### 临时使用

如果您不想修改系统配置文件，可以使用临时配置:

```bash
source scripts/setup_env.sh
```

## 故障排除

### Docker命令不可用

1. **检查Docker Desktop是否启动**:
   - 确保Docker Desktop应用程序正在运行
   - 查看系统托盘中是否有Docker图标

2. **检查Docker安装路径**:
   ```bash
   ls -la /usr/local/bin/docker
   ls -la /Applications/Docker.app/Contents/Resources/bin/
   ```

3. **手动验证路径**:
   ```bash
   /usr/local/bin/docker --version
   ```

### 配置未生效

1. **确认配置已添加**:
   ```bash
   grep -n "Docker环境配置" ~/.zshrc
   ```

2. **手动重新加载配置**:
   ```bash
   source ~/.zshrc
   ```

3. **检查PATH环境变量**:
   ```bash
   echo $PATH | grep -o '/usr/local/bin\|/Applications/Docker.app/Contents/Resources/bin'
   ```

## 注意事项

- 脚本会自动检测您使用的shell类型(zsh/bash)
- 在macOS上，bash用户的配置会添加到`~/.bash_profile`
- 脚本具有幂等性，多次执行不会重复添加配置
- 如果遇到权限问题，请确保有写入home目录配置文件的权限

## 卸载

如需移除配置，请手动编辑您的shell配置文件，删除包含"Docker环境配置 - 由course-platform项目自动添加"注释的相关行。