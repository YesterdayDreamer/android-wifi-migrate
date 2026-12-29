# WiFi Migrate

[简体中文](README.md) | [English](README.en.md)

> **先试 WiFi Password Manager。** 如果它和 Shizuku 在新旧两台 Android 手机上都能用，直接在 App 内导出并恢复原生备份通常最方便。WiFi Password Manager 支持查看已保存网络、导入和导出 JSON，以及 GZip 和加密导出。
>
> [WiFi Password Manager · GitHub](https://github.com/Khh-vu/wifi-password-manager) · [F-Droid](https://f-droid.org/packages/io.github.wifi_password_manager/) · [Shizuku](https://github.com/RikkaApps/Shizuku)

**跨品牌 Android Wi-Fi 迁移工具 · 0.5.1 Beta**

在 Windows 上合并备份、检查同名冲突，勾选要迁移的网络。只需转移几条网络时，可直接用新手机扫电脑屏幕上的二维码。

## 快速开始

**[下载 Windows x64 免安装版](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-windows-x64.zip)** · [Windows SHA-256](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-windows-x64.zip.sha256) · [源码包](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-source.zip) · [源码 SHA-256](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-source.zip.sha256) · [全部附件](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/tag/v0.5.1-beta)

**Windows 版已内置 ADB 35.0.2 和两个配套 DLL，可离线使用。** ADB 使用 libusb（LGPL-2.1-or-later）。[ADB 许可和完整构建树指引](docs/adb-sources.md) · [ADB 组件源码](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/adb-35.0.2-sources.zip) · [AOSP 对应版本清单](https://android.googlesource.com/platform/manifest/+/refs/tags/platform-tools-35.0.2/default.xml)

1. 将 ZIP 完整解压到可写文件夹，保留 `_internal` 和 `platform-tools` 两个目录，双击 **WiFi-Migrate.exe**。已包含 Python、二维码和 PDF 支持。此测试版未做代码签名。
2. 点击「试用示例」体验 8 条虚构网络，或点击「选择备份文件」、直接拖入备份。打开文件默认只在内存中预览。
3. 点击网络名称查看详情，勾选左侧方框后再点「迁移所选」。表头方框可全选当前筛选结果。切换筛选时保留勾选，处理隐藏项前会提示确认。
4. 选择「手机扫码」，点击图块显示二维码。扫码后在手机的已保存网络中核对。需要文件时，可用「导出与管理」保存所选网络或二维码 PDF。

**扫码无需 ADB。** 使用 USB 时，请确认 Windows 已安装相应驱动，并在手机上开启 USB 调试、允许这台电脑连接。之前手动选择的 ADB 和 `ADB_PATH` 仍优先。点侧栏「配置 ADB」可查看版本和路径，或点「切换到内置」。源码版可在线配置、导入原版 ZIP 或选择本地文件。详见[操作指南](docs/toolkit.md#配置-adb)。

**源码启动**需要带 Tkinter 的 Python 3.10 或更新版本。解压源码包后双击 **Start.cmd**，首次启动会创建独立环境并安装依赖。可在源码目录运行 `.\.venv\Scripts\python.exe -m pip install -e ".[pdf]"` 安装可选 PDF 支持。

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

数据在本地处理。读取本机 Wi-Fi 和从手机取回备份会在电脑上保存文件。备份、CSV/JSON、二维码、PDF 和离线扫码页可能含有密码，迁移报告可能含设备标识。清空列表不会删除已生成的文件。公开分享前请检查内容。详见 [SECURITY.md](SECURITY.md)。

WiFi Migrate 自有代码采用 [MIT 许可证](LICENSE)。随附的 ADB 使用 libusb（LGPL-2.1-or-later）。Windows 包的 `platform-tools` 目录提供 `README.txt`、`NOTICE.txt`、相关许可证和 `adb-35.0.2-sources.zip`。维护者可按 [ADB 许可和完整构建树指引](docs/adb-sources.md) 获取对应版本的构建树。本轮未新增真机验证。
