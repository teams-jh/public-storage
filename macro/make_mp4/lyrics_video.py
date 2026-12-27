"""로컬 가사 인식·번역, 이미지 배치와 시간별 영상 렌더링."""

import argparse
from colorsys import hsv_to_rgb, rgb_to_hsv
from decimal import Decimal
from functools import lru_cache
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import wave

from make_mp4 import audio_duration_seconds, find_ffmpeg, global_number, matching_pairs, repeat_count


def settings(profile="k_pop"):
    source = (Path(__file__).resolve().parents[2] / "src/constants/global_constants.ts").read_text(encoding="utf-8")
    def read(name):
        match = re.search(rf"export const {re.escape(name)}\s*=\s*(.*?);", source, re.S)
        if not match:
            raise ValueError(f"{name} 설정을 찾을 수 없어요.")
        return json.loads(match.group(1))
    config = read("MAKE_K_POP_LYRICS_CONFIG")
    if profile != "k_pop":
        if profile.endswith("_color") and profile != "k_pop_color":
            config.update(read("MAKE_K_POP_COLOR_LYRICS_CONFIG"))
        config.update(read(f"MAKE_{profile.upper()}_LYRICS_CONFIG"))
    font_name = read("MAKE_MP4_LYRICS_FONT")
    presets = config.pop("font_presets")
    if font_name not in presets:
        choices = ", ".join(presets)
        raise ValueError(f"글꼴 '{font_name}'을 찾을 수 없어요. MAKE_MP4_LYRICS_FONT를 {choices} 중 하나로 바꿔 주세요.")
    config["font_candidates"].insert(0, presets[font_name]["file"])
    font_folder = Path(__file__).resolve().parent
    config["font_styles"] = {
        str((font_folder / preset["file"]).resolve()): preset for preset in presets.values()
    }
    return config


def save_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def normalized_lyric_text(text):
    """줄별 공백을 정리해 같은 가사 문장인지 비교할 문자열로 만들어요."""
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())


def cue_display_languages(cue, config):
    """한 가사 구간에서 화면에 표시할 언어 키 순서를 정해요."""
    source = config["source_language"]
    target = config["target_language"]
    if (config.get("deduplicate_same_translation")
            and normalized_lyric_text(cue[source]) == normalized_lyric_text(cue[target])):
        return (source,)
    romanization = config.get("romanization_language")
    if romanization and isinstance(cue.get(romanization), str) and cue[romanization].strip():
        return (source, romanization, target)
    return (source, target)


def validate_cues(cues, duration, languages=("ko", "en"), optional_languages=()):
    if not isinstance(cues, list) or not cues:
        raise ValueError("가사가 비어 있어요. lyrics.json에 가사와 시간을 넣어 주세요.")
    previous_end = 0
    fills = []
    for index, cue in enumerate(cues, start=1):
        if not isinstance(cue, dict):
            raise ValueError(f"{index}번째 가사는 객체여야 해요.")
        start, end = cue.get("start"), cue.get("end")
        if (isinstance(start, bool) or isinstance(end, bool)
                or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                or not math.isfinite(start) or not math.isfinite(end)
                or not previous_end <= start < end <= duration):
            raise ValueError(f"{index}번째 시간을 확인해 주세요. 0~{duration:.3f}초 안에서 순서대로 겹치지 않아야 해요.")
        for language in languages:
            if not isinstance(cue.get(language), str) or not cue[language].strip():
                if language == "ja":
                    fallback = next(
                        (cue[key] for key in ("en", "eng")
                         if isinstance(cue.get(key), str) and cue[key].strip()),
                        None,
                    )
                    if fallback is not None:
                        fills.append((cue, fallback))
                        continue
                    raise ValueError(f"{index}번째 가사의 ja나 en 문장을 채워 주세요.")
                raise ValueError(f"{index}번째 가사의 {language} 문장을 채워 주세요.")
        for language in optional_languages:
            value = cue.get(language)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{index}번째 가사의 {language} 문장은 문자열이어야 해요.")
        previous_end = end
    for cue, text in fills:
        cue["ja"] = text
    return cues


def decode_for_whisper(audio_path, sampling_rate):
    """FFmpeg로 모노 float32 파형을 읽어 PyAV 버전별 디코더 차이를 피해요."""
    import numpy as np

    result = subprocess.run([
        find_ffmpeg(), "-nostdin", "-v", "error", "-i", str(audio_path),
        "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(sampling_rate),
        "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1",
    ], capture_output=True)
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"음원을 읽지 못했어요: {audio_path.name}\n{detail}")
    audio = np.frombuffer(result.stdout, dtype="<f4").astype(np.float32, copy=True)
    if not audio.size:
        raise ValueError(f"음원에 소리가 없어요: {audio_path.name}")
    return audio


def load_model_with_cache(loader, label):
    """디스크 캐시를 먼저 사용하고 필요한 파일이 없을 때만 내려받아요."""
    try:
        model = loader(local_files_only=True)
    except OSError:
        print(f"저장된 {label}이 없어 내려받아요. 내려받은 파일은 다음 실행에도 사용해요.", flush=True)
        return loader(local_files_only=False)
    print(f"저장된 {label}을 사용해요.", flush=True)
    return model


@lru_cache(maxsize=None)
def speech_model(model_name, device, compute_type):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("음성 인식 패키지가 없어요. requirements.txt를 설치해 주세요.") from exc
    return load_model_with_cache(
        lambda **options: WhisperModel(model_name, device=device, compute_type=compute_type, **options),
        "음성 인식 모델",
    )


def transcribe(mp3, config, args):
    language = config["source_language"]
    print(f"{config['source_label']} 가사를 인식해요: {args.model} ({args.device})", flush=True)
    model = speech_model(args.model, args.device, args.compute_type)
    audio = decode_for_whisper(mp3, model.feature_extractor.sampling_rate)
    segments, _ = model.transcribe(audio, language=language, word_timestamps=True,
                                   beam_size=config["beam_size"], vad_filter=False,
                                   condition_on_previous_text=False)
    cues = []
    def make_cue(start, end, text):
        cue = dict(start=start, end=end, ko="", en="")
        cue[language] = text
        return cue
    for segment in segments:
        if not segment.words:
            if segment.text.strip() and segment.end > segment.start:
                cues.append(make_cue(segment.start, segment.end, segment.text.strip()))
            continue
        group = []
        for word in segment.words:
            if word.end <= word.start:
                continue
            if group and (len("".join(w.word for w in group)) + len(word.word) > config["max_chars"]
                          or word.end - group[0].start > config["max_cue_seconds"]):
                cues.append(make_cue(group[0].start, group[-1].end, "".join(w.word for w in group).strip()))
                group = []
            group.append(word)
        if group:
            cues.append(make_cue(group[0].start, group[-1].end, "".join(w.word for w in group).strip()))
    return cues


def read_lyrics_data(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return {"cues": data}
    if not isinstance(data, dict):
        raise ValueError("가사 JSON은 cues 목록이 있는 객체 또는 목록이어야 해요.")
    return data


def track_lyrics_config(config, data):
    if config["source_language"] != "en" or data is None:
        return config
    cues = data.get("cues")
    if not isinstance(cues, list) or not cues:
        return config
    source_language = data.get("source_language")
    display_languages = data.get("display_languages")
    japanese_display = display_languages in (["ko", "ja"], ["ja", "ko"])
    japanese_cues = source_language is None and display_languages is None and any(
        isinstance(cue, dict) and isinstance(cue.get("ja"), str) and cue["ja"].strip()
        for cue in cues
    )
    if not (japanese_display or source_language == "ja" or japanese_cues):
        return config
    japanese_config = settings("ja_pop")
    japanese_config["translation_backend"] = config["translation_backend"]
    return japanese_config


def load_lyrics(path, mp3, duration, args, config, *, data=None):
    source_language, target_language = config["source_language"], config["target_language"]
    optional_languages = (config["romanization_language"],) if config.get("romanization_language") else ()
    with mp3.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if data is None and path.exists():
        data = read_lyrics_data(path)
    if data is not None:
        if data.get("source_sha256", digest) != digest:
            raise ValueError(f"음원이 바뀌었어요. {path.name}을 다른 이름으로 보관하고 다시 실행해 주세요.")
        if data.get("cues") == []:
            print(f"가사 목록이 비어 있어 배경과 음원만 이어 붙여요: {path.resolve()}", flush=True)
            return []
        if data.get("instrumental") is True:
            raise ValueError("연주곡은 cues를 빈 목록으로 저장해 주세요.")
        if data.get("source_language", source_language) != source_language:
            # 원문 언어와 화면에 표시할 언어는 다를 수 있어요.
            # 저장된 자막을 표시하고, 다른 언어를 현재 번역 모델에 넘기지 않아요.
            cues = validate_cues(data.get("cues"), duration, (source_language, target_language), optional_languages)
            print(f"원문 언어는 {data['source_language']}예요. 저장된 {config['source_label']}·"
                  f"{config['target_label']} 가사를 사용해요: {path.resolve()}", flush=True)
            return cues
    else:
        if args.offline:
            raise ValueError(f"{path.name}이 없어요. --offline을 빼거나 가사 JSON을 만들어 주세요.")
        cues = transcribe(mp3, config, args)
        previous_end = 0
        for cue in cues:
            cue["start"] = max(previous_end, cue["start"])
            cue["end"] = min(duration, cue["end"])
            previous_end = cue["end"]
        cues = [cue for cue in cues if cue["start"] < cue["end"] and cue[source_language]]
        data = {"source_sha256": digest, "recognition_model": args.model,
                "source_language": source_language, "review_required": True, "cues": cues}
        validate_cues(cues, duration, (source_language,), optional_languages)
        save_json(path, data)
    cues = validate_cues(data.get("cues"), duration, (source_language,), optional_languages)
    missing = [cue for cue in cues if not isinstance(cue.get(target_language), str) or not cue[target_language].strip()]
    if missing and args.offline:
        raise ValueError(f"{config['target_label']} 가사가 비어 있어요. {path.name}의 {target_language} 문장을 채워 주세요.")
    if missing:
        dependencies = ("torch", "transformers", "sentencepiece") if config["translation_backend"] == "local" else ("deep_translator",)
        if any(importlib.util.find_spec(name) is None for name in dependencies):
            raise RuntimeError("번역 패키지가 없어요. python -m pip install -r requirements.txt를 실행해 주세요.")
        translated = {cue[source_language]: cue[target_language] for cue in cues if cue.get(target_language)}
        if config["translation_backend"] == "local":
            print(f"PC에서 {config['target_label']}로 번역해요.", flush=True)
        else:
            print(f"{config['target_label']}로 번역해요. 가사 문장을 Google 번역으로 보내요.", flush=True)
        for index, cue in enumerate(cues, start=1):
            if cue in missing:
                try:
                    text = translated.get(cue[source_language]) or translate_text(cue[source_language], config)
                    if not isinstance(text, str) or not text.strip():
                        raise ValueError("빈 번역 결과예요.")
                    cue[target_language] = text.strip()
                    translated[cue[source_language]] = cue[target_language]
                    save_json(path, data)
                    print(f"{config['target_label']} 가사를 저장했어요: {index}/{len(cues)}", flush=True)
                except Exception as exc:
                    raise RuntimeError(f"{index}번째 번역을 받지 못했어요. 다시 실행하면 이어서 번역해요: {exc}") from exc
    return cues


@lru_cache(maxsize=None)
def local_translator(model_name, family="marian", source_tag=None):
    from huggingface_hub import hf_hub_download

    print(f"번역 모델을 준비해요: {model_name}", flush=True)
    def load(**options):
        if family == "nllb":
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            if not Path(model_name).is_dir():
                hf_hub_download(repo_id=model_name, filename="sentencepiece.bpe.model", **options)
            tokenizer = AutoTokenizer.from_pretrained(model_name, src_lang=source_tag, **options)
            model = AutoModelForSeq2SeqLM.from_pretrained(model_name, **options)
            model.eval()
            return tokenizer, model
        from transformers import MarianMTModel, MarianTokenizer
        if not Path(model_name).is_dir():
            # 캐시가 비었을 때 일부 Transformers 버전은 OSError 대신 TypeError를 내요.
            # 필수 토크나이저 파일을 먼저 확인해 캐시 누락을 일관되게 처리해요.
            for filename in ("source.spm", "target.spm", "vocab.json"):
                hf_hub_download(repo_id=model_name, filename=filename, **options)
        tokenizer = MarianTokenizer.from_pretrained(model_name, **options)
        model = MarianMTModel.from_pretrained(model_name, **options)
        model.eval()
        return tokenizer, model

    return load_model_with_cache(load, "번역 모델")


def translate_text(text, config):
    if config["translation_backend"] == "local":
        import torch

        tokenizer, model = local_translator(config["translation_model"], config.get("translation_family", "marian"),
                                            config.get("translation_source_tag"))
        inputs = tokenizer(text, return_tensors="pt", truncation=False)
        if inputs["input_ids"].shape[-1] > model.config.max_position_embeddings:
            raise ValueError("번역할 가사가 너무 길어요. JSON에서 짧은 문장으로 나눠 주세요.")
        with torch.inference_mode():
            language_options = {}
            if config.get("translation_target_tag"):
                language_options["forced_bos_token_id"] = tokenizer.convert_tokens_to_ids(config["translation_target_tag"])
            output = model.generate(**inputs, num_beams=config["beam_size"], do_sample=False,
                                    max_new_tokens=config["translation_max_new_tokens"], **language_options)
        return tokenizer.decode(output[0], skip_special_tokens=True)

    # deep-translator는 요청 timeout을 전달하지 않아 별도 프로세스로 실행 시간을 제한해요.
    worker = (
        "import json,sys; from deep_translator import GoogleTranslator; "
        "data=json.loads(sys.stdin.read()); "
        "print(json.dumps(GoogleTranslator(source=data['source'], target=data['target']).translate(data['text'])))"
    )
    try:
        payload = dict(text=text, source=config["source_language"], target=config["target_language"])
        result = subprocess.run([sys.executable, "-c", worker], input=json.dumps(payload),
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=config["translation_timeout_seconds"])
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Google 번역 응답이 늦어요. --translation-backend local로 PC에서 번역해 주세요.") from exc
    if result.returncode:
        if "TooManyRequests" in result.stderr:
            raise RuntimeError("Google 번역 요청이 제한됐어요(429). --translation-backend local로 PC에서 번역해 주세요.")
        detail = next((line.strip() for line in reversed(result.stderr.splitlines()) if line.strip()), "오류 내용을 받지 못했어요.")
        raise RuntimeError(f"Google 번역을 받지 못했어요: {detail}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Google 번역 결과를 읽지 못했어요. --translation-backend local로 실행해 주세요.") from exc


def find_font(config, supplied, *, source=False):
    candidates = config["source_font_candidates"] if source else config["font_candidates"]
    label = config["source_label"] if source else "한글"
    for candidate in ([str(supplied)] if supplied else candidates):
        path = Path(candidate)
        if not supplied and not path.is_absolute():
            path = Path(__file__).resolve().parent / path
        if path.is_file():
            return str(path.resolve())
    raise ValueError(f"{label} 폰트를 찾을 수 없어요. --font로 사용할 폰트 파일을 지정해 주세요.")


def lyric_window(cues, current_index, radius):
    """현재 가사와 실제로 존재하는 이전·다음 가사를 표시 순서대로 골라요."""
    return [(index - current_index, cues[index])
            for index in range(max(0, current_index - radius), min(len(cues), current_index + radius + 1))]


def wrap_lyric_line(text, font, width):
    """단어를 보존하고, 들어가는 괄호 구절은 묶어서 균형 있게 줄을 나눠요."""
    measure = lru_cache(maxsize=None)(font.getlength)
    tokens = []
    for phrase in re.findall(r"\([^()]*\)\S*|\S+", text):
        words = [phrase] if measure(phrase) <= width else phrase.split()
        for word in words:
            if measure(word) <= width:
                tokens.append(word)
                continue
            # 공백 없는 긴 단어도 화면 밖으로 나가지 않게 글자 경계에서 나눠요.
            piece = ""
            for character in word:
                if piece and measure(piece + character) > width:
                    tokens.append(piece)
                    piece = ""
                piece += character
            tokens.append(piece)

    # 줄 수를 먼저 최소화하고, 같은 줄 수에서는 짧은 마지막 줄을 피하도록 균형을 맞춰요.
    best = [(0, 0, [])] * (len(tokens) + 1)
    for start in range(len(tokens) - 1, -1, -1):
        candidates = []
        for end in range(start + 1, len(tokens) + 1):
            line = " ".join(tokens[start:end])
            length = measure(line)
            if length > width:
                break
            count, cost, remaining = best[end]
            candidates.append((count + 1, cost + (width - length) ** 2, [line, *remaining]))
        if not candidates:
            raise ValueError("영어 한 글자가 가사 영역보다 넓어요. --rect를 넓혀 주세요.")
        best[start] = min(candidates, key=lambda candidate: candidate[:2])
    return best[0][-1] or [""]


def lyric_highlight_color(background, config):
    from PIL import Image

    sample = background.convert("RGB")
    sample_size = config["highlight_sample_size"]
    sample.thumbnail((sample_size, sample_size), Image.Resampling.BOX)
    palette_size = config["highlight_palette_size"]
    swatches = sample.quantize(colors=palette_size).convert("RGB").getcolors(palette_size)

    def swatch_score(swatch):
        count, color = swatch
        return count * (max(color) - min(color)), count

    _, color = max(swatches, key=swatch_score)
    hue, saturation, value = rgb_to_hsv(*(channel / 255 for channel in color))
    min_value, max_value = config["highlight_value_range"]
    value = min(max_value, max(min_value, value))
    return tuple(round(channel * 255) for channel in hsv_to_rgb(
        hue, saturation * config["highlight_saturation_scale"], value))


def lyric_frame(background, cues, current_index, config, font_path, rect, *, waiting=False, source_font_path=None):
    from PIL import Image, ImageColor, ImageDraw, ImageFont

    image = background.convert("RGBA")
    overlay = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(overlay)
    x, y, width, height = [value * dimension for value, dimension in
                            zip(rect, (image.width, image.height, image.width, image.height))]
    radius = config["context_radius"]
    window = lyric_window(cues, current_index, radius)
    slot_height = height / (radius * 2 + 1)
    available_height = slot_height * (1 - config["context_slot_gap_ratio"])
    maximum = max(1, round(image.height * config["font_ratio"]))
    minimum = max(1, round(image.height * config["min_font_ratio"]))
    wrap_languages = config.get("auto_wrap_languages", [])
    font_styles = config.get("font_styles", {})
    def line_layout(text, font_size, language):
        path = source_font_path if source_font_path and language == config["source_language"] else font_path
        font = ImageFont.truetype(path, font_size)
        style = font_styles.get(path, {})
        padding = max(config["min_text_padding_px"], round(font_size * config["text_padding_ratio"]))
        lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()] or [""]
        if language in wrap_languages:
            lines = [wrapped for line in lines
                     for wrapped in wrap_lyric_line(line, font, width - padding * 2)]
        line_height_ratio = style.get("line_height_ratio")
        if line_height_ratio is None:
            ascent, descent = font.getmetrics()
            content_height = ascent + descent
        else:
            # 실제 그리는 위치를 기준으로 악센트처럼 기본 높이를 넘는 글자도 포함해요.
            text_bottom = max(font.getbbox(line, anchor="mt")[3] for line in lines)
            content_height = max(round(font_size * line_height_ratio), text_bottom)
        line_height = content_height + padding * 2
        line_gap = font_size * config["line_gap_ratio"]
        group_height = len(lines) * line_height + (len(lines) - 1) * line_gap
        return (lines, font, padding, line_height, line_gap, group_height)

    source_language = config["source_language"]
    target_language = config["target_language"]
    romanization_language = config.get("romanization_language")
    has_romanization = bool(romanization_language) and any(
        romanization_language in cue_display_languages(cue, config) for cue in cues
    )

    def font_size_for(language, base_size):
        if language == source_language:
            return base_size
        scale = (config["romanization_font_scale"] if language == romanization_language
                 else config["translation_font_scale"])
        return max(1, min(base_size - 1, round(base_size * scale)))

    def language_gap_for(languages, base_size):
        if len(languages) <= 1:
            return 0
        if romanization_language and romanization_language in languages:
            return base_size * config["romanization_language_gap_ratio"]
        return base_size * config["language_gap_ratio"]

    # 기본 크기는 영역 높이로만 정해요. 어느 문장이 길어도 다른 줄의 기본 크기는 같아요.
    reference_sets = [(source_language, target_language)]
    if has_romanization:
        reference_sets.append((source_language, romanization_language, target_language))
    for size in range(maximum, minimum - 1, -1):
        reference_heights = []
        for languages in reference_sets:
            gap = language_gap_for(languages, size)
            normal_height = (
                sum(line_layout("", font_size_for(language, size), language)[-1] for language in languages)
                + gap * max(0, len(languages) - 1)
            )
            reference_heights.append(normal_height)
        if max(reference_heights) <= available_height:
            break
    else:
        raise ValueError("가사 영역의 높이가 부족해요. --rect를 넓혀 주세요.")

    standard_box_height = reference_heights[-1] if config.get("uniform_cue_box_height") else 0

    def minimum_size_for(language, normal_size):
        if language in wrap_languages:
            return max(min(minimum, normal_size), round(normal_size * config["auto_wrap_min_font_scale"]))
        return min(minimum, normal_size)

    layouts = []
    for offset, cue in window:
        row_languages = cue_display_languages(cue, config)
        row_styles = [
            (language, normal_size, minimum_size_for(language, normal_size))
            for language in row_languages
            for normal_size in (font_size_for(language, size),)
        ]
        row_gap = language_gap_for(row_languages, size)
        groups = []
        for language, normal_size, minimum_size in row_styles:
            # 각 가사·언어의 너비를 따로 맞춰 주변 가사와 다른 언어의 크기를 유지해요.
            for font_size in range(normal_size, minimum_size - 1, -1):
                group = line_layout(cue[language], font_size, language)
                lines, font, padding, *_ = group
                if max(font.getlength(line) for line in lines) + padding * 2 <= width:
                    break
            else:
                raise ValueError("가사가 영역보다 길어요. JSON에서 짧은 구간으로 나누거나 --rect를 넓혀 주세요.")
            groups.append(group)
        total = sum(group[-1] for group in groups) + row_gap * max(0, len(groups) - 1)
        layouts.append((offset, row_styles, groups, total, row_gap))

    # 여러 줄이 있는 구간은 주변 칸의 여유 공간을 먼저 사용해요.
    # 모두 한 줄이면 기존의 고정된 칸과 글자 크기를 그대로 유지해요.
    slot_sizes = [slot_height] * (radius * 2 + 1)
    slot_gap = slot_height - available_height
    if any(total > available_height for _, _, _, total, _ in layouts):
        if wrap_languages:
            # 여백은 보이는 가사 묶음에만 배정해 긴 현재 가사의 공간을 남겨요.
            slot_sizes = [0] * len(slot_sizes)
        for offset, _, _, total, _ in layouts:
            slot_sizes[offset + radius] = total + slot_gap
        while sum(slot_sizes) > height:
            candidates = [(row, group_index) for row, (_, row_styles, groups, total, _) in enumerate(layouts)
                          if total > available_height
                          for group_index, group in enumerate(groups)
                          if group[1].size > row_styles[group_index][2]
                          and (not wrap_languages or len(group[0]) > 1)]
            if not candidates:
                if wrap_languages and any(offset != 0 for offset, _, _, _, _ in layouts):
                    # 현재 가사는 읽을 수 있는 크기로 남기고 먼 주변 가사부터 생략해요.
                    row = max((row for row, (offset, _, _, _, _) in enumerate(layouts) if offset != 0),
                              key=lambda row: abs(layouts[row][0]))
                    offset, _, _, _, _ = layouts.pop(row)
                    slot_sizes[offset + radius] = 0
                    continue
                raise ValueError("가사 영역의 높이가 부족해요. JSON에서 구간을 나누거나 --rect를 넓혀 주세요.")
            row, group_index = max(candidates, key=lambda item: layouts[item[0]][2][item[1]][-1])
            offset, row_styles, groups, _, gap = layouts[row]
            language = row_styles[group_index][0]
            group = groups[group_index]
            groups[group_index] = line_layout(cues[current_index + offset][language],
                                              group[1].size - 1, language)
            total = sum(group[-1] for group in groups) + gap * max(0, len(groups) - 1)
            layouts[row] = (offset, row_styles, groups, total, gap)
            slot_sizes[offset + radius] = total + slot_gap
        extra = (height - sum(slot_sizes)) / len(slot_sizes)
        slot_sizes = [size + extra for size in slot_sizes]

    text_color = ImageColor.getrgb(config["text_color"])
    content_box = tuple(map(round, (x, y, x + width, y + height)))
    content_left, content_top, content_right, content_bottom = content_box
    panel_padding = round(image.height * config["panel_padding_ratio"])
    panel_left = max(0, content_left - panel_padding)
    panel_top = max(0, content_top - panel_padding)
    panel_right = min(image.width, content_right + panel_padding)
    panel_bottom = min(image.height, content_bottom + panel_padding)
    panel_width = panel_right - panel_left
    panel_color = (*ImageColor.getrgb(config["panel_color"]), round(255 * config["panel_opacity"]))
    panel = Image.new("RGBA", (panel_width, panel_bottom - panel_top), panel_color)

    box_heights = {
        offset: max(total, min(standard_box_height, slot_sizes[offset + radius] - slot_gap))
        for offset, _, _, total, _ in layouts
    }
    slot_tops = {
        offset: y + sum(slot_sizes[:offset + radius]) + (slot_sizes[offset + radius] - box_heights[offset]) / 2
        for offset, _, _, _, _ in layouts
    }
    max_cue_gap_ratio = config.get("context_cue_gap_ratio")
    if max_cue_gap_ratio is not None and 0 in slot_tops:
        max_cue_gap = size * max_cue_gap_ratio
        # 현재 가사를 기준으로 위·아래 가사의 과도한 빈 여백만 줄여요.
        offsets = sorted(slot_tops)
        center_pos = offsets.index(0)
        for index in range(center_pos - 1, -1, -1):
            offset = offsets[index]
            below_top = slot_tops[offsets[index + 1]]
            slot_tops[offset] = max(slot_tops[offset], below_top - max_cue_gap - box_heights[offset])
        for index in range(center_pos + 1, len(offsets)):
            offset = offsets[index]
            above_offset = offsets[index - 1]
            above_bottom = slot_tops[above_offset] + box_heights[above_offset]
            slot_tops[offset] = min(slot_tops[offset], above_bottom + max_cue_gap)

    for offset, _, groups, total, language_gap in layouts:
        # 이전 가사의 자리를 남겨 대기→발화 전환 때 긴 가사도 위치가 바뀌지 않게 해요.
        if waiting and offset < 0:
            continue
        box_top = slot_tops[offset]
        box_height = box_heights[offset]
        active = offset == 0 and not waiting
        if active:
            band_top = max(panel_top, round(box_top - slot_gap / 2))
            band_bottom = min(panel_bottom, round(box_top + box_height + slot_gap / 2))
            original_background = background.crop(content_box)
            band_color = (*lyric_highlight_color(original_background, config), round(255 * config["highlight_opacity"]))
            panel.paste(band_color, (0, band_top - panel_top, panel_width, band_bottom - panel_top))
        alpha = round(255 * (1 if active else config["context_opacity"]))
        fill = (*text_color, alpha)
        top = box_top + (box_height - total) / 2
        for lines, font, padding, line_height, line_gap, _ in groups:
            for line in lines:
                position = (x + width / 2, top + padding)
                draw.text(position, line, font=font, anchor="mt", fill=fill)
                top += line_height + line_gap
            top += language_gap - line_gap
    image.alpha_composite(panel, (panel_left, panel_top))
    return Image.alpha_composite(image, overlay).convert("RGB")


def decode_wav(ffmpeg, mp3, wav, output_options=()):
    """가사 시간 검증과 영상에 사용할 PCM의 정확한 길이를 읽어요."""
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(mp3), "-vn", "-c:a", "pcm_s16le", *output_options, str(wav)], check=True)
    with wave.open(str(wav), "rb") as audio:
        return Decimal(audio.getnframes()) / Decimal(audio.getframerate())


def normalize_track(ffmpeg, source, output, target_loudness, max_true_peak):
    """곡 전체를 측정한 뒤 한 가지 게인을 적용해 곡 안의 음량 차이를 유지해요."""
    command = [ffmpeg, "-nostdin", "-hide_banner", "-i", str(source)]
    measured = subprocess.run(
        [*command, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
        stderr=subprocess.PIPE, encoding="utf-8", errors="replace", check=True,
    )
    report = re.search(r'\{\s*"input_i"\s*:[^}]+\}', measured.stderr)
    if report is None:
        raise RuntimeError("곡의 음량을 읽을 수 없어요. FFmpeg에서 loudnorm 필터를 쓸 수 있는지 확인해 주세요.")

    stats = json.loads(report.group())
    loudness = Decimal(stats["input_i"])
    true_peak = Decimal(stats["input_tp"])
    # 무음이나 측정 기준보다 짧은 곡에는 증폭을 적용하지 않아요.
    target_gain = target_loudness - loudness if loudness.is_finite() else Decimal(0)
    gain = min(target_gain, max_true_peak - true_peak)
    if gain == 0:
        source.replace(output)
        return

    subprocess.run(
        [*command, "-v", "error", "-af", f"volume={gain:f}dB", "-c:a", "pcm_s16le", str(output)],
        check=True,
    )
    source.unlink()


def create_json_only(ffmpeg, mp3, args, config, wav_options=()):
    path = mp3.with_suffix(".lyrics.json")
    # 사용자가 수정한 파일과 미완성 파일도 옵션 3에서는 그대로 두어요.
    if path.exists():
        print(f"이미 있는 가사 JSON은 건너뛰어요: {path.name}")
        return
    if args.dry_run:
        print(f"{mp3.name} → {path.name} / 가사 JSON만 만들어요")
        return
    with tempfile.TemporaryDirectory(prefix="lyrics_json_") as directory:
        duration = decode_wav(ffmpeg or find_ffmpeg(), mp3, Path(directory) / "audio.wav", wav_options)
        load_lyrics(path, mp3, float(duration), args, config)
    print(f"가사 JSON을 만들었어요: {path.name}", flush=True)


def relative_luminance(rgb):
    """배경 대비 가독성과 색상 구분을 판단하는 상대 휘도를 계산해요."""
    def linear(channel):
        normalized = channel / 255.0
        return normalized / 12.92 if normalized <= 0.03928 else ((normalized + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def mix_rgb(base_rgb, target_rgb, ratio):
    """두 RGB 색상을 ratio(0~1) 비율로 섞어요."""
    clamped = max(0.0, min(1.0, float(ratio)))
    return tuple(round(a * (1.0 - clamped) + b * clamped) for a, b in zip(base_rgb, target_rgb))


def fit_single_line_font(text, font_path, max_size, min_size, max_width):
    """텍스트가 지정 너비 안에 들어가도록 폰트 크기를 맞춰요."""
    from PIL import ImageFont

    for size in range(max_size, min_size - 1, -1):
        font = ImageFont.truetype(font_path, size)
        if font.getlength(text) <= max_width:
            return font
    return ImageFont.truetype(font_path, min_size)


def song_color_seed(song_key, explicit_seed=None):
    """곡별 고유 문자열로 재현 가능한 랜덤 시드를 만들어요."""
    if explicit_seed is not None:
        return int(explicit_seed)
    return int.from_bytes(hashlib.sha256(song_key.encode("utf-8")).digest()[:8], "big")


def extract_song_title(stem):
    """파일명에서 앞의 번호나 '[앨범명]' 표시를 떼고 노래 제목만 꺼내요."""
    cleaned = stem.strip()
    cleaned = re.sub(r"^\d+\.\s*", "", cleaned)
    cleaned = re.sub(r"^(?:\[[^\]]*\]\s*)+", "", cleaned).strip()
    return cleaned or stem.strip()


def resolve_font_candidate(candidate):
    """상대 경로는 make_mp4 폴더 기준으로 풀고 존재하는 폰트 경로만 돌려줘요."""
    path = Path(candidate)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent / path
    return str(path.resolve()) if path.is_file() else None


def folder_title_fonts(relative_folder):
    """전용 제목 폰트 폴더에서 사용할 수 있는 .ttf/.otf 파일 목록을 이름순으로 찾아요."""
    if not relative_folder:
        return []
    folder = Path(relative_folder)
    if not folder.is_absolute():
        folder = Path(__file__).resolve().parent / folder
    if not folder.is_dir():
        return []
    return [
        str(path.resolve())
        for path in sorted(folder.iterdir(), key=lambda item: (item.name.casefold(), item.name))
        if path.is_file() and path.suffix.lower() in (".ttf", ".otf")
    ]


def choose_title_style(title, config, fallback_font_path, seed, *, dark_bg=False):
    """곡별 랜덤 시드로 과하지 않고 세련된 인트로 제목 글꼴과 2색 그라데이션을 골라요."""
    from PIL import ImageColor

    rng = random.Random(seed ^ 0x5A3C9E17)
    has_non_ascii = any(ord(ch) > 127 for ch in title)
    folder_key = "title_korean_fonts_folder" if has_non_ascii else "title_latin_fonts_folder"
    available = folder_title_fonts(config.get(folder_key))
    if not available:
        raw_candidates = (
            config["title_korean_font_candidates"]
            if has_non_ascii
            else config["title_latin_font_candidates"]
        )
        available = [resolved for item in raw_candidates if (resolved := resolve_font_candidate(item))]
    title_font_path = rng.choice(available) if available else fallback_font_path

    subtitle_font_path = next(
        (resolved for item in config["title_subtitle_font_candidates"] if (resolved := resolve_font_candidate(item))),
        fallback_font_path,
    )
    if dark_bg and config.get("title_dark_bg_gradient_palettes"):
        palette_hex = rng.choice(config["title_dark_bg_gradient_palettes"])
        color_a = ImageColor.getrgb(palette_hex[0])
        color_b = ImageColor.getrgb(palette_hex[1])
    else:
        palette_hex = rng.choice(config["title_gradient_palettes"])
        color_a = ImageColor.getrgb(palette_hex[0])
        color_b = ImageColor.getrgb(palette_hex[1])
        if dark_bg:
            color_a = mix_rgb(color_a, (255, 255, 255), 0.72)
            color_b = mix_rgb(color_b, (255, 255, 255), 0.62)
    direction = rng.choice(("horizontal", "diagonal", "vertical", "center_glow"))
    return {
        "title_font_path": title_font_path,
        "subtitle_font_path": subtitle_font_path,
        "color_a": color_a,
        "color_b": color_b,
        "direction": direction,
        "dark_bg": dark_bg,
    }


def render_gradient_title_layer(text, font, color_a, color_b, direction, config, *, dark_bg=False):
    """노래 제목 글자에 부드러운 2색 그라데이션과 입체감 있는 3D 그림자를 입힌 RGBA 레이어를 만들어요."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    probe = ImageDraw.Draw(Image.new("L", (1, 1), 0))
    left, top, right, bottom = probe.textbbox((0, 0), text, font=font)
    text_w = max(1, right - left)
    text_h = max(1, bottom - top)

    extrude_depth = max(0, int(config["title_extrude_depth_px"]))
    shadow_offset = int(config["title_shadow_offset_px"])
    shadow_blur = int(config["title_shadow_blur_px"])
    shadow_opacity = float(config["title_shadow_opacity"])
    pad = shadow_blur * 2 + shadow_offset + extrude_depth + 4

    layer_w = text_w + pad * 2
    layer_h = text_h + pad * 2
    draw_x = pad - left
    draw_y = pad - top

    mask = Image.new("L", (layer_w, layer_h), 0)
    ImageDraw.Draw(mask).text((draw_x, draw_y), text, font=font, fill=255)

    xs = np.linspace(0.0, 1.0, text_w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, text_h, dtype=np.float32)[:, None]
    if direction == "vertical":
        t = np.broadcast_to(ys, (text_h, text_w))
    elif direction == "diagonal":
        t = xs * 0.65 + ys * 0.35
    elif direction == "center_glow":
        t = np.broadcast_to(np.exp(-((xs - 0.5) / 0.28) ** 2), (text_h, text_w))
    else:
        t = np.broadcast_to(xs, (text_h, text_w))

    ca = np.array(color_a, dtype=np.float32)[None, None, :]
    cb = np.array(color_b, dtype=np.float32)[None, None, :]
    grad_rgb = np.clip(ca * (1.0 - t[:, :, None]) + cb * t[:, :, None], 0.0, 255.0).astype(np.uint8)
    grad_img = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    grad_img.paste(Image.fromarray(grad_rgb, mode="RGB"), (pad, pad))
    grad_img.putalpha(mask)

    result = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    if shadow_opacity > 0:
        shadow_mask = Image.new("L", (layer_w, layer_h), 0)
        shadow_mask.paste(mask, (round(shadow_offset * 0.55), shadow_offset))
        if shadow_blur > 0:
            shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        effective_shadow_opacity = min(0.85, shadow_opacity * 1.6) if dark_bg else shadow_opacity
        shadow_alpha = shadow_mask.point(lambda value: round(value * effective_shadow_opacity))
        shadow_color = (0, 0, 0) if dark_bg else mix_rgb(color_a, (0, 0, 0), 0.65)
        shadow_img = Image.new("RGBA", (layer_w, layer_h), (*shadow_color, 255))
        shadow_img.putalpha(shadow_alpha)
        result = Image.alpha_composite(result, shadow_img)

    if extrude_depth > 0:
        extrude_color = mix_rgb(color_b, (0, 0, 0), 0.78) if dark_bg else mix_rgb(color_a, (0, 0, 0), 0.48)
        for step in range(extrude_depth, 0, -1):
            step_alpha = round(255 * (0.42 + 0.38 * (1.0 - (step - 1) / max(1, extrude_depth))))
            step_mask = Image.new("L", (layer_w, layer_h), 0)
            step_mask.paste(mask, (round(step * 0.5), step))
            step_layer = Image.new("RGBA", (layer_w, layer_h), (*extrude_color, 255))
            step_layer.putalpha(step_mask.point(lambda value, a=step_alpha: round(value * a / 255.0)))
            result = Image.alpha_composite(result, step_layer)

    result = Image.alpha_composite(result, grad_img)
    return result, pad, text_w, text_h


def render_tracked_subtitle_layer(text, font, fill_rgb, tracking_px, config, *, dark_bg=False):
    """자간을 맞춘 부제에 입체감 있는 그림자를 입힌 RGBA 레이어를 만들어요."""
    from PIL import Image, ImageDraw, ImageFilter

    probe = ImageDraw.Draw(Image.new("L", (1, 1), 0))
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0)), 0, 1, 1

    glyph_boxes = [probe.textbbox((0, 0), ch, font=font, anchor="la") for ch in text]
    widths = [font.getlength(ch) for ch in text]
    total_w = max(1, round(sum(widths) + tracking_px * max(0, len(text) - 1)))
    min_top = min(box[1] for box in glyph_boxes)
    max_bottom = max(box[3] for box in glyph_boxes)
    text_h = max(1, max_bottom - min_top)

    extrude_depth = max(0, int(config["subtitle_extrude_depth_px"]))
    shadow_offset = int(config["subtitle_shadow_offset_px"])
    shadow_blur = int(config["subtitle_shadow_blur_px"])
    shadow_opacity = float(config["subtitle_shadow_opacity"])
    pad = shadow_blur * 2 + shadow_offset + extrude_depth + 4

    layer_w = total_w + pad * 2
    layer_h = text_h + pad * 2

    mask = Image.new("L", (layer_w, layer_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    cursor_x = float(pad)
    draw_y = pad - min_top
    for ch, ch_w in zip(text, widths):
        mask_draw.text((cursor_x, draw_y), ch, font=font, anchor="la", fill=255)
        cursor_x += ch_w + tracking_px

    result = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    if shadow_opacity > 0:
        shadow_mask = Image.new("L", (layer_w, layer_h), 0)
        shadow_mask.paste(mask, (round(shadow_offset * 0.55), shadow_offset))
        if shadow_blur > 0:
            shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        effective_shadow_opacity = min(0.85, shadow_opacity * 1.6) if dark_bg else shadow_opacity
        shadow_alpha = shadow_mask.point(lambda value: round(value * effective_shadow_opacity))
        shadow_color = (0, 0, 0) if dark_bg else mix_rgb(fill_rgb, (0, 0, 0), 0.65)
        shadow_img = Image.new("RGBA", (layer_w, layer_h), (*shadow_color, 255))
        shadow_img.putalpha(shadow_alpha)
        result = Image.alpha_composite(result, shadow_img)

    if extrude_depth > 0:
        extrude_color = mix_rgb(fill_rgb, (0, 0, 0), 0.78) if dark_bg else mix_rgb(fill_rgb, (0, 0, 0), 0.45)
        for step in range(extrude_depth, 0, -1):
            step_alpha = round(255 * (0.38 + 0.35 * (1.0 - (step - 1) / max(1, extrude_depth))))
            step_mask = Image.new("L", (layer_w, layer_h), 0)
            step_mask.paste(mask, (round(step * 0.5), step))
            step_layer = Image.new("RGBA", (layer_w, layer_h), (*extrude_color, 255))
            step_layer.putalpha(step_mask.point(lambda value, a=step_alpha: round(value * a / 255.0)))
            result = Image.alpha_composite(result, step_layer)

    fg = Image.new("RGBA", (layer_w, layer_h), (*fill_rgb, 255))
    fg.putalpha(mask)
    result = Image.alpha_composite(result, fg)
    return result, pad, total_w, text_h


def boxes_overlap(box_a, box_b):
    """두 사각형 (left, top, right, bottom)이 겹치는지 확인해요."""
    return box_a[0] < box_b[2] and box_a[2] > box_b[0] and box_a[1] < box_b[3] and box_a[3] > box_b[1]


def layout_intro_title_layers(
    title,
    subtitle,
    style,
    config,
    width,
    height,
    top_half_y,
    sign_box,
    *,
    area_left=0,
    area_right=None,
):
    """지정 영역 안에서 제목과 부제를 최대한 크고 균형 있게 배치해요."""
    from PIL import ImageFont

    region_left = int(area_left)
    region_right = int(width if area_right is None else area_right)
    region_w = max(1, region_right - region_left)
    center_x = region_left + region_w / 2.0

    pad_x = round(region_w * config["title_padding_x_ratio"])
    max_text_w = max(20, region_w - pad_x * 2)
    min_title_size = max(10, round(height * config["title_min_font_ratio"]))
    max_title_size = max(min_title_size, round(height * config["title_max_font_ratio"]))
    base_sub_size = max(10, round(height * config["title_subtitle_font_ratio"]))
    min_sub_size = min(18, max(8, round(height * 0.017)))
    gap_base = int(config["title_subtitle_gap_px"])
    dark_bg = bool(style.get("dark_bg", False))

    area_top = top_half_y + int(config["title_area_top_padding_px"])
    area_bottom = height - int(config["title_area_bottom_padding_px"])
    max_area_h = max(40, area_bottom - area_top)

    fitted_title_font = fit_single_line_font(title, style["title_font_path"], max_title_size, min_title_size, max_text_w)
    start_title_size = fitted_title_font.size

    def build_at_scale(scale):
        title_size = max(min_title_size, round(start_title_size * scale))
        sub_size = max(min_sub_size, round(base_sub_size * scale))
        gap = max(8, round(gap_base * scale))
        title_font = ImageFont.truetype(style["title_font_path"], title_size)
        sub_font = ImageFont.truetype(style["subtitle_font_path"], sub_size)
        tracking_px = round(sub_size * config["title_subtitle_tracking_ratio"])

        title_layer, title_pad, text_w, text_h = render_gradient_title_layer(
            title,
            title_font,
            style["color_a"],
            style["color_b"],
            style["direction"],
            config,
            dark_bg=dark_bg,
        )
        sub_layer, sub_pad, sub_w, sub_h = render_tracked_subtitle_layer(
            subtitle,
            sub_font,
            style["color_a"],
            tracking_px,
            config,
            dark_bg=dark_bg,
        )
        block_h = text_h + gap + sub_h
        block_top = area_top + (max_area_h - block_h) / 2.0

        title_left = round(center_x - text_w / 2.0)
        title_top = round(block_top)
        sub_left = round(center_x - sub_w / 2.0)
        sub_top = round(block_top + text_h + gap)

        title_rect = (title_left, title_top, title_left + text_w, title_top + text_h)
        sub_rect = (sub_left, sub_top, sub_left + sub_w, sub_top + sub_h)
        return (
            title_layer,
            (title_left - title_pad, title_top - title_pad),
            sub_layer,
            (sub_left - sub_pad, sub_top - sub_pad),
            title_rect,
            sub_rect,
            block_h,
        )

    best = None
    for step in range(25):
        scale = 1.0 - step * 0.03
        if scale < 0.35:
            break
        candidate = build_at_scale(scale)
        _, _, _, _, title_rect, sub_rect, block_h = candidate
        best = candidate
        fits_bounds = (
            block_h <= max_area_h
            and title_rect[2] - title_rect[0] <= max_text_w
            and sub_rect[2] - sub_rect[0] <= max_text_w
        )
        clear_of_sign = (
            sign_box is None
            or (not boxes_overlap(title_rect, sign_box) and not boxes_overlap(sub_rect, sign_box))
        )
        if fits_bounds and clear_of_sign:
            return candidate
    return best


def scaled_title_config(config, height):
    """1080p 기준 픽셀 값을 현재 이미지 높이에 비례해 조정해요."""
    px_scale = height / 1080.0
    if abs(px_scale - 1.0) < 1e-6:
        return config
    scaled = dict(config)
    for key in (
        "title_subtitle_gap_px",
        "title_area_top_padding_px",
        "title_area_bottom_padding_px",
        "title_extrude_depth_px",
        "title_shadow_offset_px",
        "title_shadow_blur_px",
        "subtitle_extrude_depth_px",
        "subtitle_shadow_offset_px",
        "subtitle_shadow_blur_px",
    ):
        value = int(config[key])
        scaled[key] = 0 if value <= 0 else max(1, round(value * px_scale))
    return scaled


def composite_clipped_layer(canvas_rgba, layer, pos, clip_box):
    """레이어가 지정된 영역(clip_box) 밖으로 번지지 않게 잘라서 합성해요."""
    clip_l, clip_t, clip_r, clip_b = clip_box
    x, y = pos
    src_l = max(0, clip_l - x)
    src_t = max(0, clip_t - y)
    src_r = min(layer.width, clip_r - x)
    src_b = min(layer.height, clip_b - y)
    if src_r <= src_l or src_b <= src_t:
        return
    cropped = layer.crop((src_l, src_t, src_r, src_b))
    canvas_rgba.alpha_composite(cropped, (x + src_l, y + src_t))


def render_split_intro_frame(background, title, font_path, config, *, seed=0):
    """4:6 분할 화면의 오른쪽 6 영역에 노래 제목과 부제(HAN/ROM/ENG Lyrics)를 그린 인트로 프레임을 만들어요."""
    from PIL import ImageStat

    width, height = background.size
    area_left = round(width * float(config["title_area_left_ratio"]))
    area_right = round(width * float(config["title_area_right_ratio"]))
    area_left = max(0, min(width - 1, area_left))
    area_right = max(area_left + 1, min(width, area_right))

    region = background.crop((area_left, 0, area_right, height)).convert("RGB")
    mean_rgb = ImageStat.Stat(region).mean[:3]
    dark_bg = relative_luminance(mean_rgb) < float(config["title_light_bg_luminance_threshold"])

    title_config = scaled_title_config(config, height)
    style = choose_title_style(title, title_config, font_path, seed, dark_bg=dark_bg)
    title_layer, title_pos, sub_layer, sub_pos, *_ = layout_intro_title_layers(
        title,
        title_config["title_subtitle_text"],
        style,
        title_config,
        width,
        height,
        0,
        None,
        area_left=area_left,
        area_right=area_right,
    )

    clip_box = (area_left, 0, area_right, height)
    canvas_rgba = background.convert("RGBA")
    composite_clipped_layer(canvas_rgba, title_layer, title_pos, clip_box)
    composite_clipped_layer(canvas_rgba, sub_layer, sub_pos, clip_box)
    return canvas_rgba.convert("RGB")


def render_track_frames(
    background,
    cues,
    duration,
    config,
    rect,
    font_path,
    work,
    *,
    source_font_path=None,
    song_title=None,
    seed=0,
):
    """첫 가사 전에는 인트로 제목(또는 대기 가사)을 보여 주고, 시작 후에는 다음 가사 시작까지 강조해요."""
    if not cues:
        blank = work / "blank.png"
        background.save(blank)
        return [(blank, duration)]
    starts = [Decimal(str(cue["start"])) for cue in cues]
    use_intro = bool(song_title and config.get("title_subtitle_text"))
    min_intro = Decimal(str(config.get("title_min_duration_seconds", 0))) if use_intro else Decimal(0)
    intro_end = min(duration, max(starts[0], min_intro))
    timeline = []
    if intro_end > 0:
        if use_intro:
            path = work / "intro.png"
            render_split_intro_frame(background, song_title, font_path, config, seed=seed).save(path)
        else:
            path = work / "waiting_0.png"
            lyric_frame(background, cues, 0, config, font_path, rect,
                        waiting=True, source_font_path=source_font_path).save(path)
        timeline.append((path, intro_end))
    for index, (start, next_start) in enumerate(zip(starts, starts[1:] + [duration])):
        # end는 실제 보컬보다 빠를 수 있어요. 다음 가사의 start까지 현재 가사를 유지하되,
        # 인트로 최소 표시 구간과 겹치는 앞부분은 인트로가 채워요.
        seg_start = max(start, intro_end)
        if next_start <= seg_start:
            continue
        path = work / f"cue_{index}.png"
        lyric_frame(background, cues, index, config, font_path, rect, source_font_path=source_font_path).save(path)
        timeline.append((path, next_start - seg_start))
    return timeline


def encode_timeline(ffmpeg, timeline, audio_input, duration, config, work, output):
    fps = int(global_number("MAKE_K_POP_VIDEO_FPS"))
    entries = []
    cursor = Decimal(0)
    for path, length in timeline:
        end = cursor + length
        frames = round(end * fps) - round(cursor * fps)
        name = path.relative_to(work).as_posix()
        if frames > 0:
            entries.extend([f"file '{name}'", f"option framerate {fps}",
                            f"duration {Decimal(frames) / fps:.12f}"])
        cursor = end
    entries.extend([f"file '{name}'", f"option framerate {fps}"])
    (work / "frames.txt").write_text("\n".join(entries) + "\n", encoding="utf-8")
    subprocess.run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-stats", "-y",
        "-f", "concat", "-safe", "0", "-i", "frames.txt", *audio_input,
        "-map", "0:v:0", "-map", "1:a:0", "-t", str(duration),
        "-vf", f"pad=ceil(iw/2)*2:ceil(ih/2)*2,fps={fps},tpad=stop_mode=clone:stop=-1", "-r", str(fps),
        "-c:v", "libx264", "-preset", config["encoder_preset"], "-crf", str(config["crf"]),
        "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
        f"{int(global_number('MAKE_MP4_AUDIO_BITRATE_KBPS'))}k", "-movflags", "+faststart", str(output.resolve())
    ], cwd=work, check=True)


def render_video(ffmpeg, mp3, image_path, output, args, config, rect, font_path=None):
    with tempfile.TemporaryDirectory(prefix="make_mp4_") as directory:
        work = Path(directory)
        source_wav = work / "source.wav"
        wav = work / "audio.wav"
        # PCM 반복으로 MP3 인코더 지연이 반복 경계마다 누적되지 않게 해요.
        duration = decode_wav(ffmpeg, mp3, source_wav)
        lyrics_path = mp3.with_suffix(".lyrics.json")
        try:
            data = read_lyrics_data(lyrics_path)
        except FileNotFoundError:
            data = None
        if data is not None or args.prepare_only:
            config = track_lyrics_config(config, data)
            cues = load_lyrics(lyrics_path, mp3, float(duration), args, config, data=data)
            print(f"가사 {len(cues)}구간을 준비했어요: {mp3.stem}", flush=True)
        else:
            cues = []
            print(f"가사 JSON이 없어 이미지와 음원으로 영상을 만들어요 ({mp3.stem})", flush=True)
        if args.prepare_only:
            return
        from PIL import Image, ImageOps

        source_font_path = None
        if cues:
            font_path = font_path or find_font(config, args.font)
            if "source_font_candidates" in config:
                source_font_path = find_font(config, args.font, source=True)
        normalize_track(ffmpeg, source_wav, wav,
                        global_number("MAKE_POP_MERGE_TARGET_LOUDNESS_LUFS"),
                        global_number("MAKE_POP_MERGE_MAX_TRUE_PEAK_DBTP"))
        with Image.open(image_path) as opened:
            background = ImageOps.exif_transpose(opened).convert("RGB")
        song_title = None
        seed = 0
        if getattr(args, "no_title", False):
            print("인트로 제목을 건너뛰어요 (--no_title).", flush=True)
        elif cues and config.get("title_subtitle_text"):
            with mp3.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            seed = song_color_seed(f"{mp3.stem}|{digest}")
            song_title = extract_song_title(mp3.stem)
            min_intro = Decimal(str(config.get("title_min_duration_seconds", 0)))
            if min_intro > 0 or Decimal(str(cues[0]["start"])) > 0:
                title_style = choose_title_style(song_title, config, font_path, seed)
                print(
                    f"인트로 제목: {song_title} (폰트: {Path(title_style['title_font_path']).stem})",
                    flush=True,
                )
        timeline = render_track_frames(background, cues, duration, config, rect, font_path, work,
                                       source_font_path=source_font_path,
                                       song_title=song_title, seed=seed)
        temporary = output.with_suffix(".partial.mp4")
        print(f"MP4를 만들어요: {mp3.stem} / 약 {duration / 60:.1f}분", flush=True)
        try:
            encode_timeline(ffmpeg, timeline, ["-i", str(wav)], duration, config, work, temporary)
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)


def repeat_video(ffmpeg, source, output, duration, config=None):
    """곡 사이에 무음을 넣고 마지막 곡까지 재생해 기준 길이를 초과해요."""
    config = settings() if config is None else config
    gap = Decimal(str(config["repeat_gap_seconds"]))
    if gap < 0:
        raise ValueError("곡 사이 무음 길이는 0초 이상으로 설정해 주세요.")
    source_duration = audio_duration_seconds(ffmpeg, source)
    # n곡 + (n-1)개 무음이 기준을 초과해야 해요. 마지막에는 무음을 붙이지 않아요.
    loops = repeat_count(source_duration + gap, Decimal(str(duration)) + gap,
                         global_number("MAKE_MP4_DURATION_ROUNDING_SECONDS"))
    temporary = output.with_suffix(".partial.mp4")
    total = source_duration * loops + gap * (loops - 1)
    print(f"반복 영상을 만들어요: {output.name} / 곡 전체 {loops}회 / 곡 사이 {gap}초 무음 / 약 {total / 60:.1f}분", flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix="k_pop_repeat_") as directory:
            work = Path(directory)
            # 목록에는 ASCII 상대 경로만 넣어 한글·공백·따옴표가 있는 파일명도 처리해요.
            shutil.copyfile(source, work / "source.mp4")
            if loops > 1 and gap > 0:
                # 무음 동안은 곡의 마지막 화면을 유지해요. 한 곡 출력에는 무음을 넣지 않아요.
                subprocess.run([
                    ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", "source.mp4", "-map", "0:v:0", "-map", "0:a:0",
                    "-vf", f"tpad=stop_mode=clone:stop_duration={gap}", "-af", f"apad=pad_dur={gap}",
                    "-r", str(int(global_number("MAKE_K_POP_VIDEO_FPS"))),
                    "-c:v", "libx264", "-preset", config["encoder_preset"], "-crf", str(config["crf"]),
                    "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
                    f"{int(global_number('MAKE_MP4_AUDIO_BITRATE_KBPS'))}k", "padded.mp4",
                ], cwd=work, check=True)
                entries = ["file 'padded.mp4'"] * (loops - 1) + ["file 'source.mp4'"]
            else:
                entries = ["file 'source.mp4'"] * loops
            (work / "repeat.txt").write_text("\n".join(entries) + "\n", encoding="utf-8")
            subprocess.run([
                ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "concat", "-safe", "0", "-i", "repeat.txt",
                "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-movflags", "+faststart", str(temporary.resolve()),
            ], cwd=work, check=True)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def create_outputs(ffmpeg, mp3, image, result, args, config):
    if args.output_option == "3":
        create_json_only(ffmpeg, mp3, args, config)
        return
    single = result / f"{mp3.stem}.mp4"
    hour = result / f"{mp3.stem}{config['hour_suffix']}.mp4"
    targets = ([single] if args.output_option == "1" else [hour] if args.output_option == "2" else [single, hour])
    pending = [path for path in targets if args.force or not path.exists()]
    for path in targets:
        if path not in pending:
            print(f"이미 만든 영상은 건너뛰어요: {path.name} (다시 만들려면 --force)")
    if args.prepare_only:
        if not args.dry_run:
            render_video(ffmpeg, mp3, image, single, args, config, args.rect)
        return
    if args.dry_run:
        for path in pending:
            kind = "한 곡" if path == single else f"곡 사이 {config['repeat_gap_seconds']}초 무음, 곡 전체를 반복해 {config['repeat_duration_seconds']}초 초과"
            print(f"{mp3.name} + {image.name} → {path} / {kind}")
        return
    if not pending:
        return
    with tempfile.TemporaryDirectory(prefix="k_pop_source_") as directory:
        source = single
        if single in pending:
            render_video(ffmpeg, mp3, image, single, args, config, args.rect)
        elif hour in pending and (args.force or not single.exists() or not mp3.with_suffix(".lyrics.json").exists()):
            # JSON이 없으면 기존 한 곡 영상에 가사가 들어 있을 수 있어요.
            source = Path(directory) / "source.mp4"
            render_video(ffmpeg, mp3, image, source, args, config, args.rect)
        if hour in pending:
            repeat_video(ffmpeg, source, hour, config["repeat_duration_seconds"], config=config)


def parse_rect(text):
    try:
        values = tuple(map(float, text.split(",")))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("x,y,너비,높이를 숫자로 넣어 주세요.") from exc
    if (len(values) != 4 or not all(math.isfinite(value) for value in values)
            or min(values) < 0 or min(values[2:]) <= 0
            or values[0] + values[2] > 1 or values[1] + values[3] > 1):
        raise argparse.ArgumentTypeError("x,y,너비,높이를 0~1 비율로 넣어 주세요. 영역은 이미지 안에 있어야 해요.")
    return values


def normalize_cli_args(argv=None):
    """`--option --no_title` 형태도 일반 플래그처럼 인식할 수 있게 인자를 정리해요."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    normalized = []
    index = 0
    after_double_dash = False
    while index < len(tokens):
        token = tokens[index]
        if after_double_dash:
            normalized.append(token)
            index += 1
            continue
        if token == "--":
            after_double_dash = True
            normalized.append(token)
            index += 1
            continue
        if (
            token == "--option"
            and index + 1 < len(tokens)
            and tokens[index + 1] in ("--no_title", "--no-title")
        ):
            index += 1
            continue
        normalized.append(token)
        index += 1
    return normalized


def main(profile="k_pop"):
    config = settings(profile)
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parent
    parser.add_argument("option", nargs="?", choices=("1", "2", "3"), help="1: 한 곡만, 2: 1시간 반복만, 3: 없는 가사 JSON만, 생략: 영상 둘 다 만들어요")
    parser.add_argument("--folder", type=Path, default=root / config["input_folder"], help=f"음원과 이미지가 있는 폴더 (기본: {config['input_folder']})")
    parser.add_argument("--dry-run", action="store_true", help="파일과 길이만 확인해요. 다운로드·번역·파일 저장은 하지 않아요")
    parser.add_argument("--prepare-only", action="store_true", help="가사 JSON만 준비해요")
    length = parser.add_mutually_exclusive_group()
    length.add_argument("--option", choices=("1", "2", "3"), dest="named_option", help="1: 한 곡만, 2: 1시간 반복만, 3: 없는 가사 JSON만")
    length.add_argument("--single-pass", action="store_const", const="1", dest="named_option", help="옵션 1과 같아요")
    length.add_argument("--repeat-hour", action="store_const", const="2", dest="named_option", help="옵션 2와 같아요")
    parser.add_argument("--no_title", "--no-title", action="store_true", dest="no_title",
                        help="앞부분 인트로 제목과 부제를 표시하지 않아요 (--option --no_title 형식도 지원해요)")
    parser.add_argument("--force", action="store_true", help="기존 MP4를 새로 만들어요. 가사 JSON은 재사용해요")
    parser.add_argument("--offline", action="store_true", help="가사 인식과 자동 번역 없이 실행해요")
    parser.add_argument("--font", type=Path, help="가사에 사용할 폰트 파일 경로예요")
    parser.add_argument("--rect", type=parse_rect, default=tuple(config["rect"]), help="가사 영역 x,y,너비,높이 비율")
    parser.add_argument("--model", default=config["model"], help="Whisper 모델 이름 또는 로컬 모델 폴더")
    parser.add_argument("--device", default=config["device"], choices=("cpu", "cuda", "auto"))
    parser.add_argument("--compute-type", default=config["compute_type"])
    parser.add_argument("--translation-backend", choices=("local", "google"), default=config["translation_backend"],
                        help="가사 번역 방식 (기본: PC에서 번역, google: Google 번역으로 전송)")
    args = parser.parse_args(normalize_cli_args())
    if args.option and args.named_option:
        parser.error("숫자 옵션과 --option/--single-pass/--repeat-hour 중 하나만 사용해 주세요.")
    args.output_option = args.option or args.named_option
    if args.output_option == "3":
        print("[시작] 옵션 3: 가사 JSON만 만들어요. 이미 있는 JSON은 건너뛰어요.", flush=True)
    elif args.prepare_only:
        print("[시작] 가사 JSON만 준비해요. 기존 JSON의 빈 번역은 이어서 채워요.", flush=True)
    elif args.output_option == "1":
        print("[시작] 옵션 1. 한 곡 MP4만 만들어요.", flush=True)
    else:
        minutes = config["repeat_duration_seconds"] / 60
        gap = config["repeat_gap_seconds"]
        if args.output_option == "2":
            print(f"[시작] 옵션 2: 곡 전체를 반복해 {minutes:g}분을 넘는 MP4만 만들어요. 곡 사이에는 {gap}초 무음을 넣어요.", flush=True)
        else:
            print(f"[시작] 기본 실행: 한 곡 MP4와 {minutes:g}분을 넘는 반복 MP4를 모두 만들어요. 곡 사이에는 {gap}초 무음을 넣어요.", flush=True)
    if args.no_title:
        print("[옵션] 인트로 제목을 표시하지 않아요.", flush=True)
    if args.dry_run:
        print("[미리 확인] 실제 파일은 만들지 않아요.", flush=True)
    config["translation_backend"] = args.translation_backend
    folder = args.folder.resolve()
    json_only = args.output_option == "3"
    pairs = ([(path, None) for path in sorted(folder.iterdir(), key=lambda path: path.name.casefold())
              if path.is_file() and path.suffix.lower() == ".mp3"] if json_only else list(matching_pairs(folder)))
    if not pairs:
        print("MP3 파일이 없어요." if json_only else "이름이 같은 MP3와 PNG/JPG 파일이 없어요.")
        return 0
    ffmpeg = None if json_only else find_ffmpeg()
    result = root / config["output_folder"]
    if not args.dry_run and not json_only:
        result.mkdir(parents=True, exist_ok=True)
    failed = False
    for mp3, image in pairs:
        try:
            create_outputs(ffmpeg, mp3, image, result, args, config)
        except Exception as exc:
            failed = True
            print(f"만들지 못했어요: {mp3.name}\n{exc}", file=sys.stderr)
    return int(failed)
