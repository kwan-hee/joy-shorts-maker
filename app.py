"""
Joy Shorts Maker
================
1) 사진 여러 장 + 음성 1개  ->  9:16 세로 쇼츠 MP4
2) 롱폼 영상 + 세로 배경 + (선택) 배경음악  ->  N초 단위로 잘라 여러 개의 쇼츠 MP4

모두 오프라인, ffmpeg.exe 만으로 동작.
"""

import os
import sys
import subprocess
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


# ---------------------------------------------------------------------------
# 경로 설정
#   - Python 으로 실행할 때: 프로젝트 폴더 = app.py 가 있는 폴더
#   - PyInstaller .exe 로 실행할 때:
#       BASE_DIR (사용자 결과물) = .exe 가 있는 폴더
#       FFMPEG_EXE = PyInstaller 가 풀어둔 _internal 폴더 안의 ffmpeg.exe
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    # PyInstaller 로 패키징된 상태
    EXE_DIR = Path(sys.executable).resolve().parent          # .exe 가 있는 폴더
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", EXE_DIR / "_internal"))
    BASE_DIR = EXE_DIR
    FFMPEG_EXE = BUNDLE_DIR / "ffmpeg.exe"
else:
    # 그냥 python app.py 로 실행
    BASE_DIR = Path(__file__).resolve().parent
    FFMPEG_EXE = BASE_DIR / "ffmpeg.exe"

ASSETS_DIR = BASE_DIR / "assets"
OUTPUT_DIR = BASE_DIR / "output"
LONGFORM_DIR = OUTPUT_DIR / "longform"

PHOTO_OUTPUT_FILE = OUTPUT_DIR / "photo_voice_shorts.mp4"

# 출력 영상 크기 (세로 쇼츠)
TARGET_W = 1080
TARGET_H = 1920

# 가운데 끼울 원본 영상 너비 (16:9 유지 -> 높이는 540)
INNER_VIDEO_W = 960
INNER_VIDEO_H = 540  # 960 * 9 / 16

# 지원 확장자
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv"}


# ---------------------------------------------------------------------------
# FFmpeg 도우미
# ---------------------------------------------------------------------------
def _creationflags():
    """Windows 에서 콘솔창 안 뜨게 하는 플래그."""
    return 0x08000000 if os.name == "nt" else 0


def get_media_duration(path: Path) -> float:
    """ffmpeg 만으로 미디어 길이를 초 단위로 알아낸다 (음성/영상 둘 다)."""
    result = subprocess.run(
        [str(FFMPEG_EXE), "-i", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=_creationflags(),
    )
    raw = result.stderr or b""
    output = raw.decode("utf-8", errors="replace")

    duration = 0.0
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("Duration:"):
            try:
                time_str = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = time_str.split(":")
                duration = int(h) * 3600 + int(m) * 60 + float(s)
            except Exception:
                duration = 0.0
            break
    return duration


def run_ffmpeg(args):
    """ffmpeg.exe 실행 (stderr 를 bytes 로 반환)."""
    proc = subprocess.run(
        [str(FFMPEG_EXE)] + args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=_creationflags(),
    )
    return proc


# ===========================================================================
# 기능 1: 사진 + 음성 -> 세로 쇼츠
# ===========================================================================
class PhotoShortsWorker(QThread):
    progress = Signal(str)
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(self, image_paths, audio_path):
        super().__init__()
        self.image_paths = [Path(p) for p in image_paths]
        self.audio_path = Path(audio_path)

    def run(self):
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

            self.progress.emit("음성 길이 확인 중...")
            duration = get_media_duration(self.audio_path)
            if duration <= 0:
                self.finished_err.emit("음성 파일 길이를 읽지 못했어요.")
                return

            n = len(self.image_paths)
            per_image = duration / n
            self.progress.emit(
                f"음성 길이 {duration:.1f}초 / 사진 {n}장 / 한 장당 {per_image:.2f}초"
            )

            FPS = 30
            TARGET_ZOOM = 1.25  # 1.0 -> 1.25 (25% 확대)
            z_amount = TARGET_ZOOM - 1.0

            cmd = []
            for img in self.image_paths:
                cmd += [
                    "-loop", "1",
                    "-framerate", "1",
                    "-t", "1",
                    "-i", str(img),
                ]
            cmd += ["-i", str(self.audio_path)]

            filters = []
            for i in range(n):
                frames = max(2, int(per_image * FPS))
                f = (
                    f"[{i}:v]"
                    f"scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=decrease,"
                    f"pad={TARGET_W}:{TARGET_H}:(ow-iw)/2:(oh-ih)/2:color=black,"
                    f"setsar=1,"
                    f"scale={TARGET_W * 4}:{TARGET_H * 4}:flags=bicubic,"
                    f"zoompan=z='1+{z_amount}*on/{frames}':"
                    f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={TARGET_W}x{TARGET_H}:fps={FPS}"
                    f"[v{i}]"
                )
                filters.append(f)

            concat_inputs = "".join(f"[v{i}]" for i in range(n))
            filters.append(f"{concat_inputs}concat=n={n}:v=1:a=0[vout]")

            audio_index = n
            cmd += [
                "-filter_complex", ";".join(filters),
                "-map", "[vout]",
                "-map", f"{audio_index}:a",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-preset", "medium",
                "-crf", "20",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-r", str(FPS),
                "-y",
                str(PHOTO_OUTPUT_FILE),
            ]

            self.progress.emit("영상 생성 중...")
            self._dump_log(cmd, "photo")

            proc = run_ffmpeg(cmd)
            self._dump_stderr(proc.stderr, "photo")

            if proc.returncode != 0:
                err = (proc.stderr or b"").decode("utf-8", errors="replace")
                tail = "\n".join(err.strip().splitlines()[-15:])
                self.finished_err.emit("FFmpeg 오류:\n\n" + tail)
                return

            self.finished_ok.emit(str(PHOTO_OUTPUT_FILE))

        except Exception as e:
            self.finished_err.emit(f"예상치 못한 오류: {e}")

    def _dump_log(self, cmd, tag):
        try:
            pretty = " ".join(f'"{a}"' if " " in a else a for a in [str(FFMPEG_EXE)] + cmd)
            (OUTPUT_DIR / f"last_ffmpeg_command_{tag}.txt").write_text(pretty, encoding="utf-8")
        except Exception:
            pass

    def _dump_stderr(self, data, tag):
        try:
            (OUTPUT_DIR / f"last_ffmpeg_log_{tag}.txt").write_bytes(data or b"")
        except Exception:
            pass


# ===========================================================================
# 기능 2: 롱폼 영상 -> N초 단위 쇼츠 여러 개
# ===========================================================================
class LongFormWorker(QThread):
    progress = Signal(str)
    finished_ok = Signal(str)   # 완료 메시지 (저장 폴더 경로)
    finished_err = Signal(str)

    def __init__(self, video_path, bg_path, bgm_path, chunk_seconds):
        super().__init__()
        self.video_path = Path(video_path)
        self.bg_path = Path(bg_path)
        self.bgm_path = Path(bgm_path) if bgm_path else None
        self.chunk_seconds = float(chunk_seconds)

    def run(self):
        try:
            LONGFORM_DIR.mkdir(parents=True, exist_ok=True)

            self.progress.emit("영상 길이 확인 중...")
            total = get_media_duration(self.video_path)
            if total <= 0:
                self.finished_err.emit("영상 길이를 읽지 못했어요.")
                return

            chunk = self.chunk_seconds
            if chunk < 1:
                self.finished_err.emit("자를 초는 1초 이상이어야 해요.")
                return

            # 몇 개로 나눠지나? (마지막 조각이 짧아도 포함)
            num_chunks = int((total + chunk - 0.001) // chunk)
            self.progress.emit(
                f"전체 {total:.1f}초 / {self.chunk_seconds:.0f}초씩 → {num_chunks}개 쇼츠 예정"
            )

            for idx in range(num_chunks):
                start = idx * chunk
                # 마지막 조각은 남은 길이만큼만
                this_dur = min(chunk, total - start)
                if this_dur <= 0:
                    break

                out_name = f"shorts_{idx + 1:03d}.mp4"
                out_path = LONGFORM_DIR / out_name
                self.progress.emit(
                    f"[{idx + 1}/{num_chunks}] {out_name} 만드는 중... "
                    f"({start:.1f}~{start + this_dur:.1f}초)"
                )

                cmd = self._build_chunk_cmd(start, this_dur, out_path, idx)
                self._dump_cmd(cmd, idx)

                proc = run_ffmpeg(cmd)
                self._dump_stderr(proc.stderr, idx)

                if proc.returncode != 0:
                    err = (proc.stderr or b"").decode("utf-8", errors="replace")
                    tail = "\n".join(err.strip().splitlines()[-15:])
                    self.finished_err.emit(
                        f"{out_name} 생성 중 FFmpeg 오류:\n\n{tail}"
                    )
                    return

            self.finished_ok.emit(str(LONGFORM_DIR))

        except Exception as e:
            self.finished_err.emit(f"예상치 못한 오류: {e}")

    def _build_chunk_cmd(self, start, dur, out_path, idx):
        """한 조각의 ffmpeg 명령을 만든다.

        구성:
          입력 0: 자를 영상 부분 (-ss start -t dur)
          입력 1: 세로 배경 이미지 (-loop 1)
          입력 2: 배경음악 (있을 때만, -stream_loop -1 로 무한 반복)

        합성:
          - 배경 이미지를 1080x1920 으로 맞춤 (잘릴 부분은 잘라냄)
          - 원본 영상은 가로 960px (16:9 -> 540px) 로 줄여서 가운데에 얹음
          - 음성: 원본 영상 소리는 그대로, 배경음악은 0.25 볼륨으로 섞기
        """
        has_bgm = self.bgm_path is not None and self.bgm_path.exists()

        cmd = [
            "-ss", f"{start:.3f}",
            "-t", f"{dur:.3f}",
            "-i", str(self.video_path),
            "-loop", "1",
            "-i", str(self.bg_path),
        ]
        if has_bgm:
            cmd += [
                "-stream_loop", "-1",
                "-i", str(self.bgm_path),
            ]

        # 영상 필터
        v_filter = (
            # 배경: 화면 가득 채우고 1080x1920 으로 자르기
            f"[1:v]scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_W}:{TARGET_H},setsar=1[bg];"
            # 원본 영상: 가로 960px (16:9 유지)
            f"[0:v]scale={INNER_VIDEO_W}:-2,setsar=1[fg];"
            # 가운데에 얹기
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2[vout]"
        )

        # 오디오 필터
        if has_bgm:
            a_filter = (
                f"[0:a]volume=1.0[a0];"
                f"[2:a]volume=0.25[a1];"
                f"[a0][a1]amix=inputs=2:duration=first:dropout_transition=0[aout]"
            )
            filter_complex = v_filter + ";" + a_filter
            audio_map = ["-map", "[aout]"]
        else:
            filter_complex = v_filter
            audio_map = ["-map", "0:a?"]   # 원본 영상에 오디오 없으면 무시

        cmd += [
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            *audio_map,
            "-t", f"{dur:.3f}",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "medium",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "192k",
            "-r", "30",
            "-y",
            str(out_path),
        ]
        return cmd

    def _dump_cmd(self, cmd, idx):
        try:
            pretty = " ".join(f'"{a}"' if " " in a else a for a in [str(FFMPEG_EXE)] + cmd)
            (LONGFORM_DIR / f"_cmd_{idx + 1:03d}.txt").write_text(pretty, encoding="utf-8")
        except Exception:
            pass

    def _dump_stderr(self, data, idx):
        try:
            (LONGFORM_DIR / f"_log_{idx + 1:03d}.txt").write_bytes(data or b"")
        except Exception:
            pass


# ===========================================================================
# UI: 탭 1 - 사진 + 음성
# ===========================================================================
class PhotoShortsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.image_paths = []
        self.audio_path = None
        self.worker = None

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("사진 여러 장 + 음성 1개 → 세로 쇼츠 1개")
        title.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(title)

        img_row = QHBoxLayout()
        self.btn_pick_images = QPushButton("1. 사진 선택 (여러 장)")
        self.btn_clear_images = QPushButton("사진 목록 비우기")
        img_row.addWidget(self.btn_pick_images)
        img_row.addWidget(self.btn_clear_images)
        layout.addLayout(img_row)

        self.list_images = QListWidget()
        self.list_images.setMinimumHeight(150)
        layout.addWidget(self.list_images)

        self.btn_pick_audio = QPushButton("2. 음성 파일 선택 (mp3 / wav / m4a)")
        layout.addWidget(self.btn_pick_audio)
        self.label_audio = QLabel("선택된 음성: (없음)")
        layout.addWidget(self.label_audio)

        self.btn_make = QPushButton("3. 쇼츠 만들기 (output 폴더에 저장)")
        self.btn_make.setStyleSheet("font-weight: bold; padding: 8px;")
        layout.addWidget(self.btn_make)

        self.label_status = QLabel("준비됨.")
        layout.addWidget(self.label_status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.btn_pick_images.clicked.connect(self.pick_images)
        self.btn_clear_images.clicked.connect(self.clear_images)
        self.btn_pick_audio.clicked.connect(self.pick_audio)
        self.btn_make.clicked.connect(self.make_shorts)

    def pick_images(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "사진 파일 선택 (여러 장 가능)", str(BASE_DIR),
            "이미지 파일 (*.jpg *.jpeg *.png)",
        )
        for f in files or []:
            if Path(f).suffix.lower() in IMAGE_EXTS:
                self.image_paths.append(f)
                self.list_images.addItem(f)
        self.label_status.setText(f"사진 {len(self.image_paths)}장 선택됨.")

    def clear_images(self):
        self.image_paths.clear()
        self.list_images.clear()
        self.label_status.setText("사진 목록을 비웠어요.")

    def pick_audio(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "음성 파일 선택", str(BASE_DIR),
            "음성 파일 (*.mp3 *.wav *.m4a)",
        )
        if not f:
            return
        if Path(f).suffix.lower() not in AUDIO_EXTS:
            QMessageBox.warning(self, "안내", "지원하지 않는 음성 형식이에요.")
            return
        self.audio_path = f
        self.label_audio.setText(f"선택된 음성: {f}")

    def make_shorts(self):
        if not FFMPEG_EXE.exists():
            QMessageBox.critical(self, "ffmpeg.exe 가 없어요",
                                 f"프로젝트 폴더에 ffmpeg.exe 가 필요해요.\n경로: {FFMPEG_EXE}")
            return
        if not self.image_paths:
            QMessageBox.information(self, "안내", "사진을 한 장 이상 선택해 주세요.")
            return
        if not self.audio_path:
            QMessageBox.information(self, "안내", "음성 파일을 선택해 주세요.")
            return

        self._set_busy(True)
        self.label_status.setText("작업을 시작합니다...")

        self.worker = PhotoShortsWorker(self.image_paths, self.audio_path)
        self.worker.progress.connect(self.label_status.setText)
        self.worker.finished_ok.connect(self.on_done)
        self.worker.finished_err.connect(self.on_error)
        self.worker.start()

    def on_done(self, output_path):
        self._set_busy(False)
        self.label_status.setText(f"완료! 결과 파일: {output_path}")
        QMessageBox.information(self, "완료", f"쇼츠 영상이 만들어졌어요!\n\n{output_path}")

    def on_error(self, msg):
        self._set_busy(False)
        self.label_status.setText("오류가 발생했어요.")
        QMessageBox.critical(self, "오류", msg)

    def _set_busy(self, busy):
        for b in (self.btn_pick_images, self.btn_clear_images,
                  self.btn_pick_audio, self.btn_make):
            b.setEnabled(not busy)
        self.progress.setVisible(busy)


# ===========================================================================
# UI: 탭 2 - 롱폼 자르기
# ===========================================================================
class LongFormTab(QWidget):
    def __init__(self):
        super().__init__()
        self.video_path = None
        self.bg_path = None
        self.bgm_path = None
        self.worker = None

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("롱폼 영상 → N초 단위로 잘라 세로 쇼츠 여러 개 만들기")
        title.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(title)

        # 1) 롱폼 영상
        self.btn_pick_video = QPushButton("1. 롱폼 영상 선택 (mp4 / mov / mkv)")
        layout.addWidget(self.btn_pick_video)
        self.label_video = QLabel("선택된 영상: (없음)")
        layout.addWidget(self.label_video)

        # 2) 자를 초
        sec_row = QHBoxLayout()
        sec_row.addWidget(QLabel("2. 자를 초:"))
        self.input_seconds = QLineEdit("50")
        self.input_seconds.setFixedWidth(80)
        sec_row.addWidget(self.input_seconds)
        sec_row.addWidget(QLabel("초 (예: 30, 50, 60)"))
        sec_row.addStretch()
        layout.addLayout(sec_row)

        # 3) 세로 배경 템플릿
        self.btn_pick_bg = QPushButton("3. 세로 배경 템플릿 선택 (jpg / jpeg / png)")
        layout.addWidget(self.btn_pick_bg)
        self.label_bg = QLabel("선택된 배경: (없음)")
        layout.addWidget(self.label_bg)

        # 4) 배경음악 (선택)
        bgm_row = QHBoxLayout()
        self.btn_pick_bgm = QPushButton("4. 배경음악 선택 (선택사항)")
        self.btn_clear_bgm = QPushButton("배경음악 지우기")
        bgm_row.addWidget(self.btn_pick_bgm)
        bgm_row.addWidget(self.btn_clear_bgm)
        layout.addLayout(bgm_row)
        self.label_bgm = QLabel("선택된 배경음악: (없음)  ※ 비워두면 원본 소리만 사용")
        layout.addWidget(self.label_bgm)

        # 5) 만들기
        self.btn_make = QPushButton("5. 쇼츠 만들기 (output/longform 폴더에 저장)")
        self.btn_make.setStyleSheet("font-weight: bold; padding: 8px;")
        layout.addWidget(self.btn_make)

        self.label_status = QLabel("준비됨.")
        layout.addWidget(self.label_status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # 시그널
        self.btn_pick_video.clicked.connect(self.pick_video)
        self.btn_pick_bg.clicked.connect(self.pick_bg)
        self.btn_pick_bgm.clicked.connect(self.pick_bgm)
        self.btn_clear_bgm.clicked.connect(self.clear_bgm)
        self.btn_make.clicked.connect(self.make_shorts)

    def pick_video(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "롱폼 영상 선택", str(BASE_DIR),
            "영상 파일 (*.mp4 *.mov *.mkv)",
        )
        if not f:
            return
        if Path(f).suffix.lower() not in VIDEO_EXTS:
            QMessageBox.warning(self, "안내", "지원하지 않는 영상 형식이에요.")
            return
        self.video_path = f
        self.label_video.setText(f"선택된 영상: {f}")

    def pick_bg(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "세로 배경 템플릿 선택", str(BASE_DIR),
            "이미지 파일 (*.jpg *.jpeg *.png)",
        )
        if not f:
            return
        if Path(f).suffix.lower() not in IMAGE_EXTS:
            QMessageBox.warning(self, "안내", "지원하지 않는 이미지 형식이에요.")
            return
        self.bg_path = f
        self.label_bg.setText(f"선택된 배경: {f}")

    def pick_bgm(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "배경음악 선택", str(BASE_DIR),
            "음성 파일 (*.mp3 *.wav *.m4a)",
        )
        if not f:
            return
        if Path(f).suffix.lower() not in AUDIO_EXTS:
            QMessageBox.warning(self, "안내", "지원하지 않는 음성 형식이에요.")
            return
        self.bgm_path = f
        self.label_bgm.setText(f"선택된 배경음악: {f}")

    def clear_bgm(self):
        self.bgm_path = None
        self.label_bgm.setText("선택된 배경음악: (없음)  ※ 비워두면 원본 소리만 사용")

    def make_shorts(self):
        if not FFMPEG_EXE.exists():
            QMessageBox.critical(self, "ffmpeg.exe 가 없어요",
                                 f"프로젝트 폴더에 ffmpeg.exe 가 필요해요.\n경로: {FFMPEG_EXE}")
            return
        if not self.video_path:
            QMessageBox.information(self, "안내", "롱폼 영상을 선택해 주세요.")
            return
        if not self.bg_path:
            QMessageBox.information(self, "안내", "세로 배경 템플릿을 선택해 주세요.")
            return

        # 자를 초 검사
        text = self.input_seconds.text().strip()
        try:
            seconds = float(text)
            if seconds < 1:
                raise ValueError()
        except Exception:
            QMessageBox.warning(self, "안내",
                                "자를 초는 1 이상의 숫자로 적어주세요. (예: 30, 50, 60)")
            return

        self._set_busy(True)
        self.label_status.setText("작업을 시작합니다...")

        self.worker = LongFormWorker(
            self.video_path, self.bg_path, self.bgm_path, seconds
        )
        self.worker.progress.connect(self.label_status.setText)
        self.worker.finished_ok.connect(self.on_done)
        self.worker.finished_err.connect(self.on_error)
        self.worker.start()

    def on_done(self, folder):
        self._set_busy(False)
        self.label_status.setText(f"완료! 저장 폴더: {folder}")
        QMessageBox.information(
            self, "완료",
            f"모든 쇼츠가 만들어졌어요!\n\n저장 위치:\n{folder}",
        )

    def on_error(self, msg):
        self._set_busy(False)
        self.label_status.setText("오류가 발생했어요.")
        QMessageBox.critical(self, "오류", msg)

    def _set_busy(self, busy):
        for b in (self.btn_pick_video, self.btn_pick_bg, self.btn_pick_bgm,
                  self.btn_clear_bgm, self.btn_make):
            b.setEnabled(not busy)
        self.input_seconds.setEnabled(not busy)
        self.progress.setVisible(busy)


# ===========================================================================
# 메인 윈도우 (탭 컨테이너)
# ===========================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Joy Shorts Maker")
        self.resize(760, 620)

        tabs = QTabWidget()
        tabs.addTab(PhotoShortsTab(), "사진 + 음성 → 쇼츠")
        tabs.addTab(LongFormTab(), "롱폼 → 쇼츠 N개")
        self.setCentralWidget(tabs)


# ---------------------------------------------------------------------------
# 엔트리 포인트
# ---------------------------------------------------------------------------
def main():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LONGFORM_DIR.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
