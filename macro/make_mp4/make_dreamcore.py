"""사진과 MP3로 처음과 끝이 이어지는 드림코어 영상을 만들어요.

효과 강도와 전환 시간은 src/constants/global_constants.ts의 MAKE_DREAMCORE_CONFIG에서 바꿔요.
`python -m pip install numpy Pillow opencv-python imageio-ffmpeg`로 패키지를 설치해요.
저장소 루트에서 `python macro/make_mp4/make_dreamcore.py`를 실행해요.
"""

import argparse
from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

from make_mp4 import find_ffmpeg, global_number

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from global_constants import load_macro_settings

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageChops, ImageOps
except ImportError as exc:
    raise SystemExit("패키지를 설치해 주세요. python -m pip install numpy Pillow opencv-python imageio-ffmpeg") from exc


@dataclass
class Water:
    area: tuple[slice, slice]
    weight: np.ndarray
    x: np.ndarray
    y: np.ndarray


@dataclass
class Scene:
    pixels: np.ndarray
    water: Water | None


@dataclass
class TrackingBand:
    start_frame: int
    end_frame: int
    top: int
    height: int
    shift: int


def sorted_files(folder, suffixes):
    if not folder.is_dir():
        raise ValueError(f"폴더를 찾을 수 없어요. 경로를 확인해 주세요. ({folder})")
    return sorted(
        (path for path in folder.iterdir() if path.is_file() and path.suffix.casefold() in suffixes),
        key=lambda path: (path.name.casefold(), path.name),
    )


def load_water(path, source_size, size, config):
    with Image.open(path) as source:
        mask = ImageOps.exif_transpose(source).convert("RGBA")
        if mask.width * source_size[1] != mask.height * source_size[0]:
            raise ValueError(f"수면 마스크를 원본 이미지와 같은 비율로 만들어 주세요. ({path})")
        mask = ImageChops.multiply(mask.convert("L"), mask.getchannel("A"))
        mask = np.asarray(ImageOps.fit(mask, size, Image.Resampling.BILINEAR))

    left, top, width, height = cv2.boundingRect(mask)
    if not width or not height:
        return None

    # 경계의 변위를 줄여 튜브나 나무의 픽셀이 수면 쪽으로 당겨지지 않게 해요.
    distance = cv2.distanceTransform(cv2.compare(mask, 0, cv2.CMP_GT), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    feather = max(1, 2 * config["water_displacement_px"])
    area = (slice(top, top + height), slice(left, left + width))
    weight = np.clip((distance[area] - math.sqrt(2)) / feather, 0, 1) * (mask[area] / np.float32(255))
    x = np.arange(left, left + width, dtype=np.float32)[None, :]
    y = np.arange(top, top + height, dtype=np.float32)[:, None]
    return Water(area, weight, x, y)


def tape_size(width, height, config):
    tape_width = min(width, config["vhs_width_px"])
    return tape_width, max(1, round(height * tape_width / width))


def load_scene(path, mask_path, config):
    size = (config["width"], config["height"])
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        source_size = image.size
        pixels = np.asarray(ImageOps.fit(image, size, Image.Resampling.LANCZOS))

    # 작은 물빛과 달의 하이라이트를 축소 전에 읽어요.
    highlights = cv2.subtract(cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY), config["bloom_threshold"])
    reduced = cv2.resize(pixels, tape_size(*size, config), interpolation=cv2.INTER_AREA)
    pixels = cv2.resize(reduced, size, interpolation=cv2.INTER_LINEAR)
    luma = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    desaturation = config["desaturation_fraction"]
    pixels = cv2.addWeighted(pixels, 1 - desaturation, cv2.cvtColor(luma, cv2.COLOR_GRAY2RGB), desaturation, 0)
    glow = cv2.GaussianBlur(highlights, (0, 0), config["bloom_radius_px"])
    pixels = cv2.addWeighted(pixels, 1, cv2.cvtColor(glow, cv2.COLOR_GRAY2RGB), config["bloom_strength"], 0)
    water = load_water(mask_path, source_size, size, config) if mask_path else None
    return Scene(pixels, water)


def moving_water(pixels, water, phase, config):
    spatial_frequency = math.tau / config["water_wavelength_px"]
    wave_x = np.sin(water.y * spatial_frequency + phase)
    wave_y = np.sin(water.x * spatial_frequency - phase)
    amplitude = water.weight * (config["water_displacement_px"] / math.sqrt(2))
    map_x = water.x + amplitude * wave_x
    map_y = water.y + amplitude * wave_y
    surface = cv2.remap(pixels, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    glint = np.maximum(wave_x * wave_y, 0) * water.weight
    glint = cv2.convertScaleAbs(glint, alpha=config["water_glint_levels"])
    frame = pixels.copy()
    frame[water.area] = cv2.add(surface, cv2.cvtColor(glint, cv2.COLOR_GRAY2RGB))
    return frame


def smoothstep(value):
    return value * value * (3 - 2 * value)


def tracking_bands(frame_count, height, config):
    rng = np.random.default_rng(frame_count)
    fps = config["fps"]
    gap_min = max(1, round(config["tracking_gap_min_seconds"] * fps))
    gap_max = max(gap_min, round(config["tracking_gap_max_seconds"] * fps))
    height_min = min(height, config["tracking_height_min_px"])
    height_max = min(height, config["tracking_height_max_px"])
    end_frame = 0
    while end_frame < frame_count:
        start_frame = end_frame + int(rng.integers(gap_min, gap_max, endpoint=True))
        length = int(rng.integers(config["tracking_min_frames"], config["tracking_max_frames"], endpoint=True))
        end_frame = start_frame + length
        if end_frame >= frame_count:
            return  # 마지막 프레임에는 띠를 넣지 않아요.
        band_height = int(rng.integers(height_min, height_max, endpoint=True))
        top = int(rng.integers(0, height - band_height, endpoint=True))
        shift = int(rng.integers(config["tracking_shift_min_px"], config["tracking_shift_max_px"], endpoint=True))
        yield TrackingBand(start_frame, end_frame, top, band_height, shift if rng.integers(2) else -shift)


def apply_tracking_band(frame, band, config):
    strip = frame[band.top:band.top + band.height]
    width = strip.shape[1]
    rows = np.arange(band.height, dtype=np.float32)[:, None]
    # 띠 양쪽 경계에서 이동이 서서히 0에 가까워져요.
    envelope = np.sin(math.pi * (rows + 0.5) / band.height) ** 2
    map_x = np.arange(width, dtype=np.float32)[None, :] - band.shift * envelope
    map_y = np.broadcast_to(rows, map_x.shape)
    shifted = cv2.remap(strip, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    lift = cv2.convertScaleAbs(envelope, alpha=config["tracking_band_levels"])
    strip[:] = cv2.add(shifted, cv2.cvtColor(np.broadcast_to(lift, map_x.shape), cv2.COLOR_GRAY2RGB))


def apply_tape_noise(frame, grain, brightness, grain_scale):
    height, width = frame.shape[:2]
    luma = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    strength = cv2.LUT(luma, grain_scale)
    grain = cv2.resize(grain, (width, height), interpolation=cv2.INTER_LINEAR)
    centered = cv2.subtract(grain, 127.5, dtype=cv2.CV_32F)
    noise = cv2.multiply(centered, strength, dtype=cv2.CV_16S)
    return cv2.addWeighted(frame, brightness, cv2.merge((noise, noise, noise)), 1, 0, dtype=cv2.CV_8U)


def render_scene(scene, index, seconds, slot, overlap, single, config):
    if single:
        progress = (1 - math.cos(math.tau * seconds / slot)) / 2
    else:
        progress = smoothstep((seconds + overlap) / (slot + overlap))
        if index % 2:
            progress = 1 - progress
    zoom = 1 + config["zoom_fraction"] * progress

    pixels = scene.pixels
    if scene.water is not None:
        period = config["water_period_seconds"]
        cycles_per_second = max(1, round(slot / period)) / slot if single else 1 / period
        pixels = moving_water(pixels, scene.water, math.tau * seconds * cycles_per_second, config)

    height, width = pixels.shape[:2]
    margin = width * (zoom - 1) / 2
    pan = 0
    if index % 3 == 1:
        pan = min(width * config["pan_fraction"], margin) * (2 * progress - 1)
    transform = np.array([
        [zoom, 0, pan - margin],
        [0, zoom, -height * (zoom - 1) / 2],
    ], dtype=np.float32)
    return cv2.warpAffine(pixels, transform, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def render_frames(scenes, frame_count, config):
    duration = frame_count / config["fps"]
    slot = duration / len(scenes)
    single = len(scenes) == 1
    # 각 장면은 slot만큼 시간을 차지하고 이전 구간의 끝 overlap에서 미리 들어와요.
    overlap = 0 if single else min(config["transition_seconds"], slot / 2)
    brightness_cycles = max(1, round(duration / config["brightness_period_seconds"]))
    grain_count = max(2, math.ceil((frame_count - 1) / config["grain_interval_frames"]))
    height, width = scenes[0].pixels.shape[:2]
    noise_width, noise_height = tape_size(width, height, config)
    luma = np.arange(256, dtype=np.float32)
    shadow = smoothstep(np.clip(1 - luma / config["grain_shadow_ceiling"], 0, 1))
    grain_scale = (config["grain_levels"] + (config["grain_shadow_levels"] - config["grain_levels"]) * shadow) / 127.5
    bands = tracking_bands(frame_count, height, config)
    band = next(bands, None)

    @lru_cache(maxsize=2)
    def grain_pattern(index):
        rng = np.random.default_rng(index)
        return rng.integers(0, 256, size=(noise_height, noise_width), dtype=np.uint8)

    for frame_index in range(frame_count):
        # 첫 장면의 움직임과 필름 효과를 마지막 프레임에서 시작 상태로 맞춰요.
        phase = frame_index / max(1, frame_count - 1) if frame_index < frame_count - 1 else 0
        seconds = phase * duration
        index = int(seconds / slot)
        local_time = seconds - index * slot
        frame = render_scene(scenes[index], index, local_time, slot, overlap, single, config)
        until_cut = slot - local_time
        if until_cut < overlap:
            next_index = (index + 1) % len(scenes)
            incoming = render_scene(scenes[next_index], next_index, -until_cut, slot, overlap, single, config)
            blend = smoothstep(1 - until_cut / overlap)
            frame = cv2.addWeighted(frame, 1 - blend, incoming, blend, 0)

        if band is not None and frame_index == band.end_frame:
            band = next(bands, None)
        if band is not None and band.start_frame <= frame_index:
            apply_tracking_band(frame, band, config)

        brightness = 1 + math.sin(math.tau * phase * brightness_cycles) * config["brightness_fraction"]
        grain_phase = phase * grain_count
        grain_index = int(grain_phase)
        blend = grain_phase - grain_index
        grain = cv2.addWeighted(grain_pattern(grain_index), 1 - blend,
                                grain_pattern((grain_index + 1) % grain_count), blend, 0)
        yield apply_tape_noise(frame, grain, brightness, grain_scale)


def count_frames(ffmpeg, mp3, fps):
    # MP3 컨테이너의 표시 시간 대신 디코더가 패딩을 처리한 뒤의 재생 시간을 읽어요.
    probe = subprocess.run([
        ffmpeg, "-nostdin", "-v", "error", "-xerror", "-nostats", "-progress", "pipe:1",
        "-i", str(mp3), "-map", "0:a:0", "-f", "null", "-",
    ], stdout=subprocess.PIPE, text=True, check=True)
    fields = dict(line.split("=", 1) for line in probe.stdout.splitlines() if "=" in line)
    microseconds = fields.get("out_time_us", "")
    if not microseconds.isdecimal() or int(microseconds) <= 0:
        raise ValueError(f"MP3 재생 시간을 읽을 수 없어요. 음원 파일을 확인해 주세요. ({mp3})")
    # FFmpeg의 마이크로초 반올림을 감안해 30fps의 한 프레임 안으로 맞춰요.
    return max(1, math.ceil((int(microseconds) - 0.5) * fps / 1_000_000))


def encode(ffmpeg, mp3, output, scenes, frame_count, config, audio_bitrate):
    output.parent.mkdir(parents=True, exist_ok=True)
    # 처음부터 같은 폴더에 고유한 MP4 경로를 잡아 두면 이름을 바꿀 수 없어도 완성본이 남아요.
    with NamedTemporaryFile(prefix=f"{output.stem} - ", suffix=".mp4", dir=output.parent, delete=False) as work:
        temporary = Path(work.name)
    try:
        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-stats", "-xerror", "-y",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-framerate", str(config["fps"]),
            "-video_size", f"{config['width']}x{config['height']}", "-i", "pipe:0", "-i", str(mp3),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", str(config["video_crf"]), "-preset", config["encoder_preset"],
            "-c:a", "aac", "-b:a", f"{audio_bitrate}k", "-movflags", "+faststart", str(temporary),
        ]
        broken_pipe = False
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                with encoder.stdin as pipe:
                    for frame in render_frames(scenes, frame_count, config):
                        pipe.write(memoryview(frame).cast("B"))
            except BrokenPipeError:
                broken_pipe = True
            except BaseException:
                encoder.kill()
                raise
            if encoder.wait() or broken_pipe:
                raise RuntimeError("FFmpeg 인코딩 중 문제가 생겼어요. 위 오류 메시지를 확인해 주세요.")
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise

    try:
        temporary.replace(output)
    except OSError:
        if temporary.is_file():
            return temporary
        raise
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--images", type=Path, help="사진이 들어 있는 폴더를 지정해요.")
    parser.add_argument("--mp3", type=Path, help="음악 파일 하나나 여러 곡이 들어 있는 폴더를 지정해요.")
    parser.add_argument("--output", type=Path, help="MP4를 저장할 폴더나 파일을 지정해요.")
    parser.add_argument("--masks", type=Path, help="수면 마스크 폴더를 지정해요. 기본값은 사진 폴더 옆 masks예요.")
    args = parser.parse_args()

    folder = Path(__file__).resolve().parent
    try:
        config = load_macro_settings("MAKE_DREAMCORE_CONFIG")
        image_dir = args.images or folder / config["images_folder"]
        audio_input = args.mp3 or folder / config["mp3_folder"]
        output = args.output or folder / config["output_folder"]
        mask_dir = args.masks or image_dir.parent / config["masks_folder_name"]

        images = sorted_files(image_dir, (".png", ".jpg", ".jpeg", ".webp"))
        if not images:
            raise ValueError(f"이미지가 없어요. PNG, JPG 또는 WebP를 넣어 주세요. ({image_dir})")
        if audio_input.is_file() and audio_input.suffix.casefold() == ".mp3":
            tracks = [audio_input]
        elif audio_input.is_dir():
            tracks = sorted_files(audio_input, (".mp3",))
        else:
            raise ValueError(f"MP3 파일이나 폴더를 찾을 수 없어요. 경로를 확인해 주세요. ({audio_input})")
        if not tracks:
            raise ValueError(f"MP3가 없어요. 음악 파일을 넣어 주세요. ({audio_input})")
        output_is_file = output.suffix.casefold() == ".mp4" and not output.is_dir()
        if output_is_file and len(tracks) != 1:
            raise ValueError("여러 곡을 처리할 때는 --output에 폴더를 지정해 주세요.")

        masks = {}
        if args.masks is not None or mask_dir.exists():
            masks = {path.stem.casefold(): path for path in sorted_files(mask_dir, (".png",))}
        ffmpeg = find_ffmpeg()
        audio_bitrate = int(global_number("MAKE_MP4_AUDIO_BITRATE_KBPS"))
        scenes = [load_scene(path, masks.get(path.stem.casefold()), config) for path in images]
    except (OSError, ValueError, RuntimeError, cv2.error) as exc:
        print(exc, file=sys.stderr)
        return 1

    failed = False
    for track in tracks:
        target = output if output_is_file else output / f"{track.stem}.mp4"
        try:
            frame_count = count_frames(ffmpeg, track, config["fps"])
            print(f"{track.name} · 이미지 {len(scenes)}장 · {frame_count / config['fps']:.2f}초", flush=True)
            saved = encode(ffmpeg, track, target, scenes, frame_count, config, audio_bitrate)
            if saved != target:
                print("지정한 이름으로 저장할 수 없어 같은 폴더에 새 이름으로 저장했어요.", flush=True)
            print(f"저장했어요. {saved}", flush=True)
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, cv2.error) as exc:
            failed = True
            print(f"{track.name} 영상을 만들지 못했어요. {exc}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("영상 만들기를 중단했어요.") from None
