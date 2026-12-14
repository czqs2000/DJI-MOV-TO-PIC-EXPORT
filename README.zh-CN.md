# DJI MOV-TO-PIC EXPORT

[English](README.md) | **简体中文** | [한국어](README.ko.md) | [日本語](README.ja.md) | [Español](README.es.md) | [Português](README.pt.md) | [العربية](README.ar.md)

一款把大疆无人机视频抽帧为高分辨率照片、写入 GPS 与拍摄参数、并导出飞行轨迹的 Windows 桌面工具。

它加载 MOV/MP4 视频及同名的 `.srt` 字幕文件（在 DJI FLY 中打开「视频字幕」后随视频生成的遥测文件），支持播放、暂停、逐帧查看，并把暂停的那一帧导出为 JPG 或 PNG，同时把经纬度、拍摄时间、相机参数与版权写入 EXIF，还能把字幕里的坐标按时间码导出成 KML / GPX 轨迹。

---

## 为什么会有这个软件？

因为大疆无人机拍摄的视频分辨率越来越高，完全可以使用视频抽帧生成高分辨率的照片，这样拍视频时就不需要单独拍摄照片，节省飞机电池、增加飞行时间。这个工具把抽帧自动化了，更重要的是把 DJI 字幕文件里记录的遥测数据转移到了照片的元数据里。

## 功能特性

**视频与播放**
- 支持 `.mov`、`.mp4`、`.m4v`、`.avi`、`.mkv`；多选添加、添加文件夹、拖放文件列表、「打开文件所在位置」按钮。
- 播放 / 暂停 / 逐帧、进度条拖动、时间码显示，输出位置跟随当前选中的文件。
- 界面可选择 GPU 硬件解码（D3D11VA）或软件解码，并实时显示实际生效的后端；GPU 不可用时自动回退并提示。
- 解码在独立线程中进行，预览按显示尺寸降采样，4K / 5.1K 播放不阻塞界面。

**导出图片**
- JPG（质量 1–100）或 PNG（无损压缩 0–9）。
- 按当前时间码匹配 SRT 区段 `[start, end)`，写入以下 EXIF 字段：

  | EXIF 字段 | SRT 中的来源 |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`、`longitude`（兼容 DJI 拼写 `longtitude`） |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | 拍摄时间行 |
  | ExposureTime | `shutter` 快门 |
  | FNumber | `fnum` 光圈（DJI 值除以 100） |
  | ISOSpeedRatings | `iso` 感光度 |
  | ExposureBiasValue | `ev` 曝光补偿 |
  | FocalLength | `focal_len` 焦距（DJI 值除以 10） |
  | UserComment | 完整参数文本 |
  | Copyright | 可编辑版权框，默认 `Xiaolu Chu / 初晓璐` |

- 北纬/南纬、东经/西经下拉决定坐标正负号（默认北纬、东经）。
- 两个默认不勾选、且不做设置记忆的复选框：**不写入EXIF信息**（不写任何元数据）、**不写入位置信息**（只去掉经纬度）。
- JPG 使用 APP1/EXIF 段；PNG 使用标准 `eXIf` chunk（插在 `IHDR` 之后）。
- 输出命名 `{原始文件名}_{mm}{ss}{tt}.{ext}`：`mm` 分钟、`ss` 秒、`tt` 两位 10 毫秒单位，例如 `DJI_0052_000160.jpg`。

**导出 GPS 轨迹**
- 主界面独立的「3 · 导出 GPS 轨迹」区块：选择 KML / GPX、半球与保存路径。
- KML 2.2 只输出一条 `LineString` 轨迹（单个 Placemark），用 `<TimeSpan>` 记录首末 UTC 时间，描述里写明 SRT 时间码范围与点数。
- GPX 1.1 输出一条 `<trk>`，其中 `<trkseg>/<trkpt>` 点带 `<ele>` 海拔、UTC `<time>` 与 SRT 时间码。
- 时间码始终写入点名/描述；字幕含拍摄时间时再补 UTC 时间戳。

**界面**
- 七种语言：中文、English、한국어、日本語、Español、Português、العربية（阿拉伯语自动切换为 RTL 布局）。
- 菜单栏：文件 / 语言选项 / 如何获取字幕 / 给作者打赏（Buy me a coffee）/ 关于，内置 DJI FLY 字幕设置示意图、软件功能介绍。

---

## 下载与安装

从 [Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases) 下载 `DJI MOV-TO-PIC EXPORT.exe`，单文件绿色版，无需安装 Python。

以下三张图片需**与 exe 放在同一目录**（程序运行时读取，未打包进 exe）：

| 文件 | 用途 |
| --- | --- |
| `dji.jpg` | 「如何获得大疆无人机字幕」提示中的示意图 |
| `ko-fi_qrcode.jpg` | Ko-Fi 打赏二维码 |
| `alipay_qrcode.jpg` | 支付宝打赏二维码 |

缺文件时对应位置显示降级提示，不会报错。

## 使用步骤

1. 在 DJI FLY 的「拍摄 / Camera」界面打开**视频字幕**（见下方说明），拍摄后即可得到与视频同名的 `.srt` 文件。
2. 添加视频（字幕放在同目录，或手动加载字幕）。
3. 播放或拖动进度条到想要的画面，暂停。
4. 选择 JPG/PNG、质量、输出位置、版权、半球以及两个 EXIF 选项。
5. 点击**导出当前帧**。
6. 需要飞行轨迹时，在「导出 GPS 轨迹」区块选择 KML 或 GPX 导出。

### 如何获得大疆无人机字幕

![DJI FLY 视频字幕设置](docs/dji_fly_subtitles.jpg)

1. 在大疆的 DJI FLY 里进入飞行界面
2. 把拍摄模式切换为视频拍摄
3. 点屏幕右上角的「...」
4. 选中「拍摄」界面（英文版为 Camera 界面）
5. 打开「视频字幕」（英文版为 Video Subtitles 选项）

在拍摄视频后，就会多出一个与视频同名的 `.srt` 字幕文件。

## DJI SRT 格式

每条字幕覆盖很短的时间区段，并重复记录该帧的遥测信息：

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

程序解析 `latitude`、`longitude`/`longtitude`、`shutter`、`fnum`、`iso`、`ev`、`focal_len`、`abs_alt` 与拍摄时间行。DJI 的 `fnum`、`focal_len` 分别放大了 100 倍和 10 倍，写入前会还原。区段匹配采用左闭右开 `[start, end)`，空隙处取前一条最近的字幕。

## 解码方式与性能

「解码方式」下拉提供 自动（优先 GPU）/ GPU 硬件解码 / 软件解码，旁边的标签显示真实后端，例如 `FFMPEG · GPU (D3D11VA)`。

用真实素材 `DJI_0052.MOV`（HEVC 5120×2700、29.97fps、1550 帧）实测：

| 模式 | 实际显示帧率 | 时间轴同步 | GUI 阻塞 |
| --- | --- | --- | --- |
| 自动 / GPU | 约 21 fps | 29 fps | 0.5 ms |
| 软件解码 | 约 6 fps | 18.7 fps | 0.28 ms |

GPU 硬解让真正送到屏幕的画面提升约 3.5 倍。5.1K HEVC 仍达不到满 30fps，瓶颈是 OpenCV 必须把全分辨率帧转成 BGR 回传内存，这一步在单文件架构里无法绕过。导出时始终用软件解码读取原始分辨率帧，保证画质稳定。

## 从源码构建

- Python 3.13（实测 3.13.14），Windows。
- 依赖：PySide6 6.9.3、opencv-python 5.1.0.95、numpy 2.5.5、piexif、PyInstaller 6.22.3。

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat` 用 PyInstaller 以 `--onefile --windowed` 打包，嵌入 `app.ico`，并排除 QtWebEngine/QML/Quick/tkinter，最终 exe 约 93 MB。`tools/fetch_wheels.py` 可下载离线 wheel，`tools/make_icon.py` 可重新生成图标。

源码运行：`python mov_gps_exporter.py`；测试位于 `tests/`（如 `python tests/selftest.py`、`python tests/gui_track_export.py`）。

## 项目结构

```
mov_gps_exporter.py     主窗口、播放线程、SRT 解析、EXIF 写入、导出
track_export.py         KML / GPX 生成（仅标准库）
dialogs.py              关于 / 语言 / 打赏 / 字幕帮助 / 软件功能介绍弹框
i18n.py                 7 语言共 166 个词条
menu_icons.py           自绘矢量菜单图标
menubar_style.py        Qt6 菜单栏「图标+文字」的 QProxyStyle 修正
tools/                  图标生成与 wheel 下载脚本
tests/                  自检、GUI 冒烟测试、解码性能基准
docs/                   文档图片
```

## 已知限制

- 无音频播放（只处理视频画面）。
- 5.1K HEVC 播放已明显流畅，但仍低于源帧率，见上表。
- 二维码图片未打包，移动 exe 时需一并移动三张图片。
- 中文版权以 UTF-8 写入 EXIF，字节正确，但在旧版 Windows 照片属性面板中可能显示乱码。
- GPU 硬解依赖显卡驱动与编码格式；4K H.264 素材软硬解码均可跑满 25fps。

## 作者

**初晓璐 / Xiaolu Chu** — Getty Images 摄影师、越野爱好者、中国双语导游。

- 邮箱：czqs2000@163.com
- 网站：https://www.ChinaTravelBigBang.com
- Instagram：https://www.instagram.com/chinatravelbigbang/
- X：https://x.com/cntravelbigbang

如果觉得这个软件好用，可以在「给作者打赏 / Buy me a coffee」里通过 Ko-Fi 或支付宝给作者打赏一点。

---

© Xiaolu Chu / 初晓璐
