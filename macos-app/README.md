# RollSync — macOS App Build

Python 없이 macOS에서 바로 실행 가능한 `.app` 번들을 빌드합니다.

## 사전 요구사항

빌드 환경에만 필요합니다 (사용자 Mac에는 불필요):

- **Python 3.10+** — `brew install python@3.12`
- **ExifTool** — `brew install exiftool` (빌드된 앱에서도 런타임 필요)

## 빌드 방법

```bash
cd macos-app
./build.sh
```

빌드 완료 후:
- `dist/RollSync.app` — 독립 실행 앱
- `dist/RollSync.dmg` — 배포용 디스크 이미지

## 설치 방법

1. `RollSync.dmg`를 열고 `RollSync.app`을 Applications 폴더로 드래그
2. ExifTool이 설치되어 있어야 합니다: `brew install exiftool`
3. 처음 실행 시 Gatekeeper 경고가 뜨면: System Settings → Privacy & Security → "Open Anyway"

## 기존 버전과의 차이점

| 기능 | `copy_exif_gui.py` (기존) | `rollsync_app.py` (macOS 앱) |
|------|--------------------------|------------------------------|
| 실행 방식 | `python copy_exif_gui.py` | 더블클릭 (.app) |
| Python 필요 | 필요 | 불필요 (번들됨) |
| Source 정렬 | 파일명 순서만 | 파일명 또는 **EXIF 촬영일 순** |
| ExifTool 탐색 | PATH만 검색 | `/opt/homebrew/bin` 등 자동 탐색 |

## EXIF 촬영일 정렬 (새 기능)

macOS Photos 앱에서 사진을 Finder로 내보내면 **파일 생성일이 현재 시간으로** 변경됩니다.
하지만 파일 내부의 **EXIF DateTimeOriginal은 그대로** 유지됩니다.

"EXIF DateTaken" 정렬 옵션을 선택하면 exiftool로 원래 촬영 시간을 읽어
실제 촬영 순서대로 source 이미지를 정렬합니다.

## 디렉토리 구조

```
macos-app/
├── rollsync_app.py     # 메인 앱 소스
├── RollSync.spec       # PyInstaller 빌드 설정
├── build.sh            # 원클릭 빌드 스크립트
├── requirements.txt    # 빌드 의존성 (pyinstaller)
├── README.md           # 이 파일
├── dist/               # (빌드 산출물, git 제외)
└── build/              # (빌드 임시, git 제외)
```
