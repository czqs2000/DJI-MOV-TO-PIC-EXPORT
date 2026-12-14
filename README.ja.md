# DJI MOV-TO-PIC EXPORT

[English](README.md) | [简体中文](README.zh-CN.md) | [한국어](README.ko.md) | **日本語** | [Español](README.es.md) | [Português](README.pt.md) | [العربية](README.ar.md)

DJI ドローンの動画からフレームを切り出して GPS と EXIF 情報付きの高解像度写真にし、飛行軌跡を KML / GPX で書き出す Windows デスクトップツールです。

MOV/MP4 動画と同名の `.srt` 字幕ファイル（DJI FLY で「ビデオ字幕」を有効にすると生成されるテレメトリファイル）を読み込み、再生・一時停止・コマ送りができます。停止したフレームを JPG または PNG として書き出す際、GPS 座標、撮影時刻、カメラ設定、著作権を EXIF に記録します。

---

## なぜこのソフトウェアが必要か

DJI ドローンの動画はどんどん高解像度化しています。4K や 5.1K 動画から取り出した 1 フレームは、そのまま使える高解像度写真になります。つまり撮影中に別途写真を撮る必要がなく、バッテリーを節約し飛行時間を延ばせます。このツールは抽帧（フレーム抽出）を自動化するだけでなく、DJI の字幕ファイルに記録されたテレメトリを写真のメタデータへ移すことが最大の目的です。

## 主な機能

**動画と再生**
- `.mov`、`.mp4`、`.m4v`、`.avi`、`.mkv` に対応。複数選択追加、フォルダ追加、ドラッグ＆ドロップのファイル一覧、「ファイルの場所を開く」ボタン。
- 再生 / 一時停止 / コマ送り、シークバー、タイムコード表示、出力先が選択ファイルに追従。
- GPU ハードウェアデコード（D3D11VA）とソフトウェアデコードを UI で切り替え、実際に有効なバックエンドをリアルタイム表示。GPU が使えない場合は自動的にソフトウェアへフォールバックして通知。
- デコードは別スレッドで実行し、プレビューは表示サイズに縮小するため 4K / 5.1K 再生でも UI が止まりません。

**写真の書き出し**
- JPG（品質 1–100）または PNG（無劣化、圧縮 0–9）。
- 現在のタイムコードに対応する SRT 区間 `[start, end)` を検索し、次の EXIF フィールドへ書き込み:

  | EXIF フィールド | SRT 内の出典 |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`、`longitude`（DJI の誤記 `longtitude` も可） |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | 撮影時刻の行 |
  | ExposureTime | `shutter` |
  | FNumber | `fnum`（DJI 値を 100 で割る） |
  | ISOSpeedRatings | `iso` |
  | ExposureBiasValue | `ev` |
  | FocalLength | `focal_len`（DJI 値を 10 で割る） |
  | UserComment | パラメータ全文 |
  | Copyright | 編集可能な著作権欄、既定値 `Xiaolu Chu / 初晓璐` |

- 北緯/南緯、東経/西経の選択で座標の符号を決定（既定: N、E）。
- 既定でオフ、設定にも保存されない 2 つのチェックボックス：**EXIF 情報を書き込まない**（全メタデータをスキップ）、**位置情報を書き込まない**（緯度経度のみ除去）。
- JPG は APP1/EXIF セグメント、PNG は `IHDR` の直後に挿入する標準 `eXIf` チャンクを使用。
- 出力名: `{元ファイル名}_{mm}{ss}{tt}.{ext}` — `mm` 分、`ss` 秒、`tt` 10 ミリ秒単位の 2 桁。例 `DJI_0052_000160.jpg`。

**GPS 軌跡の書き出し**
- 専用の「3 · GPS 軌跡を書き出す」ブロックで KML/GPX、半球、保存先を選択。
- KML 2.2 は `LineString` 軌跡 1 本（単一 Placemark）のみ。最初と最後の UTC 時刻を `<TimeSpan>` に、SRT タイムコード範囲と点数を説明に記録。
- GPX 1.1 は 1 つの `<trk>` に `<trkseg>/<trkpt>` を格納し、各点に `<ele>`、UTC `<time>`、SRT タイムコードを付与。
- タイムコードは常に点名/説明に残り、SRT に撮影時刻がある場合のみ UTC タイムスタンプを追加。

**インターフェース**
- 7 言語: 中文、English、한국어、日本語、Español、Português、العربية（アラビア語は RTL レイアウト自動適用）。
- メニュー: ファイル / 言語オプション / 字幕の取得方法 / Buy me a coffee / 情報。DJI FLY の「ビデオ字幕」設定画面とソフトウェア機能紹介を内蔵。

---

## ダウンロードとインストール

[Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases) から `DJI MOV-TO-PIC EXPORT.exe` を入手してください。単一ファイルビルドなので Python のインストールは不要です。

次の 3 枚の画像を **exe と同じフォルダ** に置いてください（実行時に読み込み、exe には同梱されていません）:

| ファイル | 用途 |
| --- | --- |
| `dji.jpg` | 「字幕の取得方法」ヘルプの設定画面 |
| `ko-fi_qrcode.jpg` | Ko-Fi 支援 QR コード |
| `alipay_qrcode.jpg` | Alipay 支援 QR コード |

画像が無い場合はエラーではなく案内が表示されます。

## 使い方

1. DJI FLY の「撮影 / Camera」画面で **ビデオ字幕** を有効化（下記参照）。撮影後、動画と同名の `.srt` が生成されます。
2. 動画を追加（字幕は同じフォルダに置くか手動で読み込み）。
3. 再生またはスライダーで目的のフレームへ移動し、一時停止。
4. JPG/PNG、品質、出力先、著作権、半球、2 つの EXIF オプションを選択。
5. **現在のフレームを書き出す** をクリック。
6. 飛行軌跡が必要なら「GPS 軌跡を書き出す」ブロックで KML または GPX を選択。

### DJI 字幕の取得方法

![DJI FLY のビデオ字幕設定](docs/dji_fly_subtitles.jpg)

1. DJI FLY で飛行画面に入る。
2. 撮影モードを動画撮影に切り替える。
3. 画面右上の「...」をタップ。
4. 「撮影」画面を選択（英語版は Camera）。
5. **ビデオ字幕**（英語版は Video Subtitles）をオンにする。

撮影後、動画と同名の `.srt` 字幕ファイルが増えます。

## DJI SRT 形式

各字幕は短い時間区間を表し、そのフレームのテレメトリを繰り返し記録します:

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

`latitude`、`longitude`/`longtitude`、`shutter`、`fnum`、`iso`、`ev`、`focal_len`、`abs_alt` と撮影時刻の行を解析します。DJI は `fnum` と `focal_len` をそれぞれ 100 倍・10 倍で保存するため、書き込み前に元に戻します。区間一致は左閉右開 `[start, end)`、隙間は直前の字幕を使います。

## デコードと性能

「デコード方式」ドロップダウンは 自動（GPU 優先）/ GPU ハードウェアデコード / ソフトウェアデコードを提供し、隣のラベルに `FFMPEG · GPU (D3D11VA)` などの実際のバックエンドを表示します。

実素材 `DJI_0052.MOV`（HEVC 5120×2700、29.97fps、1550 フレーム）での実測:

| モード | 実表示フレームレート | タイムライン同期 | GUI ブロック |
| --- | --- | --- | --- |
| 自動 / GPU | 約 21 fps | 29 fps | 0.5 ms |
| ソフトウェア | 約 6 fps | 18.7 fps | 0.28 ms |

GPU ハードウェアデコードは画面に届くフレームを約 3.5 倍に増やします。5.1K HEVC が 30fps に届かないのは、OpenCV が全解像度フレームを BGR に変換してシステムメモリへ戻す必要があるためで、単一ファイル構成ではこのコピーを避けられません。書き出し時は画質安定のため常にソフトウェアデコードで元解像度フレームを読みます。

## ソースからビルド

- Python 3.13（3.13.14 で検証）、Windows。
- 依存: PySide6 6.9.3、opencv-python 5.1.0.95、numpy 2.5.5、piexif、PyInstaller 6.22.3。

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat` は PyInstaller を `--onefile --windowed` で呼び、`app.ico` を埋め込み、QtWebEngine/QML/Quick/tkinter を除外して約 93 MB の exe を作ります。`tools/fetch_wheels.py` でオフライン wheel を取得、`tools/make_icon.py` でアイコンを再生成できます。

ソース実行: `python mov_gps_exporter.py`。テストは `tests/`（例 `python tests/selftest.py`、`python tests/gui_track_export.py`）。

## プロジェクト構成

```
mov_gps_exporter.py     メインウィンドウ、再生スレッド、SRT 解析、EXIF 書き込み、書き出し
track_export.py         KML / GPX 生成（標準ライブラリのみ）
dialogs.py              情報 / 言語 / 支援 / 字幕ヘルプ / 機能紹介ダイアログ
i18n.py                 7 言語 166 項目
menu_icons.py           自作ベクターメニューアイコン
menubar_style.py        Qt6 メニューバーのアイコン+文字用 QProxyStyle 修正
tools/                  アイコン生成・wheel ダウンロードスクリプト
tests/                  セルフテスト、GUI スモークテスト、デコードベンチマーク
docs/                   ドキュメント画像
```

## 既知の制限

- 音声再生なし（映像フレームのみ）。
- 5.1K HEVC 再生は滑らかですが元のフレームレートには届きません（上表参照）。
- QR 画像は同梱しないため、exe を移動する際は 3 枚の画像も一緒に移動が必要。
- 中文の著作権は UTF-8 で EXIF に記録されバイトは正しいものの、旧版 Windows の写真プロパティでは文字化けする場合があります。
- GPU デコードはグラフィックドライバとコーデックに依存。4K H.264 ではソフト/ハードとも 25fps に到達。

## 作者

**初晓璐 / Xiaolu Chu** — Getty Images フォトグラファー、オフロード愛好家、中国のバイリンガルガイド。

- メール: czqs2000@163.com
- ウェブ: https://www.ChinaTravelBigBang.com
- Instagram: https://www.instagram.com/chinatravelbigbang/
- X: https://x.com/cntravelbigbang

役に立ったら「Buy me a coffee」メニューの Ko-Fi または Alipay でコーヒーをご馳走いただけます。

---

© Xiaolu Chu / 初晓璐
