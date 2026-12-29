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

## 0.4.0 Beta

1. 在 Windows x64 的独立 Python 3.12 环境中安装依赖。使用 `python -m pip install -r requirements.txt "reportlab>=4,<6" "Pillow>=10" "zxing-cpp>=2.3,<3" "pyinstaller>=6,<7" colorama`。保留 Python、Tcl/Tk 和依赖包的许可文件。
2. 运行 `python -m unittest discover -s tests -v`，确认有图形环境时 Tk 用例实际执行。检查合成示例的离线转换、二维码解码、PDF、预览和选择范围。
3. 在仓库外生成两个独立压缩包。源码包使用 `python scripts/package_release.py --out ../android-wifi-migrate-v0.4.0-beta-source.zip`。免安装包使用 `python scripts/build_windows.py --out ../android-wifi-migrate-v0.4.0-beta-windows-x64.zip`。验证解压后 `WiFi-Migrate.exe --self-test` 返回 0。
4. 检查源码清单、两个 ZIP 与 SHA-256。助手未更改，沿用此前发布的 0.3.0-rc1 Debug APK 和摘要。标记 `v0.4.0-beta` 为预发布，并核对远端标签、附件和摘要。
