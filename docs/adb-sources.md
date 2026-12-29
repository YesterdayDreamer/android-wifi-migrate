# ADB 35.0.2 · 来源、许可与重新构建

Windows 免安装包的 `platform-tools` 内含 Google 发布的 ADB 35.0.2（构建号 12147458）。`adb.exe`、`AdbWinApi.dll`、`AdbWinUsbApi.dll` 和 `NOTICE.txt` 取自[原始 Windows ZIP](https://dl.google.com/android/repository/platform-tools_r35.0.2-win.zip)，未修改。原包 SHA-256 为 `2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9`。程序无需联网或下载组件即可使用随附的 ADB。

**ADB 使用 libusb。** libusb 的 Windows 代码采用 GNU LGPL 2.1 或更高版本。本发行包依照 LGPLv3 第 4(d)(0) 节及 GPLv3 第 6(d) 节提供源码与重新链接所需的构建树。你可以替换或修改该库，并为调试这些修改进行逆向工程。WiFi Migrate 单独调用 ADB。项目的 MIT 许可仅适用于本项目代码。第三方组件保留原有许可与版权声明。

## 对应源码和工具链

- **完整构建树**可免费从 [AOSP 35.0.2 清单](https://android.googlesource.com/platform/manifest/+/refs/tags/platform-tools-35.0.2/default.xml)获取。[清单提交](https://android.googlesource.com/platform/manifest/+/0599fe556de4c9763a9ed7207980e270ca16f540)明确对应构建号 12147458。下方命令获取完整源码、Soong、编译工具和依赖。
- **本地副本**可打开同目录的 `adb-35.0.2-sources.zip`，也可以[单独下载](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/adb-35.0.2-sources.zip)。包含原始清单、ADB 主机端源码、Windows USB 接口源码、完整 libusb 源码归档及许可。未收录与 Windows 主机工具无关的 Android 签名样例、测试 APK、说明图片及预编译程序。构建时按下方步骤同步完整树。
- [ADB 源码](https://android.googlesource.com/platform/packages/modules/adb/+/ce9ea51f30f69f7560db692f7cb4d5d5502c3653/) · [libusb 源码](https://android.googlesource.com/platform/external/libusb/+/ab84e07b9a3575bc6eddb87dba87f85f0ab8490f/) · [Windows USB 库](https://android.googlesource.com/platform/development/+/db0a64ff5d737accf45252d05f97320373edad34/host/windows/) · [SDK 构建说明](https://android.googlesource.com/platform/sdk/+/refs/tags/platform-tools-35.0.2/docs/howto_build_SDK.txt)

## Rebuild and relink

ADB uses libusb (LGPL 2.1 or later). This distribution uses the LGPLv3 section 4(d)(0) source option. Modification of the library and reverse engineering to debug such modifications are permitted. The accompanying `GPL-3.0.txt`, `LGPL-3.0.txt`, `LGPL-2.1.txt`, `ADB-NOTICE.txt`, `USB-NOTICE.txt` and `NOTICE.txt` contain the licenses and notices. The Google binaries are unmodified. No warranty is provided.

For the complete corresponding source, build scripts and cross toolchain, use the free AOSP manifest at https://android.googlesource.com/platform/manifest/+/refs/tags/platform-tools-35.0.2/default.xml . The adjacent source ZIP is a convenience copy of the components listed above. On an x86-64 Linux host with the [AOSP build prerequisites and Repo](https://source.android.com/docs/setup/start/requirements), start in an empty directory with ample disk space. Sync the release tag before editing `external/libusb`.

```sh
repo init -u https://android.googlesource.com/platform/manifest -b refs/tags/platform-tools-35.0.2 -g default,tools
repo sync -c -j4
source build/envsetup.sh
lunch aosp_x86_64-trunk_staging-eng
# Modify external/libusb here, then rebuild the Windows host program.
m -j4 host_cross_adb host_cross_AdbWinApi host_cross_AdbWinUsbApi
```

The Windows host target links libusb into ADB. Its default output is `out/host/windows-x86/bin/adb.exe`. Keep both companion DLLs alongside it. The corresponding DLLs are also in `development/host/windows/prebuilt/usb/`. For the DLL build instructions see `development/host/windows/usb/{api,winusb}/BUILDME.TXT`. The commands reflect the tagged build definitions. A local rebuild will not carry Google's signing certificate.

要使用重建的版本，请将新程序和配套 DLL 放在独立目录。在「配置 ADB」中点「选择本地文件…」并选中该目录的 `adb.exe`，再点「测试当前 ADB」。程序不会要求自编译版本与 Google 文件的哈希相同。发布者应在提供二进制下载期间保持完整对应源码和构建材料可获取。
