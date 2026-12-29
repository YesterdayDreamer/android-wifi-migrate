# WiFi Migrate

[简体中文](README.md) | [English](README.en.md)

> **先试 WiFi Password Manager。** 如果它和 Shizuku 在新旧两台 Android 手机上都能用，直接在 App 内导出并恢复原生备份通常最方便。WiFi Password Manager 支持查看已保存网络、导入和导出 JSON，以及 GZip 和加密导出。
>
> [WiFi Password Manager · GitHub](https://github.com/Khh-vu/wifi-password-manager) · [F-Droid](https://f-droid.org/packages/io.github.wifi_password_manager/) · [Shizuku](https://github.com/RikkaApps/Shizuku)

**跨品牌 Android Wi-Fi 迁移工具 · 0.4.0 Beta**

在 Windows 上整理多种备份、检查冲突并选择要迁移的网络。适合两台手机需要不同恢复方式、想合并多份备份，或手头只有旧 ADB 备份及 Windows WLAN 配置的情况。

## 快速开始

**[下载 Windows x64 免安装版](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.4.0-beta/android-wifi-migrate-v0.4.0-beta-windows-x64.zip)** · [源码包](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.4.0-beta/android-wifi-migrate-v0.4.0-beta-source.zip) · [全部附件和校验值](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/tag/v0.4.0-beta)

1. 把 Windows ZIP 完整解压到可写的文件夹，保留旁边的 `_internal` 目录，双击 **WiFi-Migrate.exe**。已包含 Python、二维码和 PDF 依赖。此测试版未做代码签名。
2. 首次使用可点「试用示例」，用 8 条虚构网络熟悉界面。已有文件可点 **仅预览**，先在内存中检查、合并和筛选，避免自动生成整份明文备份。
3. 选中要迁移的网络，再点「迁移所选」。没有选中时使用全部筛选结果。跨筛选保留选择，存在隐藏的已选记录时会先提示。
4. 想直接导出完整结果，可用「打开备份」。本地文件在 `runs/` 中，请妥善保管。清空列表不会删除文件。

**源码启动**需要带 Tkinter 的 Python 3.10 或更新版本。解压源码包后双击 **Start.cmd**，首次启动在项目内创建独立环境并下载安装基础依赖。PDF 为可选功能，在源码目录运行 `.\.venv\Scripts\python.exe -m pip install -e ".[pdf]"`。

仅连接手机时需要 ADB。可选择已有工具，或按需从 Google 下载。详见[操作指南](docs/toolkit.md)。

## 界面预览

以下为 Windows 实际运行截图，使用虚构示例。

![首页](docs/screenshots/main-interface.png)

<details>
<summary>查看网络列表和迁移页面</summary>

![网络列表](docs/screenshots/network-catalog.png)

![迁移方式](docs/screenshots/migration-methods.png)

</details>

## 备份、整理与导出

- 读取 WPM 明文或 GZip JSON、支持的 Android Backup/TAR/设置文件、CSV/JSON 和 Windows WLAN XML。也可读取 Windows 本机保存的 WLAN。旧式 ADB Backup 取决于旧机固件，加密 WPM 导出请在原 App 解密后重新导出。
- 搜索、筛选和合并备份，保留同名冲突，选择单条或批量导出。
- 导出扩展 JSON、CSV、二维码 PNG、离线扫码清单及 A4 PDF。原始备份可独立归档并用 SHA-256 校验。

## 选择迁移方式

| 方式 | 适用情况与步骤 |
| --- | --- |
| **WiFi Password Manager + Shizuku · 推荐** | 优先使用 App 原生备份。工作台生成的兼容 JSON 尚待真机验证，建议先试少量并检查 App 的 On-device 分类。 |
| **Android 导入助手 · 实验性** | Android 11+ 可用系统确认界面，每批最多 5 条。助手可导出系统结果报告。 |
| **电脑 ADB 直写 · 实验性** | 先只读预览，再试存一条、检查系统列表并确认，才可批量保存。 |
| **二维码** | 适合少量迁移，可扫电脑屏幕或复制图片到手机。纯 OWE 和 Open/OWE 过渡网络不会生成开放二维码，WPA2/WPA3 过渡码仅携带标记过的 WPA2 兼容项。 |

旧机和新机在界面中分别选择。文件复制、系统保存和自动重连分别核对。[兼容性记录](docs/compatibility.md)列出了鸿蒙 4.2 → vivo 的 WPM 原生迁移、华为 USB Shizuku、小米助手安装和传输，以及华为和小米的 ADB 只读预览。助手系统保存、ADB 实际写入及自动重连仍待验证。

## 隐私与许可证

数据在本地处理。备份、CSV/JSON、二维码、PDF 和内嵌二维码的离线 HTML 都可能含有凭据。迁移报告也可能含设备标识。公开分享前请检查文件内容。详见 [SECURITY.md](SECURITY.md) 和 [MIT 许可证](LICENSE)。
