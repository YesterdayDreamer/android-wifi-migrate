# WiFi Migrate 0.5.1 Beta

将 Windows x64 ZIP 完整解压到可写目录，保留 `_internal` 和 `platform-tools` 文件夹，双击 **WiFi-Migrate.exe**。升级建议解压到新目录，旧版的 `runs` 和归档仍在原目录。源码版请运行 **Start.cmd**。

## 从导入到扫码

1. 选择「试用示例」可用 8 条虚构网络熟悉流程。也可以用 Ctrl+O 选取文件，或在支持拖放的 Windows 窗口中拖入单个备份或 WLAN XML 文件夹。
2. 从文件导入只在内存中读取。读取本机 Wi-Fi 会先请求确认，再用 Windows 工具导出含密钥的 XML。通过手机取回的备份原件也会存入本机。
3. 在「选择网络」页，点击名称可查看详情，密码默认隐藏。复制密码会写入系统剪贴板。点击左侧方框才会勾选网络。点击表头复选框全选或取消当前匹配项。没有勾选时无法迁移。
4. Ctrl+F 搜索网络，点击「可扫码」「需核对」「同名」筛选。Ctrl+A 选中当前列表，列表中的 Esc 清空勾选，搜索框中的 Esc 重置筛选。跨筛选保留选择，点击「仅留可见」可取消隐藏项。
5. 点击「迁移所选」，选择「手机扫码」，点击左侧图块显示二维码。用新手机逐条扫码后检查系统已保存列表，点击「确认已保存」切到下一条。点击「已跳过」查看无法扫码的原因。切换页面时二维码会隐藏，返回改选后同一批次保留进度。
6. 迁移报告区分复制、提交、系统已保存和实测重连。扫码进度与生成本地文件之前的手动记录只在当前批次保留。换批次或退出前请自行核对。
7. 需要保存文件时，用「导出与管理」选择导出勾选的网络或生成 PDF。也可在迁移页为当前批次生成本地文件，生成后可通过「文件与归档」打开离线扫码清单。离线扫码页和应用内的进度独立。
8. 导出的 JSON、CSV、PDF、二维码和归档可能包含明文密码，请妥善保管。清空当前列表不会删除已生成的文件。

## 连接手机

扫码和检查已有备份都不需要连接手机。Windows 免安装版已内置 ADB。使用 USB 时，请确认 Windows 已安装相应驱动，在手机上开启 USB 调试并授权这台电脑。分别在旧机和新机页面点「查找设备」，核对所选手机。若唯一在线设备仍被标为旧机，请在来源页点「取消选择」，再从新机页面查找。

- **从旧手机导入**时，可在手机安装 [Shizuku](https://github.com/RikkaApps/Shizuku/releases) 和 [WiFi Password Manager](https://github.com/Khh-vu/wifi-password-manager/releases)（WPM）。点「启动 Shizuku」，在手机上为 WPM 授权并导出 JSON 或 GZip，再点「从旧手机取回」。若找不到启动文件，请查看 Shizuku 的电脑启动页。旧式 ADB 备份是否可用取决于固件。
- **迁移到新机**时，勾选网络并点「迁移所选」。需要批量传输时点「生成本地文件…」，按所选路线操作。使用「手机 App」时，在新机启动 Shizuku 并授权 WPM，点「复制兼容 JSON」，在手机上从 Download 文件夹导入。请先少量试用。
- **核对结果**时，在 WPM 的 On-device 分类检查系统已保存的网络。App-only 仅表示应用内有记录。完成文件复制后仍需在手机上导入，并分别核对系统保存和自动重连。本版没有新增真机验证。

## 配置 ADB

Windows x64 免安装版可离线使用 `platform-tools` 中的 `adb.exe`、`AdbWinApi.dll` 和 `AdbWinUsbApi.dll`。之前手动选择的 ADB 和 `ADB_PATH` 仍优先于内置版本。打开侧栏「配置 ADB」查看当前来源和路径，点「测试当前 ADB」检查版本，或用「切换到内置」恢复内置的 35.0.2 版。检查版本不会扫描手机。

ADB 使用 libusb（LGPL-2.1-or-later）。同目录提供 `README.txt`、`NOTICE.txt`、相关许可证和 `adb-35.0.2-sources.zip`。[ADB 许可和完整构建树指引](adb-sources.md) · [ADB 组件源码](https://github.com/YesterdayDreamer/android-wifi-migrate/releases/download/v0.5.1-beta/adb-35.0.2-sources.zip) · [AOSP 对应版本清单](https://android.googlesource.com/platform/manifest/+/refs/tags/platform-tools-35.0.2/default.xml)

### 源码版配置

Windows 源码版用户可在「配置 ADB」窗口任选一种方式。

1. **在线配置**可点「一键配置…」。阅读并同意 [Google 的条款](https://developer.android.com/studio/terms) 后，程序从 Google 下载 Windows Platform Tools 35.0.2 并校验。
2. **离线配置**可在联网电脑上下载 [Google 原版 ZIP](https://dl.google.com/android/repository/platform-tools_r35.0.2-win.zip)，将原包复制到本机，点「导入 ZIP…」。请保留原包，解压后重新打包会改变校验值。
3. **已有 ADB** 可点「选择本地文件…」指定可信的 `adb.exe`，保留同目录的配套 DLL。已有内置副本时也可切换回内置版本。

在线配置与导入 ZIP 使用同一份原包，其 SHA-256 为 `2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9`。校验通过后优先安装到程序旁的 `platform-tools`。目录不可写或已被占用时改用用户缓存。切换工具后，请重新查找并核对所选手机。

## 故障排查

- 电脑直连属于实验性功能。桌面先预览，再试存一条。系统已保存列表回读成功并由用户再次核对后，才允许批量保存。无法回读时请选择其他路线。
- 原生 WPM 明文 JSON 可直接在手机 App 导入。工作台转换出来的兼容 JSON 尚未真机验证。Open/OWE 过渡条目不会用开放认证提交。WPA2/WPA3 过渡条目在通用扫码、助手和电脑直连中只使用明确标记的 WPA2 兼容项。
- 0.3.0 新版助手报告校验输入 SHA-256、总数、处理数、逐条 ID 和批次。仍可导入旧报告，但也必须匹配来源和条数。报告不能代替系统列表和重连检查。

- 下载失败可重新尝试，或选择已有完整 Platform Tools 目录中的 adb.exe。离线备份和导出不依赖 ADB。
- 显示待授权时请在对应手机确认调试弹窗。两台手机同时连接时分别选择角色。
- 检测到 Shizuku 服务后，仍需在 WiFi Password Manager 内检查授权。
- 找不到手机系统保存界面时可切换扫码。助手报告和当前结果不匹配时，请回到生成该 JSON 的那次导出。
- 生成本地文件后，结果目录中的 `migration-results.json` 可能含设备标识。请勿公开分享实际报告、备份或二维码。

主 JSON 的 `raw` 字段可能包含企业网络敏感数据。各迁移方式能保留的字段不同，缺少的常见字段会在 `missing_fields` 标记。原件与导出文件请分开保管。

## 批量导入和打印

- **手机 App** 支持读取 WPM 的明文 JSON 和 GZip JSON，导出的兼容 JSON 是明文。加密备份请在原应用中解密后重新导出。若两台手机均能使用 WPM，优先试用原生导出与导入。历史实测范围见[兼容性记录](compatibility.md)。
- **导入助手** 可在 Android 11 及以上系统中请求系统确认。下载发布页的独立助手 APK，依次点「安装助手 APK」「复制 JSON」「打开助手」。在手机上选择 Download 里的 JSON，每批至多五条。将手机保存的结果报告传回电脑，用「读入结果…」核对批次。系统返回成功后仍需核对已保存列表和重连。
- **电脑直连** 属于实验性功能。依次点「检测并预览」「试存一条」，待回读成功并在新机上核对后再点「批量保存」。换设备或更改范围后需重新检测。
- **打印**时，在「选择网络」页勾选所需记录，从「导出与管理」中选「保存勾选的二维码 PDF…」。源码版可在项目目录运行 `.\.venv\Scripts\python.exe -m pip install -e ".[pdf]"` 安装可选依赖。

如需自行构建助手，在 JDK 17、Gradle 8.9 和 Android SDK 35 环境下执行 `gradle -p android-importer assembleDebug`。APK 位于 `android-importer/app/build/outputs/apk/debug/`。助手通过系统文件选择器读取 JSON，无需联网权限。

## 原件与归档

在「文件与归档」中选「归档原始文件…」，或执行 `python launch.py archive 原文件 --result 结果目录`。通过「查看归档历史」查找 `runs/archives` 下的原件。可用 `python launch.py verify-archive 归档目录` 校验后复制其中的 `original` 文件或将它重新选作输入。文件归档、结果目录和 PDF 都可能含有敏感数据。
