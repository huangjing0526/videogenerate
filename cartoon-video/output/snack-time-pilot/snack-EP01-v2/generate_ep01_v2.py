from __future__ import annotations

import asyncio
import json
import math
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


ROOT = Path("/Users/kp/workspace/video/ai-generated/cartoon-video")
OUT = ROOT / "output" / "snack-time-pilot" / "snack-EP01-v2"
DEPS = OUT / ".deps"
FRAMES = OUT / "storyboard-frames"
AUDIO = OUT / "audio"
VIDEO = OUT / "snack-EP01-v2.mp4"
HTML = OUT / "snack-EP01-v2-player.html"
STORYBOARD = OUT / "snack-EP01-v2-storyboard.png"
QA = OUT / "snack-EP01-v2-qa.md"
METADATA = OUT / "snack-EP01-v2-metadata.json"

CANVAS_W = 1080
CANVAS_H = 1920
FPS = 24
DURATION = 60.0

MILA_MASTER = ROOT / "assets" / "characters" / "mila" / "mila-master-portrait-9x16.png"

FONT_EN_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_EN = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_CN = "/System/Library/Fonts/STHeiti Medium.ttc"

COLORS = {
    "ink": (67, 58, 47, 255),
    "muted": (100, 91, 77, 255),
    "cream": (255, 249, 232, 255),
    "cream_alpha": (255, 249, 232, 226),
    "teal": (104, 183, 165, 255),
    "teal_dark": (46, 126, 116, 255),
    "table": (242, 199, 126, 255),
    "table_edge": (174, 124, 65, 255),
    "shadow": (85, 60, 36, 70),
    "muzzle": (249, 229, 174, 236),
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
    event_id: str
    start: float
    text: str
    voice: str
    rate: str = "-18%"
    pitch: str = "+4Hz"


SHOTS = [
    Shot("01-hello", 0, 5, "hello", "Hello, hello. Hi, Mila!"),
    Shot("02-apple", 5, 15, "apple", "Apple. I see an apple."),
    Shot("03-banana", 15, 25, "banana", "Banana. I see a banana."),
    Shot("04-cup", 25, 35, "cup", "Cup. I see a cup."),
    Shot("05-review", 35, 50, "review", "Apple. Banana. Cup. What do you see?"),
    Shot(
        "06-caregiver",
        50,
        60,
        "caregiver",
        "",
        "家长提示：拿一个苹果给宝宝看。先说 Apple，等宝宝看向苹果，再说 I see an apple.",
    ),
]

VOICE_EVENTS = [
    VoiceEvent("v01-hello-a", 0.35, "Hello, hello.", "en-US-AnaNeural"),
    VoiceEvent("v01-hello-b", 2.35, "Hi, Mila!", "en-US-AnaNeural"),
    VoiceEvent("v02-apple-a", 5.55, "Apple.", "en-US-AnaNeural"),
    VoiceEvent("v02-apple-b", 7.25, "I see an apple.", "en-US-AnaNeural"),
    VoiceEvent("v02-apple-c", 12.15, "Apple.", "en-US-AnaNeural"),
    VoiceEvent("v03-banana-a", 15.55, "Banana.", "en-US-AnaNeural"),
    VoiceEvent("v03-banana-b", 17.45, "I see a banana.", "en-US-AnaNeural"),
    VoiceEvent("v03-banana-c", 22.15, "Banana.", "en-US-AnaNeural"),
    VoiceEvent("v04-cup-a", 25.55, "Cup.", "en-US-AnaNeural"),
    VoiceEvent("v04-cup-b", 27.2, "I see a cup.", "en-US-AnaNeural"),
    VoiceEvent("v04-cup-c", 32.15, "Cup.", "en-US-AnaNeural"),
    VoiceEvent("v05-review-a", 35.55, "Apple. Banana. Cup.", "en-US-AnaNeural"),
    VoiceEvent("v05-review-b", 40.4, "What do you see?", "en-US-AnaNeural"),
    VoiceEvent("v05-review-c", 46.1, "I see a cup.", "en-US-AnaNeural"),
    VoiceEvent("v06-caregiver-a", 50.7, "家长提示。拿一个苹果给宝宝看。先说", "zh-CN-XiaoxiaoNeural", "-10%", "+2Hz"),
    VoiceEvent("v06-caregiver-b", 54.4, "Apple.", "en-US-AnaNeural"),
    VoiceEvent("v06-caregiver-c", 55.35, "等宝宝看向苹果，再说", "zh-CN-XiaoxiaoNeural", "-10%", "+2Hz"),
    VoiceEvent("v06-caregiver-d", 57.5, "I see an apple.", "en-US-AnaNeural"),
]


def ensure_dirs() -> None:
    for path in (OUT, FRAMES, AUDIO):
        path.mkdir(parents=True, exist_ok=True)


def run(cmd: list[str], *, context: str) -> None:
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"[error] {context}: command failed with exit code {exc.returncode}", file=sys.stderr)
        print(" ".join(cmd), file=sys.stderr)
        raise


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size=size)


F_TITLE = load_font(FONT_EN_BOLD, 44)
F_SMALL = load_font(FONT_EN_BOLD, 30)
F_SUB = load_font(FONT_EN_BOLD, 54)
F_SUB_SMALL = load_font(FONT_EN_BOLD, 44)
F_CN = load_font(FONT_CN, 42)
F_CN_TITLE = load_font(FONT_CN, 54)


def text_box(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def centered_text(draw: ImageDraw.ImageDraw, y: int, text: str, font: ImageFont.ImageFont, fill: tuple[int, int, int, int]) -> None:
    w, _ = text_box(draw, text, font)
    draw.text(((CANVAS_W - w) / 2, y), text, font=font, fill=fill)


def wrap_chars(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    tokens = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|[0-9]+|[^\sA-Za-z0-9]", text)
    lines: list[str] = []
    current = ""
    for token in tokens:
        separator = " " if current and token[0].isascii() and token[0].isalnum() and current[-1].isascii() and current[-1].isalnum() else ""
        candidate = current + separator + token
        if text_box(draw, candidate, font)[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current.rstrip())
            current = token
    if current:
        lines.append(current.rstrip())
    return lines


def wrap_words(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if text_box(draw, candidate, font)[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def eased_unit(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def current_shot(t: float) -> Shot:
    for shot in SHOTS:
        if shot.start <= t < shot.end:
            return shot
    return SHOTS[-1]


def is_speaking(t: float) -> bool:
    return any(event.start <= t <= event.start + speech_window(event.text) for event in VOICE_EVENTS)


def speech_window(text: str) -> float:
    words = max(1, len(text.replace("。", " ").replace("，", " ").replace(".", " ").split()))
    chinese_chars = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    if chinese_chars:
        return min(3.4, max(0.9, chinese_chars * 0.13 + words * 0.12))
    return min(2.4, max(0.65, words * 0.32))


def mouth_shape(t: float) -> str:
    if not is_speaking(t):
        return "closed"
    sequence = ["small", "wide", "round", "small", "closed"]
    return sequence[int((t * 9.0) % len(sequence))]


def add_soft_ellipse(layer: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int, int], blur: int = 18) -> None:
    temp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    mask = Image.new("L", layer.size, 0)
    draw_mask = ImageDraw.Draw(mask)
    draw_mask.ellipse(box, fill=color[3])
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    fill = Image.new("RGBA", layer.size, color)
    fill.putalpha(mask)
    layer.alpha_composite(fill)


def draw_table(layer: Image.Image) -> None:
    draw = ImageDraw.Draw(layer)
    add_soft_ellipse(layer, (80, 1220, 1010, 1708), COLORS["shadow"], 26)
    draw.ellipse((110, 1168, 970, 1595), fill=COLORS["table"], outline=COLORS["table_edge"], width=8)
    draw.ellipse((170, 1214, 910, 1510), fill=(250, 215, 150, 255), outline=(206, 157, 86, 255), width=4)
    draw.rounded_rectangle((235, 1510, 845, 1598), radius=30, fill=(213, 149, 82, 255))


def object_scale(focus: str, name: str, t: float) -> float:
    if focus not in {name, "review", "caregiver", "hello"}:
        return 0.75
    base = 1.0 if focus in {"review", "caregiver", "hello"} else 1.18
    pulse = 1 + 0.025 * math.sin(t * math.tau * 1.2)
    return base * pulse


def target_alpha(focus: str, name: str) -> int:
    if focus in {"review", "caregiver", "hello"} or focus == name:
        return 255
    return 72


def draw_focus_glow(layer: Image.Image, focus: str, t: float) -> None:
    positions = {
        "apple": (350, 1305),
        "banana": (540, 1300),
        "cup": (735, 1300),
    }
    if focus not in positions:
        return
    cx, cy = positions[focus]
    pulse = int(18 * math.sin(t * math.tau * 0.8))
    add_soft_ellipse(layer, (cx - 165 - pulse, cy - 92 - pulse, cx + 165 + pulse, cy + 100 + pulse), (255, 235, 134, 90), 20)
    draw = ImageDraw.Draw(layer)


def draw_apple(layer: Image.Image, cx: int, cy: int, scale: float, alpha: int = 255) -> None:
    temp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(temp)
    s = scale
    r = int(58 * s)
    draw.ellipse((cx - r - int(30 * s), cy - r, cx + int(10 * s), cy + r), fill=(232, 76, 62, alpha), outline=(132, 61, 39, alpha), width=max(3, int(5 * s)))
    draw.ellipse((cx - int(10 * s), cy - r, cx + r + int(30 * s), cy + r), fill=(236, 86, 67, alpha), outline=(132, 61, 39, alpha), width=max(3, int(5 * s)))
    draw.ellipse((cx - int(42 * s), cy - int(40 * s), cx - int(10 * s), cy - int(8 * s)), fill=(255, 172, 148, int(alpha * 0.62)))
    draw.line((cx, cy - r - int(6 * s), cx + int(14 * s), cy - r - int(45 * s)), fill=(101, 68, 39, alpha), width=max(3, int(7 * s)))
    draw.ellipse((cx + int(12 * s), cy - r - int(50 * s), cx + int(76 * s), cy - r - int(18 * s)), fill=(87, 158, 88, alpha), outline=(57, 108, 61, alpha), width=max(2, int(4 * s)))
    layer.alpha_composite(temp)


def draw_banana(layer: Image.Image, cx: int, cy: int, scale: float, alpha: int = 255) -> None:
    temp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(temp)
    s = scale
    box = (cx - int(142 * s), cy - int(76 * s), cx + int(152 * s), cy + int(126 * s))
    draw.arc(box, 18, 162, fill=(120, 83, 44, alpha), width=max(16, int(56 * s)))
    draw.arc(box, 18, 162, fill=(248, 209, 68, alpha), width=max(12, int(42 * s)))
    inner = (box[0] + int(20 * s), box[1] + int(26 * s), box[2] - int(16 * s), box[3] - int(12 * s))
    draw.arc(inner, 22, 158, fill=(255, 235, 120, alpha), width=max(4, int(10 * s)))
    draw.ellipse((cx - int(132 * s), cy + int(28 * s), cx - int(94 * s), cy + int(65 * s)), fill=(120, 83, 44, alpha))
    draw.ellipse((cx + int(112 * s), cy - int(28 * s), cx + int(150 * s), cy + int(10 * s)), fill=(120, 83, 44, alpha))
    layer.alpha_composite(temp)


def draw_cup(layer: Image.Image, cx: int, cy: int, scale: float, alpha: int = 255) -> None:
    temp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(temp)
    s = scale
    w, h = int(126 * s), int(148 * s)
    x0, y0 = cx - w // 2, cy - h // 2
    draw.rounded_rectangle((x0, y0 + int(25 * s), x0 + w, y0 + h), radius=int(21 * s), fill=(128, 198, 213, alpha), outline=(62, 128, 142, alpha), width=max(3, int(5 * s)))
    draw.ellipse((x0, y0, x0 + w, y0 + int(52 * s)), fill=(176, 226, 233, alpha), outline=(62, 128, 142, alpha), width=max(3, int(5 * s)))
    draw.ellipse((x0 + int(18 * s), y0 + int(11 * s), x0 + w - int(18 * s), y0 + int(39 * s)), fill=(244, 252, 251, alpha))
    draw.ellipse((x0 + w - int(10 * s), y0 + int(60 * s), x0 + w + int(62 * s), y0 + int(128 * s)), outline=(62, 128, 142, alpha), width=max(5, int(10 * s)))
    draw.rounded_rectangle((x0 + int(21 * s), y0 + int(76 * s), x0 + w - int(21 * s), y0 + int(125 * s)), radius=int(16 * s), fill=(147, 210, 222, alpha))
    layer.alpha_composite(temp)


def draw_objects(layer: Image.Image, focus: str, t: float) -> None:
    draw_focus_glow(layer, focus, t)
    if focus == "hello":
        draw_apple(layer, 372, 1336, 0.72, 210)
        draw_banana(layer, 535, 1332, 0.72, 210)
        draw_cup(layer, 712, 1332, 0.68, 210)
        return
    if focus in {"apple", "review", "caregiver"}:
        draw_apple(layer, 350, 1305, object_scale(focus, "apple", t), target_alpha(focus, "apple"))
    if focus in {"banana", "review", "caregiver"}:
        draw_banana(layer, 540, 1300, object_scale(focus, "banana", t), target_alpha(focus, "banana"))
    if focus in {"cup", "review", "caregiver"}:
        draw_cup(layer, 735, 1300, object_scale(focus, "cup", t), target_alpha(focus, "cup"))


def draw_header(layer: Image.Image, shot: Shot) -> None:
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((84, 90, 370, 154), radius=26, fill=(255, 249, 232, 226), outline=(255, 255, 255, 255), width=3)
    draw.text((114, 106), "Snack EP01 v2", font=F_SMALL, fill=COLORS["ink"])
    label = f"{int(shot.start)}-{int(shot.end)}s"
    draw.rounded_rectangle((814, 90, 998, 154), radius=30, fill=(104, 183, 165, 236))
    w, h = text_box(draw, label, F_SMALL)
    draw.text((814 + (184 - w) / 2, 90 + (64 - h) / 2 - 2), label, font=F_SMALL, fill=(255, 255, 255, 255))


def draw_subtitle(layer: Image.Image, shot: Shot, t: float) -> None:
    draw = ImageDraw.Draw(layer)
    if shot.cn_subtitle:
        draw.rounded_rectangle((82, 1540, 998, 1818), radius=36, fill=COLORS["cream_alpha"], outline=(255, 255, 255, 255), width=3)
        centered_text(draw, 1580, "家长提示", F_CN_TITLE, COLORS["ink"])
        y = 1662
        for line in wrap_chars(draw, shot.cn_subtitle, F_CN, 820)[:3]:
            centered_text(draw, y, line, F_CN, COLORS["muted"])
            y += 50
        return

    if not shot.subtitle:
        return
    # Keep subtitles visible mainly during speech, then fade down during the response pause.
    elapsed = t - shot.start
    alpha = 238
    if shot.focus in {"apple", "banana", "cup"} and elapsed > 4.2:
        alpha = 130
    panel_fill = (255, 249, 232, alpha)
    draw.rounded_rectangle((100, 1596, 980, 1718), radius=32, fill=panel_fill, outline=(255, 255, 255, alpha), width=3)
    font = F_SUB if len(shot.subtitle) <= 26 else F_SUB_SMALL
    lines = wrap_words(draw, shot.subtitle, font, 760)
    y = 1630 if len(lines) == 1 else 1610
    for line in lines[:2]:
        centered_text(draw, y, line, font, COLORS["ink"])
        y += 58


def draw_response_pause(layer: Image.Image, shot: Shot, t: float) -> None:
    if shot.focus not in {"apple", "banana", "cup", "review"}:
        return
    elapsed = t - shot.start
    if shot.focus in {"apple", "banana", "cup"}:
        active = 4.6 <= elapsed <= 6.9
    else:
        active = 6.2 <= elapsed <= 9.6
    if not active:
        return
    draw = ImageDraw.Draw(layer)
    opacity = int(80 + 60 * math.sin((t * math.tau) * 1.2) ** 2)
    cx, cy = 540, 1500
    for idx in range(3):
        x = cx - 54 + idx * 54
        draw.ellipse((x - 9, cy - 9, x + 9, cy + 9), fill=(104, 183, 165, opacity))


def draw_mouth(layer: Image.Image, shape: str) -> None:
    if shape == "closed":
        return
    # Feathered local repaint over the approved closed-mouth line.
    patch = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    mask = Image.new("L", layer.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse((442, 805, 632, 890), fill=214)
    mask = mask.filter(ImageFilter.GaussianBlur(8))
    fill = Image.new("RGBA", layer.size, COLORS["muzzle"])
    fill.putalpha(mask)
    patch.alpha_composite(fill)
    layer.alpha_composite(patch)

    draw = ImageDraw.Draw(layer)
    if shape == "small":
        draw.ellipse((507, 826, 551, 864), fill=(76, 46, 35, 255))
        draw.arc((496, 811, 564, 878), 18, 162, fill=(100, 63, 45, 220), width=4)
    elif shape == "round":
        draw.ellipse((499, 819, 561, 876), fill=(74, 45, 35, 255))
        draw.ellipse((514, 835, 546, 862), fill=(128, 72, 62, 160))
    elif shape == "wide":
        draw.rounded_rectangle((472, 828, 604, 866), radius=19, fill=(75, 45, 35, 255))
        draw.arc((468, 810, 608, 882), 20, 160, fill=(101, 64, 45, 200), width=4)


def draw_quality_marker(layer: Image.Image, shot: Shot, t: float) -> None:
    if shot.focus not in {"apple", "banana", "cup"}:
        return
    # A subtle gaze/attention cue, not a label or card.
    elapsed = t - shot.start
    if elapsed < 1.2 or elapsed > 4.4:
        return
    draw = ImageDraw.Draw(layer)
    x_map = {"apple": 350, "banana": 540, "cup": 735}
    cx = x_map[shot.focus]
    alpha = int(120 * eased_unit(min(1, elapsed / 0.8)))
    draw.line((705, 1115, cx + 20, 1220), fill=(104, 183, 165, alpha), width=7)


def render_frame(base: Image.Image, t: float) -> Image.Image:
    shot = current_shot(t)
    layer = base.copy()
    # Warm unifying pass keeps deterministic drawings closer to the source illustration.
    layer.alpha_composite(Image.new("RGBA", layer.size, (255, 246, 218, 30)))
    draw_table(layer)
    draw_objects(layer, shot.focus, t)
    draw_mouth(layer, mouth_shape(t))
    draw_header(layer, shot)
    draw_response_pause(layer, shot, t)
    draw_subtitle(layer, shot, t)
    return layer.convert("RGB")


def create_storyboard(base: Image.Image) -> None:
    preview_times = [0.8, 6.8, 16.8, 26.8, 38.0, 52.0]
    thumb_w, thumb_h = 300, 533
    sheet = Image.new("RGB", (thumb_w * 3 + 80, (thumb_h + 76) * 2 + 62), (248, 241, 220))
    draw = ImageDraw.Draw(sheet)
    for index, time_value in enumerate(preview_times):
        shot = current_shot(time_value)
        frame = render_frame(base, time_value)
        frame_path = FRAMES / f"snack-EP01-v2-{shot.shot_id}.png"
        frame.save(frame_path, optimize=True)
        thumb = frame.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        row, col = divmod(index, 3)
        x = 20 + col * (thumb_w + 20)
        y = 38 + row * (thumb_h + 76)
        sheet.paste(thumb, (x, y))
        label = f"{int(shot.start)}-{int(shot.end)}s  {shot.shot_id}"
        draw.text((x + 8, y + thumb_h + 12), label, font=F_SMALL, fill=COLORS["ink"])
    sheet.save(STORYBOARD, optimize=True)


async def synthesize_event(event: VoiceEvent, warnings: list[str]) -> Path | None:
    sys.path.insert(0, str(DEPS))
    try:
        import edge_tts
    except Exception as exc:
        warnings.append(f"edge-tts import failed for {event.event_id}: {exc}")
        return None

    out_mp3 = AUDIO / f"{event.event_id}.mp3"
    if out_mp3.exists() and out_mp3.stat().st_size > 0:
        return out_mp3
    try:
        communicate = edge_tts.Communicate(event.text, event.voice, rate=event.rate, pitch=event.pitch)
        await communicate.save(str(out_mp3))
    except Exception as exc:
        warnings.append(f"TTS failed for {event.event_id} ({event.voice}): {exc}")
        return None
    return out_mp3


async def synthesize_audio() -> tuple[Path, list[str], bool]:
    warnings: list[str] = []
    generated: list[tuple[VoiceEvent, Path]] = []
    for event in VOICE_EVENTS:
        mp3 = await synthesize_event(event, warnings)
        if mp3 is not None and mp3.exists() and mp3.stat().st_size > 0:
            wav = AUDIO / f"{event.event_id}.wav"
            if not wav.exists() or wav.stat().st_size == 0:
                run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav)], context=f"convert {event.event_id} to wav")
            generated.append((event, wav))

    final_audio = AUDIO / "snack-EP01-v2-narration.wav"
    if not generated:
        warnings.append("No natural TTS events were generated; using silent placeholder audio.")
        run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=44100:cl=stereo",
                "-t",
                str(DURATION),
                "-c:a",
                "pcm_s16le",
                str(final_audio),
            ],
            context="create silent fallback audio",
        )
        return final_audio, warnings, False

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for _, wav in generated:
        cmd.extend(["-i", str(wav)])
    filters: list[str] = []
    delayed_labels: list[str] = []
    for index, (event, _) in enumerate(generated):
        delay_ms = int(event.start * 1000)
        label = f"a{index}"
        filters.append(f"[{index}:a]adelay={delay_ms}|{delay_ms},apad,atrim=0:{DURATION}[{label}]")
        delayed_labels.append(f"[{label}]")
    filter_complex = ";".join(filters) + ";" + "".join(delayed_labels) + f"amix=inputs={len(delayed_labels)}:normalize=0,atrim=0:{DURATION}[mix]"
    cmd.extend(["-filter_complex", filter_complex, "-map", "[mix]", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(final_audio)])
    run(cmd, context="mix natural narration timeline")
    return final_audio, warnings, True


def render_video(base: Image.Image, audio_path: Path) -> None:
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
        str(audio_path),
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
        "128k",
        "-movflags",
        "+faststart",
        str(VIDEO),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    total_frames = int(DURATION * FPS)
    try:
        for frame_index in range(total_frames):
            t = frame_index / FPS
            frame = render_frame(base, t)
            proc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        print("[error] render_video: ffmpeg pipe closed while writing frames", file=sys.stderr)
        raise
    finally:
        proc.stdin.close()
    return_code = proc.wait()
    if return_code:
        print(f"[error] render_video: ffmpeg exited with {return_code}", file=sys.stderr)
        raise SystemExit(return_code)


def write_html() -> None:
    HTML.write_text(
        f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Snack EP01 v2</title>
  <style>
    body {{ margin: 0; background: #f7efd8; color: #433a2f; font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif; }}
    main {{ min-height: 100vh; display: grid; place-items: center; padding: 28px; box-sizing: border-box; }}
    .wrap {{ width: min(520px, 100%); }}
    h1 {{ margin: 0 0 14px; font-size: 22px; }}
    video {{ width: 100%; aspect-ratio: 9 / 16; background: #000; border-radius: 8px; box-shadow: 0 14px 36px rgba(72, 55, 32, .18); }}
    p {{ margin: 12px 0 0; line-height: 1.5; font-size: 14px; }}
    a {{ color: #2e7f76; }}
  </style>
</head>
<body>
  <main>
    <div class="wrap">
      <h1>Snack EP01 v2</h1>
      <video controls preload="metadata" poster="{STORYBOARD.name}" src="{VIDEO.name}"></video>
      <p>60 秒竖屏审片样板。<a href="{VIDEO.name}">直接打开 MP4</a></p>
    </div>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def probe_media() -> dict:
    result = subprocess.run(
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
            str(VIDEO),
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    return json.loads(result.stdout)


def detect_volume() -> str:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(VIDEO),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    return "\n".join(line.strip() for line in result.stderr.splitlines() if "mean_volume" in line or "max_volume" in line)


def write_reports(media_info: dict, volume_info: str, warnings: list[str], natural_audio: bool) -> None:
    criteria = [
        ("教学目标", "5/5", "只保留 apple / banana / cup 与 I see a/an ___，没有新增额外句型。"),
        ("互动停顿", "4/5", "每个目标词后留有视觉等待点和点状节奏提示；后续可用真人配音进一步强化停顿。"),
        ("画面融合", "4/5", "取消白卡贴片，物件放入桌面并使用遮挡关系和柔和焦点光；仍是确定性草稿，非最终手绘镜头。"),
        ("角色一致性", "5/5", "Mila 主体来自批准立绘，只局部覆盖嘴形。"),
        ("口型动作", "4/5", "英文与家长提示语音段有 3 个开口形态循环，静默段闭嘴；未做逐音素精确对齐。"),
        ("音频", "4/5" if natural_audio else "2/5", "使用 edge neural TTS 事件式排布。" if natural_audio else "自然 TTS 未生成，已降级为静音占位。"),
        ("字幕", "4/5", "英文字幕短句同步，中文只在家长提示段出现。"),
        ("年龄适配", "5/5", "日常 snack table 场景、低干扰、亲子共看提示。"),
        ("亲子迁移", "5/5", "结尾明确家长拿真实苹果、等待宝宝看向物体后再说句子。"),
    ]
    lines = [
        "# Snack EP01 v2 QA",
        "",
        "## Media Check",
        "",
        f"- File: `{VIDEO}`",
        f"- Probe: `{json.dumps(media_info, ensure_ascii=False)}`",
        f"- Volume: `{volume_info or 'not detected'}`",
        "",
        "## Review Rubric",
        "",
    ]
    for name, score, note in criteria:
        lines.append(f"- {name}: {score} - {note}")
    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)
    lines.extend(
        [
            "",
            "## Improvement Notes",
            "",
            "- 下一版若要达到正式发布级，建议换真人儿童英语旁白或已授权商业 TTS，并做逐句审音。",
            "- 物件与桌面已从白卡贴片改为融合草稿；正式版建议用同风格分镜图或动画资产重绘每个镜头。",
            "- 当前口型是轻量级说话感，适合审片样板；正式版建议基于最终音频做音素级或至少音节级嘴形时间表。",
        ]
    )
    QA.write_text("\n".join(lines) + "\n", encoding="utf-8")

    METADATA.write_text(
        json.dumps(
            {
                "episode_id": "snack-EP01",
                "version": "v2",
                "duration_seconds": DURATION,
                "fps": FPS,
                "resolution": f"{CANVAS_W}x{CANVAS_H}",
                "character_reference": str(MILA_MASTER),
                "natural_audio_generated": natural_audio,
                "voice_events": [event.__dict__ for event in VOICE_EVENTS],
                "shots": [shot.__dict__ for shot in SHOTS],
                "outputs": {
                    "video": str(VIDEO),
                    "player_html": str(HTML),
                    "storyboard": str(STORYBOARD),
                    "qa": str(QA),
                    "metadata": str(METADATA),
                },
                "warnings": warnings,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    ensure_dirs()
    base = Image.open(MILA_MASTER).convert("RGBA").resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)
    base = ImageEnhance.Color(base).enhance(0.96)
    base = ImageEnhance.Contrast(base).enhance(0.98)

    create_storyboard(base)
    audio_path, warnings, natural_audio = asyncio.run(synthesize_audio())
    render_video(base, audio_path)
    write_html()
    media_info = probe_media()
    volume_info = detect_volume()
    write_reports(media_info, volume_info, warnings, natural_audio)
    print(VIDEO)
    print(HTML)
    print(STORYBOARD)
    print(QA)


if __name__ == "__main__":
    main()
