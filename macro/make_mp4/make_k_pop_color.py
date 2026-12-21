"""멤버별 색상을 적용한 16:9 컬러 코디드 가사 MP4 영상을 만들어요."""

import argparse
from colorsys import hsv_to_rgb
from dataclasses import dataclass
from decimal import Decimal
import hashlib
from pathlib import Path
import random
import re
import sys
import tempfile

from lyrics_video import (
    cue_display_languages,
    decode_wav,
    encode_timeline,
    find_font,
    normalized_lyric_text,
    normalize_track,
    read_lyrics_data,
    repeat_video,
    settings,
    validate_cues,
)
from make_mp4 import find_ffmpeg, global_number


if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def color_settings():
    """전역 상수에서 컬러 코디드 가사 영상 설정을 불러와요."""
    return settings("k_pop_color")


def find_lyrics_json(mp3):
    """음원과 같은 이름의 .lyrics.json 또는 .json 파일을 찾아요."""
    for suffix in (".lyrics.json", ".json"):
        candidate = mp3.with_suffix(suffix)
        if candidate.is_file():
            return candidate
    return None


def matching_color_tracks(folder):
    """입력 폴더에서 가사 JSON과 짝이 맞는 MP3 목록을 찾아요."""
    if not folder.is_dir():
        raise ValueError(f"입력 폴더를 찾을 수 없어요. 경로를 확인해 주세요: {folder}")
    tracks = []
    for path in sorted(folder.iterdir(), key=lambda item: (item.name.casefold(), item.name)):
        if not path.is_file() or path.suffix.lower() != ".mp3":
            continue
        lyrics_path = find_lyrics_json(path)
        if lyrics_path is None:
            print(f"가사 JSON이 없어 건너뛰어요: {path.name}", flush=True)
            continue
        tracks.append((path, lyrics_path))
    return tracks


def is_all_member_token(token, config):
    """전체 멤버 합창을 뜻하는 표시인지 확인해요."""
    all_tokens = {item.strip().casefold() for item in config["all_member_tokens"]}
    return token.strip().casefold() in all_tokens


def normalize_member_tokens(raw_members, cue_index=None):
    """가사 구간의 members 항목을 공백이 정리된 문자열 목록으로 바꿔요."""
    if raw_members is None:
        return []
    if isinstance(raw_members, str):
        items = [raw_members]
    elif isinstance(raw_members, list):
        items = raw_members
    else:
        location = f"{cue_index}번째 가사의 " if cue_index is not None else ""
        raise ValueError(f"{location}members는 문자열 목록이어야 해요.")
    tokens = []
    for item in items:
        if not isinstance(item, str):
            location = f"{cue_index}번째 가사의 " if cue_index is not None else ""
            raise ValueError(f"{location}members 항목은 문자열이어야 해요.")
        cleaned = item.strip()
        if cleaned:
            tokens.append(cleaned)
    return tokens


def collect_song_members(data, cues, config):
    """JSON에서 이 곡에 등장하는 멤버 목록을 순서대로 모아요."""
    ordered = []
    seen = set()

    def add(name):
        if is_all_member_token(name, config):
            return
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(name)

    top_members = normalize_member_tokens(data.get("members"))
    if top_members:
        for name in top_members:
            add(name)
        for index, cue in enumerate(cues, start=1):
            for name in normalize_member_tokens(cue.get("members"), cue_index=index):
                add(name)
    else:
        found = {}
        for index, cue in enumerate(cues, start=1):
            for name in normalize_member_tokens(cue.get("members"), cue_index=index):
                if is_all_member_token(name, config):
                    continue
                found.setdefault(name.casefold(), name)
        ordered = [found[key] for key in sorted(found)]

    if not ordered:
        raise ValueError("JSON에서 멤버 이름을 찾을 수 없어요. 각 가사의 members 항목을 확인해 주세요.")
    return ordered


def resolve_cue_members(raw_members, song_members, config, cue_index=None):
    """현재 구간을 부르는 멤버 목록과 전체 합창 여부를 계산해요."""
    tokens = normalize_member_tokens(raw_members, cue_index=cue_index)
    if not tokens:
        return [], False
    if any(is_all_member_token(token, config) for token in tokens):
        return list(song_members), True
    lookup = {name.casefold(): name for name in song_members}
    active = []
    seen = set()
    for token in tokens:
        canonical = lookup.get(token.casefold(), token)
        key = canonical.casefold()
        if key not in seen:
            seen.add(key)
            active.append(canonical)
    return active, False


def split_member_name(member_name):
    """'한글 - 영어' 형식의 멤버 이름을 (한글, 영어)로 나눠요."""
    parts = re.split(r"\s*-\s*", member_name.strip(), maxsplit=1)
    if len(parts) == 2 and parts[0] and parts[1]:
        return parts[0], parts[1]
    return member_name.strip(), ""


def find_member_image(images_folder, member_name, config):
    """멤버 이름과 일치하는 사진 파일을 이미지 폴더에서 찾아요."""
    if not images_folder.is_dir():
        raise FileNotFoundError(f"멤버 사진 폴더를 찾을 수 없어요: {images_folder}")
    extensions = [ext.lower() for ext in config["member_image_extensions"]]
    for ext in extensions:
        direct = images_folder / f"{member_name}{ext}"
        if direct.is_file():
            return direct
    target = member_name.casefold()
    by_ext = {}
    for file in images_folder.iterdir():
        if file.is_file() and file.stem.casefold() == target and file.suffix.lower() in extensions:
            by_ext.setdefault(file.suffix.lower(), file)
    for ext in extensions:
        if ext in by_ext:
            return by_ext[ext]
    raise FileNotFoundError(f"멤버 사진을 찾을 수 없어요: {images_folder / (member_name + extensions[0])}")


def relative_luminance(rgb):
    """흰 배경 대비 가독성과 검은색 구분을 판단하는 상대 휘도를 계산해요."""
    def linear(channel):
        normalized = channel / 255.0
        return normalized / 12.92 if normalized <= 0.03928 else ((normalized + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def hsv_color_with_luminance(hue_degrees, saturation, target_luminance):
    """색상과 채도를 유지하면서 목표 휘도에 가장 가까운 선명한 RGB 색을 만들어요."""
    hue = (hue_degrees % 360.0) / 360.0
    low, high = 0.42, 0.96
    best_rgb = (128, 64, 64)
    best_diff = float("inf")
    for _ in range(20):
        mid = (low + high) / 2.0
        rgb = tuple(round(channel * 255) for channel in hsv_to_rgb(hue, saturation, mid))
        lum = relative_luminance(rgb)
        diff = abs(lum - target_luminance)
        if diff < best_diff:
            best_diff = diff
            best_rgb = rgb
        if lum < target_luminance:
            low = mid
        else:
            high = mid
    return best_rgb


def song_color_seed(song_key, explicit_seed=None):
    """곡별 고유 문자열로 재현 가능한 랜덤 시드를 만들어요."""
    if explicit_seed is not None:
        return int(explicit_seed)
    return int.from_bytes(hashlib.sha256(song_key.encode("utf-8")).digest()[:8], "big")


def assign_member_colors(members, config, seed):
    """곡별 랜덤 시드로 멤버마다 뚜렷하게 구분되는 비검정 색상을 배정해요."""
    rng = random.Random(seed)
    count = len(members)
    base_hue = rng.uniform(0.0, 360.0)
    sector = 360.0 / count
    jitter = sector * config["member_color_hue_jitter_ratio"]
    sat_min, sat_max = config["member_color_saturation_range"]
    lum_min, lum_max = config["member_color_luminance_range"]

    colors = []
    for index in range(count):
        hue = (base_hue + index * sector + rng.uniform(-jitter, jitter)) % 360.0
        saturation = rng.uniform(sat_min, sat_max)
        if count > 6:
            # 인원이 많을 때는 인접 색상의 명도를 번갈아 조절해 구분감을 높여요.
            mid = (lum_min + lum_max) / 2.0
            target_lum = rng.uniform(lum_min, mid) if index % 2 == 0 else rng.uniform(mid, lum_max)
        else:
            target_lum = rng.uniform(lum_min, lum_max)
        colors.append(hsv_color_with_luminance(hue, saturation, target_lum))

    rng.shuffle(colors)
    return dict(zip(members, colors))


def rgb_to_hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def mix_rgb(base_rgb, target_rgb, ratio):
    """두 RGB 색상을 ratio(0~1) 비율로 섞어요."""
    clamped = max(0.0, min(1.0, float(ratio)))
    return tuple(round(a * (1.0 - clamped) + b * clamped) for a, b in zip(base_rgb, target_rgb))


def scale_rgb(base_rgb, factor):
    """RGB 색상의 밝기를 배율만큼 조절해요."""
    return tuple(max(0, min(255, round(channel * factor))) for channel in base_rgb)


def create_bling_gradient_box(width, height, base_rgb, highlight_mix, shadow_scale):
    """멤버 색상으로 대각선 광택이 흐르는 블링블링한 그라데이션 이미지를 만들어요."""
    import numpy as np
    from PIL import Image

    w = max(1, int(width))
    h = max(1, int(height))
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    diag = xs * 0.62 + ys * 0.38

    deep = np.array(scale_rgb(base_rgb, shadow_scale), dtype=np.float32)
    mid_deep = np.array(scale_rgb(base_rgb, (1.0 + shadow_scale) / 2.0), dtype=np.float32)
    base = np.array(base_rgb, dtype=np.float32)
    bright = np.array(mix_rgb(base_rgb, (255, 255, 255), highlight_mix), dtype=np.float32)
    bright_soft = np.array(mix_rgb(base_rgb, (255, 255, 255), highlight_mix * 0.88), dtype=np.float32)

    stops = np.array([0.0, 0.16, 0.30, 0.45, 0.60, 0.76, 0.90, 1.0], dtype=np.float32)
    palette = np.stack([deep, base, bright, base, mid_deep, bright_soft, base, deep], axis=0)

    out = np.empty((h, w, 3), dtype=np.float32)
    for channel in range(3):
        out[:, :, channel] = np.interp(diag, stops, palette[:, channel])

    # 미세한 사선 광택 물결을 더해 메탈릭한 반짝임 느낌을 살려요.
    shimmer = np.sin((xs * 3.0 - ys * 2.0) * np.pi) * 10.0 * highlight_mix
    out = np.clip(out + shimmer[:, :, None], 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def apply_active_inner_glow(image, base_rgb, border_w, glow_px, max_opacity):
    """활성 멤버 사진 안쪽 가장자리에 멤버 색상의 은은한 광채를 입혀요."""
    import numpy as np
    from PIL import Image

    if glow_px <= 0 or max_opacity <= 0:
        return image
    w, h = image.size
    inner_l = border_w
    inner_t = border_w
    inner_r = w - border_w - 1
    inner_b = h - border_w - 1
    if inner_r <= inner_l or inner_b <= inner_t:
        return image

    xs = np.arange(w, dtype=np.float32)[None, :]
    ys = np.arange(h, dtype=np.float32)[:, None]
    dist_left = xs - inner_l
    dist_right = inner_r - xs
    dist_top = ys - inner_t
    dist_bottom = inner_b - ys
    min_dist = np.minimum(np.minimum(dist_left, dist_right), np.minimum(dist_top, dist_bottom))

    inside = min_dist >= 0
    strength = np.where(inside, np.clip(1.0 - min_dist / float(glow_px), 0.0, 1.0) ** 2.0, 0.0)
    alpha = np.clip(strength * max_opacity * 255.0, 0.0, 255.0).astype(np.uint8)

    glow_tint = mix_rgb(base_rgb, (255, 255, 255), 0.42)
    overlay = np.zeros((h, w, 4), dtype=np.uint8)
    overlay[:, :, 0] = glow_tint[0]
    overlay[:, :, 1] = glow_tint[1]
    overlay[:, :, 2] = glow_tint[2]
    overlay[:, :, 3] = alpha
    return Image.alpha_composite(image.convert("RGBA"), Image.fromarray(overlay, mode="RGBA")).convert("RGB")


def draw_four_point_sparkle(overlay, cx, cy, radius, tint_rgb, opacity):
    """활성 테두리 위에 4각 별빛 반짝이와 은은한 빛 번짐을 그려요."""
    import numpy as np
    from PIL import Image, ImageDraw

    if radius <= 1 or opacity <= 0:
        return
    halo_r = int(round(radius * 1.45))
    size = halo_r * 2 + 1
    yy, xx = np.mgrid[-halo_r:halo_r + 1, -halo_r:halo_r + 1].astype(np.float32)
    dist = np.sqrt(xx * xx + yy * yy) / max(1.0, float(halo_r))
    halo_alpha = np.clip((np.clip(1.0 - dist, 0.0, 1.0) ** 2.6) * 255.0 * opacity * 0.65, 0.0, 255.0).astype(np.uint8)
    halo_rgba = np.zeros((size, size, 4), dtype=np.uint8)
    halo_tint = mix_rgb(tint_rgb, (255, 255, 255), 0.72)
    halo_rgba[:, :, 0] = halo_tint[0]
    halo_rgba[:, :, 1] = halo_tint[1]
    halo_rgba[:, :, 2] = halo_tint[2]
    halo_rgba[:, :, 3] = halo_alpha
    halo_img = Image.fromarray(halo_rgba, mode="RGBA")
    dest_x = round(cx) - halo_r
    dest_y = round(cy) - halo_r
    src_x = max(0, -dest_x)
    src_y = max(0, -dest_y)
    paste_x = max(0, dest_x)
    paste_y = max(0, dest_y)
    if paste_x < overlay.width and paste_y < overlay.height:
        max_w = min(halo_img.width - src_x, overlay.width - paste_x)
        max_h = min(halo_img.height - src_y, overlay.height - paste_y)
        if max_w > 0 and max_h > 0:
            cropped_halo = halo_img.crop((src_x, src_y, src_x + max_w, src_y + max_h))
            overlay.alpha_composite(cropped_halo, (paste_x, paste_y))

    draw = ImageDraw.Draw(overlay)
    core_w = max(1.6, radius * 0.19)
    star_points = [
        (cx, cy - radius),
        (cx + core_w, cy - core_w),
        (cx + radius, cy),
        (cx + core_w, cy + core_w),
        (cx, cy + radius),
        (cx - core_w, cy + core_w),
        (cx - radius, cy),
        (cx - core_w, cy - core_w),
    ]
    star_alpha = round(255 * opacity)
    draw.polygon(star_points, fill=(255, 255, 255, star_alpha))
    diag_r = radius * 0.42
    diag_w = max(1.0, radius * 0.11)
    diag_points = [
        (cx - diag_r, cy - diag_r),
        (cx, cy - diag_w),
        (cx + diag_r, cy - diag_r),
        (cx + diag_w, cy),
        (cx + diag_r, cy + diag_r),
        (cx, cy + diag_w),
        (cx - diag_r, cy + diag_r),
        (cx - diag_w, cy),
    ]
    draw.polygon(diag_points, fill=(255, 255, 255, round(star_alpha * 0.72)))


def apply_active_bling_frame(card, base_rgb, config):
    """활성 멤버 카드에 삐져나오지 않는 블링블링한 그라데이션 테두리를 그려요."""
    from PIL import Image, ImageDraw

    w, h = card.size
    border_w = config["active_border_width_px"]
    gradient = create_bling_gradient_box(
        w,
        h,
        base_rgb,
        config["active_border_highlight_mix"],
        config["active_border_shadow_scale"],
    )
    mask = Image.new("L", (w, h), 255)
    mask_draw = ImageDraw.Draw(mask)
    if w > border_w * 2 and h > border_w * 2:
        mask_draw.rectangle((border_w, border_w, w - border_w - 1, h - border_w - 1), fill=0)

    framed = card.copy()
    framed.paste(gradient, (0, 0), mask)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rim_alpha = round(255 * config["active_border_inner_rim_opacity"])
    if rim_alpha > 0 and w > border_w * 2 and h > border_w * 2:
        rim_color = (*mix_rgb(base_rgb, (255, 255, 255), 0.85), rim_alpha)
        draw.rectangle(
            (border_w - 2, border_w - 2, w - border_w + 1, h - border_w + 1),
            outline=rim_color,
            width=2,
        )

    return Image.alpha_composite(framed.convert("RGBA"), overlay).convert("RGB")


def draw_active_frame_sparkles(canvas, slots, active_set, member_colors, photo_h, config):
    """반짝이 별빛을 전체 캔버스 최상위 레이어에 그려 테두리 바깥으로도 자연스럽게 빛나게 해요."""
    from PIL import Image

    sparkle_count = int(config["active_sparkle_count"])
    sparkle_opacity = config["active_sparkle_opacity"]
    if sparkle_count <= 0 or sparkle_opacity <= 0 or not active_set:
        return canvas

    width, height = canvas.size
    border_w = config["active_border_width_px"]
    half_b = border_w / 2.0
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    for member, left, right in slots:
        if member not in active_set:
            continue
        slot_w = right - left
        base_rgb = member_colors[member]
        # 영상 바깥 모서리(0, width)에 닿는 변은 별끝이 잘리지 않게 안쪽 경계에 맞춰요.
        left_x = border_w if left == 0 else left + half_b
        right_x = right - border_w if right >= width else right - half_b
        top_y = border_w
        bottom_y = photo_h - half_b
        candidates = [
            (left + slot_w * 0.24, top_y, border_w * 1.15),
            (right_x, photo_h * 0.26, border_w * 1.30),
            (left_x, photo_h * 0.62, border_w * 1.15),
            (left + slot_w * 0.78, bottom_y, border_w * 1.25),
            (right_x, photo_h * 0.78, border_w * 1.00),
            (left_x, photo_h * 0.18, border_w * 0.95),
        ]
        for cx, cy, radius in candidates[:sparkle_count]:
            draw_four_point_sparkle(overlay, cx, cy, radius, base_rgb, sparkle_opacity)

    return Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")


def draw_glossy_divider_bar(canvas, left, top, right, bottom, base_rgb, config):
    """가로 강조 바를 삐져나오지 않고 은은한 광택 그라데이션으로 채워요."""
    import numpy as np
    from PIL import Image

    w = right - left
    h = bottom - top
    if w <= 0 or h <= 0:
        return
    gloss_mix = config["divider_bar_gloss_mix"]
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    # 상단 하이라이트 + 가로로 흐르는 진주빛 광택을 조합해요.
    top_bevel = ((1.0 - ys) ** 2.2) * 0.45
    wave = (0.5 + 0.5 * np.sin((xs * 2.5 - 0.35) * np.pi)) ** 2.0 * 0.55
    sheen = np.clip((top_bevel + wave) * gloss_mix, 0.0, 0.75)

    base = np.array(base_rgb, dtype=np.float32)[None, None, :]
    white = np.array([255.0, 255.0, 255.0], dtype=np.float32)[None, None, :]
    deep_factor = 1.0 - (ys ** 1.8) * 0.16
    bar = base * deep_factor[:, :, None] * (1.0 - sheen[:, :, None]) + white * sheen[:, :, None]
    bar_img = Image.fromarray(np.clip(bar, 0.0, 255.0).astype(np.uint8), mode="RGB")
    canvas.paste(bar_img, (left, top))


def apply_bottom_vignette(image, height_ratio, max_opacity):
    """사진 하단에 은은한 어두운 그라데이션을 깔아 이름 글자가 잘 보이게 해요."""
    from PIL import Image

    vignette_h = max(1, round(image.height * height_ratio))
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    start_y = image.height - vignette_h
    strip = Image.new("RGBA", (1, vignette_h))
    strip_pixels = []
    for row in range(vignette_h):
        progress = row / max(1, vignette_h - 1)
        alpha = round(255 * max_opacity * (progress ** 1.6))
        strip_pixels.append((0, 0, 0, alpha))
    strip.putdata(strip_pixels)
    overlay.paste(strip.resize((image.width, vignette_h), Image.Resampling.NEAREST), (0, start_y))
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def fit_single_line_font(text, font_path, max_size, min_size, max_width):
    """텍스트가 지정 너비 안에 들어가도록 폰트 크기를 맞춰요."""
    from PIL import ImageFont

    for size in range(max_size, min_size - 1, -1):
        font = ImageFont.truetype(font_path, size)
        if font.getlength(text) <= max_width:
            return font
    return ImageFont.truetype(font_path, min_size)


def draw_member_name(card, member_name, member_color, font_path, config):
    """멤버 사진 하단에 한글 이름과 그 아래 영어 이름을 멤버 색상 외곽선으로 적어요."""
    from PIL import ImageColor, ImageDraw

    draw = ImageDraw.Draw(card)
    ko_name, en_name = split_member_name(member_name)
    canvas_height = config["height"]
    border_w = config["active_border_width_px"]
    side_padding = border_w + max(10, round(card.width * 0.05))
    max_text_width = max(20, card.width - side_padding * 2)
    min_size = config["member_name_min_font_px"]

    ko_max = max(min_size, round(canvas_height * config["member_ko_font_ratio"]))
    en_max = max(min_size, round(canvas_height * config["member_en_font_ratio"]))
    ko_font = fit_single_line_font(ko_name, font_path, ko_max, min_size, max_text_width)
    en_font = fit_single_line_font(en_name, font_path, en_max, min_size, max_text_width) if en_name else None

    ko_stroke = max(config["member_name_min_stroke_px"], round(ko_font.size * config["member_name_stroke_ratio"]))
    en_stroke = (
        max(config["member_name_min_stroke_px"], round(en_font.size * config["member_name_stroke_ratio"]))
        if en_font is not None else 0
    )

    ko_box = draw.textbbox((0, 0), ko_name, font=ko_font, anchor="mt", stroke_width=ko_stroke)
    ko_height = ko_box[3] - ko_box[1]
    en_height = 0
    gap = 0
    if en_font is not None:
        en_box = draw.textbbox((0, 0), en_name, font=en_font, anchor="mt", stroke_width=en_stroke)
        en_height = en_box[3] - en_box[1]
        gap = round(ko_font.size * config["member_name_gap_ratio"])

    total_height = ko_height + gap + en_height
    bottom_anchor = card.height - border_w - config["member_name_bottom_margin_px"]
    top_y = max(border_w, bottom_anchor - total_height)
    center_x = card.width / 2
    fill_color = ImageColor.getrgb(config["member_name_fill_color"])

    draw.text(
        (center_x, top_y - ko_box[1]),
        ko_name,
        font=ko_font,
        anchor="mt",
        fill=fill_color,
        stroke_width=ko_stroke,
        stroke_fill=member_color,
    )
    if en_font is not None:
        en_y = top_y + ko_height + gap - en_box[1]
        draw.text(
            (center_x, en_y),
            en_name,
            font=en_font,
            anchor="mt",
            fill=fill_color,
            stroke_width=en_stroke,
            stroke_fill=member_color,
        )


@dataclass(frozen=True)
class MemberCardSet:
    """멤버 한 명의 활성(컬러+테두리)·비활성(흑백)·인트로(컬러) 카드 묶음이에요."""

    active: object
    gray: object
    intro: object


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


def choose_title_style(title, config, fallback_font_path, seed):
    """곡별 랜덤 시드로 과하지 않고 세련된 인트로 제목 글꼴과 2색 그라데이션을 골라요."""
    from PIL import ImageColor

    rng = random.Random(seed ^ 0x5A3C9E17)
    has_non_ascii = any(ord(ch) > 127 for ch in title)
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
    palette_hex = rng.choice(config["title_gradient_palettes"])
    color_a = ImageColor.getrgb(palette_hex[0])
    color_b = ImageColor.getrgb(palette_hex[1])
    direction = rng.choice(("horizontal", "diagonal", "vertical", "center_glow"))
    return {
        "title_font_path": title_font_path,
        "subtitle_font_path": subtitle_font_path,
        "color_a": color_a,
        "color_b": color_b,
        "direction": direction,
    }


def draw_two_tone_divider_bar(canvas, top, bottom, color_a, color_b, config):
    """인트로 가로 강조 바를 제목 팔레트의 2색 광택 그라데이션으로 채워요."""
    import numpy as np
    from PIL import Image

    w = canvas.width
    h = bottom - top
    if w <= 0 or h <= 0:
        return
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    ca = np.array(color_a, dtype=np.float32)[None, None, :]
    cb = np.array(color_b, dtype=np.float32)[None, None, :]
    base = ca * (1.0 - xs[:, :, None]) + cb * xs[:, :, None]

    gloss_mix = config["divider_bar_gloss_mix"] * 0.65
    top_bevel = ((1.0 - ys) ** 2.2) * gloss_mix
    white = np.array([255.0, 255.0, 255.0], dtype=np.float32)[None, None, :]
    bar = base * (1.0 - top_bevel[:, :, None]) + white * top_bevel[:, :, None]
    canvas.paste(Image.fromarray(np.clip(bar, 0.0, 255.0).astype(np.uint8), mode="RGB"), (0, top))


def render_gradient_title_layer(text, font, color_a, color_b, direction, config):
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
        shadow_alpha = shadow_mask.point(lambda value: round(value * shadow_opacity))
        shadow_color = mix_rgb(color_a, (0, 0, 0), 0.65)
        shadow_img = Image.new("RGBA", (layer_w, layer_h), (*shadow_color, 255))
        shadow_img.putalpha(shadow_alpha)
        result = Image.alpha_composite(result, shadow_img)

    if extrude_depth > 0:
        extrude_color = mix_rgb(color_a, (0, 0, 0), 0.48)
        for step in range(extrude_depth, 0, -1):
            step_alpha = round(255 * (0.42 + 0.38 * (1.0 - (step - 1) / max(1, extrude_depth))))
            step_mask = Image.new("L", (layer_w, layer_h), 0)
            step_mask.paste(mask, (round(step * 0.5), step))
            step_layer = Image.new("RGBA", (layer_w, layer_h), (*extrude_color, 255))
            step_layer.putalpha(step_mask.point(lambda value, a=step_alpha: round(value * a / 255.0)))
            result = Image.alpha_composite(result, step_layer)

    result = Image.alpha_composite(result, grad_img)
    return result, pad, text_w, text_h


def render_tracked_subtitle_layer(text, font, fill_rgb, tracking_px, config):
    """자간을 맞춘 부제(COLOR CODED LYRICS)에 입체감 있는 그림자를 입힌 RGBA 레이어를 만들어요."""
    from PIL import Image, ImageDraw, ImageFilter

    probe = ImageDraw.Draw(Image.new("L", (1, 1), 0))
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0)), 0, 1, 1

    glyph_boxes = [probe.textbbox((0, 0), ch, font=font, anchor="lt") for ch in text]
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
        mask_draw.text((cursor_x, draw_y), ch, font=font, anchor="lt", fill=255)
        cursor_x += ch_w + tracking_px

    result = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    if shadow_opacity > 0:
        shadow_mask = Image.new("L", (layer_w, layer_h), 0)
        shadow_mask.paste(mask, (round(shadow_offset * 0.55), shadow_offset))
        if shadow_blur > 0:
            shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        shadow_alpha = shadow_mask.point(lambda value: round(value * shadow_opacity))
        shadow_color = mix_rgb(fill_rgb, (0, 0, 0), 0.65)
        shadow_img = Image.new("RGBA", (layer_w, layer_h), (*shadow_color, 255))
        shadow_img.putalpha(shadow_alpha)
        result = Image.alpha_composite(result, shadow_img)

    if extrude_depth > 0:
        extrude_color = mix_rgb(fill_rgb, (0, 0, 0), 0.45)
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


def render_intro_frame(slots, cards, title, font_path, config, *, seed=0, sign_overlay=None):
    """최초 가사 시작 전 노래 제목과 COLOR CODED LYRICS를 보여 주는 인트로 프레임을 그려요."""
    from PIL import Image, ImageColor, ImageDraw, ImageFont

    width = config["width"]
    height = config["height"]
    top_half_y = round(height * config["top_half_ratio"])
    bar_h = config["divider_bar_height_px"]
    photo_h = top_half_y - bar_h
    bg_rgb = ImageColor.getrgb(config["background_color"])

    style = choose_title_style(title, config, font_path, seed)
    color_a = style["color_a"]
    color_b = style["color_b"]

    canvas = Image.new("RGB", (width, height), bg_rgb)
    for member, left, _ in slots:
        canvas.paste(cards[member].intro, (left, 0))

    draw = ImageDraw.Draw(canvas)
    divider_w = config["member_divider_width_px"]
    if divider_w > 0:
        half_div = divider_w // 2
        for _, left, _ in slots[1:]:
            draw.rectangle((left - half_div, 0, left - half_div + divider_w - 1, photo_h - 1), fill=bg_rgb)

    wash_color = mix_rgb(color_a, color_b, 0.35)
    draw_bottom_gradient(
        canvas,
        top_half_y,
        config["bottom_gradient_height_px"],
        wash_color,
        bg_rgb,
        config["bottom_gradient_opacity"] * 0.72,
    )
    draw_two_tone_divider_bar(canvas, photo_h, top_half_y, color_a, color_b, config)

    pad_x = round(width * config["title_padding_x_ratio"])
    max_title_w = width - pad_x * 2
    max_title_size = max(24, round(height * config["title_max_font_ratio"]))
    min_title_size = max(16, round(height * config["title_min_font_ratio"]))
    title_font = fit_single_line_font(title, style["title_font_path"], max_title_size, min_title_size, max_title_w)

    subtitle = config["title_subtitle_text"]
    subtitle_size = max(18, round(height * config["title_subtitle_font_ratio"]))
    subtitle_font = ImageFont.truetype(style["subtitle_font_path"], subtitle_size)
    tracking_px = round(subtitle_size * config["title_subtitle_tracking_ratio"])

    title_layer, pad, text_w, text_h = render_gradient_title_layer(
        title,
        title_font,
        color_a,
        color_b,
        style["direction"],
        config,
    )
    sub_layer, sub_pad, sub_w, sub_h = render_tracked_subtitle_layer(
        subtitle,
        subtitle_font,
        color_a,
        tracking_px,
        config,
    )
    gap = int(config["title_subtitle_gap_px"])

    area_top = top_half_y + config["lyric_padding_top_px"]
    area_bottom = height - config["lyric_padding_bottom_px"]
    block_h = text_h + gap + sub_h
    block_top = area_top + (area_bottom - area_top - block_h) / 2.0

    title_x = round(width / 2.0 - text_w / 2.0) - pad
    title_y = round(block_top) - pad
    sub_x = round(width / 2.0 - sub_w / 2.0) - sub_pad
    sub_y = round(block_top + text_h + gap) - sub_pad

    canvas_rgba = canvas.convert("RGBA")
    canvas_rgba.alpha_composite(title_layer, (title_x, title_y))
    canvas_rgba.alpha_composite(sub_layer, (sub_x, sub_y))
    canvas = canvas_rgba.convert("RGB")

    if sign_overlay is not None:
        sign_x = max(0, width - sign_overlay.width - config["sign_margin_right_px"])
        sign_y = max(0, height - sign_overlay.height - config["sign_margin_bottom_px"])
        canvas.paste(sign_overlay, (sign_x, sign_y), sign_overlay)

    return canvas


def build_member_cards(members, member_colors, images_folder, font_path, config):
    """멤버별 컬러·흑백 초상화 카드를 미리 만들어 프레임 렌더링 속도를 높여요."""
    from PIL import Image, ImageOps

    width = config["width"]
    height = config["height"]
    top_half_y = round(height * config["top_half_ratio"])
    photo_h = top_half_y - config["divider_bar_height_px"]
    count = len(members)
    cards = {}
    slots = []

    for index, member in enumerate(members):
        left = round(index * width / count)
        right = round((index + 1) * width / count)
        slot_w = right - left
        image_path = find_member_image(images_folder, member, config)
        with Image.open(image_path) as opened:
            fitted = ImageOps.fit(
                ImageOps.exif_transpose(opened).convert("RGB"),
                (slot_w, photo_h),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, config["portrait_crop_center_y"]),
            )
        intro_card = apply_bottom_vignette(
            fitted,
            config["member_name_vignette_ratio"],
            config["member_name_vignette_opacity"],
        )
        color_card = apply_active_inner_glow(
            intro_card.copy(),
            member_colors[member],
            config["active_border_width_px"],
            config["active_inner_glow_px"],
            config["active_inner_glow_opacity"],
        )
        gray_card = apply_bottom_vignette(
            ImageOps.grayscale(fitted).convert("RGB"),
            config["member_name_vignette_ratio"],
            config["member_name_vignette_opacity"],
        )
        draw_member_name(intro_card, member, member_colors[member], font_path, config)
        draw_member_name(color_card, member, member_colors[member], font_path, config)
        color_card = apply_active_bling_frame(color_card, member_colors[member], config)
        draw_member_name(gray_card, member, member_colors[member], font_path, config)
        cards[member] = MemberCardSet(active=color_card, gray=gray_card, intro=intro_card)
        slots.append((member, left, right))

    return slots, cards


def color_cue_languages(cue, config):
    """한 가사 구간에서 하단에 표시할 언어 순서를 정하고 중복 문장을 없애요."""
    languages = list(cue_display_languages(cue, config))
    romanization = config.get("romanization_language")
    source = config["source_language"]
    target = config["target_language"]
    if romanization and romanization in languages:
        rom_norm = normalized_lyric_text(cue[romanization])
        if rom_norm in (normalized_lyric_text(cue[source]), normalized_lyric_text(cue[target])):
            languages.remove(romanization)
    return tuple(languages)


def measure_language_group(text, font_path, font_size, config):
    """한 언어의 줄 목록과 높이를 계산해요."""
    from PIL import ImageFont

    font = ImageFont.truetype(font_path, font_size)
    style = config.get("font_styles", {}).get(font_path, {})
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()] or [""]
    line_height_ratio = style.get("line_height_ratio")
    if line_height_ratio is None:
        ascent, descent = font.getmetrics()
        line_height = ascent + descent
    else:
        text_bottom = max(font.getbbox(line, anchor="mt")[3] for line in lines)
        line_height = max(round(font_size * line_height_ratio), text_bottom)
    line_gap = round(font_size * config["line_gap_ratio"])
    total_height = len(lines) * line_height + max(0, len(lines) - 1) * line_gap
    return lines, font, line_height, line_gap, total_height


def layout_bottom_lyrics(cue, font_path, config, max_width, max_height):
    """하단 영역에 kor·rom·eng 가사가 넘치지 않게 글자 크기와 간격을 계산해요."""
    languages = color_cue_languages(cue, config)
    source = config["source_language"]
    romanization = config.get("romanization_language")
    base_max = max(1, round(config["height"] * config["font_ratio"]))
    min_size = max(1, round(config["height"] * config["min_font_ratio"]))

    def target_size(language, base_size):
        if language == source:
            return base_size
        scale = (
            config["romanization_font_scale"]
            if language == romanization
            else config["translation_font_scale"]
        )
        return max(min_size, round(base_size * scale))

    def group_gap_for(base_size):
        if len(languages) <= 1:
            return 0
        ratio = (
            config["romanization_language_gap_ratio"]
            if romanization and romanization in languages
            else config["language_gap_ratio"]
        )
        return round(base_size * ratio)

    for base_size in range(base_max, min_size - 1, -1):
        groups = []
        fits_width = True
        for language in languages:
            start_size = target_size(language, base_size)
            fitted = None
            for font_size in range(start_size, min_size - 1, -1):
                group = measure_language_group(cue[language], font_path, font_size, config)
                lines, font, *_ = group
                if max(font.getlength(line) for line in lines) <= max_width:
                    fitted = group
                    break
            if fitted is None:
                fits_width = False
                break
            groups.append(fitted)
        if not fits_width:
            continue
        gap = group_gap_for(base_size)
        total_height = sum(group[-1] for group in groups) + gap * max(0, len(groups) - 1)
        if total_height <= max_height:
            return groups, gap, total_height

    raise ValueError("하단 가사 영역에 문장이 들어가지 않아요. JSON에서 긴 가사를 짧게 나눠 주세요.")


def draw_bottom_gradient(canvas, top_y, height_px, accent_rgb, background_rgb, max_opacity):
    """가로 강조 바 아래에 배경으로 부드럽게 녹아드는 색 번짐을 그려요."""
    from PIL import Image

    if height_px <= 0 or max_opacity <= 0:
        return
    strip = Image.new("RGB", (1, height_px))
    pixels = []
    for row in range(height_px):
        progress = row / max(1, height_px - 1)
        alpha = max_opacity * ((1.0 - progress) ** 1.6)
        blended = tuple(
            round(accent * alpha + bg * (1.0 - alpha))
            for accent, bg in zip(accent_rgb, background_rgb)
        )
        pixels.append(blended)
    strip.putdata(pixels)
    canvas.paste(strip.resize((canvas.width, height_px), Image.Resampling.NEAREST), (0, top_y))


def load_sign_overlay(config, supplied=None):
    """영상 오른쪽 아래에 붙일 싸인 PNG를 불러와 여백을 정리하고 크기를 맞춰요."""
    from PIL import Image, ImageOps

    configured = config.get("sign_image_path")
    if supplied is not None:
        sign_path = Path(supplied)
    elif configured:
        candidate = Path(configured)
        sign_path = candidate if candidate.is_absolute() else Path(__file__).resolve().parents[2] / candidate
    else:
        return None

    if not sign_path.is_file():
        raise FileNotFoundError(f"싸인 이미지 파일을 찾을 수 없어요: {sign_path}")

    with Image.open(sign_path) as opened:
        sign = ImageOps.exif_transpose(opened).convert("RGBA")
    bbox = sign.getbbox()
    if bbox is None:
        return None
    sign = sign.crop(bbox)

    target_width = max(1, round(config["width"] * config["sign_width_ratio"]))
    target_height = max(1, round(sign.height * target_width / sign.width))
    sign = sign.resize((target_width, target_height), Image.Resampling.LANCZOS)

    opacity = float(config.get("sign_opacity", 1.0))
    if opacity < 1.0:
        alpha = sign.getchannel("A").point(lambda value: round(value * max(0.0, opacity)))
        sign.putalpha(alpha)
    return sign


def render_color_frame(
    slots,
    cards,
    member_colors,
    cue,
    font_path,
    config,
    *,
    cue_index=None,
    sign_overlay=None,
):
    """특정 시점의 컬러 코디드 가사 16:9 프레임 한 장을 그려요."""
    from PIL import Image, ImageColor, ImageDraw

    width = config["width"]
    height = config["height"]
    top_half_y = round(height * config["top_half_ratio"])
    bar_h = config["divider_bar_height_px"]
    photo_h = top_half_y - bar_h
    bg_rgb = ImageColor.getrgb(config["background_color"])
    multi_rgb = ImageColor.getrgb(config["multi_member_color"])
    idle_bar_rgb = ImageColor.getrgb(config["idle_bar_color"])

    song_members = [member for member, _, _ in slots]
    if cue is None:
        active_set = set()
        accent_rgb = idle_bar_rgb
        lyric_rgb = multi_rgb
        gradient_opacity = config["multi_gradient_opacity"]
    else:
        active_list, is_all = resolve_cue_members(cue.get("members"), song_members, config, cue_index=cue_index)
        active_set = set(active_list)
        if is_all or len(active_list) != 1:
            accent_rgb = multi_rgb
            lyric_rgb = multi_rgb
            gradient_opacity = config["multi_gradient_opacity"]
        else:
            accent_rgb = member_colors[active_list[0]]
            lyric_rgb = accent_rgb
            gradient_opacity = config["bottom_gradient_opacity"]

    canvas = Image.new("RGB", (width, height), bg_rgb)
    for member, left, _ in slots:
        if member not in active_set:
            canvas.paste(cards[member].gray, (left, 0))

    draw = ImageDraw.Draw(canvas)
    divider_w = config["member_divider_width_px"]
    if divider_w > 0:
        half_div = divider_w // 2
        for _, left, _ in slots[1:]:
            draw.rectangle((left - half_div, 0, left - half_div + divider_w - 1, photo_h - 1), fill=bg_rgb)

    for member, left, _ in slots:
        if member in active_set:
            canvas.paste(cards[member].active, (left, 0))

    draw_bottom_gradient(
        canvas,
        top_half_y,
        config["bottom_gradient_height_px"],
        accent_rgb,
        bg_rgb,
        gradient_opacity,
    )
    draw_glossy_divider_bar(canvas, 0, photo_h, width, top_half_y, accent_rgb, config)

    tab_ext = config["active_tab_extension_px"]
    if len(active_set) > 1 or tab_ext > 0:
        for member, left, right in slots:
            if member not in active_set:
                continue
            draw_glossy_divider_bar(
                canvas,
                left,
                photo_h,
                right,
                top_half_y + tab_ext,
                member_colors[member],
                config,
            )

    if cue is not None:
        pad_x = round(width * config["lyric_padding_x_ratio"])
        lyric_top = top_half_y + config["lyric_padding_top_px"]
        lyric_bottom = height - config["lyric_padding_bottom_px"]
        max_width = width - pad_x * 2
        max_height = lyric_bottom - lyric_top
        groups, group_gap, total_height = layout_bottom_lyrics(cue, font_path, config, max_width, max_height)
        cursor_y = lyric_top + (max_height - total_height) / 2
        center_x = width / 2
        for lines, font, line_height, line_gap, _ in groups:
            for line in lines:
                draw.text((center_x, cursor_y), line, font=font, anchor="mt", fill=lyric_rgb)
                cursor_y += line_height + line_gap
            cursor_y += group_gap - line_gap

    if sign_overlay is not None:
        sign_x = max(0, width - sign_overlay.width - config["sign_margin_right_px"])
        sign_y = max(0, height - sign_overlay.height - config["sign_margin_bottom_px"])
        canvas.paste(sign_overlay, (sign_x, sign_y), sign_overlay)

    canvas = draw_active_frame_sparkles(canvas, slots, active_set, member_colors, photo_h, config)

    return canvas


def render_color_track_frames(
    slots,
    cards,
    member_colors,
    cues,
    duration,
    font_path,
    config,
    work,
    *,
    sign_overlay=None,
    song_title=None,
    seed=0,
):
    """곡 전체 타임라인에 맞춰 인트로·대기·가사 프레임을 생성하고 재생 시간을 연결해요."""
    idle_path = work / "idle.png"
    render_color_frame(
        slots,
        cards,
        member_colors,
        None,
        font_path,
        config,
        sign_overlay=sign_overlay,
    ).save(idle_path)

    intro_path = idle_path
    if song_title:
        intro_path = work / "intro.png"
        render_intro_frame(
            slots,
            cards,
            song_title,
            font_path,
            config,
            seed=seed,
            sign_overlay=sign_overlay,
        ).save(intro_path)

    if not cues:
        return [(intro_path, duration)]

    threshold = Decimal(str(config["idle_gap_threshold_seconds"]))
    timeline = []
    first_start = Decimal(str(cues[0]["start"]))
    if first_start > 0:
        timeline.append((intro_path, first_start))

    for index, cue in enumerate(cues):
        start = Decimal(str(cue["start"]))
        end = Decimal(str(cue["end"]))
        next_start = Decimal(str(cues[index + 1]["start"])) if index + 1 < len(cues) else duration
        cue_path = work / f"cue_{index}.png"
        render_color_frame(
            slots,
            cards,
            member_colors,
            cue,
            font_path,
            config,
            cue_index=index + 1,
            sign_overlay=sign_overlay,
        ).save(cue_path)
        gap = next_start - end
        if gap >= threshold and gap > 0:
            timeline.append((cue_path, end - start))
            timeline.append((idle_path, gap))
        else:
            timeline.append((cue_path, next_start - start))

    return timeline


def load_color_song(mp3, lyrics_path, duration, config):
    """컬러 코디드 가사 JSON을 검증하고 가사와 멤버 목록을 돌려줘요."""
    data = read_lyrics_data(lyrics_path)
    with mp3.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if data.get("source_sha256", digest) != digest:
        raise ValueError(f"음원이 바뀌었어요. {lyrics_path.name}을 확인해 주세요.")
    optional_languages = (config["romanization_language"],) if config.get("romanization_language") else ()
    cues = validate_cues(
        data.get("cues"),
        duration,
        (config["source_language"], config["target_language"]),
        optional_languages,
    )
    members = collect_song_members(data, cues, config)
    for index, cue in enumerate(cues, start=1):
        resolve_cue_members(cue.get("members"), members, config, cue_index=index)
    return data, cues, members, digest


def render_color_video(ffmpeg, mp3, lyrics_path, images_folder, output, args, config, font_path):
    """한 곡의 컬러 코디드 가사 MP4 영상을 만들어요."""
    with tempfile.TemporaryDirectory(prefix="make_k_pop_color_") as directory:
        work = Path(directory)
        source_wav = work / "source.wav"
        wav = work / "audio.wav"
        duration = decode_wav(ffmpeg, mp3, source_wav)
        _, cues, members, digest = load_color_song(mp3, lyrics_path, float(duration), config)
        seed = song_color_seed(f"{mp3.stem}|{digest}", args.seed)
        member_colors = assign_member_colors(members, config, seed)
        color_summary = ", ".join(f"{name}({rgb_to_hex(member_colors[name])})" for name in members)
        print(f"멤버 {len(members)}명 색상: {color_summary}", flush=True)
        print(f"가사 {len(cues)}구간을 준비했어요: {mp3.stem}", flush=True)

        slots, cards = build_member_cards(members, member_colors, images_folder, font_path, config)
        sign_overlay = load_sign_overlay(config, getattr(args, "sign", None))
        normalize_track(
            ffmpeg,
            source_wav,
            wav,
            global_number("MAKE_POP_MERGE_TARGET_LOUDNESS_LUFS"),
            global_number("MAKE_POP_MERGE_MAX_TRUE_PEAK_DBTP"),
        )
        song_title = extract_song_title(mp3.stem)
        timeline = render_color_track_frames(
            slots,
            cards,
            member_colors,
            cues,
            duration,
            font_path,
            config,
            work,
            sign_overlay=sign_overlay,
            song_title=song_title,
            seed=seed,
        )
        temporary = output.with_suffix(".partial.mp4")
        print(f"MP4를 만들어요: {mp3.stem} / 약 {duration / 60:.1f}분", flush=True)
        try:
            encode_timeline(ffmpeg, timeline, ["-i", str(wav)], duration, config, work, temporary)
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"만들었어요: {output.name}", flush=True)


def create_color_outputs(ffmpeg, mp3, lyrics_path, images_folder, result, args, config, font_path):
    """옵션에 따라 한 곡 영상과 1시간 반복 영상을 만들어요."""
    single = result / f"{mp3.stem}.mp4"
    hour = result / f"{mp3.stem}{config['hour_suffix']}.mp4"
    if args.output_option == "2":
        targets = [hour]
    elif args.output_option == "both":
        targets = [single, hour]
    else:
        targets = [single]

    pending = [path for path in targets if args.force or not path.exists()]
    for path in targets:
        if path not in pending:
            print(f"이미 만든 영상은 건너뛰어요: {path.name} (다시 만들려면 --force)", flush=True)

    if args.dry_run:
        data = read_lyrics_data(lyrics_path)
        cues = data.get("cues") or []
        members = collect_song_members(data, cues, config)
        for member in members:
            find_member_image(images_folder, member, config)
        with mp3.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        seed = song_color_seed(f"{mp3.stem}|{digest}", args.seed)
        member_colors = assign_member_colors(members, config, seed)
        color_summary = ", ".join(f"{name}({rgb_to_hex(member_colors[name])})" for name in members)
        for path in pending:
            kind = "한 곡 16:9 컬러 코디드" if path == single else f"1시간 반복 ({config['repeat_duration_seconds']}초 초과)"
            print(f"{mp3.name} + {lyrics_path.name} → {path} / {kind}", flush=True)
            print(f"  멤버 색상: {color_summary}", flush=True)
        return

    if not pending:
        return

    with tempfile.TemporaryDirectory(prefix="k_pop_color_source_") as directory:
        source = single
        if single in pending:
            render_color_video(ffmpeg, mp3, lyrics_path, images_folder, single, args, config, font_path)
        elif hour in pending and (args.force or not single.exists()):
            source = Path(directory) / "source.mp4"
            render_color_video(ffmpeg, mp3, lyrics_path, images_folder, source, args, config, font_path)
        if hour in pending:
            repeat_video(ffmpeg, source, hour, config["repeat_duration_seconds"], config=config)


def main():
    config = color_settings()
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "option",
        nargs="?",
        choices=("1", "2", "both"),
        help="1: 한 곡만(기본), 2: 1시간 반복만, both: 한 곡과 1시간 반복 모두 만들어요",
    )
    parser.add_argument(
        "--folder",
        type=Path,
        default=root / config["input_folder"],
        help=f"MP3와 가사 JSON이 있는 폴더 (기본: {config['input_folder']})",
    )
    parser.add_argument(
        "--images",
        type=Path,
        help=f"멤버 사진 폴더 경로 (기본: 입력 폴더/{config['members_images_folder']})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / config["output_folder"],
        help=f"완성된 MP4를 저장할 폴더 (기본: {config['output_folder']})",
    )
    length = parser.add_mutually_exclusive_group()
    length.add_argument("--option", choices=("1", "2", "both"), dest="named_option", help="1: 한 곡만, 2: 1시간 반복만, both: 둘 다")
    length.add_argument("--single-pass", action="store_const", const="1", dest="named_option", help="한 곡 영상만 만들어요")
    length.add_argument("--repeat-hour", action="store_const", const="2", dest="named_option", help="1시간 반복 영상만 만들어요")
    length.add_argument("--both", action="store_const", const="both", dest="named_option", help="한 곡과 1시간 반복 영상을 모두 만들어요")
    parser.add_argument("--force", action="store_true", help="이미 만든 MP4를 덮어써서 다시 만들어요")
    parser.add_argument("--dry-run", action="store_true", help="연결된 파일과 멤버 색상만 확인하고 영상은 만들지 않아요")
    parser.add_argument("--font", type=Path, help="멤버 이름과 가사에 사용할 폰트 파일 경로예요")
    parser.add_argument("--sign", type=Path, help="영상 오른쪽 아래에 넣을 싸인 PNG 파일 경로예요")
    parser.add_argument("--seed", type=int, help="멤버 색상을 정할 랜덤 시드를 직접 지정해요")
    args = parser.parse_args()

    if args.option and args.named_option:
        parser.error("위치 옵션과 --option/--single-pass/--repeat-hour/--both 중 하나만 사용해 주세요.")
    args.output_option = args.option or args.named_option or "1"

    folder = args.folder.resolve()
    images_folder = args.images.resolve() if args.images else folder / config["members_images_folder"]
    result = args.output.resolve()

    if args.output_option == "1":
        print("[시작] 16:9 컬러 코디드 가사 MP4를 만들어요.", flush=True)
    elif args.output_option == "2":
        print("[시작] 1시간 반복 컬러 코디드 가사 MP4만 만들어요.", flush=True)
    else:
        print("[시작] 한 곡과 1시간 반복 컬러 코디드 가사 MP4를 모두 만들어요.", flush=True)
    if args.dry_run:
        print("[미리 확인] 실제 파일은 만들지 않아요.", flush=True)

    tracks = matching_color_tracks(folder)
    if not tracks:
        print(f"가사 JSON과 짝이 맞는 MP3 파일이 없어요: {folder}")
        return 0

    font_path = find_font(config, args.font)
    ffmpeg = None if args.dry_run else find_ffmpeg()
    if not args.dry_run:
        result.mkdir(parents=True, exist_ok=True)

    failed = False
    for mp3, lyrics_path in tracks:
        try:
            create_color_outputs(ffmpeg, mp3, lyrics_path, images_folder, result, args, config, font_path)
        except Exception as exc:
            failed = True
            print(f"만들지 못했어요: {mp3.name}\n{exc}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"실행할 수 없어요: {exc}", file=sys.stderr)
        raise SystemExit(1)
