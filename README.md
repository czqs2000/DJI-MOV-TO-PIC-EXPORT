# DJI MOV-TO-PIC EXPORT

**English** | [简体中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | [Español](README.es.md) | [Português](README.pt.md) | [العربية](README.ar.md)

A Windows desktop tool that turns frames from DJI drone videos into high-resolution, geotagged photos — and exports the flight path as KML / GPX.

It loads a MOV/MP4 video together with its same-named `.srt` subtitle file (the telemetry file produced by DJI FLY when "Video Subtitles" is enabled), lets you play, pause and step frame by frame, and exports the paused frame as a JPG or PNG with GPS coordinates, capture time, camera settings and copyright written into EXIF.

---

## Why this software exists

DJI drones now shoot video at ever higher resolutions. A single frame pulled from a 4K or 5.1K video is already a usable high-resolution photograph. So there is no need to take separate still photos while filming — which saves battery and extends flight time. This tool automates that extraction and, more importantly, transfers the telemetry recorded in the DJI subtitle file into the photo's metadata.

## Features

**Video and playback**
- Loads `.mov`, `.mp4`, `.m4v`, `.avi`, `.mkv`; multi-select add, add folder, drag & drop file list, "Open file location" button.
- Play / pause / frame stepping, seek slider, timecode display, output folder follows the selected file.
- GPU hardware decoding (D3D11VA) and software decoding, selectable in the UI with the active backend shown live; automatically falls back to software when GPU decoding is unavailable.
- Decoding runs in a separate thread with downscaled preview frames, so 4K/5.1K playback stays responsive.

**Export pictures**
- JPG (quality 1–100) or PNG (lossless, compression 0–9).
- Reads the matching SRT cue for the current timecode `[start, end)` and writes into EXIF:

  | EXIF field | Source in the SRT |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`, `longitude` (also accepts DJI's `longtitude` typo) |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | recording time line |
  | ExposureTime | `shutter` |
  | FNumber | `fnum` (DJI value divided by 100) |
  | ISOSpeedRatings | `iso` |
  | ExposureBiasValue | `ev` |
  | FocalLength | `focal_len` (DJI value divided by 10) |
  | UserComment | full parameter text |
  | Copyright | editable copyright field, default `Xiaolu Chu / 初晓璐` |

- N/S and E/W hemisphere selectors (defaults: N, E) determine the sign of the coordinates.
- Two opt-in checkboxes, both off by default and never persisted: **Do not write EXIF** (skip all metadata) and **Do not write location** (skip only latitude/longitude).
- JPG uses an APP1/EXIF segment; PNG uses the standard `eXIf` chunk inserted after `IHDR`.
- Output name: `{original_stem}_{mm}{ss}{tt}.{ext}` — `mm` minutes, `ss` seconds, `tt` hundredths of a second (two digits), e.g. `DJI_0052_000160.jpg`.

**Export GPS track**
- A dedicated "3 · Export GPS Track" section: pick KML or GPX, hemisphere, and destination file.
- KML 2.2 produces a single `LineString` track (one Placemark), with a `<TimeSpan>` covering the first/last UTC time and a description with the SRT timecode range and point count.
- GPX 1.1 produces one `<trk>` with `<trkseg>/<trkpt>` points carrying `<ele>`, UTC `<time>` and the SRT timecode.
- Timecodes always appear in point names/descriptions; UTC timestamps are added when the SRT contains a recording time.

**Interface**
- Seven languages: 中文, English, 한국어, 日本語, Español, Português, العربية (including RTL layout for Arabic).
- Menu bar with File / Language / How to get DJI subtitles / Buy me a coffee / About, plus in-app help showing the DJI FLY "Video Subtitles" setting and a software introduction.

---

## Download and install

Get `DJI MOV-TO-PIC EXPORT.exe` from [Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases). It is a single-file build — no Python installation is required.

Keep these three images **in the same folder as the exe** (they are read at runtime, not bundled into the exe):

| File | Used for |
| --- | --- |
| `dji.jpg` | screenshot in the "How to get DJI subtitles" help dialog |
| `ko-fi_qrcode.jpg` | Ko-Fi donation QR code |
| `alipay_qrcode.jpg` | Alipay donation QR code |

If any of them is missing, the corresponding dialog shows a hint instead of failing.

## Quick start

1. In DJI FLY, enable **Video Subtitles** under the Camera/Shooting settings (see [How to get DJI subtitles](#how-to-get-dji-subtitles)) — after recording you get an `.srt` file with the same name as the video.
2. Add the video (and keep the `.srt` beside it, or load it manually).
3. Play or scrub to the frame you want, then pause.
4. Choose JPG/PNG, quality, output folder, copyright, hemisphere and the two EXIF options.
5. Click **Export current frame**.
6. For a flight path, use the "Export GPS Track" section and choose KML or GPX.

### How to get DJI subtitles

![DJI FLY Video Subtitles setting](docs/dji_fly_subtitles.jpg)

1. Open the flight interface in DJI FLY.
2. Switch the shooting mode to Video.
3. Tap the "..." in the top-right corner.
4. Select the Camera / 拍摄 tab.
5. Turn on **Video Subtitles** (视频字幕).

After recording, a `.srt` subtitle file with the same name as the video appears next to it.

## The DJI SRT format

Each cue covers a short time range and repeats the frame telemetry:

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

The parser reads `latitude`, `longitude`/`longtitude`, `shutter`, `fnum`, `iso`, `ev`, `focal_len`, `abs_alt` and the recording-time line. DJI stores `fnum` and `focal_len` scaled by 100 and 10 respectively, so the tool converts them back. Cue matching uses a left-closed, right-open interval `[start, end)`; gaps fall back to the nearest preceding cue.

## Decoding and performance

The "Decode mode" dropdown offers Auto (GPU first) / GPU hardware decoding / Software decoding, and the status label shows the real backend, e.g. `FFMPEG · GPU (D3D11VA)`.

Measured with a real `DJI_0052.MOV` (HEVC 5120×2700, 29.97 fps, 1550 frames):

| Mode | Displayed frame rate | Timeline sync | GUI blocking |
| --- | --- | --- | --- |
| Auto / GPU | ~21 fps | 29 fps | 0.5 ms |
| Software | ~6 fps | 18.7 fps | 0.28 ms |

GPU decoding gives roughly 3.5× more frames on screen. 5.1K HEVC does not reach a full 30 fps because OpenCV must convert every full-resolution frame back to BGR in system memory; that copy cannot be avoided inside this single-file architecture. Exported frames are always read at original resolution with software decoding for stable image quality.

## Build from source

- Python 3.13 (tested on 3.13.14), Windows.
- Dependencies: PySide6 6.9.3, opencv-python 5.1.0.95, numpy 2.5.5, piexif, PyInstaller 6.22.3.

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat` calls PyInstaller with `--onefile --windowed`, embeds `app.ico`, and excludes QtWebEngine/QML/Quick/tkinter to keep the ~93 MB exe small. Offline wheels can be fetched with `tools/fetch_wheels.py`, and the icon regenerated with `tools/make_icon.py`.

Run the source directly with `python mov_gps_exporter.py`, or execute the tests from `tests/` (for example `python tests/selftest.py`, `python tests/gui_track_export.py`).

## Project structure

```
mov_gps_exporter.py     main window, playback thread, SRT parsing, EXIF writing, export
track_export.py         KML / GPX generation (standard library only)
dialogs.py              about / language / donation / subtitle help / software info dialogs
i18n.py                 166 keys in 7 languages
menu_icons.py           hand-drawn vector menu icons
menubar_style.py        QProxyStyle fix for Qt6 menu bar icon+text
tools/                  icon generator and wheel downloader
tests/                  self-test, GUI smoke tests, decoding benchmarks
docs/                   documentation images
```

## Known limitations

- No audio playback (video frames only).
- 5.1K HEVC playback is smooth but below the source frame rate; see the performance table above.
- QR code images are not bundled — moving the exe requires moving the three images too.
- A UTF-8 Chinese copyright string may appear garbled in the legacy Windows photo properties panel on older systems, although the EXIF bytes are correct.
- GPU decoding depends on the graphics driver and the codec; H.264 4K reaches full 25 fps in both modes.

## Author

**Xiaolu Chu / 初晓璐** — Getty Images photographer, off-road enthusiast, bilingual tour guide in China.

- Email: czqs2000@163.com
- Website: https://www.ChinaTravelBigBang.com
- Instagram: https://www.instagram.com/chinatravelbigbang/
- X: https://x.com/cntravelbigbang

If you find this tool useful, you can buy the author a coffee via Ko-Fi or Alipay (QR codes in the "Buy me a coffee" menu).

---

© Xiaolu Chu / 初晓璐
