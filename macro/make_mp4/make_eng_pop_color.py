"""영어 원문·발음(pron)·한글 번역 순서로 16:9 멤버별 컬러 코디드 가사 MP4 영상을 만들어요."""

import sys

import make_k_pop_color as color_video


def color_settings():
    """전역 상수에서 영어 곡 컬러 코디드 가사 영상 설정을 불러와요."""
    return color_video.color_settings("eng_pop_color")


def main():
    return color_video.main("eng_pop_color", description=__doc__)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"실행할 수 없어요: {exc}", file=sys.stderr)
        raise SystemExit(1)
