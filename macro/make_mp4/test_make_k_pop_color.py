"""멤버별 컬러 코디드 가사 영상 생성 로직을 검증해요."""

from decimal import Decimal
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import make_eng_pop_color as eng_color_video
import make_k_pop_color as color_video


class ColorLyricsTests(unittest.TestCase):
    def test_title_font_pool_loads_downloaded_en_and_ko_fonts_and_picks_randomly(self):
        config = color_video.color_settings()
        fallback = color_video.find_font(config, None)
        en_fonts = color_video.folder_title_fonts(config["title_latin_fonts_folder"])
        ko_fonts = color_video.folder_title_fonts(config["title_korean_fonts_folder"])
        self.assertGreaterEqual(len(en_fonts), 10)
        self.assertGreaterEqual(len(ko_fonts), 8)

        en_picked = {
            color_video.choose_title_style("LOVE ATTACK", config, fallback, seed=seed)["title_font_path"]
            for seed in range(30)
        }
        ko_picked = {
            color_video.choose_title_style("별빛처럼", config, fallback, seed=seed)["title_font_path"]
            for seed in range(30)
        }
        self.assertTrue(en_picked.issubset(set(en_fonts)))
        self.assertTrue(ko_picked.issubset(set(ko_fonts)))
        self.assertGreater(len(en_picked), 3)
        self.assertGreater(len(ko_picked), 3)

    def test_extract_album_name_and_preflight_blocks_missing_album_before_encoding(self):
        self.assertEqual(
            color_video.extract_album_name("[미니 1집 SCENEDROME] LOVE ATTACK 222"),
            "미니 1집 SCENEDROME",
        )
        self.assertEqual(
            color_video.extract_album_name("01. [미니 2집 Glow Up] Glow Up"),
            "미니 2집 Glow Up",
        )
        self.assertIsNone(color_video.extract_album_name("LOVE ATTACK"))
        self.assertIsNone(color_video.extract_album_name("[] LOVE ATTACK"))

        config = color_video.color_settings()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images_root = root / "images"
            album_ok = images_root / "미니 1집 SCENEDROME"
            album_ok.mkdir(parents=True)
            Image.new("RGB", (400, 500), (200, 80, 90)).save(album_ok / "제나 - ZENA.png")

            ok_mp3 = root / "[미니 1집 SCENEDROME] LOVE ATTACK.mp3"
            ok_json = ok_mp3.with_suffix(".lyrics.json")
            ok_mp3.write_bytes(b"mp3")
            ok_json.write_text(
                json.dumps({"cues": [{"start": 0, "end": 1, "ko": "가사", "en": "Lyrics", "members": ["제나 - ZENA"]}]}),
                encoding="utf-8",
            )

            # 정상 앨범 폴더가 있으면 통과해요.
            resolved = color_video.preflight_validate_tracks([(ok_mp3, ok_json)], images_root, config)
            self.assertEqual(resolved, [(ok_mp3, ok_json, album_ok)])

            # 존재하지 않는 앨범명이 하나라도 섞여 있으면 시작 단계에서 전체 실행을 막아요.
            missing_album_mp3 = root / "[없는 앨범] TEST.mp3"
            missing_album_json = missing_album_mp3.with_suffix(".lyrics.json")
            missing_album_mp3.write_bytes(b"mp3")
            missing_album_json.write_text(ok_json.read_text(encoding="utf-8"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "없는 앨범"):
                color_video.preflight_validate_tracks(
                    [(ok_mp3, ok_json), (missing_album_mp3, missing_album_json)],
                    images_root,
                    config,
                )

            # 파일명에 [앨범명] 자체가 없어도 시작 단계에서 막아요.
            no_bracket_mp3 = root / "NO ALBUM.mp3"
            no_bracket_json = no_bracket_mp3.with_suffix(".lyrics.json")
            no_bracket_mp3.write_bytes(b"mp3")
            no_bracket_json.write_text(ok_json.read_text(encoding="utf-8"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"\[앨범명\]"):
                color_video.preflight_validate_tracks(
                    [(ok_mp3, ok_json), (no_bracket_mp3, no_bracket_json)],
                    images_root,
                    config,
                )

            # main() 단계에서도 인코딩이나 결과 폴더 생성 전에 중단돼요.
            output_dir = root / "result"
            with patch.object(
                color_video.sys,
                "argv",
                ["make_k_pop_color.py", "--folder", str(root), "--output", str(output_dir)],
            ), patch.object(color_video, "render_color_video") as renderer:
                with self.assertRaises(ValueError):
                    color_video.main()
            renderer.assert_not_called()
            self.assertFalse(output_dir.exists())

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
            immediate_cues = [
                {"start": 0.0, "end": 1.2, "ko": "바로 시작", "en": "Start now", "members": ["리브 - LIV"]},
                {"start": 1.2, "end": 2.0, "ko": "다음", "en": "Next", "members": ["제나 - ZENA"]},
            ]
            immediate_timeline = color_video.render_color_track_frames(
                slots,
                cards,
                member_colors,
                immediate_cues,
                Decimal("2.0"),
                font_path,
                config,
                work,
                song_title="LOVE ATTACK",
                seed=19,
            )
            self.assertEqual(
                [(path.name, length) for path, length in immediate_timeline],
                [("intro.png", Decimal("0.5")), ("cue_0.png", Decimal("0.7")), ("cue_1.png", Decimal("0.8"))],
            )
            self.assertEqual(sum(length for _, length in immediate_timeline), Decimal("2.0"))
            intro_a = color_video.render_intro_frame(slots, cards, "LOVE ATTACK", font_path, config, seed=1)
            intro_b = color_video.render_intro_frame(slots, cards, "LOVE ATTACK", font_path, config, seed=99)
            self.assertEqual(intro_a.size, (1920, 1080))
            self.assertNotEqual(intro_a.tobytes(), intro_b.tobytes())

            # 제목과 부제가 오른쪽 아래 싸인 영역을 침범하지 않는지 검증해요.
            sign = color_video.load_sign_overlay(config)
            top_half_y = round(config["height"] * config["top_half_ratio"])
            sign_x = config["width"] - sign.width - config["sign_margin_right_px"]
            sign_y = config["height"] - sign.height - config["sign_margin_bottom_px"]
            safe = int(config["title_sign_safe_margin_px"])
            sign_box = (sign_x - safe, sign_y - safe, config["width"], config["height"])
            for sample_title in ("NEON", "LOVE ATTACK", "VERY LONG SONG TITLE EXAMPLE"):
                style = color_video.choose_title_style(sample_title, config, font_path, seed=19)
                _, _, _, _, title_rect, sub_rect, _ = color_video.layout_intro_title_layers(
                    sample_title,
                    config["title_subtitle_text"],
                    style,
                    config,
                    config["width"],
                    config["height"],
                    top_half_y,
                    sign_box,
                )
                self.assertFalse(color_video.boxes_overlap(title_rect, sign_box))
                self.assertFalse(color_video.boxes_overlap(sub_rect, sign_box))

    def test_split_member_name_handles_korean_english_and_single_name(self):
        self.assertEqual(color_video.split_member_name("제나 - ZENA"), ("제나", "ZENA"))
        self.assertEqual(color_video.split_member_name("리브-LIV"), ("리브", "LIV"))
        self.assertEqual(color_video.split_member_name("미나미"), ("미나미", ""))
        self.assertEqual(color_video.split_member_name("RM - RM"), ("RM", ""))
        self.assertEqual(color_video.split_member_name("rm - RM"), ("rm", ""))
        self.assertEqual(color_video.split_member_name("V-V"), ("V", ""))

    def test_draw_member_name_draws_once_when_both_parts_match(self):
        config = color_video.color_settings()
        font_path = color_video.find_font(config, None)
        card = Image.new("RGB", (400, 500), (80, 120, 220))
        original_text = ImageDraw.ImageDraw.text
        drawn = []

        def record_text(drawer, position, text, **kwargs):
            drawn.append(text)
            return original_text(drawer, position, text, **kwargs)

        with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
            color_video.draw_member_name(card, "RM - RM", (220, 80, 90), font_path, config)
        self.assertEqual(drawn, ["RM"])

        drawn.clear()
        with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
            color_video.draw_member_name(card, "제나 - ZENA", (220, 80, 90), font_path, config)
        self.assertEqual(drawn, ["제나", "ZENA"])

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

    def test_member_grid_keeps_order_and_balances_rows(self):
        config = color_video.color_settings()
        max_columns = config["member_grid_max_columns"]
        self.assertEqual(max_columns, 12)
        for count, expected_rows in ((12, [12]), (13, [7, 6]), (24, [12, 12]), (25, [9, 8, 8])):
            with self.subTest(count=count):
                members = [f"Member {index}" for index in range(count)]
                slots = color_video.layout_member_slots(members, 1920, 524, max_columns)
                self.assertEqual([slot.member for slot in slots], members)
                row_tops = sorted({slot.top for slot in slots})
                self.assertEqual([sum(slot.top == top for slot in slots) for top in row_tops], expected_rows)
                self.assertEqual(slots[0].top, 0)
                self.assertEqual(slots[-1].bottom, 524)
                self.assertLessEqual(max(slot.right - slot.left for slot in slots) - min(
                    slot.right - slot.left for slot in slots
                ), 1)
                for top in row_tops:
                    row = [slot for slot in slots if slot.top == top]
                    self.assertAlmostEqual(row[0].left, 1920 - row[-1].right, delta=1)

    def test_large_member_grid_renders_in_both_color_video_profiles(self):
        members = [f"Member {index + 1}" for index in range(24)]
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            for member in members:
                Image.new("RGB", (100, 160), (80, 120, 220)).save(images / f"{member}.png")

            for config in (color_video.color_settings(), eng_color_video.color_settings()):
                with self.subTest(profile=config["input_folder"]):
                    font_path = color_video.find_font(config, None)
                    colors = color_video.assign_member_colors(members, config, seed=42)
                    slots, cards = color_video.build_member_cards(members, colors, images, font_path, config)
                    first, last = slots[0], slots[-1]
                    self.assertEqual(cards[last.member].active.size, (160, 262))
                    first_center = ((first.left + first.right) // 2, (first.top + first.bottom) // 2)
                    last_center = ((last.left + last.right) // 2, (last.top + last.bottom) // 2)

                    intro = color_video.render_intro_frame(slots, cards, "Grid", font_path, config)
                    self.assertEqual(intro.getpixel(first_center), (80, 120, 220))
                    self.assertEqual(intro.getpixel(last_center), (80, 120, 220))
                    self.assertEqual(intro.getpixel((first_center[0], last.top)), (255, 255, 255))

                    cue = {"ko": "가사", "en": "Lyrics", "members": [last.member]}
                    solo = color_video.render_color_frame(slots, cards, colors, cue, font_path, config)
                    self.assertEqual(len(set(solo.getpixel(first_center))), 1)
                    self.assertGreater(len(set(solo.getpixel(last_center))), 1)
                    with patch.object(color_video, "draw_four_point_sparkle") as sparkle:
                        color_video.render_color_frame(slots, cards, colors, cue, font_path, config)
                    self.assertTrue(sparkle.called)
                    self.assertTrue(all(last.top <= call.args[2] < last.bottom for call in sparkle.call_args_list))

                    duet = color_video.render_color_frame(
                        slots, cards, colors, dict(cue, members=[first.member, last.member]), font_path, config
                    )
                    self.assertGreater(len(set(duet.getpixel(first_center))), 1)
                    bar_y = last.bottom + config["divider_bar_height_px"] // 2
                    self.assertEqual(len(set(duet.getpixel((first_center[0], bar_y)))), 1)
                    self.assertGreater(len(set(duet.getpixel((last_center[0], bar_y)))), 1)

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
                slot = slots[slot_index]
                return frame.getpixel(((slot.left + slot.right) // 2, 160))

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
            active_left, active_right = slots[1].left, slots[1].right
            top_half_y = round(config["height"] * config["top_half_ratio"])
            top_edge_colors = {solo_frame.getpixel((x, 4)) for x in range(active_left + 4, active_right - 4, 8)}
            self.assertGreater(len(top_edge_colors), 5)
            self.assertEqual(
                solo_frame.getpixel((slots[0].left + 20, top_half_y + 2)),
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

    def test_no_title_cli_option_skips_intro_title(self):
        ffmpeg = color_video.find_ffmpeg()
        config = color_video.color_settings()
        font_path = color_video.find_font(config, None)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images" / "TEST"
            images.mkdir(parents=True)
            Image.new("RGB", (400, 500), (220, 80, 90)).save(images / "리브 - LIV.png")
            mp3 = root / "[TEST] mini.mp3"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(mp3)],
                check=True,
            )
            lyrics_path = mp3.with_suffix(".lyrics.json")
            lyrics_path.write_text(
                json.dumps(
                    {
                        "cues": [
                            {"start": 0.0, "end": 1.0, "ko": "안녕", "en": "Hello", "members": ["리브 - LIV"]},
                            {"start": 1.0, "end": 2.0, "ko": "잘가", "en": "Bye", "members": ["리브 - LIV"]},
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_dir = root / "result"
            with patch.object(
                color_video.sys,
                "argv",
                ["make_k_pop_color.py", "--option", "--no_title", "--folder", str(root), "--output", str(out_dir)],
            ), patch.object(color_video, "render_color_video") as renderer:
                self.assertEqual(color_video.main(), 0)
            called_args = renderer.call_args.args[5]
            self.assertTrue(called_args.no_title)
            self.assertEqual(called_args.output_option, "1")

            def write_dummy_encode(_ffmpeg, _timeline, _audio_input, _duration, _config, _work, output_path):
                output_path.write_bytes(b"mp4")

            args = type("Args", (), {"seed": 123, "no_title": True})()
            with patch.object(color_video, "render_intro_frame") as intro_renderer, \
                    patch.object(color_video, "encode_timeline", side_effect=write_dummy_encode) as encode_mock:
                color_video.render_color_video(
                    ffmpeg, mp3, lyrics_path, images, root / "mini.mp4", args, config, font_path
                )
            intro_renderer.assert_not_called()
            timeline = encode_mock.call_args.args[1]
            self.assertEqual(
                [(path.name, length) for path, length in timeline],
                [("cue_0.png", Decimal("1.0")), ("cue_1.png", Decimal("1.0"))],
            )

    def test_eng_pop_color_settings_and_en_pron_ko_order(self):
        config = eng_color_video.color_settings()
        self.assertEqual(config["input_folder"], "eng_pop_color")
        self.assertEqual(config["output_folder"], "result/eng_pop_color")
        self.assertEqual(config["members_images_folder"], "images")
        self.assertEqual(config["source_language"], "en")
        self.assertEqual(config["romanization_language"], "pron")
        self.assertEqual(config["target_language"], "ko")
        self.assertEqual((config["width"], config["height"]), (1920, 1080))

        # en → pron → ko 순서로 표시해요.
        full_cue = {
            "en": "'Cause I, I, I'm in the stars tonight",
            "pron": "커즈 아, 아, 아임 인 더 스타즈 투나잇",
            "ko": "오늘 밤 난 별들 속에 있으니까",
        }
        self.assertEqual(color_video.color_cue_languages(full_cue, config), ("en", "pron", "ko"))

        # en과 ko가 같더라도 pron이 다르면 중복 번역만 빼고 en → pron을 표시해요.
        same_ko = {
            "en": "Swim, swim",
            "pron": "스윔, 스윔",
            "ko": "Swim, swim",
        }
        self.assertEqual(color_video.color_cue_languages(same_ko, config), ("en", "pron"))

        # en·pron·ko가 모두 같으면 en 한 줄만 표시해요.
        all_same = {"en": "Oh, oh", "pron": "Oh, oh", "ko": "Oh, oh"}
        self.assertEqual(color_video.color_cue_languages(all_same, config), ("en",))

        # pron이 없으면 en → ko 두 줄을 표시해요.
        no_pron = {"en": "Light it up", "ko": "밝게 비춰"}
        self.assertEqual(color_video.color_cue_languages(no_pron, config), ("en", "ko"))

        # 실제 프레임 렌더링에서 en → pron → ko가 위에서 아래 순서로 그려지는지 검증해요.
        font_path = color_video.find_font(config, None)
        members = ["정국 - JUNGKOOK", "RM - RM"]
        member_colors = color_video.assign_member_colors(members, config, seed=17)
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory) / "images"
            images.mkdir()
            Image.new("RGB", (400, 500), (220, 80, 90)).save(images / "정국 - JUNGKOOK.png")
            Image.new("RGB", (400, 500), (80, 120, 220)).save(images / "RM - RM.png")
            slots, cards = color_video.build_member_cards(members, member_colors, images, font_path, config)

            drawn = []
            original_text = ImageDraw.ImageDraw.text

            def record_text(drawer, position, text, **kwargs):
                drawn.append((text, position[1], kwargs.get("fill")))
                return original_text(drawer, position, text, **kwargs)

            cue = {
                "en": "Water falling off your skin",
                "pron": "워터 폴링 오프 유어 스킨",
                "ko": "피부 위로 흘러내리는 물방울",
                "members": ["정국 - JUNGKOOK"],
            }
            with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
                color_video.render_color_frame(slots, cards, member_colors, cue, font_path, config)

            self.assertEqual(
                [text for text, _, _ in drawn],
                ["Water falling off your skin", "워터 폴링 오프 유어 스킨", "피부 위로 흘러내리는 물방울"],
            )
            ys = [y for _, y, _ in drawn]
            self.assertEqual(ys, sorted(ys))
            self.assertTrue(all(fill == member_colors["정국 - JUNGKOOK"] for _, _, fill in drawn))

    def test_eng_pop_color_main_and_short_mp4_encoding(self):
        ffmpeg = color_video.find_ffmpeg()
        config = eng_color_video.color_settings()
        font_path = color_video.find_font(config, None)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images" / "BE"
            images.mkdir(parents=True)
            Image.new("RGB", (400, 500), (220, 80, 90)).save(images / "정국 - JUNGKOOK.png")
            Image.new("RGB", (400, 500), (80, 120, 220)).save(images / "RM - RM.png")

            mp3 = root / "003. [BE] Dynamite.mp3"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(mp3)],
                check=True,
            )
            lyrics_path = mp3.with_suffix(".lyrics.json")
            lyrics_path.write_text(
                json.dumps(
                    {
                        "source_language": "en",
                        "cues": [
                            {
                                "start": 0.2,
                                "end": 1.0,
                                "en": "'Cause I'm in the stars tonight",
                                "pron": "커즈 아임 인 더 스타즈 투나잇",
                                "ko": "오늘 밤 난 별들 속에 있으니까",
                                "members": ["정국 - JUNGKOOK"],
                            },
                            {
                                "start": 1.0,
                                "end": 1.8,
                                "en": "Dynamite",
                                "pron": "다이너마이트",
                                "ko": "Dynamite",
                                "members": ["all"],
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            out_dir = root / "result"
            with patch.object(
                color_video.sys,
                "argv",
                ["make_eng_pop_color.py", "--dry-run", "--folder", str(root), "--output", str(out_dir)],
            ):
                self.assertEqual(eng_color_video.main(), 0)

            output = root / "dynamite.mp4"
            args = type("Args", (), {"seed": 77})()
            color_video.render_color_video(ffmpeg, mp3, lyrics_path, images, output, args, config, font_path)
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
