# 浏览器扩展更新器

一个用于检查和更新 Chrome/Edge 浏览器扩展的桌面工具，支持从 GitHub Releases 获取最新版本。

## 功能特性

- 🔍 **版本检查** - 自动检测本地扩展版本，对比 GitHub 最新版本
- 📥 **自动下载** - 从 GitHub Releases 下载扩展更新包
- 🖥️ **图形界面** - 简洁的 tkinter GUI，无需命令行
- ⚙️ **灵活配置** - 支持 JSON/YAML 配置文件
- 🌐 **代理支持** - 支持 HTTP 代理访问 GitHub
- ☁️ **云同步** - WebDAV 备份/恢复配置
- 📊 **统计日志** - 记录检查和更新历史

## 支持的浏览器

- Google Chrome
- Microsoft Edge (Chromium)

## 安装

### 方式一：直接运行 (推荐)

```bash
# 克隆项目
git clone https://github.com/your-repo/browser-extension-updater.git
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

## 使用方法

### 启动图形界面

```bash
python run.py
# 或
python run.py ui
```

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
      "custom_path": ""
    }
  ],
  "settings": {
    "download_dir": "./downloads",
    "github_token": "",
    "proxy": "http://127.0.0.1:7890",
    "timeout": 20
  }
}
```

### 配置字段说明

| 字段 | 说明 |
|------|------|
| `name` | 扩展显示名称 |
| `extension_id` | 浏览器扩展 ID (32位字符) |
| `github_repo` | GitHub 仓库 (支持完整 URL 或 owner/repo 格式) |
| `asset_pattern` | Release 资源文件匹配模式 (如 `*.zip`, `*.crx`) |
| `browser` | 浏览器类型: `chrome` 或 `edge` |
| `custom_path` | 自定义扩展路径 (用于解压缩加载的扩展) |
| `github_token` | GitHub Token (可选，提高 API 限制) |
| `proxy` | HTTP 代理地址 |
| `timeout` | 请求超时时间 (秒) |

### 获取扩展 ID

1. 打开浏览器扩展管理页面 (`chrome://extensions` 或 `edge://extensions`)
2. 开启"开发者模式"
3. 找到扩展，复制 ID (32位字符串)

### 自定义扩展路径

对于通过"加载已解压的扩展程序"安装的扩展，需要设置 `custom_path` 为扩展目录路径：

```json
{
  "name": "My Extension",
  "extension_id": "xxx",
  "custom_path": "E:/software/Chrome/my-extension"
}
```

## 项目结构

```
browser-extension-updater/
├── run.py              # 程序入口
├── build.py            # 打包脚本
├── setup.py            # 安装脚本
├── requirements.txt    # 依赖
├── config.example.json # 配置示例
├── src/
│   ├── ui.py          # 图形界面
│   ├── config.py      # 配置管理
│   ├── main.py        # 主逻辑
│   ├── cli.py         # 命令行接口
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

## 许可证

MIT License
