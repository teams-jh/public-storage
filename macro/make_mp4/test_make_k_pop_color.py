"""멤버별 컬러 코디드 가사 영상 생성 로직을 검증해요."""

from decimal import Decimal
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import make_k_pop_color as color_video


class ColorLyricsTests(unittest.TestCase):
    def test_extract_song_title_strips_album_brackets_and_track_numbers(self):
        self.assertEqual(color_video.extract_song_title("[미니 1집 SCENEDROME] LOVE ATTACK"), "LOVE ATTACK")
        self.assertEqual(color_video.extract_song_title("054. [Love Yourself 結 'Answer'] MIC Drop"), "MIC Drop")
        self.assertEqual(color_video.extract_song_title("[정규 1집] [Special] 별빛처럼"), "별빛처럼")
        self.assertEqual(color_video.extract_song_title("LOVE ATTACK"), "LOVE ATTACK")
        self.assertEqual(color_video.extract_song_title("[ONLY BRACKETS]"), "[ONLY BRACKETS]")

    def test_intro_frame_uses_title_card_before_first_cue_and_varies_style_by_seed(self):
        config = dict(color_video.color_settings(), idle_gap_threshold_seconds=1.0)
        font_path = color_video.find_font(config, None)
        members = ["리브 - LIV", "제나 - ZENA"]
        member_colors = color_video.assign_member_colors(members, config, seed=19)
        cues = [
            {"start": 2.5, "end": 4.0, "ko": "안녕", "en": "Hello", "members": ["리브 - LIV"]},
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images"
            images.mkdir()
            Image.new("RGB", (400, 500), (220, 80, 90)).save(images / "리브 - LIV.png")
            Image.new("RGB", (400, 500), (80, 120, 220)).save(images / "제나 - ZENA.png")
            slots, cards = color_video.build_member_cards(members, member_colors, images, font_path, config)
            work = root / "work"
            work.mkdir()
            timeline = color_video.render_color_track_frames(
                slots,
                cards,
                member_colors,
                cues,
                Decimal("6.0"),
                font_path,
                config,
                work,
                song_title="LOVE ATTACK",
                seed=19,
            )
            self.assertEqual(
                [(path.name, length) for path, length in timeline],
                [("intro.png", Decimal("2.5")), ("cue_0.png", Decimal("1.5")), ("idle.png", Decimal("2.0"))],
            )
            intro_a = color_video.render_intro_frame(slots, cards, "LOVE ATTACK", font_path, config, seed=1)
            intro_b = color_video.render_intro_frame(slots, cards, "LOVE ATTACK", font_path, config, seed=99)
            self.assertEqual(intro_a.size, (1920, 1080))
            self.assertNotEqual(intro_a.tobytes(), intro_b.tobytes())

    def test_split_member_name_handles_korean_english_and_single_name(self):
        self.assertEqual(color_video.split_member_name("제나 - ZENA"), ("제나", "ZENA"))
        self.assertEqual(color_video.split_member_name("리브-LIV"), ("리브", "LIV"))
        self.assertEqual(color_video.split_member_name("미나미"), ("미나미", ""))

    def test_collect_and_resolve_members_with_all_and_multi(self):
        config = color_video.color_settings()
        cues = [
            {"start": 0, "end": 1, "ko": "하나", "en": "One", "members": ["제나 - ZENA"]},
            {"start": 1, "end": 2, "ko": "둘", "en": "Two", "members": ["메이 - MAY", "제나 - ZENA"]},
            {"start": 2, "end": 3, "ko": "모두", "en": "All", "members": ["ALL"]},
            {"start": 3, "end": 4, "ko": "셋", "en": "Three", "members": ["리브 - LIV"]},
        ]
        members = color_video.collect_song_members({"cues": cues}, cues, config)
        self.assertEqual(members, ["리브 - LIV", "메이 - MAY", "제나 - ZENA"])

        ordered = color_video.collect_song_members(
            {"members": ["제나 - ZENA", "리브 - LIV", "메이 - MAY"], "cues": cues},
            cues,
            config,
        )
        self.assertEqual(ordered, ["제나 - ZENA", "리브 - LIV", "메이 - MAY"])

        solo, is_all = color_video.resolve_cue_members(["제나 - ZENA"], members, config)
        self.assertEqual((solo, is_all), (["제나 - ZENA"], False))

        duet, is_all = color_video.resolve_cue_members(["메이 - MAY", "제나 - ZENA"], members, config)
        self.assertEqual((duet, is_all), (["메이 - MAY", "제나 - ZENA"], False))

        everyone, is_all = color_video.resolve_cue_members(["all"], members, config)
        self.assertEqual((everyone, is_all), (members, True))

    def test_member_colors_vary_by_song_are_distinct_and_never_black(self):
        config = color_video.color_settings()
        members = ["리브 - LIV", "메이 - MAY", "미나미 - MINAMI", "원이 - WONI", "제나 - ZENA"]
        song_a = color_video.assign_member_colors(members, config, color_video.song_color_seed("song-a"))
        song_b = color_video.assign_member_colors(members, config, color_video.song_color_seed("song-b"))

        self.assertNotEqual(song_a, song_b)
        for palette in (song_a, song_b):
            self.assertEqual(len(set(palette.values())), len(members))
            for rgb in palette.values():
                # 검은색/회색이 아니고 흰 배경에서 읽을 수 있는 범위인지 확인해요.
                self.assertGreater(max(rgb) - min(rgb), 55)
                lum = color_video.relative_luminance(rgb)
                self.assertGreaterEqual(lum, 0.07)
                self.assertLessEqual(lum, 0.30)
                self.assertNotEqual(rgb, (0, 0, 0))

    def test_cue_languages_deduplicate_same_text_and_keep_kor_rom_eng(self):
        config = color_video.color_settings()
        same = {"ko": "I am all you need", "rom": "I am all you need", "en": "I am all you need"}
        self.assertEqual(color_video.color_cue_languages(same, config), ("ko",))

        korean = {"ko": "걸음마다", "rom": "georeummada", "en": "With every step,"}
        self.assertEqual(color_video.color_cue_languages(korean, config), ("ko", "rom", "en"))

        no_rom = {"ko": "걸음마다", "en": "With every step,"}
        self.assertEqual(color_video.color_cue_languages(no_rom, config), ("ko", "en"))

    def test_render_frame_applies_color_to_singing_members_grayscale_to_others_and_black_for_multi_or_all(self):
        config = color_video.color_settings()
        font_path = color_video.find_font(config, None)
        members = ["리브 - LIV", "메이 - MAY", "제나 - ZENA"]
        member_colors = color_video.assign_member_colors(members, config, seed=42)

        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory) / "images"
            images.mkdir()
            # 각 멤버 사진을 채도가 높은 서로 다른 단색으로 만들어 흑백 여부를 픽셀로 검증해요.
            for member, rgb in zip(members, ((230, 60, 60), (60, 210, 70), (60, 90, 230))):
                Image.new("RGB", (400, 500), rgb).save(images / f"{member}.png")

            slots, cards = color_video.build_member_cards(members, member_colors, images, font_path, config)

            def is_grayscale_pixel(pixel):
                return max(pixel) - min(pixel) <= 2

            def sample_center_of(frame, slot_index):
                _, left, right = slots[slot_index]
                return frame.getpixel(((left + right) // 2, 160))

            original_text = ImageDraw.ImageDraw.text
            drawn = []

            def record_text(drawer, position, text, **kwargs):
                drawn.append((text, kwargs.get("fill")))
                return original_text(drawer, position, text, **kwargs)

            solo_cue = {"ko": "걸음마다", "rom": "georeummada", "en": "With every step,", "members": ["메이 - MAY"]}
            with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
                solo_frame = color_video.render_color_frame(slots, cards, member_colors, solo_cue, font_path, config)

            self.assertEqual(solo_frame.size, (1920, 1080))
            self.assertTrue(is_grayscale_pixel(sample_center_of(solo_frame, 0)))
            self.assertFalse(is_grayscale_pixel(sample_center_of(solo_frame, 1)))
            self.assertTrue(is_grayscale_pixel(sample_center_of(solo_frame, 2)))
            self.assertEqual([text for text, _ in drawn], ["걸음마다", "georeummada", "With every step,"])
            self.assertTrue(all(fill == member_colors["메이 - MAY"] for _, fill in drawn))

            # 활성 테두리는 단색이 아니라 그라데이션이고, 가로 바 아래로 삐져나오지 않아요.
            _, active_left, active_right = slots[1]
            top_half_y = round(config["height"] * config["top_half_ratio"])
            top_edge_colors = {solo_frame.getpixel((x, 4)) for x in range(active_left + 4, active_right - 4, 8)}
            self.assertGreater(len(top_edge_colors), 5)
            self.assertEqual(
                solo_frame.getpixel((slots[0][1] + 20, top_half_y + 2)),
                solo_frame.getpixel((active_left + 20, top_half_y + 2)),
            )

            # 반짝이 별빛은 최상위 레이어에서 그려져 활성 카드 오른쪽 경계 바깥으로도 자연스럽게 번져요.
            photo_h = top_half_y - config["divider_bar_height_px"]
            sparkle_y = round(photo_h * 0.26)
            outside_with_sparkle = solo_frame.getpixel((active_right + 3, sparkle_y))
            no_sparkle_frame = color_video.render_color_frame(
                slots,
                cards,
                member_colors,
                solo_cue,
                font_path,
                dict(config, active_sparkle_count=0),
            )
            outside_without_sparkle = no_sparkle_frame.getpixel((active_right + 3, sparkle_y))
            self.assertGreater(sum(outside_with_sparkle), sum(outside_without_sparkle))

            # 2명 이상이면 노래하는 2명은 컬러, 나머지는 흑백, 가사는 검은색이에요.
            drawn.clear()
            duet_cue = {"ko": "같은 가사", "rom": "같은 가사", "en": "같은 가사", "members": ["리브 - LIV", "제나 - ZENA"]}
            with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
                duet_frame = color_video.render_color_frame(slots, cards, member_colors, duet_cue, font_path, config)

            self.assertFalse(is_grayscale_pixel(sample_center_of(duet_frame, 0)))
            self.assertTrue(is_grayscale_pixel(sample_center_of(duet_frame, 1)))
            self.assertFalse(is_grayscale_pixel(sample_center_of(duet_frame, 2)))
            self.assertEqual(drawn, [("같은 가사", (0, 0, 0))])

            # all이면 모든 멤버가 컬러이고 가사는 검은색이에요.
            drawn.clear()
            all_cue = {"ko": "다 같이", "rom": "da gachi", "en": "All together", "members": ["all"]}
            with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
                all_frame = color_video.render_color_frame(slots, cards, member_colors, all_cue, font_path, config)

            for index in range(len(members)):
                self.assertFalse(is_grayscale_pixel(sample_center_of(all_frame, index)))
            self.assertTrue(all(fill == (0, 0, 0) for _, fill in drawn))

    def test_timeline_inserts_idle_only_on_long_gaps_and_matches_exact_duration(self):
        config = dict(color_video.color_settings(), idle_gap_threshold_seconds=1.0)
        font_path = color_video.find_font(config, None)
        members = ["제나 - ZENA"]
        member_colors = color_video.assign_member_colors(members, config, seed=7)
        cues = [
            {"start": 2.0, "end": 3.0, "ko": "첫째", "en": "First", "members": ["제나 - ZENA"]},
            {"start": 3.4, "end": 4.5, "ko": "둘째", "en": "Second", "members": ["제나 - ZENA"]},
            {"start": 6.0, "end": 7.0, "ko": "셋째", "en": "Third", "members": ["제나 - ZENA"]},
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images"
            images.mkdir()
            Image.new("RGB", (400, 500), (200, 100, 100)).save(images / "제나 - ZENA.png")
            slots, cards = color_video.build_member_cards(members, member_colors, images, font_path, config)
            work = root / "work"
            work.mkdir()
            timeline = color_video.render_color_track_frames(
                slots, cards, member_colors, cues, Decimal("9.5"), font_path, config, work
            )

            self.assertEqual(sum(length for _, length in timeline), Decimal("9.5"))
            actual = [(path.name, length) for path, length in timeline]
            expected = [
                ("idle.png", Decimal("2.0")),
                ("cue_0.png", Decimal("1.4")),
                ("cue_1.png", Decimal("1.1")),
                ("idle.png", Decimal("1.5")),
                ("cue_2.png", Decimal("1.0")),
                ("idle.png", Decimal("2.5")),
            ]
            self.assertEqual(actual, expected)

    def test_sign_overlay_is_cropped_resized_and_placed_bottom_right(self):
        config = color_video.color_settings()
        font_path = color_video.find_font(config, None)
        sign = color_video.load_sign_overlay(config)
        self.assertIsNotNone(sign)
        self.assertEqual(sign.width, round(config["width"] * config["sign_width_ratio"]))
        self.assertLess(sign.height, sign.width)

        members = ["제나 - ZENA"]
        member_colors = color_video.assign_member_colors(members, config, seed=11)
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory) / "images"
            images.mkdir()
            Image.new("RGB", (400, 500), (80, 150, 220)).save(images / "제나 - ZENA.png")
            slots, cards = color_video.build_member_cards(members, member_colors, images, font_path, config)
            without_sign = color_video.render_color_frame(slots, cards, member_colors, None, font_path, config)
            with_sign = color_video.render_color_frame(
                slots, cards, member_colors, None, font_path, config, sign_overlay=sign
            )
            corner_box = (
                config["width"] - sign.width - config["sign_margin_right_px"],
                config["height"] - sign.height - config["sign_margin_bottom_px"],
                config["width"] - config["sign_margin_right_px"],
                config["height"] - config["sign_margin_bottom_px"],
            )
            self.assertNotEqual(without_sign.crop(corner_box).tobytes(), with_sign.crop(corner_box).tobytes())

    def test_end_to_end_short_mp4_encoding(self):
        ffmpeg = color_video.find_ffmpeg()
        config = color_video.color_settings()
        font_path = color_video.find_font(config, None)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images"
            images.mkdir()
            Image.new("RGB", (400, 500), (220, 80, 90)).save(images / "리브 - LIV.png")
            Image.new("RGB", (400, 500), (80, 120, 220)).save(images / "제나 - ZENA.png")

            mp3 = root / "mini.mp3"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(mp3)],
                check=True,
            )
            lyrics_path = root / "mini.lyrics.json"
            lyrics_path.write_text(
                json.dumps(
                    {
                        "cues": [
                            {"start": 0.2, "end": 1.0, "ko": "안녕", "rom": "annyeong", "en": "Hello", "members": ["리브 - LIV"]},
                            {"start": 1.0, "end": 1.8, "ko": "Hello", "rom": "Hello", "en": "Hello", "members": ["all"]},
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            output = root / "mini.mp4"
            args = type("Args", (), {"seed": 123})()
            color_video.render_color_video(ffmpeg, mp3, lyrics_path, images, output, args, config, font_path)
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
