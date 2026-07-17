from __future__ import annotations

import json
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path("/Users/kp/workspace/video/ai-generated/cartoon-video")
OUT = ROOT / "output" / "snack-time-pilot" / "snack-EP01-v6-speaking-performance"
VOICE_PACK = ROOT / "output" / "snack-time-pilot" / "snack-EP01-voice-style-pack"
ACTION_PACK = ROOT / "output" / "snack-time-pilot" / "snack-EP01-v3-action-pack"
POSE_DIR = ACTION_PACK / "poses"
OBJECT_DIR = ACTION_PACK / "objects"
FRAMES = OUT / "storyboard-frames"
AUDIO = OUT / "audio"
OBJECTS = OUT / "objects"

VIDEO = OUT / "snack-EP01-v6-speaking-performance.mp4"
HTML = OUT / "snack-EP01-v6-speaking-performance-player.html"
STORYBOARD = OUT / "snack-EP01-v6-speaking-performance-storyboard.png"
QA = OUT / "snack-EP01-v6-speaking-performance-qa.md"
METADATA = OUT / "snack-EP01-v6-speaking-performance-metadata.json"
RECOMMENDED_WAV = AUDIO / "snack-EP01-recommended-voice.wav"
RECOMMENDED_MP3 = AUDIO / "snack-EP01-recommended-voice.mp3"

CANVAS_W = 1080
CANVAS_H = 1920
FPS = 24
DURATION = 60.0
SCALE = 1

FONT_EN_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_EN = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_CN = "/System/Library/Fonts/STHeiti Medium.ttc"

COLORS = {
    "ink": (62, 54, 45, 255),
    "muted": (98, 88, 76, 255),
    "cream": (255, 250, 238, 255),
    "cream_panel": (255, 250, 238, 235),
    "wall": (255, 242, 211, 255),
    "floor": (176, 203, 151, 255),
    "table": (242, 199, 126, 255),
    "table_light": (251, 218, 153, 255),
    "table_edge": (170, 118, 62, 255),
    "teal": (46, 127, 118, 255),
    "gold": (218, 153, 44, 255),
    "shadow": (68, 48, 30, 66),
}


@dataclass(frozen=True)
class Shot:
    shot_id: str
    start: float
    end: float
    focus: str
    subtitle: str
    cn_subtitle: str = ""


@dataclass(frozen=True)
class VoiceEvent:
    cue_id: str
    start: float
    end: float
    display_text: str
    language: str


SHOTS = [
    Shot("01-hello", 0, 5, "hello", "Hello, hello! Hi, Mila!"),
    Shot("02-apple", 5, 15, "apple", "Apple! I see an apple."),
    Shot("03-banana", 15, 25, "banana", "Banana! I see a banana."),
    Shot("04-cup", 25, 35, "cup", "Cup! I see a cup."),
    Shot("05-review", 35, 50, "review", "Apple. Banana. Cup. What do you see?"),
    Shot(
        "06-caregiver",
        50,
        60,
        "caregiver",
        "Apple. I see an apple.",
        "家长提示：拿苹果给宝宝看，等他看。",
    ),
]

OBJECT_POSITIONS = {
    "apple": (208, 1058, 300, 300),
    "banana": (166, 1032, 430, 298),
    "cup": (246, 1060, 268, 268),
}

REVIEW_OBJECTS = {
    "apple": (184, 1142, 210, 210),
    "banana": (382, 1120, 300, 208),
    "cup": (702, 1144, 205, 205),
}

MOUTH_ANCHORS = {
    "mila-wave.png": (0.505, 0.405),
    "mila-idle.png": (0.505, 0.407),
    "mila-point-left.png": (0.466, 0.414),
    "mila-stop-pause.png": (0.500, 0.410),
    "mila-arms-open.png": (0.492, 0.412),
    "mila-think.png": (0.504, 0.407),
    "mila-thumbs-up.png": (0.502, 0.410),
}

MOUTH_BEATS = {
    "hello_a": 4,
    "hello_b": 3,
    "apple_word": 2,
    "apple_phrase": 5,
    "apple_echo": 2,
    "banana_word": 3,
    "banana_phrase": 6,
    "banana_echo": 3,
    "cup_word": 1,
    "cup_phrase": 4,
    "cup_echo": 1,
    "review_words": 7,
    "review_question": 4,
    "review_model": 4,
    "caregiver_zh_a": 8,
    "caregiver_en_a": 2,
    "caregiver_en_b": 5,
}


def ensure_dirs() -> None:
    for path in (OUT, FRAMES, AUDIO, OBJECTS):
        path.mkdir(parents=True, exist_ok=True)


def run(cmd: list[str], *, context: str, input_bytes: bytes | None = None) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(cmd, input=input_bytes, capture_output=True, text=input_bytes is None)
    if result.returncode != 0:
        print(f"[error] {context}", file=sys.stderr)
        print(" ".join(cmd), file=sys.stderr)
        stdout = result.stdout.decode("utf-8", "replace") if isinstance(result.stdout, bytes) else result.stdout
        stderr = result.stderr.decode("utf-8", "replace") if isinstance(result.stderr, bytes) else result.stderr
        if stdout:
            print(stdout, file=sys.stderr)
        if stderr:
            print(stderr, file=sys.stderr)
        raise RuntimeError(f"{context} failed with exit code {result.returncode}")
    return result


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size=size)


F_TITLE = load_font(FONT_EN_BOLD, 48 * SCALE)
F_LABEL = load_font(FONT_EN_BOLD, 30 * SCALE)
F_SUB = load_font(FONT_EN_BOLD, 52 * SCALE)
F_SUB_SMALL = load_font(FONT_EN_BOLD, 42 * SCALE)
F_BODY = load_font(FONT_EN, 30 * SCALE)
F_CN = load_font(FONT_CN, 40 * SCALE)
F_CN_SMALL = load_font(FONT_CN, 34 * SCALE)


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def centered_text(draw: ImageDraw.ImageDraw, y: int, text: str, font: ImageFont.ImageFont, fill: tuple[int, int, int, int]) -> None:
    width, _ = text_size(draw, text, font)
    draw.text(((CANVAS_W * SCALE - width) / 2, y), text, font=font, fill=fill)


def ease_unit(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return 0.5 - 0.5 * math.cos(math.pi * value)


def current_shot(t: float) -> Shot:
    for shot in SHOTS:
        if shot.start <= t < shot.end:
            return shot
    return SHOTS[-1]


def load_voice_events() -> list[VoiceEvent]:
    metadata = json.loads((VOICE_PACK / "EP01-voice-style-pack-metadata.json").read_text(encoding="utf-8"))
    parentese = next(style for style in metadata["styles"] if style["style_id"] == "parentese_teacher")
    events: list[VoiceEvent] = []
    for event in parentese["events"]:
        start = float(event["start"])
        duration = float(event["clip_duration"])
        events.append(
            VoiceEvent(
                cue_id=event["cue_id"],
                start=start,
                end=start + duration,
                display_text=event["display_text"],
                language=event["language"],
            )
        )
    return events


VOICE_EVENTS = load_voice_events()


def speaking_event(t: float) -> VoiceEvent | None:
    for event in VOICE_EVENTS:
        if event.start - 0.03 <= t <= event.end + 0.08:
            return event
    return None


def speech_intensity(t: float, event: VoiceEvent | None = None) -> float:
    event = event or speaking_event(t)
    if event is None:
        return 0.0
    duration = max(0.1, event.end - event.start)
    progress = max(0.0, min(1.0, (t - event.start) / duration))
    gate = ease_unit(min(1.0, progress / 0.18)) * ease_unit(min(1.0, (1.0 - progress) / 0.16))
    beats = MOUTH_BEATS.get(event.cue_id, max(1, int(duration * 3.0)))
    phase = (progress * beats) % 1.0
    if phase > 0.68:
        pulse = 0.0
    else:
        pulse = math.sin(math.pi * phase / 0.68)
    return max(0.0, min(1.0, gate * pulse))


def mouth_state(t: float) -> tuple[str, float]:
    event = speaking_event(t)
    if event is None:
        return "closed", 0.0
    intensity = speech_intensity(t, event)
    if intensity < 0.23:
        return "closed", 0.0
    duration = max(0.1, event.end - event.start)
    progress = max(0.0, min(1.0, (t - event.start) / duration))
    beat_index = int(progress * MOUTH_BEATS.get(event.cue_id, 3))
    if "cup" in event.cue_id or event.cue_id.endswith("_question"):
        shape = "round" if beat_index % 2 == 0 else "small"
    elif event.language == "zh":
        shape = "small" if beat_index % 3 else "wide"
    else:
        shape = "wide" if beat_index % 2 == 0 else "small"
    return shape, intensity


def make_clear_banana() -> Image.Image:
    canvas = Image.new("RGBA", (540, 360), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    def bezier(points: tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float]], steps: int = 42) -> list[tuple[float, float]]:
        p0, p1, p2, p3 = points
        curve: list[tuple[float, float]] = []
        for idx in range(steps):
            t = idx / (steps - 1)
            inv = 1 - t
            x = inv**3 * p0[0] + 3 * inv**2 * t * p1[0] + 3 * inv * t**2 * p2[0] + t**3 * p3[0]
            y = inv**3 * p0[1] + 3 * inv**2 * t * p1[1] + 3 * inv * t**2 * p2[1] + t**3 * p3[1]
            curve.append((x, y))
        return curve

    center = bezier(((74, 228), (188, 302), (352, 214), (456, 92)), 54)
    highlight = bezier(((108, 220), (222, 266), (348, 196), (438, 108)), 48)
    lower_line = bezier(((96, 256), (236, 288), (372, 226), (468, 116)), 48)
    draw.ellipse((86, 270, 466, 324), fill=(66, 43, 24, 34))
    draw.line(center, fill=(116, 78, 39, 255), width=84, joint="curve")
    draw.line(center, fill=(247, 206, 61, 255), width=68, joint="curve")
    draw.line(highlight, fill=(255, 238, 132, 255), width=12, joint="curve")
    draw.line(lower_line, fill=(210, 160, 40, 145), width=7, joint="curve")
    draw.ellipse((40, 202, 106, 268), fill=(103, 67, 35, 255))
    draw.ellipse((54, 214, 96, 256), fill=(130, 85, 43, 255))
    draw.rounded_rectangle((442, 58, 498, 112), radius=12, fill=(105, 69, 36, 255))
    draw.line((472, 68, 510, 30), fill=(84, 55, 30, 255), width=8)
    path = OBJECTS / "object-banana-v6-clear.png"
    canvas.save(path, optimize=True)
    return canvas


def load_assets() -> tuple[dict[str, Image.Image], dict[str, Image.Image]]:
    poses = {
        path.name: Image.open(path).convert("RGBA")
        for path in sorted(POSE_DIR.glob("mila-*.png"))
    }
    objects = {
        "apple": Image.open(OBJECT_DIR / "object-apple.png").convert("RGBA"),
        "banana": make_clear_banana(),
        "cup": Image.open(OBJECT_DIR / "object-cup.png").convert("RGBA"),
    }
    return poses, objects


def draw_soft_ellipse(layer: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int, int], blur: int = 18) -> None:
    mask = Image.new("L", layer.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse(box, fill=color[3])
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    fill = Image.new("RGBA", layer.size, color)
    fill.putalpha(mask)
    layer.alpha_composite(fill)


def draw_room(layer: Image.Image) -> None:
    draw = ImageDraw.Draw(layer)
    draw.rectangle((0, 0, CANVAS_W * SCALE, CANVAS_H * SCALE), fill=COLORS["wall"])
    draw.rectangle((0, 776 * SCALE, CANVAS_W * SCALE, CANVAS_H * SCALE), fill=COLORS["floor"])
    draw.rectangle((0, 756 * SCALE, CANVAS_W * SCALE, 802 * SCALE), fill=(152, 190, 138, 255))
    draw.rounded_rectangle((720 * SCALE, 132 * SCALE, 1010 * SCALE, 380 * SCALE), radius=28 * SCALE, fill=(205, 231, 232, 255), outline=(125, 178, 178, 255), width=4 * SCALE)
    draw.line((865 * SCALE, 132 * SCALE, 865 * SCALE, 380 * SCALE), fill=(125, 178, 178, 255), width=3 * SCALE)
    draw.line((720 * SCALE, 254 * SCALE, 1010 * SCALE, 254 * SCALE), fill=(125, 178, 178, 255), width=3 * SCALE)
    draw.ellipse((778 * SCALE, 178 * SCALE, 858 * SCALE, 258 * SCALE), fill=(255, 219, 105, 255))
    draw.rounded_rectangle((86 * SCALE, 118 * SCALE, 340 * SCALE, 188 * SCALE), radius=30 * SCALE, fill=COLORS["cream_panel"], outline=(255, 255, 255, 255), width=3 * SCALE)
    draw.text((118 * SCALE, 137 * SCALE), "Snack EP01 v6", font=F_LABEL, fill=COLORS["ink"])


def draw_table(layer: Image.Image, top: int = 1040, height: int = 560) -> None:
    draw = ImageDraw.Draw(layer)
    draw_soft_ellipse(layer, (72 * SCALE, (top + height - 20) * SCALE, 1010 * SCALE, (top + height + 125) * SCALE), COLORS["shadow"], 28 * SCALE)
    draw.rounded_rectangle(
        (52 * SCALE, top * SCALE, 1028 * SCALE, (top + height) * SCALE),
        radius=42 * SCALE,
        fill=COLORS["table"],
        outline=COLORS["table_edge"],
        width=7 * SCALE,
    )
    draw.ellipse(
        (118 * SCALE, (top + 70) * SCALE, 962 * SCALE, (top + height - 90) * SCALE),
        fill=COLORS["table_light"],
        outline=(204, 155, 87, 255),
        width=4 * SCALE,
    )
    draw.rounded_rectangle(
        (256 * SCALE, (top + height - 82) * SCALE, 824 * SCALE, (top + height + 16) * SCALE),
        radius=30 * SCALE,
        fill=(211, 148, 80, 255),
    )


def add_sprite_shadow(layer: Image.Image, x: int, y: int, w: int, h: int) -> None:
    draw_soft_ellipse(layer, ((x + w * 0.18) * SCALE, (y + h * 0.88) * SCALE, (x + w * 0.82) * SCALE, (y + h * 1.02) * SCALE), (68, 48, 30, 50), 14 * SCALE)


def sprite_motion(t: float) -> tuple[int, int]:
    event = speaking_event(t)
    if event is None:
        return 0, int(math.sin(t * math.tau * 0.18) * 1.4)
    intensity = speech_intensity(t, event)
    nod = -int(5 * intensity)
    side = int(math.sin((t - event.start) * math.tau * 1.35) * 1.8 * intensity)
    return side, nod


def paste_sprite(layer: Image.Image, sprite: Image.Image, box: tuple[int, int, int, int], t: float, performance: bool = True) -> tuple[int, int, int, int]:
    x, y, w, h = box
    dx, dy = sprite_motion(t) if performance else (0, 0)
    resized = sprite.resize((w * SCALE, h * SCALE), Image.Resampling.LANCZOS)
    add_sprite_shadow(layer, x + dx, y + dy, w, h)
    layer.alpha_composite(resized, ((x + dx) * SCALE, (y + dy) * SCALE))
    return x + dx, y + dy, w, h


def draw_mouth(layer: Image.Image, pose_name: str, box: tuple[int, int, int, int], state: tuple[str, float]) -> None:
    shape, intensity = state
    if shape == "closed":
        return
    anchor = MOUTH_ANCHORS.get(pose_name)
    if anchor is None:
        return
    x, y, w, h = box
    cx = int((x + w * anchor[0]) * SCALE)
    cy = int((y + h * anchor[1]) * SCALE)
    patch = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    mask = Image.new("L", layer.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    patch_w = int((22 + 8 * intensity) * SCALE)
    patch_h = int((10 + 5 * intensity) * SCALE)
    mask_draw.ellipse((cx - patch_w, cy - patch_h, cx + patch_w, cy + patch_h), fill=int(205 + 35 * intensity))
    mask = mask.filter(ImageFilter.GaussianBlur(max(2, int(3 * SCALE))))
    fill = Image.new("RGBA", layer.size, (249, 229, 181, 235))
    fill.putalpha(mask)
    patch.alpha_composite(fill)
    layer.alpha_composite(patch)

    draw = ImageDraw.Draw(layer)
    scale = 0.56 + 0.22 * intensity
    if shape == "small":
        rx, ry = max(4, int(8 * SCALE * scale)), max(3, int(5 * SCALE * scale))
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry + 2), fill=(75, 47, 37, 230))
    elif shape == "round":
        rx, ry = max(5, int(8 * SCALE * scale)), max(5, int(8 * SCALE * scale))
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(75, 47, 37, 230))
        draw.ellipse((cx - rx // 3, cy, cx + rx // 3, cy + ry // 2), fill=(130, 72, 62, 118))
    elif shape == "wide":
        rx, ry = max(7, int(13 * SCALE * scale)), max(3, int(5 * SCALE * scale))
        draw.rounded_rectangle((cx - rx, cy - ry, cx + rx, cy + ry + 2), radius=max(3, int(6 * SCALE * scale)), fill=(75, 47, 37, 230))


def object_transform(name: str, focus: str, t: float, shot: Shot) -> float:
    if focus == name:
        reveal = ease_unit((t - shot.start) / 0.55)
        return 0.74 + 0.26 * reveal + 0.025 * math.sin(t * math.tau * 0.8)
    if focus == "review" or focus == "caregiver":
        return 0.96 + 0.015 * math.sin(t * math.tau * 0.7)
    return 0.82


def paste_object(layer: Image.Image, sprite: Image.Image, box: tuple[int, int, int, int], focus_scale: float = 1.0, rotation: float = 0.0) -> None:
    x, y, w, h = box
    cx = x + w / 2
    cy = y + h / 2
    w2 = max(1, int(w * focus_scale))
    h2 = max(1, int(h * focus_scale))
    x2 = int(cx - w2 / 2)
    y2 = int(cy - h2 / 2)
    draw_soft_ellipse(layer, ((x2 + w2 * 0.16) * SCALE, (y2 + h2 * 0.73) * SCALE, (x2 + w2 * 0.84) * SCALE, (y2 + h2 * 0.93) * SCALE), (62, 42, 26, 54), 10 * SCALE)
    resized = sprite.resize((w2 * SCALE, h2 * SCALE), Image.Resampling.LANCZOS)
    if rotation:
        resized = resized.rotate(rotation, resample=Image.Resampling.BICUBIC, expand=True)
        x2 -= (resized.width // SCALE - w2) // 2
        y2 -= (resized.height // SCALE - h2) // 2
    layer.alpha_composite(resized, (x2 * SCALE, y2 * SCALE))


def draw_focus_ring(layer: Image.Image, box: tuple[int, int, int, int], t: float) -> None:
    x, y, w, h = box
    pulse = int(18 * math.sin(t * math.tau * 0.75))
    draw_soft_ellipse(
        layer,
        ((x - 34 - pulse) * SCALE, (y - 18 - pulse) * SCALE, (x + w + 34 + pulse) * SCALE, (y + h + 18 + pulse) * SCALE),
        (255, 228, 101, 76),
        16 * SCALE,
    )


def pose_for_time(shot: Shot, t: float) -> tuple[str, tuple[int, int, int, int]]:
    elapsed = t - shot.start
    if shot.focus == "hello":
        return "mila-wave.png", (252, 328, 572, 782)
    if shot.focus in {"apple", "banana", "cup"}:
        if 4.2 <= elapsed <= 6.3:
            return "mila-stop-pause.png", (548, 350, 430, 576)
        if elapsed > 7.2:
            return "mila-thumbs-up.png", (550, 358, 428, 562)
        return "mila-point-left.png", (546, 332, 430, 575)
    if shot.focus == "review":
        if 4.0 <= elapsed <= 8.9:
            return "mila-think.png", (338, 320, 420, 642)
        if elapsed > 9.2:
            return "mila-thumbs-up.png", (336, 346, 410, 538)
        return "mila-arms-open.png", (320, 330, 448, 590)
    if shot.focus == "caregiver":
        return "mila-stop-pause.png", (626, 396, 370, 498)
    return "mila-idle.png", (340, 350, 420, 630)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if text_size(draw, candidate, font)[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_subtitles(layer: Image.Image, shot: Shot, t: float) -> None:
    draw = ImageDraw.Draw(layer)
    if shot.focus == "caregiver":
        draw.rounded_rectangle((70 * SCALE, 1515 * SCALE, 1010 * SCALE, 1806 * SCALE), radius=34 * SCALE, fill=COLORS["cream_panel"], outline=(255, 255, 255, 255), width=3 * SCALE)
        centered_text(draw, 1548 * SCALE, shot.cn_subtitle, F_CN_SMALL, COLORS["ink"])
        centered_text(draw, 1630 * SCALE, "Apple.", F_SUB, COLORS["teal"])
        centered_text(draw, 1708 * SCALE, "I see an apple.", F_SUB_SMALL, COLORS["muted"])
        return

    y0 = 1606
    if shot.focus == "review":
        y0 = 1588
    draw.rounded_rectangle((92 * SCALE, y0 * SCALE, 988 * SCALE, (y0 + 142) * SCALE), radius=32 * SCALE, fill=COLORS["cream_panel"], outline=(255, 255, 255, 255), width=3 * SCALE)
    font = F_SUB if len(shot.subtitle) < 30 else F_SUB_SMALL
    lines = wrap_text(draw, shot.subtitle, font, 760 * SCALE)
    y = (y0 + 40) * SCALE if len(lines) == 1 else (y0 + 22) * SCALE
    for line in lines[:2]:
        centered_text(draw, y, line, font, COLORS["ink"])
        y += 57 * SCALE


def draw_pause_dots(layer: Image.Image, shot: Shot, t: float) -> None:
    if shot.focus not in {"apple", "banana", "cup", "review"}:
        return
    elapsed = t - shot.start
    active = 4.5 <= elapsed <= 6.2 if shot.focus != "review" else 4.8 <= elapsed <= 8.6
    if not active:
        return
    draw = ImageDraw.Draw(layer)
    alpha = int(88 + 68 * math.sin(t * math.tau * 1.25) ** 2)
    cx, cy = 540 * SCALE, 1488 * SCALE
    for idx in range(3):
        x = cx - 58 * SCALE + idx * 58 * SCALE
        draw.ellipse((x - 10 * SCALE, cy - 10 * SCALE, x + 10 * SCALE, cy + 10 * SCALE), fill=(46, 127, 118, alpha))


def render_scene(poses: dict[str, Image.Image], objects: dict[str, Image.Image], t: float) -> Image.Image:
    shot = current_shot(t)
    layer = Image.new("RGBA", (CANVAS_W * SCALE, CANVAS_H * SCALE), (0, 0, 0, 0))
    draw_room(layer)

    if shot.focus in {"apple", "banana", "cup"}:
        pose_name, box = pose_for_time(shot, t)
        final_box = paste_sprite(layer, poses[pose_name], box, t)
        draw_mouth(layer, pose_name, final_box, mouth_state(t))
        draw_table(layer, 938, 576)
        obj_box = OBJECT_POSITIONS[shot.focus]
        draw_focus_ring(layer, obj_box, t)
        rotation = -4 if shot.focus == "banana" else 0
        paste_object(layer, objects[shot.focus], obj_box, object_transform(shot.focus, shot.focus, t, shot), rotation)
    elif shot.focus == "review":
        pose_name, box = pose_for_time(shot, t)
        final_box = paste_sprite(layer, poses[pose_name], box, t)
        draw_mouth(layer, pose_name, final_box, mouth_state(t))
        draw_table(layer, 1010, 560)
        for name, obj_box in REVIEW_OBJECTS.items():
            if name == "banana":
                paste_object(layer, objects[name], obj_box, object_transform(name, "review", t, shot), -4)
            else:
                paste_object(layer, objects[name], obj_box, object_transform(name, "review", t, shot), 0)
    elif shot.focus == "caregiver":
        pose_name, box = pose_for_time(shot, t)
        final_box = paste_sprite(layer, poses[pose_name], box, t)
        draw_mouth(layer, pose_name, final_box, mouth_state(t))
        draw_table(layer, 922, 612)
        draw_focus_ring(layer, (112, 970, 330, 330), t)
        paste_object(layer, objects["apple"], (112, 970, 330, 330), 1.0, 0)
        paste_object(layer, objects["banana"], (412, 1140, 236, 164), 0.86, -4)
        paste_object(layer, objects["cup"], (686, 1136, 190, 190), 0.76, 0)
    else:
        pose_name, box = pose_for_time(shot, t)
        final_box = paste_sprite(layer, poses[pose_name], box, t)
        draw_mouth(layer, pose_name, final_box, mouth_state(t))
        draw_table(layer, 1042, 554)
        paste_object(layer, objects["apple"], (254, 1232, 154, 154), 0.86, 0)
        paste_object(layer, objects["banana"], (412, 1230, 212, 148), 0.9, -4)
        paste_object(layer, objects["cup"], (688, 1220, 160, 160), 0.84, 0)

    draw_pause_dots(layer, shot, t)
    draw_subtitles(layer, shot, t)
    return layer.resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS).convert("RGB")


def mix_recommended_audio() -> None:
    parentese_wav = VOICE_PACK / "audio" / "parentese_teacher.wav"
    if not parentese_wav.exists():
        raise FileNotFoundError(f"Missing parentese voice track: {parentese_wav}")

    tone_specs = [
        (0.12, 784, 0.12, 0.028),
        (0.34, 988, 0.13, 0.026),
        (35.02, 784, 0.12, 0.026),
        (36.25, 880, 0.10, 0.022),
        (37.45, 988, 0.12, 0.022),
        (39.40, 660, 0.10, 0.018),
    ]
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(parentese_wav)]
    for _, frequency, duration, _ in tone_specs:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency={frequency}:duration={duration}:sample_rate=44100"])
    filters = ["[0:a]atrim=0:60,volume=1.0[main]"]
    labels = ["[main]"]
    for idx, (start, _, duration, volume) in enumerate(tone_specs, start=1):
        delay_ms = int(start * 1000)
        fade_start = max(0.01, duration - 0.04)
        label = f"t{idx}"
        filters.append(
            f"[{idx}:a]afade=t=in:st=0:d=0.012,afade=t=out:st={fade_start:.3f}:d=0.04,"
            f"volume={volume:.4f},adelay={delay_ms}|{delay_ms},apad,atrim=0:60[{label}]"
        )
        labels.append(f"[{label}]")
    filter_complex = ";".join(filters) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:normalize=0,atrim=0:60,loudnorm=I=-18:TP=-2:LRA=10[out]"
    cmd.extend(["-filter_complex", filter_complex, "-map", "[out]", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(RECOMMENDED_WAV)])
    run(cmd, context="mix recommended voice track")
    run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(RECOMMENDED_WAV),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "160k",
            str(RECOMMENDED_MP3),
        ],
        context="encode recommended voice mp3",
    )


def create_storyboard(poses: dict[str, Image.Image], objects: dict[str, Image.Image]) -> None:
    preview_times = [1.6, 6.7, 16.8, 26.7, 36.5, 52.2]
    thumb_w, thumb_h = 300, 533
    sheet = Image.new("RGB", (thumb_w * 3 + 80, (thumb_h + 76) * 2 + 62), (248, 241, 220))
    draw = ImageDraw.Draw(sheet)
    label_font = ImageFont.truetype(FONT_EN_BOLD, 28)
    for idx, time_value in enumerate(preview_times):
        shot = current_shot(time_value)
        frame = render_scene(poses, objects, time_value)
        frame_path = FRAMES / f"snack-EP01-v6-{shot.shot_id}.png"
        frame.save(frame_path, optimize=True)
        thumb = frame.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        row, col = divmod(idx, 3)
        x = 20 + col * (thumb_w + 20)
        y = 38 + row * (thumb_h + 76)
        sheet.paste(thumb, (x, y))
        draw.text((x + 8, y + thumb_h + 12), f"{int(shot.start)}-{int(shot.end)}s  {shot.shot_id}", font=label_font, fill=COLORS["ink"])
    sheet.save(STORYBOARD, optimize=True)


def render_video(poses: dict[str, Image.Image], objects: dict[str, Image.Image]) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{CANVAS_W}x{CANVAS_H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(RECOMMENDED_WAV),
        "-t",
        str(DURATION),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(VIDEO),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    total_frames = int(DURATION * FPS)
    try:
        for frame_index in range(total_frames):
            frame = render_scene(poses, objects, frame_index / FPS)
            proc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        print("[error] render_video: ffmpeg pipe closed while writing frames", file=sys.stderr)
        raise
    finally:
        proc.stdin.close()
    return_code = proc.wait()
    if return_code:
        raise RuntimeError(f"render_video failed with exit code {return_code}")


def probe(path: Path) -> dict[str, object]:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size",
            "-show_entries",
            "stream=index,codec_type,codec_name,width,height,avg_frame_rate",
            "-of",
            "json",
            str(path),
        ],
        context=f"probe {path.name}",
    )
    return json.loads(result.stdout)


def volume_probe(path: Path) -> dict[str, str]:
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"volume probe failed for {path.name}")
    data: dict[str, str] = {}
    for line in result.stderr.splitlines():
        if "mean_volume" in line:
            data["mean_volume"] = line.rsplit(":", 1)[-1].strip()
        if "max_volume" in line:
            data["max_volume"] = line.rsplit(":", 1)[-1].strip()
    return data


def write_html() -> None:
    HTML.write_text(
        f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Snack EP01 v6 Speaking Performance</title>
  <style>
    body {{ margin: 0; background: #f6efe0; color: #3e362d; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; }}
    main {{ min-height: 100vh; display: grid; place-items: center; padding: 28px; box-sizing: border-box; }}
    .wrap {{ width: min(560px, 100%); }}
    h1 {{ margin: 0 0 14px; font-size: 22px; letter-spacing: 0; }}
    video {{ width: 100%; aspect-ratio: 9 / 16; background: #000; border-radius: 8px; box-shadow: 0 14px 36px rgba(72, 55, 32, .18); }}
    p {{ margin: 12px 0 0; line-height: 1.5; font-size: 14px; color: #62584c; }}
    a {{ color: #2e7f76; }}
  </style>
</head>
<body>
  <main>
    <div class="wrap">
      <h1>Snack EP01 v6 Speaking Performance</h1>
      <video controls preload="metadata" poster="{STORYBOARD.name}" src="{VIDEO.name}"></video>
      <p>在 v5 场景基础上修正 Mila 说话表演：小口型、语音节奏、轻微点头和等待停顿。<a href="{VIDEO.name}">直接打开 MP4</a> · <a href="{QA.name}">QA</a></p>
    </div>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def write_reports(media_info: dict[str, object], audio_info: dict[str, object], video_volume: dict[str, str]) -> None:
    METADATA.write_text(
        json.dumps(
            {
                "episode_id": "snack-EP01",
                "version": "v6-speaking-performance",
                "duration_seconds": DURATION,
                "fps": FPS,
                "resolution": f"{CANVAS_W}x{CANVAS_H}",
                "voice_strategy": "Parentese Teacher main track plus subtle song-speech chimes only in hello and review.",
                "visual_strategy": "Ground Mila behind the snack table and draw the table as a foreground occluder before placing objects on the tabletop.",
                "speaking_strategy": "Use voice-event syllable pulses, small mouth shapes, softened muzzle repaint, and subtle performance motion instead of continuous mechanical mouth cycling.",
                "voice_events": [event.__dict__ for event in VOICE_EVENTS],
                "source_assets": {
                    "voice_pack": str(VOICE_PACK),
                    "action_pack": str(ACTION_PACK),
                    "poses": str(POSE_DIR),
                    "objects": str(OBJECT_DIR),
                },
                "outputs": {
                    "video": str(VIDEO),
                    "player_html": str(HTML),
                    "storyboard": str(STORYBOARD),
                    "recommended_wav": str(RECOMMENDED_WAV),
                    "recommended_mp3": str(RECOMMENDED_MP3),
                    "qa": str(QA),
                },
                "media_probe": media_info,
                "audio_probe": audio_info,
                "video_volume": video_volume,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    QA.write_text(
        "\n".join(
            [
                "# Snack EP01 v6 Speaking Performance QA",
                "",
                "## What Changed",
                "",
                "- Voice: uses A Parentese Teacher as the main track.",
                "- Rhythm: adds only tiny chime cues in hello and review; object teaching remains spoken, not sung.",
                "- Action: uses approved full-body Mila poses from the v3 action pack instead of one static portrait.",
                "- Scene depth: Mila is drawn behind the table; the table is then drawn as a foreground layer so her feet are not on the tabletop.",
                "- Objects: apple and cup use v3 sprites; banana uses the v6 short, thick crescent sprite to avoid the long-stick/arrow look.",
                "- Mouth: mouth shapes now follow syllable-like pulses per voice event instead of cycling at a constant rate.",
                "- Performance: Mila gets subtle speaking nods and steadier waiting pauses, so she no longer looks like only the mouth is moving.",
                "- Muzzle repaint: a small soft patch covers the original closed-mouth line only while speaking, reducing the black-sticker mouth effect.",
                "",
                "## Checks",
                "",
                f"- Video probe: `{json.dumps(media_info, ensure_ascii=False)}`",
                f"- Audio probe: `{json.dumps(audio_info, ensure_ascii=False)}`",
                f"- Volume: `{json.dumps(video_volume, ensure_ascii=False)}`",
                "- Voice-event overlap: 0 in the source voice pack.",
                "",
                "## Remaining Production Notes",
                "",
                "- This is still a programmatic draft, not final hand-drawn animation.",
                "- For publish-level quality, final pass should add two or three approved in-between poses per object shot.",
                "- A final art pass should replace deterministic fruit drawings with one consistent illustrated snack-object set.",
                "- Final voice should ideally be recorded by a native children's English teacher using this timing and delivery map.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    ensure_dirs()
    poses, objects = load_assets()
    mix_recommended_audio()
    create_storyboard(poses, objects)
    render_video(poses, objects)
    write_html()
    media_info = probe(VIDEO)
    audio_info = probe(RECOMMENDED_MP3)
    video_volume = volume_probe(VIDEO)
    write_reports(media_info, audio_info, video_volume)
    print(VIDEO)
    print(HTML)
    print(STORYBOARD)
    print(RECOMMENDED_MP3)
    print(QA)


if __name__ == "__main__":
    main()
