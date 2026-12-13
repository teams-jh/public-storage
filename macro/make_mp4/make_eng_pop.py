"""MP3와 이미지로 MP4를 만들고, 가사 JSON이 있으면 영어·일본어 가사와 한글 번역을 넣어요."""

import sys

from lyrics_video import main


if __name__ == "__main__":
    try:
        raise SystemExit(main("eng_pop"))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"실행할 수 없어요: {exc}", file=sys.stderr)
        raise SystemExit(1)
