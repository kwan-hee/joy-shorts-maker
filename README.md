# Joy Shorts Maker

오프라인으로 동작하는 쇼츠(세로 영상) 제작 앱입니다.

두 가지 기능이 있습니다:
1. **사진 + 음성 → 세로 쇼츠 1개** (사진들이 천천히 확대됨)
2. **롱폼 영상 → N초 단위로 잘라 세로 쇼츠 여러 개** (배경 템플릿 + 선택적 배경음악)

- 인터넷 연결 필요 없음
- API 사용 안 함
- Windows 전용 (ffmpeg.exe 사용)

---

## 1. 폴더 구조

```
joy-shorts-maker/
├─ app.py              ← 앱 본체 (실행 파일)
├─ requirements.txt    ← 필요한 파이썬 패키지 목록
├─ README.md           ← 설명서 (지금 읽는 파일)
├─ ffmpeg.exe          ← 직접 넣어야 함!
├─ assets/             ← 사진/음성/영상/배경 보관용 (선택)
└─ output/             ← 결과물 저장 폴더
   ├─ photo_voice_shorts.mp4   ← 기능 1 결과
   └─ longform/                ← 기능 2 결과 (shorts_001.mp4, 002, ...)
```

---

## 2. 준비물

### (1) Python 설치
- https://www.python.org 에서 Python 3.10 이상 설치
- 설치할 때 **"Add Python to PATH"** 체크 필수.

### (2) ffmpeg.exe 넣기
- https://www.gyan.dev/ffmpeg/builds/ 에서 "release essentials" zip 다운로드
- 압축 풀고 `bin/ffmpeg.exe` 를 **이 프로젝트 폴더(joy-shorts-maker) 바로 안에** 복사.

### (3) 파이썬 패키지 설치
```powershell
pip install -r requirements.txt
```

---

## 3. 실행

```powershell
python app.py
```

창이 뜨면 위쪽에 **두 개의 탭** 이 보여요. 원하는 기능을 선택해서 사용하세요.

---

## 4. 기능 1 — 사진 + 음성 → 세로 쇼츠

탭: **"사진 + 음성 → 쇼츠"**

1. **사진 선택 (여러 장)** → jpg / jpeg / png 여러 장 선택
2. **음성 파일 선택** → mp3 / wav / m4a 1개 선택
3. **쇼츠 만들기** → `output\photo_voice_shorts.mp4` 생성

동작 규칙:
- 출력 크기: **1080 × 1920 (9:16 세로)**
- 사진 한 장당 시간 = 음성 전체 길이 ÷ 사진 장수
- 사진마다 천천히 25% 확대되는 Ken Burns 효과

---

## 5. 기능 2 — 롱폼 영상 → N초 쇼츠 여러 개

탭: **"롱폼 → 쇼츠 N개"**

1. **롱폼 영상 선택** → mp4 / mov / mkv 1개
2. **자를 초 입력** → 기본 50초 (30, 50, 60 또는 원하는 숫자)
3. **세로 배경 템플릿 선택** → jpg / jpeg / png 1개
   - 어떤 크기든 자동으로 1080×1920 에 맞게 채워짐
4. **배경음악 선택** (선택사항) → mp3 / wav / m4a
   - 비워두면 원본 영상 소리만 사용
   - 선택 시: 원본 소리 100% + 배경음악 25% 로 섞임
5. **쇼츠 만들기** → `output\longform\` 안에 다음과 같이 저장됨

```
output/longform/
├─ shorts_001.mp4
├─ shorts_002.mp4
├─ shorts_003.mp4
└─ ...
```

동작 규칙:
- 출력 크기: **1080 × 1920 (9:16 세로)**
- 배경 템플릿 위에 원본 영상이 가운데 얹힘
- 가운데 영상: **가로 960px / 세로 540px (16:9 유지)**
- 진행 중에는 "[3/8] shorts_003.mp4 만드는 중..." 처럼 표시됨
- 마지막 조각이 N초보다 짧아도 끝까지 만들어짐

---

## 6. 자주 있는 문제

- **"ffmpeg.exe 가 없어요"** → 위 2-(2) 단계 다시 확인.
- **`python` 인식 안 됨** → Python 설치 시 "Add Python to PATH" 체크 안 한 경우. 다시 설치.
- **롱폼 영상이 너무 길어서 시간이 오래 걸려요** → 정상이에요. 한 조각마다 ffmpeg 가 한 번씩 돌아갑니다.
- **결과가 이상하면** → `output/last_ffmpeg_log_photo.txt` 또는 `output/longform/_log_001.txt` 등에 ffmpeg 의 실제 로그가 저장돼 있어요. 확인해 보세요.

---

## 7. 다음에 추가할 기능 (예정)

- 자막 자동 생성
- 여러 배경 템플릿을 쇼츠마다 다르게 적용
- 영상에 페이드 인/아웃 효과
