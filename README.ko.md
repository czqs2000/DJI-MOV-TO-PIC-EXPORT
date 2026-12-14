# DJI MOV-TO-PIC EXPORT

[English](README.md) | [简体中文](README.zh-CN.md) | **한국어** | [日本語](README.ja.md) | [Español](README.es.md) | [Português](README.pt.md) | [العربية](README.ar.md)

DJI 드론 영상의 프레임을 위치 정보와 EXIF가 담긴 고해상도 사진으로 추출하고, 비행 궤적을 KML / GPX로 내보내는 Windows 데스크톱 도구입니다.

MOV/MP4 영상과 같은 이름의 `.srt` 자막 파일(DJI FLY에서 「비디오 자막」을 켜면 생성되는 텔레메트리 파일)을 불러와 재생, 일시정지, 프레임 단위 이동을 할 수 있으며, 정지한 프레임을 JPG 또는 PNG로 내보내면서 GPS 좌표, 촬영 시각, 카메라 설정, 저작권을 EXIF에 기록합니다.

---

## 이 소프트웨어가 필요한 이유

DJI 드론의 영상 해상도가 점점 높아지고 있습니다. 4K나 5.1K 영상에서 추출한 프레임 한 장만으로도 활용 가능한 고해상도 사진이 됩니다. 따라서 촬영 중에 사진을 따로 찍을 필요가 없어 배터리를 아끼고 비행 시간을 늘릴 수 있습니다. 이 도구는 추출을 자동화할 뿐 아니라, DJI 자막 파일에 기록된 텔레메트리를 사진의 메타데이터로 옮겨 주는 것이 핵심입니다.

## 주요 기능

**영상 및 재생**
- `.mov`, `.mp4`, `.m4v`, `.avi`, `.mkv` 지원. 여러 파일 선택 추가, 폴더 추가, 드래그 앤 드롭 목록, 「파일 위치 열기」 버튼.
- 재생 / 일시정지 / 프레임 이동, 탐색 슬라이더, 타임코드 표시, 출력 폴더가 선택한 파일을 따라감.
- GPU 하드웨어 디코딩(D3D11VA)과 소프트웨어 디코딩을 UI에서 선택 가능하며 실제 적용된 백엔드를 실시간 표시. GPU 사용 불가 시 소프트웨어로 자동 전환하며 안내.
- 디코딩은 별도 스레드에서 실행되고 미리보기는 표시 크기로 축소되므로 4K / 5.1K 재생에서도 UI가 멈추지 않음.

**사진 내보내기**
- JPG(품질 1–100) 또는 PNG(무손실, 압축 0–9).
- 현재 타임코드에 해당하는 SRT 구간 `[start, end)`를 찾아 다음 EXIF 필드를 기록:

  | EXIF 필드 | SRT 내 출처 |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`, `longitude` (DJI의 오타 `longtitude`도 허용) |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | 촬영 시각 줄 |
  | ExposureTime | `shutter` |
  | FNumber | `fnum` (DJI 값을 100으로 나눔) |
  | ISOSpeedRatings | `iso` |
  | ExposureBiasValue | `ev` |
  | FocalLength | `focal_len` (DJI 값을 10으로 나눔) |
  | UserComment | 전체 파라미터 텍스트 |
  | Copyright | 편집 가능한 저작권 입력란, 기본값 `Xiaolu Chu / 初晓璐` |

- 북위/남위, 동경/서경 선택으로 좌표 부호 결정(기본값: N, E).
- 기본 선택 해제되어 있고 설정에도 저장되지 않는 두 옵션: **EXIF 정보 쓰지 않기**(모든 메타데이터 생략), **위치 정보 쓰지 않기**(위도/경도만 제거).
- JPG는 APP1/EXIF 세그먼트, PNG는 `IHDR` 뒤에 삽입하는 표준 `eXIf` 청크 사용.
- 출력 파일명: `{원본파일명}_{mm}{ss}{tt}.{ext}` — `mm` 분, `ss` 초, `tt` 10밀리초 단위 두 자리. 예: `DJI_0052_000160.jpg`.

**GPS 궤적 내보내기**
- 전용 「3 · GPS 궤적 내보내기」 영역에서 KML/GPX, 반구, 저장 경로 선택.
- KML 2.2는 `LineString` 궤적 하나(단일 Placemark)만 생성하며, 첫/마지막 UTC 시각을 담은 `<TimeSpan>`과 SRT 타임코드 범위·점 개수를 설명에 포함.
- GPX 1.1은 `<trk>` 하나에 `<trkseg>/<trkpt>` 점들을 담고 각 점에 `<ele>`, UTC `<time>`, SRT 타임코드 포함.
- 타임코드는 항상 점 이름/설명에 기록되며, SRT에 촬영 시각이 있을 때만 UTC 타임스탬프 추가.

**인터페이스**
- 7개 언어: 中文, English, 한국어, 日本語, Español, Português, العربية (아랍어는 RTL 레이아웃 자동 적용).
- 메뉴 모음: 파일 / 언어 옵션 / 자막 얻는 방법 / Buy me a coffee / 정보. DJI FLY 「비디오 자막」 설정 안내 그림과 소프트웨어 기능 소개 포함.

---

## 다운로드 및 설치

[Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases)에서 `DJI MOV-TO-PIC EXPORT.exe`를 받으세요. 단일 파일 빌드라 Python 설치가 필요 없습니다.

아래 세 이미지를 **exe와 같은 폴더**에 두세요 (실행 시 읽으며 exe에 포함되지 않음):

| 파일 | 용도 |
| --- | --- |
| `dji.jpg` | 「자막 얻는 방법」 도움말의 설정 화면 |
| `ko-fi_qrcode.jpg` | Ko-Fi 후원 QR 코드 |
| `alipay_qrcode.jpg` | 알리페이 후원 QR 코드 |

파일이 없으면 오류 대신 안내 문구가 표시됩니다.

## 빠른 시작

1. DJI FLY의 「촬영 / Camera」 화면에서 **비디오 자막**을 켭니다(아래 설명 참조). 촬영 후 영상과 같은 이름의 `.srt` 파일이 생깁니다.
2. 영상을 추가합니다(자막은 같은 폴더에 두거나 직접 불러오기).
3. 재생하거나 슬라이더로 원하는 프레임으로 이동한 뒤 일시정지.
4. JPG/PNG, 품질, 출력 폴더, 저작권, 반구, 두 EXIF 옵션을 선택.
5. **현재 프레임 내보내기** 클릭.
6. 비행 궤적이 필요하면 「GPS 궤적 내보내기」 영역에서 KML 또는 GPX 선택.

### DJI 자막 얻는 방법

![DJI FLY 비디오 자막 설정](docs/dji_fly_subtitles.jpg)

1. DJI FLY에서 비행 화면으로 들어갑니다.
2. 촬영 모드를 동영상으로 전환합니다.
3. 화면 오른쪽 위의 「...」 탭.
4. 「촬영」 화면 선택(영문판은 Camera).
5. **비디오 자막**(영문판 Video Subtitles) 켜기.

촬영 후 영상과 같은 이름의 `.srt` 자막 파일이 추가로 생성됩니다.

## DJI SRT 형식

각 자막은 짧은 시간 구간을 담고 해당 프레임의 텔레메트리를 반복합니다:

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

`latitude`, `longitude`/`longtitude`, `shutter`, `fnum`, `iso`, `ev`, `focal_len`, `abs_alt` 및 촬영 시각 줄을 파싱합니다. DJI는 `fnum`과 `focal_len`을 각각 100배, 10배로 저장하므로 기록 전에 되돌립니다. 구간 매칭은 좌측 닫힘·우측 열림 `[start, end)`이며, 빈 구간은 바로 앞 자막을 사용합니다.

## 디코딩 및 성능

「디코딩 방식」 드롭다운은 자동(GPU 우선) / GPU 하드웨어 디코딩 / 소프트웨어 디코딩을 제공하며, 옆 라벨에 `FFMPEG · GPU (D3D11VA)` 같은 실제 백엔드를 표시합니다.

실제 `DJI_0052.MOV`(HEVC 5120×2700, 29.97fps, 1550프레임) 측정 결과:

| 모드 | 실제 표시 프레임률 | 타임라인 동기화 | GUI 블로킹 |
| --- | --- | --- | --- |
| 자동 / GPU | 약 21 fps | 29 fps | 0.5 ms |
| 소프트웨어 | 약 6 fps | 18.7 fps | 0.28 ms |

GPU 하드웨어 디코딩은 화면에 표시되는 프레임을 약 3.5배 늘립니다. 5.1K HEVC가 30fps에 못 미치는 이유는 OpenCV가 모든 원본 해상도 프레임을 BGR로 변환해 시스템 메모리로 되돌려야 하기 때문이며, 단일 파일 구조에서는 이 복사를 피할 수 없습니다. 내보내기 시에는 화질 안정을 위해 항상 소프트웨어 디코딩으로 원본 해상도 프레임을 읽습니다.

## 소스에서 빌드

- Python 3.13(3.13.14에서 테스트), Windows.
- 의존성: PySide6 6.9.3, opencv-python 5.1.0.95, numpy 2.5.5, piexif, PyInstaller 6.22.3.

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat`는 PyInstaller를 `--onefile --windowed`로 실행하고 `app.ico`를 포함하며 QtWebEngine/QML/Quick/tkinter를 제외해 약 93 MB exe를 만듭니다. `tools/fetch_wheels.py`로 오프라인 wheel을 받고, `tools/make_icon.py`로 아이콘을 다시 생성할 수 있습니다.

소스 실행: `python mov_gps_exporter.py`. 테스트는 `tests/`에 있습니다(예: `python tests/selftest.py`, `python tests/gui_track_export.py`).

## 프로젝트 구조

```
mov_gps_exporter.py     메인 윈도우, 재생 스레드, SRT 파싱, EXIF 기록, 내보내기
track_export.py         KML / GPX 생성 (표준 라이브러리만)
dialogs.py              정보 / 언어 / 후원 / 자막 도움말 / 기능 소개 다이얼로그
i18n.py                 7개 언어 166개 항목
menu_icons.py           직접 그린 벡터 메뉴 아이콘
menubar_style.py        Qt6 메뉴 모음 아이콘+텍스트용 QProxyStyle 수정
tools/                  아이콘 생성 및 wheel 다운로드 스크립트
tests/                  자체 검사, GUI 스모크 테스트, 디코딩 벤치마크
docs/                   문서 이미지
```

## 알려진 제한 사항

- 오디오 재생 없음(영상 프레임만 처리).
- 5.1K HEVC 재생은 매끄럽지만 원본 프레임률에는 미치지 못함(위 표 참조).
- QR 이미지는 번들에 포함되지 않아 exe를 옮길 때 세 이미지도 함께 옮겨야 함.
- 한자 저작권은 UTF-8로 EXIF에 기록되어 바이트는 정확하지만, 구버전 Windows 사진 속성 패널에서는 깨져 보일 수 있음.
- GPU 디코딩은 그래픽 드라이버와 코덱에 의존. 4K H.264에서는 소프트/하드 모두 25fps 도달.

## 저자

**Xiaolu Chu / 初晓璐** — Getty Images 사진가, 오프로드 애호가, 중국 이중 언어 가이드.

- 이메일: czqs2000@163.com
- 웹사이트: https://www.ChinaTravelBigBang.com
- Instagram: https://www.instagram.com/chinatravelbigbang/
- X: https://x.com/cntravelbigbang

이 도구가 유용했다면 「Buy me a coffee」 메뉴의 Ko-Fi 또는 알리페이로 커피 한 잔 후원할 수 있습니다.

---

© Xiaolu Chu / 初晓璐
