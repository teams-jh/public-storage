"""target 폴더의 MP4 파일에서 지정한 시점의 프레임을 result 폴더에 이미지로 저장해요.

사용 예시:
  python macro/capture_thumnail/make_capture.py
  python macro/capture_thumnail/make_capture.py --time 00:05:01
"""

import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


BASE_DIR = Path(__file__).resolve().parent
MACRO_DIR = BASE_DIR.parent
sys.path[:0] = [str(MACRO_DIR), str(MACRO_DIR / "make_mp4")]

from global_constants import load_macro_settings
from make_mp4 import find_ffmpeg


CAPTURE_CONFIG = load_macro_settings("CAPTURE_THUMBNAIL_CONFIG")
TIME_PATTERN = re.compile(r"^(\d{2,}):(\d{2}):(\d{2})(?:\.(\d+))?$")


def validate_timestamp(raw_time: str) -> str:
    """HH:MM:SS(또는 HH:MM:SS.mmm) 형식의 시점 문자열인지 확인해요."""
    value = raw_time.strip()
    match = TIME_PATTERN.fullmatch(value)
    if match is None:
        raise argparse.ArgumentTypeError(
            "시간은 HH:MM:SS 형식으로 입력해 주세요. 예: 00:05:01"
        )
    minutes = int(match.group(2))
    seconds = int(match.group(3))
    if minutes >= 60 or seconds >= 60:
        raise argparse.ArgumentTypeError(
            "분과 초는 00부터 59 사이로 입력해 주세요. 예: 00:05:01"
        )
    return value


def find_target_videos(target_dir: Path, extensions: set[str]) -> list[Path]:
    """target 폴더에서 처리할 동영상 파일 목록을 이름순으로 찾아요."""
    if not target_dir.exists():
        return []
    return sorted(
        (
            path
            for path in target_dir.iterdir()
            if path.is_file() and path.suffix.lower() in extensions
        ),
        key=lambda path: path.name.lower(),
    )


def capture_frame(
    ffmpeg: str,
    video_path: Path,
    output_path: Path,
    timestamp: str,
) -> None:
    """FFmpeg로 영상의 특정 시점 프레임을 이미지 파일로 저장해요."""
    # 이전 실행의 파일 때문에 캡처 실패를 놓치지 않도록 임시 파일에 먼저 저장해요.
    with TemporaryDirectory(dir=output_path.parent) as temp_dir:
        temp_output = Path(temp_dir) / f"frame{output_path.suffix}"
        command = [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            timestamp,
            "-i",
            str(video_path),
            "-map",
            "0:V:0",
            "-frames:v",
            "1",
            "-update",
            "1",
            str(temp_output),
        ]
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or "FFmpeg 실행 중 문제가 생겼어요."
            raise RuntimeError(detail)
        if not temp_output.exists() or temp_output.stat().st_size == 0:
            raise RuntimeError(
                f"{timestamp} 시점에 캡처할 화면이 없어요. 영상 길이보다 긴 시간인지 확인해 주세요."
            )
        temp_output.replace(output_path)


def parse_args(default_time: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="target 폴더의 MP4 파일에서 지정한 시점의 화면을 캡처해 result 폴더에 저장해요."
    )
    parser.add_argument(
        "--time",
        type=validate_timestamp,
        default=default_time,
        help=f"캡처할 시간 (HH:MM:SS 형식, 기본값: {default_time})",
    )
    return parser.parse_args()


def main() -> int:
    default_time = str(CAPTURE_CONFIG["default_time"])
    target_dir = BASE_DIR / str(CAPTURE_CONFIG["target_dir"])
    result_dir = BASE_DIR / str(CAPTURE_CONFIG["result_dir"])
    output_ext = str(CAPTURE_CONFIG["output_extension"])
    video_extensions = {str(ext).lower() for ext in CAPTURE_CONFIG["video_extensions"]}

    args = parse_args(default_time)
    videos = find_target_videos(target_dir, video_extensions)
    if not videos:
        print(f"캡처할 MP4 파일이 없어요: {target_dir}")
        return 0

    try:
        ffmpeg = find_ffmpeg()
    except RuntimeError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    result_dir.mkdir(parents=True, exist_ok=True)
    failed_count = 0

    for video_path in videos:
        output_path = result_dir / f"{video_path.stem}{output_ext}"
        try:
            capture_frame(ffmpeg, video_path, output_path, args.time)
        except RuntimeError as exc:
            failed_count += 1
            print(f"[실패] {video_path.name} ({args.time}) -> {exc}", file=sys.stderr)
            continue
        print(f"[완료] {video_path.name} ({args.time}) -> {output_path.name}")

    success_count = len(videos) - failed_count
    print(f"전체 {len(videos)}개 중 {success_count}개를 저장했어요. 위치: {result_dir}")
    return 1 if failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
