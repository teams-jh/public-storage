"""외부 번역·모델 다운로드 없이 가사 렌더링과 동기화를 검증해요."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageStat

import lyrics_video as video


class LyricsTests(unittest.TestCase):
    def test_waiting_lyrics_are_dimmed_and_keep_upcoming_positions(self):
        from PIL import ImageDraw

        background = Image.new("RGB", (1200, 600), "black")
        cues = [dict(en=f"Line {letter}", ko=f"가사 {letter}") for letter in ("A", "B", "C")]
        cues[0] = dict(en="Previous line\nAnother long line", ko="이전 가사\n두 번째 줄")
        original = ImageDraw.ImageDraw.text
        for profile in ("k_pop", "eng_pop"):
            for radius in (0, 1):
                with self.subTest(profile=profile, radius=radius):
                    config = dict(video.settings(profile), context_radius=radius)
                    font = video.find_font(config, None)
                    calls = []

                    def track(drawer, position, text, **options):
                        calls.append((text, position, options["font"].size, options["fill"][-1]))
                        return original(drawer, position, text, **options)

                    with patch.object(ImageDraw.ImageDraw, "text", new=track):
                        video.lyric_frame(background, cues, 1, config, font, config["rect"])
                        active = {text: (position, size, alpha) for text, position, size, alpha in calls}
                        calls.clear()
                        video.lyric_frame(background, cues, 1, config, font, config["rect"], waiting=True)
                    self.assertEqual({text for text, _, _, _ in calls},
                                     {text for cue in cues[1:2 + radius] for text in cue.values()})
                    for text, position, size, alpha in calls:
                        self.assertEqual((position, size), active[text][:2])
                        self.assertEqual(alpha, round(255 * config["context_opacity"]))
                    self.assertEqual(active["Line B"][-1], 255)

    def test_early_vocal_end_does_not_interrupt_current_lyric(self):
        background = Image.new("RGB", (640, 360), "black")
        cues = [dict(start=10, end=12, en="First", ko="첫 가사"),
                dict(start=20, end=20.1, en="Second", ko="두 번째 가사"),
                dict(start=22.5, end=24, en="Third", ko="세 번째 가사")]
        for end in (10.01, 12, 18, 20):
            with self.subTest(end=end), tempfile.TemporaryDirectory() as directory:
                cues[0]["end"] = end
                config = video.settings("eng_pop")
                with patch.object(video, "lyric_frame", return_value=background) as render:
                    timeline = video.render_track_frames(background, cues, Decimal(30), config,
                                                         config["rect"], None, Path(directory))
                self.assertEqual(sum(length for _, length in timeline), Decimal(30))
                self.assertTrue(all(length > 0 and path.is_file() for path, length in timeline))
                actual = [(path.name, length) for path, length in timeline]
                expected = [("waiting_0.png", Decimal(10)), ("cue_0.png", Decimal(10)),
                            ("cue_1.png", Decimal("2.5")), ("cue_2.png", Decimal("7.5"))]
                self.assertEqual(actual, expected)
                waiting_indices = [call.args[2] for call in render.call_args_list if call.kwargs.get("waiting")]
                self.assertEqual(waiting_indices, [0])

    def test_waiting_handles_instrumentals_and_contiguous_cues(self):
        background = Image.new("RGB", (640, 360), "black")
        config = video.settings()
        for cues in ([], [dict(start=0, end=1, en="First", ko="첫 가사"),
                          dict(start=1, end=2, en="Second", ko="다음 가사")]):
            with self.subTest(cues=cues), tempfile.TemporaryDirectory() as directory:
                with patch.object(video, "lyric_frame", return_value=background) as render:
                    timeline = video.render_track_frames(background, cues, Decimal(3), config,
                                                         config["rect"], None, Path(directory))
                self.assertEqual(sum(length for _, length in timeline), Decimal(3))
                self.assertTrue(all(length > 0 for _, length in timeline))
                self.assertFalse(any(call.kwargs.get("waiting") for call in render.call_args_list))
                if not cues:
                    render.assert_not_called()
                    self.assertIsNone(ImageChops.difference(background, Image.open(timeline[0][0])).getbbox())

    def test_waiting_mp4_highlight_lasts_until_next_lyric(self):
        import imageio_ffmpeg

        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (640, 360), "#492000")
        cues = [dict(start=0.5, end=1, en="First lyric", ko="첫 가사"),
                dict(start=3, end=3.5, en="Following lyric", ko="다음 가사")]
        frames = {(index, waiting): video.lyric_frame(background, cues, index, config, font,
                                                      config["rect"], waiting=waiting)
                  for index in (0, 1) for waiting in (False, True)}
        fps = int(video.global_number("MAKE_K_POP_VIDEO_FPS"))
        samples = {round(seconds * fps): key for seconds, key in
                   [(0.2, (0, True)), (0.46, (0, True)), (0.54, (0, False)),
                    (0.96, (0, False)), (1.04, (0, False)), (2.96, (0, False)),
                    (3.04, (1, False)), (3.8, (1, False))]}
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            timeline = video.render_track_frames(background, cues, Decimal(4), config,
                                                 config["rect"], font, work)
            output = work / "waiting.mp4"
            video.encode_timeline(video.find_ffmpeg(), timeline,
                                  ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"],
                                  Decimal(4), config, work, output)
            decoded = imageio_ffmpeg.read_frames(str(output), pix_fmt="rgb24")
            next(decoded)
            checked = []
            for number, raw in enumerate(decoded):
                if number not in samples:
                    continue
                key = samples[number]
                actual = Image.frombytes("RGB", background.size, raw)
                def distance(expected):
                    return sum(ImageStat.Stat(ImageChops.difference(actual, expected)).mean)
                with self.subTest(frame=number):
                    self.assertLess(distance(frames[key]), distance(frames[(key[0], not key[1])]))
                checked.append(number)
            self.assertEqual(set(checked), set(samples))

    def test_long_middle_line_does_not_shrink_other_cues_or_languages(self):
        from PIL import ImageDraw

        background = Image.new("RGB", (1200, 600), "#facddd")
        original = ImageDraw.ImageDraw.text
        for profile in ("k_pop", "eng_pop"):
            config = video.settings(profile)
            font = video.find_font(config, None)
            cues = [dict(ko=f"가사 {letter}", en=f"Line {letter}") for letter in ("A", "B", "C")]

            def sizes_for(rows):
                sizes = {}
                def track(drawer, position, text, **options):
                    sizes[text] = options["font"].size
                    return original(drawer, position, text, **options)
                with patch.object(ImageDraw.ImageDraw, "text", new=track):
                    video.lyric_frame(background, rows, 1, config, font, config["rect"])
                return sizes

            normal = sizes_for(cues)
            for language in ("ko", "en"):
                if language in config.get("auto_wrap_languages", []):
                    continue  # 자동 줄바꿈 언어는 별도 가독성 테스트에서 검증해요.
                with self.subTest(profile=profile, long_language=language):
                    changed = [dict(cue) for cue in cues]
                    changed[1][language] = ("아주 긴 가사 " if language == "ko" else "A very long lyric ") * 20
                    actual = sizes_for(changed)
                    long_text = " ".join(changed[1][language].split())
                    self.assertLess(actual[long_text], normal[cues[1][language]])
                    for text, size in normal.items():
                        if text != cues[1][language]:
                            self.assertEqual(actual[text], size)

    def test_english_wrap_preserves_words_and_font_size(self):
        from PIL import ImageDraw

        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1920, 1080), "#492000")
        cue = dict(en="Where everybody knows your name (where everybody now knows your name)",
                   ko="모두가 그대 이름을 아는 곳, 이제 모두가 알아주는 곳")
        cues = [dict(en="Previous line", ko="이전 가사"), cue,
                dict(en="Following line", ko="다음 가사")]
        calls = []
        original = ImageDraw.ImageDraw.text

        def track(drawer, position, text, **options):
            calls.append((text, options["font"].size,
                          drawer.textbbox(position, text, font=options["font"], anchor=options["anchor"])))
            return original(drawer, position, text, **options)

        with patch.object(ImageDraw.ImageDraw, "text", new=track):
            video.lyric_frame(background, cues, 1, config, font, config["rect"])
        english = [(text, size) for text, size, _ in calls
                   if text not in {cue["ko"] for cue in cues}
                   and text not in {"Previous line", "Following line"}]
        self.assertGreater(len(english), 1)
        self.assertEqual(" ".join(text for text, _ in english), cue["en"])
        self.assertTrue(all(size == round(background.height * config["font_ratio"])
                            for _, size in english))
        self.assertIn("Previous line", [text for text, _, _ in calls])
        self.assertIn("Following line", [text for text, _, _ in calls])
        x, y, width, height = [value * dimension for value, dimension in
                              zip(config["rect"], (*background.size, *background.size))]
        for _, _, (left, top, right, bottom) in calls:
            self.assertGreaterEqual(left, x)
            self.assertLessEqual(right, x + width)
            self.assertGreaterEqual(top, y)
            self.assertLessEqual(bottom, y + height)

    def test_crowded_english_keeps_readable_size_and_all_current_words(self):
        from PIL import ImageDraw

        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1200, 600), "black")
        cue = dict(en="A very long lyric " * 20, ko="현재 가사")
        cues = [dict(en="Previous line", ko="이전 가사"), cue,
                dict(en="Following line", ko="다음 가사")]
        original_cues = [dict(row) for row in cues]
        calls = []
        original = ImageDraw.ImageDraw.text

        def track(drawer, position, text, **options):
            calls.append((text, options["font"].size))
            return original(drawer, position, text, **options)

        with patch.object(ImageDraw.ImageDraw, "text", new=track):
            video.lyric_frame(background, cues, 1, config, font, config["rect"])
        english = [(text, size) for text, size in calls
                   if text.startswith(("A", "very", "long", "lyric"))]
        self.assertEqual(" ".join(text for text, _ in english), " ".join(cue["en"].split()))
        floor = round(round(background.height * config["font_ratio"]) * config["auto_wrap_min_font_scale"])
        self.assertTrue(all(size >= floor for _, size in english))
        self.assertIn((cue["ko"], round(round(background.height * config["font_ratio"])
                                      * config["translation_font_scale"])), calls)
        self.assertNotIn("Previous line", [text for text, _ in calls])
        self.assertEqual(cues, original_cues)

    def test_english_too_large_to_read_reports_how_to_fix_it(self):
        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        with self.assertRaisesRegex(ValueError, "JSON.*--rect"):
            video.lyric_frame(Image.new("RGB", (1200, 600)),
                              [dict(en="A very long lyric " * 200, ko="가사")],
                              0, config, font, config["rect"])

    def test_english_wrap_keeps_fitting_parentheses_together_and_handles_long_words(self):
        from PIL import ImageFont

        config = video.settings("eng_pop")
        font = ImageFont.truetype(video.find_font(config, None), 28)
        phrase = "(where everybody now knows your name)"
        width = font.getlength(phrase)
        self.assertEqual(video.wrap_lyric_line("Where everybody knows your name " + phrase, font, width),
                         ["Where everybody knows your name", phrase])
        for text in ("Hello world", "Where everybody knows your name",
                     "(Hello), world! (Goodbye).", "W" * 70):
            lines = video.wrap_lyric_line(text, font, 180)
            self.assertEqual("".join("".join(lines).split()), "".join(text.split()))
            if " " in text:
                self.assertEqual(" ".join(lines), text)
            self.assertTrue(all(font.getlength(line) <= 180 for line in lines))

    def test_option_three_skips_existing_json_even_with_force(self):
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            path = mp3.with_suffix(".lyrics.json")
            original = b"user-edited JSON, do not touch"
            path.write_bytes(original)
            args = argparse.Namespace(output_option="3", force=True, dry_run=False)
            with patch.object(video, "find_ffmpeg") as ffmpeg, \
                    patch.object(video, "load_lyrics") as lyrics, \
                    patch.object(video, "render_video") as render:
                video.create_outputs(None, mp3, None, Path(directory) / "result", args, video.settings())
            ffmpeg.assert_not_called()
            lyrics.assert_not_called()
            render.assert_not_called()
            self.assertEqual(path.read_bytes(), original)

    def test_option_three_builds_json_without_image_font_or_result_folder(self):
        for profile, option in [("k_pop", ["3"]), ("eng_pop", ["--option", "3"])]:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                mp3 = folder / "song.MP3"
                mp3.write_bytes(b"audio")
                config = dict(video.settings(profile), output_folder=str(folder / "result"))
                def build(path, source, duration, args, selected_config):
                    video.save_json(path, dict(cues=[dict(start=0, end=1, ko="가사", en="Lyrics")]))
                with patch.object(sys, "argv", ["script", *option, "--folder", str(folder)]), \
                        patch.object(video, "settings", return_value=config), \
                        patch.object(video, "find_ffmpeg", return_value="ffmpeg"), \
                        patch.object(video, "decode_wav", return_value=Decimal(1)), \
                        patch.object(video, "load_lyrics", side_effect=build) as lyrics, \
                        patch.object(video, "find_font") as font, \
                        patch.object(video, "render_video") as render:
                    self.assertEqual(video.main(profile), 0)
                self.assertTrue(mp3.with_suffix(".lyrics.json").exists())
                self.assertFalse((folder / "result").exists())
                self.assertFalse(list(folder.glob("*.mp4")))
                font.assert_not_called()
                render.assert_not_called()
                lyrics.assert_called_once()

    def test_translation_model_missing_tokenizer_downloads_before_loading(self):
        tokenizer = object()
        model = Mock()
        transformers = SimpleNamespace(
            MarianTokenizer=SimpleNamespace(from_pretrained=Mock(return_value=tokenizer)),
            MarianMTModel=SimpleNamespace(from_pretrained=Mock(return_value=model)))
        def download(**options):
            if options["local_files_only"]:
                raise FileNotFoundError("no tokenizer cache")
            return "downloaded"
        video.local_translator.cache_clear()
        with patch.dict(sys.modules, {"transformers": transformers}), \
                patch("huggingface_hub.hf_hub_download", side_effect=download) as files:
            self.assertEqual(video.local_translator("test-en-ko-model"), (tokenizer, model))
        self.assertTrue(files.call_args_list[0].kwargs["local_files_only"])
        self.assertTrue(all(not call.kwargs["local_files_only"] for call in files.call_args_list[1:]))
        transformers.MarianTokenizer.from_pretrained.assert_called_once_with("test-en-ko-model", local_files_only=False)
        model.eval.assert_called_once()
        video.local_translator.cache_clear()

    def test_eng_pop_recognizes_english_and_translates_into_korean(self):
        config = video.settings("eng_pop")
        word = SimpleNamespace(start=0.1, end=0.8, word="Hello world")
        model = SimpleNamespace(feature_extractor=SimpleNamespace(sampling_rate=16000),
                                transcribe=Mock(return_value=(iter([SimpleNamespace(words=[word])]), None)))
        args = argparse.Namespace(model="test", device="cpu", compute_type="int8", offline=False)
        with patch.object(video, "speech_model", return_value=model), \
                patch.object(video, "decode_for_whisper", return_value=object()):
            cues = video.transcribe(Path("song.mp3"), config, args)
        self.assertEqual(model.transcribe.call_args.kwargs["language"], "en")
        self.assertEqual(cues, [dict(start=0.1, end=0.8, ko="", en="Hello world")])
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"audio")
            path = mp3.with_suffix(".lyrics.json")
            with patch.object(video, "transcribe", return_value=cues), \
                    patch.object(video.importlib.util, "find_spec", return_value=True), \
                    patch.object(video, "translate_text", return_value="안녕하세요") as translation:
                result = video.load_lyrics(path, mp3, 1, args, config)
            translation.assert_called_once_with("Hello world", config)
            self.assertEqual(result[0]["en"], "Hello world")
            self.assertEqual(result[0]["ko"], "안녕하세요")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["source_language"], "en")

    def test_foreign_source_uses_complete_bilingual_cues_without_rewriting(self):
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"audio")
            path = mp3.with_suffix(".lyrics.json")
            data = dict(source_language="es", review_required=True,
                        source_sha256=video.hashlib.sha256(mp3.read_bytes()).hexdigest(),
                        cues=[dict(start=0.1, end=0.8, source_text="Hola", en="Hello", ko="안녕하세요")])
            video.save_json(path, data)
            original = path.read_bytes()
            for profile in ("eng_pop", "k_pop"):
                for offline in (True, False):
                    with self.subTest(profile=profile, offline=offline), \
                            patch.object(video, "transcribe") as recognition, \
                            patch.object(video, "translate_text") as translation:
                        cues = video.load_lyrics(path, mp3, 1, argparse.Namespace(offline=offline),
                                                 video.settings(profile))
                        self.assertEqual(cues, data["cues"])
                        self.assertEqual(path.read_bytes(), original)
                        recognition.assert_not_called()
                        translation.assert_not_called()
            data["source_sha256"] = "different audio"
            video.save_json(path, data)
            with self.assertRaisesRegex(ValueError, "음원이 바뀌었어요"):
                video.load_lyrics(path, mp3, 1, argparse.Namespace(offline=True), video.settings("eng_pop"))

    def test_foreign_source_rejects_missing_translations_and_invalid_times(self):
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"audio")
            path = mp3.with_suffix(".lyrics.json")
            cue = dict(start=0.1, end=0.8, source_text="Hola", en="Hello", ko="안녕하세요")
            for change in (dict(en=""), dict(ko=""), dict(ko=None), dict(end=2), dict(start=float("nan"))):
                video.save_json(path, dict(source_language="es", cues=[dict(cue, **change)]))
                for offline in (True, False):
                    with self.subTest(change=change, offline=offline), \
                            patch.object(video, "translate_text") as translation:
                        with self.assertRaises(ValueError):
                            video.load_lyrics(path, mp3, 1, argparse.Namespace(offline=offline),
                                              video.settings("eng_pop"))
                        translation.assert_not_called()

    def test_eng_pop_places_smaller_korean_below_english(self):
        from PIL import ImageDraw

        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1200, 600), "#facddd")
        calls = []
        original = ImageDraw.ImageDraw.text
        def track(drawer, position, text, **kwargs):
            calls.append((position, text, kwargs["font"].size))
            return original(drawer, position, text, **kwargs)
        with patch.object(ImageDraw.ImageDraw, "text", new=track):
            video.lyric_frame(background, [dict(en="Hello world", ko="안녕하세요")], 0,
                              config, font, config["rect"])
        source, translation = calls
        self.assertEqual([source[1], translation[1]], ["Hello world", "안녕하세요"])
        self.assertGreater(source[2], translation[2])
        self.assertLess(source[0][1], translation[0][1])
        self.assertEqual(config["input_folder"], "eng_pop")
        self.assertEqual(config["output_folder"], "result/eng_pop")

    def test_eng_pop_renders_japanese_in_single_and_merged_videos(self):
        import lyrics_merge
        from PIL import ImageDraw

        config = video.settings("eng_pop")
        font = video.find_font(config, None)
        try:
            japanese_font = video.find_font(video.settings("ja_pop"), None, source=True)
        except ValueError:
            self.skipTest("일본어 글꼴이 설치되어 있지 않아요.")
        ffmpeg = video.find_ffmpeg()
        args = argparse.Namespace(offline=True, prepare_only=False, font=None, rect=config["rect"])
        cue = dict(start=0, end=1, ja="春が来た", ko="봄이 왔어요")
        original_text = ImageDraw.ImageDraw.text
        calls = []

        def record_text(draw, position, text, **kwargs):
            if draw.im.mode == "RGBA":
                calls.append((position[1], text, kwargs["font"].path))
            return original_text(draw, position, text, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            mp3 = folder / "song.mp3"
            image = mp3.with_suffix(".png")
            Image.new("RGB", (640, 360), "black").save(image)
            subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", str(mp3)], check=True)
            path = mp3.with_suffix(".lyrics.json")
            video.save_json(path, dict(source_language="ja", display_languages=["ko", "ja"], cues=[cue]))
            original = path.read_bytes()
            single = folder / "single.mp4"
            merged = folder / "merged.mp4"
            with patch.object(ImageDraw.ImageDraw, "text", new=record_text):
                video.render_video(ffmpeg, mp3, image, single, args, config, args.rect, font)
                lyrics_merge.merge_folder(ffmpeg, [(mp3, image)], merged, args, config, (), sample_rate=44100, count=1)
            self.assertTrue(single.is_file())
            self.assertTrue(merged.is_file())
            self.assertEqual(path.read_bytes(), original)
            expected = [(cue["ja"], japanese_font), (cue["ko"], font)]
            self.assertEqual([(text, face) for _, text, face in calls], expected * 2)
            self.assertLess(calls[0][0], calls[1][0])
            self.assertLess(calls[2][0], calls[3][0])

    def test_japanese_missing_ja_falls_back_to_english_or_raises(self):
        cues = [
            dict(start=0, end=1, ko="(Pinball)", en="(Pinball)"),
            dict(start=1, end=2, ko="봄이 왔어요", en="Spring has come", ja="春が来た"),
            dict(start=2, end=3, ko="오 와우", en="Oh, wow", ja="   "),
            dict(start=3, end=4, ko="좋아", eng="Nice", ja=""),
        ]
        validated = video.validate_cues(cues, 5, ("ja",))
        self.assertEqual([cue["ja"] for cue in validated], ["(Pinball)", "春が来た", "Oh, wow", "Nice"])

        for missing in (dict(start=1, end=2, ko="빈 가사"),
                        dict(start=1, end=2, ko="빈 가사", en=""),
                        dict(start=1, end=2, ko="빈 가사", en="   ", ja="")):
            with self.subTest(missing=missing):
                first = dict(start=0, end=1, ko="(Pinball)", en="(Pinball)")
                with self.assertRaisesRegex(ValueError, "2번째 가사의 ja나 en 문장을 채워 주세요"):
                    video.validate_cues([first, missing], 5, ("ja",))
                self.assertNotIn("ja", first)

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            mp3 = folder / "song.mp3"
            mp3.write_bytes(b"audio")
            path = mp3.with_suffix(".lyrics.json")
            data = dict(source_language="ja", cues=[
                dict(start=0, end=1, ko="(Pinball)", en="(Pinball)"),
                dict(start=1, end=2, ko="봄이 왔어요", en="Spring has come", ja="春が来た"),
            ])
            video.save_json(path, data)
            original = path.read_bytes()
            config = video.track_lyrics_config(video.settings("eng_pop"), data)
            loaded = video.load_lyrics(path, mp3, 3, argparse.Namespace(offline=True), config)
            self.assertEqual([cue["ja"] for cue in loaded], ["(Pinball)", "春が来た"])
            self.assertEqual(path.read_bytes(), original)

    def test_eng_pop_mp4_sync_and_silent_repeat(self):
        config = video.settings("eng_pop")
        with patch.object(video, "settings", return_value=config):
            self.test_mp4_cue_changes_gaps_repeat_boundary_and_audio()

    def test_long_korean_and_english_shrink_without_wrapping(self):
        from PIL import ImageDraw

        config = video.settings()
        font = video.find_font(config, None)
        background = Image.new("RGB", (1200, 600), "#facddd")
        cue = dict(ko="가나다라마바사아자차카타파하" * 5,
                   en="A very long English lyric without a line break " * 4)
        calls = []
        original = ImageDraw.ImageDraw.text

        def track(drawer, position, text, **kwargs):
            calls.append((text, kwargs))
            return original(drawer, position, text, **kwargs)

        with patch.object(ImageDraw.ImageDraw, "text", new=track):
            video.lyric_frame(background, [cue] * 3, 1, config, font, config["rect"])
        expected = {" ".join(cue[key].split()) for key in ("ko", "en")}
        self.assertEqual(len(calls), 6)  # 3묶음 × 2언어
        self.assertEqual({text for text, _ in calls}, expected)
        for text, options in calls:
            self.assertNotIn("\n", text)
            self.assertLessEqual(options["font"].getlength(text), background.width * config["rect"][2])
            self.assertLess(options["font"].size, round(background.height * config["font_ratio"]))

    def test_one_wrapped_language_uses_spare_space_without_shrinking_fonts(self):
        from PIL import ImageDraw

        for profile in ("k_pop", "eng_pop"):
            with self.subTest(profile=profile):
                config = video.settings(profile)
                font = video.find_font(config, None)
                background = Image.new("RGB", (1200, 600), "#facddd")
                cues = [dict(ko=f"가사 {letter}", en=f"Line {letter}") for letter in ("A", "B", "C")]
                original = ImageDraw.ImageDraw.text

                def inspect(rows):
                    sizes, boxes = {}, []
                    def track(drawer, position, text, **options):
                        sizes[text] = options["font"].size
                        boxes.append(drawer.textbbox(position, text, font=options["font"],
                                                     anchor=options["anchor"]))
                        return original(drawer, position, text, **options)
                    with patch.object(ImageDraw.ImageDraw, "text", new=track):
                        video.lyric_frame(background, rows, 1, config, font, config["rect"])
                    return sizes, boxes

                baseline, _ = inspect(cues)
                for language, extra in (("ko", "두 번째 줄"), ("en", "Second line")):
                    changed = [dict(cue) for cue in cues]
                    changed[1][language] += "\n" + extra
                    actual, boxes = inspect(changed)
                    for line, size in baseline.items():
                        self.assertEqual(actual[line], size)
                    self.assertEqual(actual[extra], baseline[cues[1][language]])
                    x, y, width, height = [value * dimension for value, dimension in
                                          zip(config["rect"], (1200, 600, 1200, 600))]
                    for left, top, right, bottom in boxes:
                        self.assertGreaterEqual(left, x)
                        self.assertLessEqual(right, x + width)
                        self.assertGreaterEqual(top, y)
                        self.assertLessEqual(bottom, y + height)
                    self.assertLessEqual(max(box[3] for box in boxes[:2]), min(box[1] for box in boxes[2:5]))
                    self.assertLessEqual(max(box[3] for box in boxes[2:5]), min(box[1] for box in boxes[5:]))

    def test_explicit_line_breaks_preserve_both_languages_and_fit_each_slot(self):
        from PIL import ImageDraw

        for profile in ("k_pop", "eng_pop"):
            with self.subTest(profile=profile):
                config = video.settings(profile)
                font = video.find_font(config, None)
                background = Image.new("RGB", (1200, 600), "#facddd")
                cue = dict(ko="이 수를 사랑해\n너도 그렇지 않니",
                           en="I love this number.\nDon't you feel the same?")
                calls = []
                original = ImageDraw.ImageDraw.text

                def track(drawer, position, text, **options):
                    bounds = drawer.textbbox(position, text, font=options["font"],
                                             anchor=options["anchor"])
                    calls.append((text, bounds))
                    return original(drawer, position, text, **options)

                with patch.object(ImageDraw.ImageDraw, "text", new=track):
                    video.lyric_frame(background, [cue] * 3, 1, config, font, config["rect"])
                languages = (config["source_language"], config["target_language"])
                expected = [line for language in languages for line in cue[language].splitlines()]
                self.assertEqual([text for text, _ in calls], expected * 3)
                x, y, width, height = [value * dimension for value, dimension in
                                      zip(config["rect"], (1200, 600, 1200, 600))]
                slot_height = height / 3
                for slot in range(3):
                    for _, (left, top, right, bottom) in calls[slot * len(expected):(slot + 1) * len(expected)]:
                        self.assertGreaterEqual(left, x)
                        self.assertLessEqual(right, x + width)
                        self.assertGreaterEqual(top, y + slot * slot_height)
                        self.assertLessEqual(bottom, y + (slot + 1) * slot_height)

    def test_lyric_window_first_middle_and_last(self):
        cues = [dict(ko=str(index), en=str(index)) for index in range(4)]
        self.assertEqual([cue["ko"] for _, cue in video.lyric_window(cues, 0, 1)], ["0", "1"])
        self.assertEqual([cue["ko"] for _, cue in video.lyric_window(cues, 1, 1)], ["0", "1", "2"])
        self.assertEqual([cue["ko"] for _, cue in video.lyric_window(cues, 2, 1)], ["1", "2", "3"])
        self.assertEqual([cue["ko"] for _, cue in video.lyric_window(cues, 3, 1)], ["2", "3"])

    def test_lyric_text_is_white_without_an_outline_on_light_and_dark_backgrounds(self):
        from PIL import ImageDraw

        background = Image.new("RGB", (1200, 600), "white")
        draw = ImageDraw.Draw(background)
        draw.rectangle((600, 300, 1199, 599), fill="black")
        cue = dict(ko="가사", en="Lyrics")
        for profile in ("k_pop", "eng_pop"):
            with self.subTest(profile=profile):
                config = video.settings(profile)
                font = video.find_font(config, None)
                original = ImageDraw.ImageDraw.text
                with patch.object(ImageDraw.ImageDraw, "text", autospec=True, side_effect=original) as text:
                    video.lyric_frame(background, [cue], 0, config, font, config["rect"])
                self.assertEqual(text.call_count, 2)
                for call in text.call_args_list:
                    self.assertEqual(call.kwargs["fill"], (255, 255, 255, 255))
                    self.assertEqual(call.kwargs.get("stroke_width", 0), 0)

    def test_lyric_panel_and_current_highlight_follow_the_photo(self):
        from PIL import ImageDraw

        config = video.settings()
        font = video.find_font(config, None)
        cues = [dict(ko="가사", en="Lyrics") for _ in range(3)]
        rect = config["rect"]
        x, y, width, height = [round(value * dimension) for value, dimension in zip(rect, (1200, 600, 1200, 600))]
        padding = round(600 * config["panel_padding_ratio"])
        panel_left, panel_right = x - padding, x + width + padding
        previous = (x + 4, y + height // 6)
        current = (x + 4, y + height // 2)
        following = (x + width - 1, y + height * 5 // 6)
        for accent, channel in (("#65a834", 1), ("#ce6740", 0)):
            with self.subTest(accent=accent):
                background = Image.new("RGB", (1200, 600), "#dddddd")
                ImageDraw.Draw(background).rectangle((x + width // 4, y, x + width // 2, y + height), fill=accent)
                frame = video.lyric_frame(background, cues, 1, config, font, rect)
                waiting = video.lyric_frame(background, cues, 1, config, font, rect, waiting=True)
                no_panel = video.lyric_frame(background, cues, 1, dict(config, panel_opacity=0), font, rect)
                panel_pixel = frame.getpixel(previous)
                self.assertEqual(ImageChops.difference(background, waiting).getbbox(),
                                 (panel_left, y - padding, panel_right, y + height + padding))
                for outside in ((panel_left - 1, current[1]), (panel_right, current[1])):
                    self.assertEqual(frame.getpixel(outside), background.getpixel(outside))
                self.assertGreater(panel_pixel[0], 0)
                self.assertLess(panel_pixel[0], background.getpixel(previous)[0])
                self.assertEqual(frame.getpixel(following), panel_pixel)
                self.assertEqual(waiting.getpixel(current), panel_pixel)
                band_pixel = frame.getpixel(current)
                self.assertEqual(band_pixel, no_panel.getpixel(current))
                self.assertGreater(band_pixel[channel], panel_pixel[channel])
                self.assertGreater(band_pixel[channel], min(band_pixel))
                self.assertEqual(band_pixel[channel], max(band_pixel))
                self.assertEqual(frame.getpixel((panel_left, current[1])), band_pixel)
                self.assertEqual(frame.getpixel((panel_right - 1, current[1])), band_pixel)

        edge_rect = (0, 0, rect[2], 1)
        edge_frame = video.lyric_frame(background, cues, 1, config, font, edge_rect, waiting=True)
        self.assertEqual(ImageChops.difference(background, edge_frame).getbbox(), (0, 0, width + padding, 600))

    def test_context_opacity_and_empty_first_slot(self):
        config = dict(video.settings(), highlight_opacity=0)
        font = video.find_font(config, None)
        background = Image.new("RGB", (1200, 600), "black")
        cues = [dict(ko="가나다", en="ABC") for _ in range(3)]
        frame = video.lyric_frame(background, cues, 1, config, font, config["rect"])
        diff = ImageChops.difference(background, frame)
        x, y, width, height = [round(value * dimension) for value, dimension in
                                zip(config["rect"], (1200, 600, 1200, 600))]
        slot = height // 3
        strengths = [sum(ImageStat.Stat(diff.crop((x, y + row * slot, x + width, y + (row + 1) * slot))).mean)
                     for row in range(3)]
        self.assertGreater(strengths[1], 0)
        self.assertAlmostEqual(strengths[0] / strengths[1], config["context_opacity"], delta=0.03)
        self.assertAlmostEqual(strengths[2] / strengths[1], config["context_opacity"], delta=0.03)
        first = video.lyric_frame(background, cues, 0, config, font, config["rect"])
        self.assertIsNone(ImageChops.difference(background, first).crop((x, y, x + width, y + slot)).getbbox())

    def test_cached_model_is_loaded_without_network(self):
        model = object()
        loader = Mock(return_value=model)
        self.assertIs(video.load_model_with_cache(loader, "테스트 모델"), model)
        loader.assert_called_once_with(local_files_only=True)

    def test_model_downloads_only_when_cache_is_missing(self):
        model = object()
        loader = Mock(side_effect=[FileNotFoundError("not cached"), model])
        self.assertIs(video.load_model_with_cache(loader, "테스트 모델"), model)
        self.assertEqual([call.kwargs for call in loader.call_args_list],
                         [{"local_files_only": True}, {"local_files_only": False}])

    def test_output_modes_and_existing_single_reuse(self):
        for mode, existing_single, has_json, expected in [
            (None, False, False, {"song.mp4", "song_1hour.mp4"}),
            ("1", False, False, {"song.mp4"}),
            ("2", False, False, {"song_1hour.mp4"}),
            (None, True, True, {"song.mp4", "song_1hour.mp4"}),
            ("2", True, False, {"song.mp4", "song_1hour.mp4"}),
        ]:
            with self.subTest(mode=mode, existing_single=existing_single, has_json=has_json), \
                    tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                result = root / "result"
                result.mkdir()
                if existing_single:
                    (result / "song.mp4").write_bytes(b"existing")
                if has_json:
                    video.save_json(root / "song.lyrics.json", {"cues": []})
                args = argparse.Namespace(output_option=mode, force=False, prepare_only=False, dry_run=False, rect=())

                def render(ffmpeg, mp3, image, output, *positional, **kwargs):
                    output.write_bytes(b"single")

                def repeat(ffmpeg, source, output, duration, config=None):
                    self.assertTrue(source.is_file())
                    output.write_bytes(b"hour")

                with patch.object(video, "render_video", side_effect=render) as renderer, \
                        patch.object(video, "repeat_video", side_effect=repeat) as repeater:
                    video.create_outputs("ffmpeg", root / "song.mp3", root / "song.png", result,
                                         args, video.settings())
                self.assertEqual({p.name for p in result.glob("*.mp4")}, expected)
                self.assertEqual(renderer.call_count, 0 if existing_single and has_json else 1)
                if existing_single:
                    self.assertEqual((result / "song.mp4").read_bytes(), b"existing")
                self.assertEqual(repeater.call_count, 0 if mode == "1" else 1)

    def test_google_failure_reports_rate_limit_and_actual_error(self):
        config = dict(video.settings(), translation_backend="google")
        for stderr, expected in [("deep_translator.exceptions.TooManyRequests: blocked", "429"),
                                 ("Traceback\nrequests.exceptions.ConnectionError: connection failed", "connection failed")]:
            with self.subTest(stderr=stderr), \
                    patch.object(video.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", stderr)):
                with self.assertRaisesRegex(RuntimeError, expected):
                    video.translate_text("테스트", config)

    def test_google_timeout_reports_local_translation_option(self):
        config = dict(video.settings(), translation_backend="google")
        with patch.object(video.subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 30)):
            with self.assertRaisesRegex(RuntimeError, "--translation-backend local"):
                video.translate_text("테스트", config)

    def test_transcription_decodes_mp3_to_pcm_without_pyav(self):
        import numpy as np

        ffmpeg = video.find_ffmpeg()
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "한글 파일 이름.mp3"
            # 스테레오·44.1kHz 입력을 모델 요구 형식(모노·16kHz)으로 바꿔요.
            subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=1", "-ac", "2", "-ar", "44100", str(mp3)], check=True)
            word = SimpleNamespace(start=0.1, end=0.5, word="테스트")
            segment = SimpleNamespace(words=[word])
            model = SimpleNamespace(feature_extractor=SimpleNamespace(sampling_rate=16000),
                                    transcribe=Mock(return_value=(iter([segment]), None)))
            whisper = SimpleNamespace(WhisperModel=Mock(return_value=model))
            args = argparse.Namespace(model="test", device="cpu", compute_type="int8")
            video.speech_model.cache_clear()
            with patch.dict(sys.modules, {"faster_whisper": whisper}), \
                    patch("av.open", side_effect=TypeError("open() got an unexpected keyword argument 'metadata_errors'")) as av_open:
                cues = video.transcribe(mp3, video.settings(), args)
                av_open.assert_not_called()
            video.speech_model.cache_clear()
            audio = model.transcribe.call_args.args[0]
            self.assertIsInstance(audio, np.ndarray)
            self.assertEqual(audio.dtype, np.float32)
            self.assertEqual(audio.shape, (16000,))
            self.assertGreater(float(np.max(np.abs(audio))), 0)
            self.assertTrue(np.isfinite(audio).all())
            self.assertEqual(cues, [dict(start=0.1, end=0.5, ko="테스트", en="")])

    def test_decode_reports_invalid_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            invalid = Path(directory) / "invalid.mp3"
            invalid.write_bytes(b"not audio")
            with self.assertRaisesRegex(RuntimeError, "음원을 읽지 못했어요"):
                video.decode_for_whisper(invalid, 16000)

    def test_validation_rejects_overlap_and_invalid_times(self):
        for start, end in [(float("nan"), 1), (0, float("inf")), (True, 1), (-1, 1), (1, 1), (1, 4)]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                video.validate_cues([dict(start=start, end=end, ko="가사", en="Lyrics")], 3)
        with self.assertRaises(ValueError):
            video.validate_cues([dict(start=0, end=2, ko="가사", en="Lyrics"),
                                 dict(start=1, end=3, ko="가사", en="Lyrics")], 3)

    def test_rect_rejects_outside_image_and_non_numbers(self):
        for text in ["0,0,2,1", "0,0,0,1", "nan,0,1,1", "x,y,w,h", "0,1"]:
            with self.subTest(text=text), self.assertRaises(argparse.ArgumentTypeError):
                video.parse_rect(text)

    def test_offline_requires_complete_translation_and_checks_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "song.lyrics.json"
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"test audio")
            args = argparse.Namespace(offline=True)
            data = dict(cues=[dict(start=0, end=1, ko="가사", en="")])
            video.save_json(path, data)
            with self.assertRaisesRegex(ValueError, "영어"):
                video.load_lyrics(path, mp3, 3, args, video.settings())
            data["cues"][0]["en"] = "Lyrics"
            video.save_json(path, data)
            self.assertEqual(video.load_lyrics(path, mp3, 3, args, video.settings()), data["cues"])
            data["source_sha256"] = "different audio"
            video.save_json(path, data)
            with self.assertRaisesRegex(ValueError, "음원이 바뀌었어요"):
                video.load_lyrics(path, mp3, 3, args, video.settings())

    def test_individual_videos_match_merge_loudness_for_both_profiles(self):
        import lyrics_merge

        self.assertIs(lyrics_merge.normalize_track, video.normalize_track)
        ffmpeg = video.find_ffmpeg()
        target = float(video.global_number("MAKE_POP_MERGE_TARGET_LOUDNESS_LUFS"))

        def loudness(path):
            result = subprocess.run(
                [ffmpeg, "-nostdin", "-hide_banner", "-i", str(path), "-vn",
                 "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                capture_output=True, encoding="utf-8", errors="replace", check=True,
            )
            return float(json.JSONDecoder().raw_decode(result.stderr[result.stderr.rfind("{"):])[0]["input_i"])

        originals, outputs = [], []
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            image = folder / "background.png"
            Image.new("RGB", (320, 180), "black").save(image)
            for profile, gain in (("k_pop", "0.1"), ("eng_pop", "4")):
                with self.subTest(profile=profile):
                    mp3 = folder / f"{profile}.mp3"
                    output = folder / f"{profile}.mp4"
                    subprocess.run(
                        [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
                         "sine=frequency=440:duration=3", "-af", f"volume={gain}", str(mp3)],
                        check=True,
                    )
                    video.save_json(mp3.with_suffix(".lyrics.json"), dict(cues=[]))
                    config = video.settings(profile)
                    args = argparse.Namespace(offline=True, prepare_only=False)
                    video.render_video(ffmpeg, mp3, image, output, args, config, config["rect"], None)
                    originals.append(loudness(mp3))
                    outputs.append(loudness(output))
                    self.assertAlmostEqual(outputs[-1], target, delta=0.5)
                    self.assertAlmostEqual(float(video.audio_duration_seconds(ffmpeg, output)), 3, delta=0.1)
            self.assertGreater(abs(originals[0] - originals[1]), 20)
            self.assertAlmostEqual(outputs[0], outputs[1], delta=0.5)

    def test_mp4_cue_changes_gaps_repeat_boundary_and_audio(self):
        ffmpeg = video.find_ffmpeg()
        config = video.settings()
        font = video.find_font(config, None)
        with tempfile.TemporaryDirectory(prefix="lyrics_test_") as directory:
            folder = Path(directory)
            mp3 = folder / "테스트 곡.mp3"
            image = folder / "테스트 곡.PNG"
            output = folder / "테스트 곡.mp4"
            single = folder / "한 곡.mp4"
            Image.new("RGB", (640, 360), "#facddd").save(image)
            subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=3", str(mp3)], check=True)
            cues = [dict(start=0.5, end=1, ko="오늘도 함께 걸어요", en="Let's walk together"),
                    dict(start=1.5, end=2.2, ko="햇살을 따라가요", en="Follow the sunlight")]
            video.save_json(mp3.with_suffix(".lyrics.json"), dict(cues=cues))
            args = argparse.Namespace(offline=True, single_pass=False, prepare_only=False)
            video.render_video(ffmpeg, mp3, image, single, args, config, config["rect"], font)
            # 3초 곡 + 3초 무음 + 3초 곡으로 6초 기준을 초과해요.
            video.repeat_video(ffmpeg, single, output, 6)
            self.assertTrue(output.exists())
            self.assertFalse(output.with_suffix(".partial.mp4").exists())
            self.assertFalse(list(folder.glob("*.preview.png")))
            self.assertAlmostEqual(float(video.audio_duration_seconds(ffmpeg, output)), 9, delta=0.15)
            info = subprocess.run([ffmpeg, "-i", str(output)], capture_output=True, text=True, errors="replace")
            self.assertIn("Audio: aac", info.stderr)
            self.assertIn("Video: h264", info.stderr)
            import imageio_ffmpeg
            decoded = imageio_ffmpeg.read_frames(str(output), pix_fmt="rgb24")
            next(decoded)
            self.assertLessEqual(abs(sum(1 for _ in decoded) - 270), 3)

            def frame_at(seconds):
                raw = subprocess.run([ffmpeg, "-v", "error", "-ss", str(seconds), "-i", str(output),
                                      "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                     capture_output=True, check=True).stdout
                return Image.frombytes("RGB", (640, 360), raw)

            panel_left = round(640 * config["rect"][0]) - round(360 * config["panel_padding_ratio"])
            waiting = frame_at(0.2)
            for seconds, visible in [(0.46, False), (0.54, True), (1.04, True),
                                     (0.7, True), (1.2, True), (1.7, True), (2.5, True),
                                     (3.2, True), (3.7, True), (4.2, True), (4.7, True), (5.5, True),
                                     (6.2, False), (6.7, True), (7.2, True), (7.7, True), (8.8, True)]:
                with self.subTest(seconds=seconds):
                    frame = frame_at(seconds)
                    difference = ImageChops.difference(waiting, frame)
                    right = sum(ImageStat.Stat(difference.crop((panel_left, 0, 640, 360))).mean)
                    left = sum(ImageStat.Stat(difference.crop((0, 0, panel_left - 2, 360))).mean)
                    self.assertLess(left, 1)
                    if visible:
                        self.assertGreater(right, 1)
                    else:
                        self.assertLess(right, 1)

            def text_difference(first, second):
                difference = ImageChops.difference(frame_at(first), frame_at(second)).crop((panel_left, 0, 640, 360))
                return sum(ImageStat.Stat(difference).mean)

            # 첫 가사는 1초에 끝나지만 다음 발화가 시작되는 1.5초까지 유지돼요.
            self.assertLess(text_difference(0.7, 1.2), 1)
            self.assertLess(text_difference(0.7, 1.46), 1)
            self.assertGreater(text_difference(0.7, 1.54), 1)
            self.assertLess(text_difference(1.7, 2.8), 1)

            import numpy as np
            audio = video.decode_for_whisper(output, 16000)
            # 무음 양끝의 AAC 경계 오차를 피해서 무음 내부와 양쪽 곡의 소리를 확인해요.
            self.assertLess(float(np.max(np.abs(audio[int(3.15 * 16000):int(5.85 * 16000)]))), 0.001)
            for start, end in [(0.2, 2.8), (6.2, 8.8)]:
                self.assertGreater(float(np.max(np.abs(audio[int(start * 16000):int(end * 16000)]))), 0.01)

    def test_translation_failure_saves_progress_and_resumes(self):
        config = video.settings()
        args = argparse.Namespace(offline=False, model="test")
        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"test audio")
            path = mp3.with_suffix(".lyrics.json")
            cues = [dict(start=0, end=1, ko="첫 문장", en=""),
                    dict(start=2, end=3, ko="둘째 문장", en="")]
            with patch.object(video, "transcribe", return_value=cues) as recognition, \
                    patch.object(video.importlib.util, "find_spec", return_value=True), \
                    patch.object(video, "translate_text", side_effect=["First line", RuntimeError("network")]):
                with self.assertRaisesRegex(RuntimeError, "2번째 번역"):
                    video.load_lyrics(path, mp3, 4, args, config)
                recognition.assert_called_once()
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["cues"][0]["en"], "First line")
            self.assertEqual(saved["cues"][1]["en"], "")
            with patch.object(video, "transcribe") as recognition, \
                    patch.object(video.importlib.util, "find_spec", return_value=True), \
                    patch.object(video, "translate_text", return_value="Second line") as translation:
                result = video.load_lyrics(path, mp3, 4, args, config)
                recognition.assert_not_called()
                translation.assert_called_once_with("둘째 문장", config)
            self.assertEqual([cue["en"] for cue in result], ["First line", "Second line"])

    def test_k_pop_renders_ko_rom_en_order_and_deduplicates_identical_ko_en(self):
        from PIL import ImageDraw

        config = video.settings("k_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1920, 1080), "#2b3a4a")
        cues = [
            dict(ko="You know you're in trouble", rom="You know you're in trouble",
                 en="You know you're in trouble"),
            dict(ko="눈을 뜬 순간 피어나", rom="Nuneul tteun sungan pieona",
                 en="Blooming the moment I open my eyes"),
            dict(ko="햇살을 따라가요", en="Follow the sunlight"),
            dict(ko="Yeah, we go up", en="  Yeah,   we go up "),
            dict(ko="오늘도 함께 걸어요", rom="   ", en="Let's walk together today"),
        ]
        original = ImageDraw.ImageDraw.text

        def render_calls(index, *, waiting=False):
            calls = []

            def track(drawer, position, text, **options):
                calls.append((
                    text,
                    position,
                    options["font"].size,
                    drawer.textbbox(position, text, font=options["font"], anchor=options["anchor"]),
                ))
                return original(drawer, position, text, **options)

            with patch.object(ImageDraw.ImageDraw, "text", new=track):
                video.lyric_frame(background, cues, index, config, font, config["rect"], waiting=waiting)
            return calls

        calls = render_calls(1)
        texts = [text for text, _, _, _ in calls]
        self.assertEqual(texts, [
            "You know you're in trouble",
            "눈을 뜬 순간 피어나",
            "Nuneul tteun sungan pieona",
            "Blooming the moment I open my eyes",
            "햇살을 따라가요",
            "Follow the sunlight",
        ])
        ys = [position[1] for _, position, _, _ in calls]
        self.assertEqual(ys, sorted(ys))
        ko_size, rom_size, en_size = calls[1][2], calls[2][2], calls[3][2]
        self.assertGreater(ko_size, en_size)
        self.assertGreater(ko_size, rom_size)
        self.assertEqual(calls[1][2], calls[4][2])
        x, y, width, height = [value * dimension for value, dimension in
                               zip(config["rect"], (*background.size, *background.size))]
        for _, _, _, (left, top, right, bottom) in calls:
            self.assertGreaterEqual(left, x)
            self.assertLessEqual(right, x + width)
            self.assertGreaterEqual(top, y)
            self.assertLessEqual(bottom, y + height)

        # rom이 없는 구간에서도 ko와 en이 같으면 ko 한 줄만 나오고, rom이 공백이면 ko·en 두 줄만 나와요.
        tail_calls = render_calls(3)
        self.assertEqual([text for text, _, _, _ in tail_calls], [
            "햇살을 따라가요",
            "Follow the sunlight",
            "Yeah, we go up",
            "오늘도 함께 걸어요",
            "Let's walk together today",
        ])

        # 대기 화면에서 발화 화면으로 바뀔 때 rom 포함 가사도 위치와 크기가 유지돼요.
        waiting_calls = render_calls(1, waiting=True)
        active_by_text = {text: (position, size) for text, position, size, _ in calls}
        self.assertEqual([text for text, _, _, _ in waiting_calls], texts[1:])
        for text, position, size, _ in waiting_calls:
            self.assertEqual((position, size), active_by_text[text])

    def test_k_pop_long_rom_shrinks_only_rom_and_handles_explicit_line_breaks(self):
        from PIL import ImageDraw

        config = video.settings("k_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1200, 600), "#facddd")
        original = ImageDraw.ImageDraw.text

        def sizes_and_boxes(rows):
            sizes, boxes = {}, []

            def track(drawer, position, text, **options):
                sizes[text] = options["font"].size
                boxes.append(drawer.textbbox(position, text, font=options["font"], anchor=options["anchor"]))
                return original(drawer, position, text, **options)

            with patch.object(ImageDraw.ImageDraw, "text", new=track):
                video.lyric_frame(background, rows, 1, config, font, config["rect"])
            return sizes, boxes

        base = [
            dict(ko="가사 A", rom="Gasa A", en="Line A"),
            dict(ko="가사 B", rom="Gasa B", en="Line B"),
            dict(ko="가사 C", rom="Gasa C", en="Line C"),
        ]
        normal, _ = sizes_and_boxes(base)
        long_rom = [dict(cue) for cue in base]
        long_rom[1]["rom"] = "A very long romanization lyric " * 12
        actual, _ = sizes_and_boxes(long_rom)
        long_text = " ".join(long_rom[1]["rom"].split())
        self.assertLess(actual[long_text], normal["Gasa B"])
        for text, size in normal.items():
            if text != "Gasa B":
                self.assertEqual(actual[text], size)

        multiline = [
            dict(ko="첫 줄\n둘째 줄", rom="Cheot jul\nDuljjae jul", en="First line\nSecond line")
        ] * 3
        _, boxes = sizes_and_boxes(multiline)
        x, y, width, height = [value * dimension for value, dimension in
                               zip(config["rect"], (*background.size, *background.size))]
        for left, top, right, bottom in boxes:
            self.assertGreaterEqual(left, x)
            self.assertLessEqual(right, x + width)
            self.assertGreaterEqual(top, y)
            self.assertLessEqual(bottom, y + height)

    def test_rom_validation_and_eng_pop_isolation(self):
        from PIL import ImageDraw

        with tempfile.TemporaryDirectory() as directory:
            mp3 = Path(directory) / "song.mp3"
            mp3.write_bytes(b"audio")
            path = mp3.with_suffix(".lyrics.json")
            valid = dict(cues=[
                dict(start=0, end=1, ko="안녕", rom="Annyeong", en="Hello"),
                dict(start=1, end=2, ko="반가워", rom="", en="Nice to meet you"),
                dict(start=2, end=3, ko="Yeah", en="Yeah"),
            ])
            video.save_json(path, valid)
            loaded = video.load_lyrics(path, mp3, 4, argparse.Namespace(offline=True), video.settings("k_pop"))
            self.assertEqual(loaded, valid["cues"])

            invalid = dict(cues=[dict(start=0, end=1, ko="안녕", rom=123, en="Hello")])
            video.save_json(path, invalid)
            with self.assertRaisesRegex(ValueError, "rom 문장은 문자열"):
                video.load_lyrics(path, mp3, 4, argparse.Namespace(offline=True), video.settings("k_pop"))

        eng_config = video.settings("eng_pop")
        font = video.find_font(eng_config, None)
        background = Image.new("RGB", (1200, 600), "black")
        calls = []
        original = ImageDraw.ImageDraw.text

        def track(drawer, position, text, **options):
            calls.append(text)
            return original(drawer, position, text, **options)

        with patch.object(ImageDraw.ImageDraw, "text", new=track):
            video.lyric_frame(background, [dict(en="Yeah", rom="Ye-ah", ko="Yeah")],
                              0, eng_config, font, eng_config["rect"])
        self.assertEqual(calls, ["Yeah", "Yeah"])

    def test_single_line_cues_keep_uniform_height_and_60_percent_area(self):
        from PIL import ImageDraw

        config = video.settings("k_pop")
        font = video.find_font(config, None)
        background = Image.new("RGB", (1920, 1080), "#2b3a4a")
        cues = [
            dict(ko="Mano a mano, I see you in slow-mo",
                 rom="Mano a mano, I see you in slow-mo",
                 en="Mano a mano, I see you in slow-mo"),
            dict(ko="You know you're in trouble, ooh-hoo-hoo-hoo",
                 rom="You know you're in trouble, ooh-hoo-hoo-hoo",
                 en="You know you're in trouble, ooh-hoo-hoo-hoo"),
            dict(ko="발버둥 쳐봐 어차피 손바닥 위에서 못 나가, you know that",
                 rom="Balbeodung chyeobwa eochapi sonbadak wieseo mot naga, you know that",
                 en="Try to struggle, you can't escape the palm of my hand anyway, you know that"),
            dict(ko="눈을 뜬 순간 피어나, all eyes on me",
                 rom="Nuneul tteun sungan pieona, all eyes on me",
                 en="Blooming the moment I open my eyes, all eyes on me"),
        ]
        original = ImageDraw.ImageDraw.text

        def band_bounds(frame):
            x, _, _, _ = [round(value * dimension) for value, dimension in
                          zip(config["rect"], (*background.size, *background.size))]
            panel_padding = round(background.height * config["panel_padding_ratio"])
            sample_x = max(0, x - panel_padding + 2)
            waiting_frame = video.lyric_frame(background, cues, 1, config, font, config["rect"], waiting=True)
            ys = [py for py in range(background.height)
                  if frame.getpixel((sample_x, py)) != waiting_frame.getpixel((sample_x, py))]
            return min(ys), max(ys)

        def text_boxes(index, selected_config=config):
            boxes = []

            def track(drawer, position, text, **options):
                boxes.append((text, drawer.textbbox(position, text, font=options["font"], anchor=options["anchor"])))
                return original(drawer, position, text, **options)

            with patch.object(ImageDraw.ImageDraw, "text", new=track):
                frame = video.lyric_frame(background, cues, index, selected_config, font, selected_config["rect"])
            return frame, boxes

        frame_1line, boxes_1line = text_boxes(1)
        frame_3line, boxes_3line = text_boxes(2)
        band_1line = band_bounds(frame_1line)
        band_3line = band_bounds(frame_3line)
        # 1줄 가사와 3줄 가사가 번갈아 나와도 강조 띠 높이와 위치가 일정하게 유지돼요.
        self.assertEqual(band_1line, band_3line)
        # 1줄 가사는 강조 띠의 세로 가운데에 위치해 위·아래 여백이 균등해요.
        active_box = dict(boxes_1line)["You know you're in trouble, ooh-hoo-hoo-hoo"]
        band_center = (band_1line[0] + band_1line[1]) / 2
        text_center = (active_box[1] + active_box[3]) / 2
        self.assertLess(abs(band_center - text_center), 6)

        # context_cue_gap_ratio를 줄이면 묶음 사이 간격이 좁아져요.
        tight_config = dict(config, context_cue_gap_ratio=0.5)
        _, tight_boxes = text_boxes(1, tight_config)
        default_top_gap = dict(boxes_1line)["You know you're in trouble, ooh-hoo-hoo-hoo"][1] - dict(boxes_1line)["Mano a mano, I see you in slow-mo"][3]
        tight_top_gap = dict(tight_boxes)["You know you're in trouble, ooh-hoo-hoo-hoo"][1] - dict(tight_boxes)["Mano a mano, I see you in slow-mo"][3]
        self.assertLess(tight_top_gap, default_top_gap)

        # 가사 패널은 오른쪽 약 60% 영역(40% 지점부터)을 사용해요.
        x, _, width, _ = config["rect"]
        panel_left_ratio = x - config["panel_padding_ratio"] * (1080 / 1920)
        panel_right_ratio = x + width + config["panel_padding_ratio"] * (1080 / 1920)
        self.assertAlmostEqual(panel_left_ratio, 0.40, delta=0.01)
        self.assertLess(panel_right_ratio, 1.0)
        self.assertAlmostEqual(panel_right_ratio - panel_left_ratio, 0.583, delta=0.02)

    def test_split_intro_frame_draws_title_and_subtitle_in_right_60_percent(self):
        for profile in ("k_pop", "eng_pop"):
            config = video.settings(profile)
            font_path = video.find_font(config, None)
            self.assertEqual(config["title_subtitle_text"], "HAN/ROM/ENG Lyrics")
            self.assertEqual(config["title_area_left_ratio"], 0.4)
            self.assertEqual(config["title_area_right_ratio"], 1.0)

            for bg_name, bg_color, expect_dark in (
                ("light", (244, 244, 242), False),
                ("dark", (42, 32, 24), True),
            ):
                with self.subTest(profile=profile, bg=bg_name):
                    background = Image.new("RGB", (1920, 1080), bg_color)
                    frame_a = video.render_split_intro_frame(background, "LIKE THAT", font_path, config, seed=1)
                    frame_b = video.render_split_intro_frame(background, "LIKE THAT", font_path, config, seed=99)
                    self.assertEqual(frame_a.size, (1920, 1080))
                    # 왼쪽 40% 영역은 원본 그대로 유지돼요.
                    split_x = round(1920 * config["title_area_left_ratio"])
                    self.assertIsNone(
                        ImageChops.difference(
                            background.crop((0, 0, split_x, 1080)),
                            frame_a.crop((0, 0, split_x, 1080)),
                        ).getbbox()
                    )
                    # 오른쪽 60% 영역에는 시드별로 다른 스타일의 제목과 부제가 그려져요.
                    right_a = frame_a.crop((split_x, 0, 1920, 1080))
                    right_b = frame_b.crop((split_x, 0, 1920, 1080))
                    self.assertIsNotNone(ImageChops.difference(background.crop((split_x, 0, 1920, 1080)), right_a).getbbox())
                    self.assertNotEqual(right_a.tobytes(), right_b.tobytes())

                    style = video.choose_title_style("LIKE THAT", config, font_path, seed=1, dark_bg=expect_dark)
                    self.assertEqual(style["dark_bg"], expect_dark)
                    if expect_dark:
                        self.assertGreater(video.relative_luminance(style["color_a"]), 0.6)
                    else:
                        self.assertLess(video.relative_luminance(style["color_a"]), 0.3)

    def test_render_track_frames_uses_intro_when_song_title_given(self):
        config = video.settings("k_pop")
        font_path = video.find_font(config, None)
        background = Image.new("RGB", (1920, 1080), "#f4f4f2")
        cases = [
            (
                "late_start",
                [dict(start=3.0, end=4.0, ko="안녕", en="Hello")],
                Decimal(6),
                [("intro.png", Decimal(3)), ("cue_0.png", Decimal(3))],
            ),
            (
                "immediate_start",
                [dict(start=0.0, end=2.0, ko="안녕", en="Hello"), dict(start=2.0, end=4.0, ko="다음", en="Next")],
                Decimal(6),
                [("intro.png", Decimal("0.5")), ("cue_0.png", Decimal("1.5")), ("cue_1.png", Decimal(4))],
            ),
            (
                "short_first_cue_under_min_intro",
                [dict(start=0.0, end=0.3, ko="야", en="Hey"), dict(start=0.3, end=1.0, ko="안녕", en="Hello")],
                Decimal(3),
                [("intro.png", Decimal("0.5")), ("cue_1.png", Decimal("2.5"))],
            ),
        ]
        for label, cues, duration, expected in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                timeline = video.render_track_frames(
                    background,
                    cues,
                    duration,
                    config,
                    config["rect"],
                    font_path,
                    work,
                    song_title="Love Me Again",
                    seed=12,
                )
                self.assertEqual([(path.name, length) for path, length in timeline], expected)
                self.assertEqual(sum(length for _, length in timeline), duration)
                self.assertTrue((work / "intro.png").is_file())

    def test_no_title_cli_option_skips_intro_title_in_render_video(self):
        self.assertEqual(video.normalize_cli_args(["--option", "--no_title"]), ["--no_title"])
        self.assertEqual(video.normalize_cli_args(["1", "--option", "--no_title"]), ["1", "--no_title"])
        self.assertEqual(video.normalize_cli_args(["--option", "1", "--no_title"]), ["--option", "1", "--no_title"])
        self.assertEqual(video.normalize_cli_args(["--option", "--no-title"]), ["--no-title"])
        self.assertEqual(video.normalize_cli_args(["--", "--option", "--no_title"]), ["--", "--option", "--no_title"])

        ffmpeg = video.find_ffmpeg()
        for profile in ("k_pop", "eng_pop"):
            config = video.settings(profile)
            font_path = video.find_font(config, None)
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                mp3 = folder / "song.mp3"
                image = mp3.with_suffix(".png")
                Image.new("RGB", (640, 360), "#f4f4f2").save(image)
                subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=1", str(mp3)], check=True)
                cue = (
                    dict(start=0.0, end=1.0, ko="안녕", en="Hello")
                    if profile == "k_pop"
                    else dict(start=0.0, end=1.0, en="Hello", ko="안녕")
                )
                video.save_json(mp3.with_suffix(".lyrics.json"), dict(cues=[cue]))

                def write_dummy_encode(_ffmpeg, _timeline, _audio_input, _duration, _config, _work, output_path):
                    output_path.write_bytes(b"mp4")

                argv_cases = [
                    (["script", "--option", "--no_title", "--folder", str(folder)], None),
                    (["script", "1", "--option", "--no_title", "--folder", str(folder)], "1"),
                    (["script", "--option", "1", "--no_title", "--folder", str(folder)], "1"),
                ]
                for argv, expected_option in argv_cases:
                    with patch.object(sys, "argv", argv), \
                            patch.object(video, "find_ffmpeg", return_value=ffmpeg), \
                            patch.object(video, "render_video") as render_mock, \
                            patch.object(video, "repeat_video"):
                        self.assertEqual(video.main(profile), 0)
                    called_args = render_mock.call_args.args[4]
                    self.assertTrue(called_args.no_title)
                    self.assertEqual(called_args.output_option, expected_option)

                args = argparse.Namespace(offline=True, prepare_only=False, font=None, rect=config["rect"], no_title=True)
                with patch.object(video, "render_split_intro_frame") as intro_renderer, \
                        patch.object(video, "encode_timeline", side_effect=write_dummy_encode) as encode_mock:
                    video.render_video(ffmpeg, mp3, image, folder / "out.mp4", args, config, args.rect, font_path)
                intro_renderer.assert_not_called()
                timeline = encode_mock.call_args.args[1]
                self.assertEqual([(path.name, length) for path, length in timeline], [("cue_0.png", Decimal(1))])


if __name__ == "__main__":
    unittest.main()
