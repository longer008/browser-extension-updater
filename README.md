# 浏览器扩展更新器

一个用于检查和更新 Chrome/Edge 浏览器扩展的桌面工具，支持从 GitHub Releases 获取最新版本。

## 功能特性

- 🔍 **版本检查** - 自动检测本地扩展版本，对比 GitHub 最新版本，启动时自动获取远程版本
- 📥 **自动下载** - 从 GitHub Releases 下载扩展更新包
- 🔄 **自动安装** - 支持自动解压安装到自定义路径，安装后自动清理临时文件
- 🖥️ **图形界面** - 简洁的 tkinter GUI，支持双击编辑、右键菜单，表格居中对齐
- ⚙️ **灵活配置** - 支持 JSON/YAML 配置文件，打包后配置文件保存在 exe 同目录
- 🌐 **代理支持** - 支持 HTTP 代理访问 GitHub
- ☁️ **云同步** - WebDAV 备份/恢复配置，支持 AES 加密，恢复后自动保存到本地
- ⏰ **后台任务** - Windows 任务计划程序定时自动检查更新，支持立即执行
- 🔔 **系统通知** - 更新完成后发送系统级通知
- 📊 **统计日志** - 记录检查和更新历史，后台任务日志同步到 UI
- 👥 **多 Profile** - 支持 Chrome/Edge 多用户配置

## 支持的浏览器

- Google Chrome
- Microsoft Edge (Chromium)

## 安装

### 方式一：直接运行 (推荐)

```bash
# 克隆项目
git clone https://github.com/longer008/browser-extension-updater.git
cd browser-extension-updater

# 安装依赖
pip install -r requirements.txt

# 运行
python run.py
```

### 方式二：打包为可执行文件

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 打包
python build.py

# 运行 dist/BrowserExtensionUpdater.exe
```

打包后的 exe 文件会自动：
- 将配置文件保存在 exe 所在目录
- 启动时自动加载同目录的 `config.json`
- 日志和下载文件也保存在 exe 同目录

## 使用方法

### 启动图形界面

```bash
python run.py
# 或
python run.py ui
```

启动后会自动：
- 加载配置文件
- 在后台获取所有扩展的远程版本信息
- 在主界面表格中显示本地版本和远程版本

### 主界面功能

- **表格显示**：插件名称、浏览器、GitHub 仓库、资源模式、本地版本、远程版本（所有内容居中对齐）
- **双击编辑**：双击表格行可编辑扩展配置
- **右键菜单**：编辑、检查版本、更新此扩展、删除
- **工具栏按钮**：添加、编辑、删除、刷新、检查所有版本、批量更新

### 命令行模式

```bash
# 检查所有扩展更新
python run.py check

# 检查指定扩展
python run.py check -n "uBlock Origin"

# 执行更新
python run.py update

# 强制更新
python run.py update -f

# 静默模式（后台任务使用）
python run.py update --silent
```

## 配置说明

复制 `config.example.json` 为 `config.json`，然后编辑：

```json
{
  "extensions": [
    {
      "name": "扩展名称",
      "extension_id": "32位扩展ID",
      "github_repo": "owner/repo",
      "asset_pattern": "*.zip",
      "browser": "chrome",
      "custom_path": "E:/software/Chrome/my-extension"
    }
  ],
  "settings": {
    "download_dir": "./downloads",
    "github_token": "",
    "check_interval_hours": 24,
    "auto_install": true,
    "proxy": "http://127.0.0.1:7890",
    "timeout": 20,
    "chrome_profile": "",
    "edge_profile": "",
    "webdav_url": "https://example.com/dav/",
    "webdav_username": "",
    "webdav_password": ""
  }
}
```

### 配置字段说明

#### 扩展配置 (extensions)

| 字段 | 说明 |
|------|------|
| `name` | 扩展显示名称 |
| `extension_id` | 浏览器扩展 ID (32位字符) |
| `github_repo` | GitHub 仓库 (支持完整 URL 或 owner/repo 格式) |
| `asset_pattern` | Release 资源文件匹配模式 (如 `*.zip`, `*.crx`) |
| `browser` | 浏览器类型: `chrome` 或 `edge` |
| `custom_path` | 自定义扩展路径 (用于解压缩加载的扩展) |

#### 全局设置 (settings)

| 字段 | 说明 |
|------|------|
| `download_dir` | 下载目录，默认 `./downloads` |
| `github_token` | GitHub Token (可选，提高 API 限制) |
| `check_interval_hours` | 检查间隔（小时），默认 24 |
| `auto_install` | 下载后自动安装，默认 false |
| `proxy` | HTTP 代理地址 |
| `timeout` | 请求超时时间（秒），默认 20 |
| `chrome_profile` | Chrome Profile 名称，留空自动检测 |
| `edge_profile` | Edge Profile 名称，留空自动检测 |
| `webdav_url` | WebDAV 服务器地址 |
| `webdav_username` | WebDAV 用户名 |
| `webdav_password` | WebDAV 密码 |

### 获取扩展 ID

1. 打开浏览器扩展管理页面 (`chrome://extensions` 或 `edge://extensions`)
2. 开启"开发者模式"
3. 找到扩展，复制 ID (32位字符串)

### 自定义扩展路径

对于通过"加载已解压的扩展程序"安装的扩展，需要设置 `custom_path` 为扩展目录路径。更新时会自动解压到该目录。

```json
{
  "name": "My Extension",
  "extension_id": "xxx",
  "github_repo": "owner/repo",
  "asset_pattern": "*.zip",
  "custom_path": "E:/software/Chrome/my-extension"
}
```

## 功能详解

### WebDAV 云同步

支持将配置备份到 WebDAV 服务器（如坚果云、TeraCloud 等）：

1. 在 **设置 → 云同步** 中配置 WebDAV 服务器地址、用户名和密码
2. 点击"测试连接"验证配置
3. 使用 **文件 → 备份到云端** 进行备份
4. 使用 **文件 → 从云端恢复** 选择备份文件恢复

特性：
- 备份支持 AES 加密，加密备份文件扩展名为 `.enc`，普通备份为 `.json`
- 恢复后自动保存到本地配置文件
- 备份文件存储在 WebDAV 服务器的 `browser_updater_backups/` 目录

### 后台任务

使用 Windows 任务计划程序实现定时自动检查更新：

1. 打开 **工具 → 后台任务管理**
2. 设置检查间隔（小时）
3. 点击"启用"创建定时任务
4. 可点击"立即运行"手动触发任务

后台任务特性：
- 系统关闭程序后仍会定时运行
- 检测到更新时自动下载
- 配置了 `custom_path` 和 `auto_install` 的扩展会自动安装
- 完成后发送系统通知
- 自动清理下载的临时文件
- 日志记录到 `logs/` 目录，可在 UI 中查看

### 系统通知

以下情况会发送系统通知：
- 检查所有版本时发现可用更新
- 批量更新完成
- 后台任务完成

通知支持多种后端：win10toast、plyer、PowerShell、MessageBox（按优先级自动选择）。

### 日志和统计

- **工具 → 查看日志** - 查看运行日志（包括后台任务日志）
- **工具 → 统计信息** - 查看检查/更新次数统计

日志文件保存在 `logs/` 目录，按月份分文件。

## 项目结构

```
browser-extension-updater/
├── run.py              # 程序入口
├── build.py            # 打包脚本
├── setup.py            # 安装脚本
├── requirements.txt    # 依赖
├── config.example.json # 配置示例
├── logs/               # 日志目录
├── downloads/          # 下载目录
├── src/
│   ├── ui.py          # 图形界面
│   ├── config.py      # 配置管理
│   ├── main.py        # 主逻辑
│   ├── cli.py         # 命令行接口
│   ├── scheduler.py   # 后台任务调度
│   ├── notifier.py    # 系统通知
│   ├── browser/       # 浏览器扩展读取
│   ├── github/        # GitHub API 客户端
│   ├── updater/       # 下载和安装
│   └── utils/         # 工具函数
└── tests/             # 测试
```

## 开发

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试
pytest tests/ -v

# 代码格式化
black src/ tests/
isort src/ tests/
```

## 依赖

- Python 3.8+
- requests - HTTP 请求
- PyYAML - YAML 配置支持
- cryptography - 备份加密（可选）
- win10toast / plyer - 系统通知（可选）

## 更新日志

### 最新版本

- ✨ 主界面添加远程版本列，启动时自动获取
- ✨ 所有表格内容居中对齐
- ✨ 打包后配置文件自动保存到 exe 同目录
- ✨ 从云端恢复后自动保存到本地
- ✨ 后台任务日志同步到 UI 日志文件
- ✨ 自动清理下载的临时文件
- 🐛 修复后台任务立即执行报错问题
- 🐛 修复工作目录问题

## 许可证

MIT License
