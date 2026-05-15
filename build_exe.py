"""
PyInstaller 로 Joy Shorts Maker 를 .exe 로 만드는 스크립트.

사용법:
    python build_exe.py

결과:
    dist/JoyShortsMaker/JoyShortsMaker.exe
    (이 폴더 전체를 zip 으로 묶어서 배포)
"""

import io
import shutil
import subprocess
import sys
from pathlib import Path

# Windows 콘솔이 한글/유니코드 경로를 print 할 수 있도록 stdout 을 UTF-8 로
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


BASE_DIR = Path(__file__).resolve().parent
APP_NAME = "JoyShortsMaker"


def main():
    ffmpeg_exe = BASE_DIR / "ffmpeg.exe"
    if not ffmpeg_exe.exists():
        print("[!] ffmpeg.exe 가 프로젝트 폴더에 없어요. 먼저 ffmpeg.exe 를 넣어주세요.")
        sys.exit(1)

    # 이전 빌드 결과 청소
    for folder in ("build", "dist"):
        p = BASE_DIR / folder
        if p.exists():
            print(f"[*] 기존 {folder}/ 삭제")
            shutil.rmtree(p)
    spec = BASE_DIR / f"{APP_NAME}.spec"
    if spec.exists():
        spec.unlink()

    # PyInstaller 명령
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--noconsole",                                   # 콘솔창 안 뜨게
        "--name", APP_NAME,
        "--add-binary", f"{ffmpeg_exe}{';' if sys.platform.startswith('win') else ':'}.",
        # ffmpeg.exe 를 .exe 옆에 같이 넣어둠
        # (app.py 에서 BASE_DIR/ffmpeg.exe 로 찾기 때문에 동일 폴더로)
        str(BASE_DIR / "app.py"),
    ]

    print("[*] PyInstaller 실행 중... (몇 분 걸려요)")
    print("    " + " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(BASE_DIR))
    if result.returncode != 0:
        print("[!] 빌드 실패")
        sys.exit(result.returncode)

    out_dir = BASE_DIR / "dist" / APP_NAME

    # 결과 폴더 안에 output / assets 빈 폴더 미리 만들어두기
    (out_dir / "output").mkdir(exist_ok=True)
    (out_dir / "output" / "longform").mkdir(exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)

    # README 도 같이 복사 (있으면)
    readme = BASE_DIR / "README.md"
    if readme.exists():
        shutil.copy2(readme, out_dir / "README.md")

    print()
    print("[OK] 빌드 완료!")
    print(f"     실행 파일: {out_dir / (APP_NAME + '.exe')}")
    print(f"     이 폴더 전체({out_dir})를 zip 으로 묶어서 배포하세요.")


if __name__ == "__main__":
    main()
