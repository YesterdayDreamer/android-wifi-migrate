# 发布目录与数据边界

日常运行产生的 `runs/`、私有输入、虚拟环境和历史备份不属于源码仓库。`.gitignore` 只是防误操作，发布包另有独立白名单。

## 生成源码包

```bash
python scripts/package_release.py --out ../wifi-migrate-source.zip
```

打包器只收录已知代码、文档、测试、工作流和明确列出的虚构示例。遇到无法解释的额外源码文件会停止；运行数据目录直接排除。ZIP 不含 `.git`，也不会自动上传到任何服务。

## 建立自己的 GitHub 仓库前

1. 在独立的发布目录操作，不要在含手机历史备份的父目录运行 `git add .`。
2. 查看 `git status --short` 和 `git diff --cached`，核对只有源码与虚构示例。
3. 不加入真实 `.adb`、TAR、配置 `.data`、CSV/JSON、二维码、离线扫码页、截图、日志或个人路径配置。
4. 不导入作者旧 `ab_decrypt` 仓库的 Git 历史或 remote。本仓库应该拥有独立历史。
5. 在 README 和兼容表中保留“电脑验证/模拟测试/作者历史经验/真机验证”的区分。

本地创建发布目录和 ZIP 不等于已发布。需要用户自己指定 GitHub 账户、仓库与上传操作后，再进行联网发布。

## 0.5.1 Beta

1. 在 Windows x64 的 Python 3.12 环境安装依赖并运行下方 0.5.0 的测试命令。使用 Google 的 [35.0.2 Windows 原包](https://dl.google.com/android/repository/platform-tools_r35.0.2-win.zip)，保存为 `build/platform-tools_r35.0.2-win.zip`。先核对 [Android SDK 条款](https://developer.android.com/studio/terms)及[组件许可、完整源码和构建树](adb-sources.md)。
2. 运行 `python scripts/prepare_adb.py --platform-tools build/platform-tools_r35.0.2-win.zip --out build/adb-public`。脚本联网获取指定标签的源码和上游声明，使用仓库 third_party 目录内的 GPLv3 与 LGPLv3 许可全文，校验输入，只保留三个随附程序文件及源码、许可材料。使用 `--cache` 时从本地读取解码后的上游输入。准备目录必须是新目录。
3. 运行 `python scripts/build_windows.py --out ../android-wifi-migrate-v0.5.1-beta-windows-x64.zip --adb-dir build/adb-public` 和 `python scripts/package_release.py --out ../android-wifi-migrate-v0.5.1-beta-source.zip`。核对 ADB 和两个 DLL 的 Google 签名、所有文件哈希及 Git 清单。解压后用隔离环境运行 `WiFi-Migrate.exe --self-test`，确认无需下载即可读取内置版本。
4. 另外发布 `build/adb-public/adb-35.0.2-sources.zip`，与 Windows 包中副本保持一致。发布页在二进制下载旁标注 libusb，附组件源码及完整 AOSP 构建树的获取说明。保留未修改的 0.3.0-rc1 Debug APK。四个附件各提供一份 .sha256。回下载核实全部附件、标签和公开源码链接。分发期间保持对应源码可用。
5. 更新 ADB 版本时同步审查构建依赖、许可、官方签名和完整源码，重新固定输入及产物摘要。公开包在缺少任一组件时必须停止构建。

## 0.5.0 Beta

1. 在 Windows x64 的独立 Python 3.12 环境中运行 `python -m pip install -r requirements.txt "reportlab>=4,<6" "zxing-cpp>=2.3,<3" "pyinstaller>=6,<7" colorama`，保留运行时和依赖许可文件。
2. 运行 `python -m unittest discover -s tests -v`，检查图形测试是否执行。用虚构数据验证拖放、勾选范围、迁移、扫码、导出和 ADB 设置。记录真机验证范围。
3. 在仓库外分别生成两个公开包。运行 `python scripts/package_release.py --out ../android-wifi-migrate-v0.5.0-beta-source.zip` 和 `python scripts/build_windows.py --out ../android-wifi-migrate-v0.5.0-beta-windows-x64.zip`。公开包不带 ADB，不使用 `--adb-dir`，不上传本机试用包。
4. 将 `SOURCE_MANIFEST.json` 与发布提交的文件清单对照。检查两个 ZIP 和各自的 `.sha256`，确认没有运行数据、个人配置或 Platform Tools。解压到干净目录，运行 `WiFi-Migrate.exe --self-test` 并确认退出码为 0。分别验证未配置 ADB、从 Google 一键配置、导入原版 ZIP 和已有本地文件的路径。
5. 沿用 0.3.0-rc1 Debug APK 和摘要。将 `v0.5.0-beta` 标记为预发布，核对远端标签、双语下载链接和附件，回下载后验证 SHA-256。

## 0.4.0 Beta

1. 在 Windows x64 的独立 Python 3.12 环境中安装依赖。使用 `python -m pip install -r requirements.txt "reportlab>=4,<6" "Pillow>=10" "zxing-cpp>=2.3,<3" "pyinstaller>=6,<7" colorama`。保留 Python、Tcl/Tk 和依赖包的许可文件。
2. 运行 `python -m unittest discover -s tests -v`，确认有图形环境时 Tk 用例实际执行。检查合成示例的离线转换、二维码解码、PDF、预览和选择范围。
3. 在仓库外生成两个独立压缩包。源码包使用 `python scripts/package_release.py --out ../android-wifi-migrate-v0.4.0-beta-source.zip`。免安装包使用 `python scripts/build_windows.py --out ../android-wifi-migrate-v0.4.0-beta-windows-x64.zip`。验证解压后 `WiFi-Migrate.exe --self-test` 返回 0。
4. 检查源码清单、两个 ZIP 与 SHA-256。助手未更改，沿用此前发布的 0.3.0-rc1 Debug APK 和摘要。标记 `v0.4.0-beta` 为预发布，并核对远端标签、附件和摘要。
