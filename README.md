# 浏览器插件版本检查与更新程序

一个用于检查和更新浏览器插件的命令行工具，支持从 GitHub Release 自动下载最新版本。

## 功能特性

- ✅ 检查本地浏览器插件版本
- ✅ 从 GitHub 获取最新 Release 版本
- ✅ 自动比较版本并提示更新
- ✅ 下载并安装更新（开发者模式）
- ✅ 支持 Chrome 和 Edge 浏览器
- ✅ 支持配置多个插件
- ✅ 美化的控制台输出

## 安装

### 依赖要求

- Python 3.8+
- pip

### 安装步骤

```bash
# 克隆或下载项目
cd browser-extension-updater

# 安装依赖
pip install -r requirements.txt
```

## 配置

复制配置文件示例并编辑：

```bash
cp config.example.json config.json
```

配置文件格式：

```json
{
  "extensions": [
    {
      "name": "uBlock Origin",
      "extension_id": "cjpalhdlnbpafiamejdnhcphjbkeiagm",
      "github_repo": "gorhill/uBlock",
      "asset_pattern": "uBlock0_*.chromium.zip",
      "browser": "chrome"
    }
  ],
  "settings": {
    "download_dir": "./downloads",
    "github_token": "",
    "check_interval_hours": 24,
    "auto_install": false
  }
}
```

### 配置说明

| 字段 | 说明 |
|------|------|
| `name` | 插件显示名称 |
| `extension_id` | 浏览器插件 ID（32 位字符串） |
| `github_repo` | GitHub 仓库地址（owner/repo） |
| `asset_pattern` | Release 资源文件匹配模式 |
| `browser` | 目标浏览器（chrome/edge） |
| `download_dir` | 下载文件保存目录 |
| `github_token` | GitHub Token（可选，提高 API 限制） |
| `auto_install` | 是否自动安装 |

## 使用方法

### 检查更新

```bash
# 检查所有配置的插件
python -m src.cli check

# 检查指定插件
python -m src.cli check --name "uBlock Origin"

# 显示详细信息
python -m src.cli check --verbose
```

### 更新插件

```bash
# 更新所有需要更新的插件
python -m src.cli update

# 强制更新指定插件
python -m src.cli update --name "uBlock Origin" --force

# 使用自定义配置文件
python -m src.cli --config ./my-config.json update
```

## 获取插件 ID

### Chrome

1. 打开 `chrome://extensions/`
2. 开启"开发者模式"
3. 找到目标插件，复制其 ID

### Edge

1. 打开 `edge://extensions/`
2. 开启"开发人员模式"
3. 找到目标插件，复制其 ID

## 注意事项

- 由于浏览器安全策略，无法完全自动化安装过程
- 更新后需要在浏览器扩展页面手动刷新或重启浏览器
- GitHub API 有速率限制，建议配置 Token

## 许可证

MIT License
