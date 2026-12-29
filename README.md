# WiFi Migrate

[简体中文](README.md) | [English](README.en.md)

> **先试 WiFi Password Manager。** 如果它和 Shizuku 在新旧两台 Android 手机上都能用，直接在 App 内导出并恢复原生备份通常最方便。WiFi Password Manager 支持查看已保存网络、导入和导出 JSON，以及 GZip 和加密导出。
>
> [WiFi Password Manager · GitHub](https://github.com/Khh-vu/wifi-password-manager) · [F-Droid](https://f-droid.org/packages/io.github.wifi_password_manager/) · [Shizuku](https://github.com/RikkaApps/Shizuku)

**跨品牌 Android Wi-Fi 迁移工具 · 0.5 本机试用版**

本机试用版 0.5.0.dev2。当前 GitHub 公开版仍为 0.4.0 Beta。

## 快速开始

1. 完整解压 Windows 免安装包并运行 WiFi-Migrate.exe。源码版运行 Start.cmd。本机试用包内置 ADB，可从侧栏「配置 ADB」查看路径和测试版本。
2. 导入备份或试用 8 条示例。文件默认仅在内存中读取。
3. 明确勾选要迁移的网络，点击「迁移所选」。可在应用内直接扫码，或在「导出与管理」中按需保存文件。
4. 批量导入需选择合适的迁移方式，手机保存和自动重连需在手机上核对。详见[操作指南](docs/toolkit.md)。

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
