# WiFi Migrate

[简体中文](README.md) | [English](README.en.md)

> **Try WiFi Password Manager first.** If it works with Shizuku on both phones, its native backup and restore workflow is usually the simplest option. WiFi Password Manager can view saved networks, import and export JSON, and produce GZip or encrypted exports.
>
> [WiFi Password Manager on GitHub](https://github.com/Khh-vu/wifi-password-manager) · [F-Droid](https://f-droid.org/packages/io.github.wifi_password_manager/) · [Shizuku](https://github.com/RikkaApps/Shizuku)

**Cross-brand Android Wi-Fi Migration Toolkit · 0.5.1 Beta**

Merge backups, review conflicts and choose which networks to transfer on Windows. For a few networks, scan QR codes directly from the computer screen with your new phone.

## Quick Start

**[Windows x64 portable ZIP](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-windows-x64.zip)** · [Windows SHA-256](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-windows-x64.zip.sha256) · [Source ZIP](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-source.zip) · [Source SHA-256](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/android-wifi-migrate-v0.5.1-beta-source.zip.sha256) · [All assets](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/tag/v0.5.1-beta)

**The Windows ZIP includes ADB 35.0.2 and its two companion DLLs for offline use.** ADB uses libusb (LGPL-2.1-or-later). [ADB licenses and full build tree guide](docs/adb-sources.md) · [ADB component sources](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/adb-35.0.2-sources.zip) · [Matching AOSP manifest](https://android.googlesource.com/platform/manifest/+/refs/tags/platform-tools-35.0.2/default.xml)

1. Extract the entire ZIP into a writable folder. Keep both `_internal` and `platform-tools` alongside **WiFi-Migrate.exe** and double-click the executable. The unsigned beta includes Python, QR and PDF support. The desktop interface is in Simplified Chinese.
2. Try **试用示例** for eight fictional networks, click **选择备份文件** to select a backup, or drop a file onto the window. Opening a backup previews it in memory.
3. Click a network name to inspect it. Tick the boxes beside the networks you want, then choose **迁移所选**. You must check at least one network. The header checkbox selects all matching rows. Selections persist across filters, and the app asks before processing hidden selections.
4. Choose **手机扫码** and click the tile to reveal a QR code. After scanning, check your phone’s saved networks. Use **导出与管理** to save selected networks or a QR PDF.

**QR scanning works without ADB.** For USB transfers, make sure Windows has the appropriate driver, enable USB debugging on the phone and authorize the computer. A previously selected ADB and `ADB_PATH` still take precedence. Open **配置 ADB** to check the active version and path, or choose **切换到内置** to switch to the bundled copy. Source users can download Platform Tools, import the original ZIP or select a local executable. See the [setup guide in Chinese](docs/toolkit.md#配置-adb).

**Running from source** requires Python 3.10+ with Tkinter. Extract the source ZIP and run **Start.cmd**. It creates a local virtual environment and installs dependencies on first launch. For optional PDF support run `.\.venv\Scripts\python.exe -m pip install -e ".[pdf]"` in the project directory.

## Screenshots

Captured from the running Windows app using synthetic data.

![Home screen](docs/screenshots/main-interface.png)

<details>
<summary>View the network catalog and migration page</summary>

![Network catalog](docs/screenshots/network-catalog.png)

![Migration methods](docs/screenshots/migration-methods.png)

</details>

## Import, organize, and export

- Open WPM plaintext or GZip JSON, supported Android Backup/TAR/settings files, CSV/JSON, and Windows WLAN XML. Windows can export locally saved WLAN profiles. Legacy ADB Backup depends on the old phone firmware. Re-export encrypted WPM backups in the original app.
- Search, filter, and merge backups while keeping conflicting records. Export a selected subset or the full collection.
- Export extended JSON, CSV, QR PNGs, offline scan sheets, and A4 PDF. Archive originals separately with SHA-256 verification.

## Migration methods

| Method | When and how to use it |
| --- | --- |
| **WiFi Password Manager + Shizuku · recommended** | Prefer native app backups. Generated compatibility JSON still needs device testing. Try a small subset and check the app's On-device category. |
| **Android Import Helper · experimental** | Android 11+ can confirm up to five records per batch through system settings. The helper exports system results. |
| **Direct ADB · experimental** | Preview, try one record, check the saved list, then confirm before batch writes. |
| **QR codes** | Scan the screen or copy the images to the phone. Pure OWE and Open/OWE transition networks are skipped by the QR route. WPA2/WPA3 transition QR codes are explicitly labeled as WPA2-only compatibility options. |

The source and target phones are selected separately. File transfer, system saving, and automatic reconnection have separate checks. The [compatibility notes](docs/compatibility.md) cover native WPM migration from HarmonyOS 4.2 to vivo, Huawei USB Shizuku, Xiaomi helper installation and transfer, and read-only ADB previews on Huawei and Xiaomi. Helper system saving, ADB writes, and automatic reconnection still await device testing.

## Privacy and license

Data processing is local. Reading Wi-Fi profiles from Windows or retrieving a phone backup saves files on your computer. Backups, CSV/JSON, QR images, PDFs and offline scan sheets can contain passwords. Migration reports may include device identifiers. Clearing the list leaves existing files in place. Check files before sharing them. See [SECURITY.md](SECURITY.md).

WiFi Migrate’s own code uses the [MIT License](LICENSE). The bundled ADB uses libusb (LGPL-2.1-or-later). The Windows ZIP includes `README.txt`, `NOTICE.txt`, license files and `adb-35.0.2-sources.zip` in `platform-tools`. Maintainers can use the [ADB licenses and full build tree guide](docs/adb-sources.md) to obtain the corresponding build tree. This release adds no new physical device test results.
