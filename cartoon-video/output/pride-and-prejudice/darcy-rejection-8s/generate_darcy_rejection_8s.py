#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output" / "pride-and-prejudice" / "darcy-rejection-8s"
AUDIO_DIR = OUT / "audio"
KEYFRAME_DIR = OUT / "keyframes"

VIDEO = OUT / "darcy-rejection-8s.mp4"
PLAYER_HTML = OUT / "darcy-rejection-8s-player.html"
STORYBOARD = OUT / "darcy-rejection-8s-storyboard.png"
METADATA = OUT / "darcy-rejection-8s-metadata.json"
FINAL_AUDIO = AUDIO_DIR / "darcy-rejection-8s-audio.wav"

CANVAS_W = 1080
CANVAS_H = 1920
FPS = 24
DURATION = 8.0
SAMPLE_RATE = 48_000

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
SAY = shutil.which("say") or "/usr/bin/say"

FONT_SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
FONT_SERIF_BOLD = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
FONT_SANS = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_SANS_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

COLORS = {
    "wall": (220, 197, 166, 255),
    "wainscot": (105, 121, 105, 255),
    "wainscot_dark": (69, 89, 78, 255),
    "floor": (123, 87, 58, 255),
    "floor_light": (154, 109, 72, 255),
    "curtain": (58, 109, 99, 255),
    "curtain_dark": (36, 74, 70, 255),
    "carpet": (126, 48, 55, 255),
    "carpet_gold": (219, 181, 93, 255),
    "desk": (95, 57, 38, 255),
    "desk_light": (132, 82, 52, 255),
    "paper": (250, 241, 213, 255),
    "ink": (48, 39, 34, 255),
    "muted": (92, 76, 66, 255),
    "caption": (255, 249, 232, 238),
    "caption_line": (210, 184, 139, 230),
    "darcy_coat": (37, 45, 61, 255),
    "darcy_vest": (220, 210, 185, 255),
    "darcy_breeches": (78, 82, 91, 255),
    "elizabeth_dress": (239, 229, 196, 255),
    "elizabeth_sash": (87, 119, 121, 255),
    "skin": (232, 184, 151, 255),
    "skin_shadow": (200, 139, 111, 255),
    "hair_brown": (84, 48, 35, 255),
    "hair_dark": (40, 30, 28, 255),
}


@dataclass(frozen=True)
class VoiceLine:
    speaker: str
    start: float
    end: float
    text: str
    voice: str
    rate: int


VOICE_LINES = [
    VoiceLine(
        speaker="Darcy",
        start=1.45,
        end=4.15,
        text="In vain have I struggled. I admire and love you.",
        voice="Daniel",
        rate=182,
    ),
    VoiceLine(
        speaker="Elizabeth",
        start=4.65,
        end=6.55,
        text="I cannot accept you, Mr. Darcy.",
        voice="Samantha",
        rate=184,
    ),
]


def run(cmd: list[str], *, context: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(cmd, text=True, capture_output=True)
    if result.returncode != 0:
        print(f"[error] {context}", file=sys.stderr)
        print(" ".join(cmd), file=sys.stderr)
        if result.stdout:
            print(result.stdout, file=sys.stderr)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"{context} failed with exit code {result.returncode}")
    return result


def ensure_dirs() -> None:
    for path in (OUT, AUDIO_DIR, KEYFRAME_DIR):
        path.mkdir(parents=True, exist_ok=True)


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size=size)
    except OSError as error:
        print(f"[warn] font fallback for {path}: {error}", file=sys.stderr)
        return ImageFont.load_default(size=size)


F_TITLE = load_font(FONT_SERIF_BOLD, 48)
F_TAG = load_font(FONT_SANS_BOLD, 24)
F_BODY = load_font(FONT_SERIF, 35)
F_BODY_BOLD = load_font(FONT_SERIF_BOLD, 39)
F_SMALL = load_font(FONT_SANS, 24)
F_SMALL_BOLD = load_font(FONT_SANS_BOLD, 28)


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def centered_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    *,
    x0: int = 0,
    x1: int = CANVAS_W,
) -> None:
    width, _ = text_size(draw, text, font)
    draw.text((x0 + (x1 - x0 - width) / 2, y), text, font=font, fill=fill)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        current = ""
        for word in raw_line.split():
            candidate = word if not current else f"{current} {word}"
            if text_size(draw, candidate, font)[0] <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def ease_unit(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return 0.5 - 0.5 * math.cos(math.pi * value)


def draw_soft_shadow(layer: Image.Image, box: tuple[int, int, int, int], alpha: int = 76, blur: int = 18) -> None:
    mask = Image.new("L", layer.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse(box, fill=alpha)
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    fill = Image.new("RGBA", layer.size, (42, 28, 20, 255))
    fill.putalpha(mask)
    layer.alpha_composite(fill)


def draw_room(layer: Image.Image, t: float) -> None:
    draw = ImageDraw.Draw(layer)
    draw.rectangle((0, 0, CANVAS_W, CANVAS_H), fill=COLORS["wall"])
    draw.rectangle((0, 892, CANVAS_W, CANVAS_H), fill=COLORS["floor"])

    for y in range(900, CANVAS_H, 84):
        draw.line((0, y, CANVAS_W, y - 48), fill=COLORS["floor_light"], width=3)
    draw.rectangle((0, 690, CANVAS_W, 925), fill=COLORS["wainscot"])
    for x in range(0, CANVAS_W, 136):
        draw.rectangle((x + 12, 722, x + 110, 890), outline=COLORS["wainscot_dark"], width=4)
    draw.rectangle((0, 670, CANVAS_W, 710), fill=COLORS["wainscot_dark"])
    draw.rectangle((0, 914, CANVAS_W, 940), fill=(70, 57, 44, 255))

    draw.rounded_rectangle((112, 118, 468, 545), radius=8, fill=(184, 211, 205, 255), outline=(77, 95, 90, 255), width=7)
    draw.line((290, 118, 290, 545), fill=(77, 95, 90, 255), width=4)
    draw.line((112, 322, 468, 322), fill=(77, 95, 90, 255), width=4)
    draw.ellipse((348, 170, 430, 252), fill=(242, 204, 103, 255))
    draw.rectangle((112, 350, 468, 545), fill=(157, 193, 191, 140))

    sway = int(math.sin(t * math.tau * 0.16) * 8)
    draw.polygon([(70, 88), (156 + sway, 88), (140 + sway, 606), (54, 608)], fill=COLORS["curtain"])
    draw.polygon([(424 - sway, 88), (516, 88), (536, 608), (438 - sway, 606)], fill=COLORS["curtain_dark"])
    draw.rectangle((54, 84, 536, 126), fill=(82, 60, 49, 255))

    draw.rounded_rectangle((650, 180, 1008, 640), radius=7, fill=(164, 142, 116, 255), outline=(85, 66, 54, 255), width=6)
    draw.rounded_rectangle((682, 222, 976, 606), radius=4, fill=(194, 168, 132, 255), outline=(95, 76, 63, 255), width=3)
    centered_text(draw, 384, "Rosings", F_BODY, (89, 66, 50, 235), x0=682, x1=976)

    draw.rounded_rectangle((74, 1058, 1012, 1548), radius=30, fill=COLORS["carpet"])
    draw.rounded_rectangle((110, 1095, 976, 1510), radius=22, outline=COLORS["carpet_gold"], width=8)
    draw.rounded_rectangle((170, 1160, 916, 1445), radius=20, outline=(198, 143, 73, 255), width=4)


def draw_desk(layer: Image.Image, t: float) -> None:
    draw = ImageDraw.Draw(layer)
    draw_soft_shadow(layer, (90, 1194, 460, 1304), 54, 15)
    draw.rounded_rectangle((92, 1012, 468, 1265), radius=24, fill=COLORS["desk"], outline=(65, 38, 28, 255), width=5)
    draw.rounded_rectangle((120, 1038, 444, 1136), radius=18, fill=COLORS["desk_light"])
    for x in (152, 270, 388):
        draw.ellipse((x - 9, 1168, x + 9, 1186), fill=(215, 174, 89, 255))
    draw.rectangle((132, 1260, 166, 1450), fill=(64, 37, 27, 255))
    draw.rectangle((394, 1260, 428, 1450), fill=(64, 37, 27, 255))

    paper_shift = int(math.sin(t * math.tau * 0.7) * 2)
    draw.polygon(
        [(220, 956 + paper_shift), (404, 978 + paper_shift), (382, 1108 + paper_shift), (198, 1088 + paper_shift)],
        fill=COLORS["paper"],
        outline=(194, 164, 126, 255),
    )
    for idx in range(5):
        y = 1000 + paper_shift + idx * 18
        draw.line((232, y, 360, y + 14), fill=(126, 97, 75, 170), width=2)


def draw_top_labels(layer: Image.Image) -> None:
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((58, 54, 480, 104), radius=25, fill=(255, 249, 232, 218), outline=(215, 185, 139, 170), width=2)
    draw.text((88, 68), "Pride and Prejudice - Chapter 34", font=F_TAG, fill=COLORS["ink"])
    draw.rounded_rectangle((826, 54, 1018, 104), radius=25, fill=(55, 91, 88, 232))
    centered_text(draw, 68, "8 seconds", F_TAG, (255, 249, 232, 255), x0=826, x1=1018)


def draw_title_card(layer: Image.Image, t: float) -> None:
    if t > 1.25:
        return
    draw = ImageDraw.Draw(layer)
    opacity = int(220 * (1 - ease_unit(max(0, t - 0.7) / 0.55)))
    if opacity <= 0:
        return
    overlay = Image.new("RGBA", layer.size, (30, 24, 20, min(85, opacity // 2)))
    layer.alpha_composite(overlay)
    draw.rounded_rectangle((112, 1458, 968, 1694), radius=26, fill=(255, 249, 232, opacity), outline=(220, 185, 130, opacity), width=3)
    centered_text(draw, 1508, "Darcy's First Proposal", F_TITLE, (48, 39, 34, opacity))
    centered_text(draw, 1582, "Elizabeth refuses him at Rosings.", F_BODY, (88, 70, 56, opacity))


def draw_eye(draw: ImageDraw.ImageDraw, cx: int, cy: int, mood: str) -> None:
    if mood == "downcast":
        draw.arc((cx - 10, cy - 2, cx + 10, cy + 14), 200, 340, fill=COLORS["ink"], width=3)
        return
    if mood == "stern":
        draw.line((cx - 12, cy - 8, cx + 10, cy - 3), fill=COLORS["ink"], width=3)
    elif mood == "shocked":
        draw.ellipse((cx - 9, cy - 7, cx + 9, cy + 9), fill=(255, 248, 235, 255), outline=COLORS["ink"], width=2)
        draw.ellipse((cx - 3, cy - 1, cx + 3, cy + 5), fill=COLORS["ink"])
        return
    else:
        draw.ellipse((cx - 8, cy - 5, cx + 8, cy + 7), fill=(255, 248, 235, 255), outline=COLORS["ink"], width=2)
    draw.ellipse((cx - 3, cy - 1, cx + 3, cy + 5), fill=COLORS["ink"])


def draw_mouth(draw: ImageDraw.ImageDraw, cx: int, cy: int, speaking: bool, mood: str) -> None:
    if speaking:
        draw.ellipse((cx - 13, cy - 8, cx + 13, cy + 12), fill=(91, 45, 48, 255))
        draw.arc((cx - 9, cy - 4, cx + 10, cy + 11), 0, 180, fill=(170, 90, 92, 210), width=2)
        return
    if mood == "stern":
        draw.line((cx - 15, cy + 4, cx + 13, cy + 1), fill=COLORS["ink"], width=3)
    elif mood == "shocked":
        draw.ellipse((cx - 6, cy - 2, cx + 6, cy + 10), outline=COLORS["ink"], width=3)
    else:
        draw.arc((cx - 14, cy - 2, cx + 14, cy + 11), 20, 155, fill=COLORS["ink"], width=3)


def draw_darcy(layer: Image.Image, t: float) -> None:
    enter = ease_unit((t - 0.85) / 1.05)
    retreat = ease_unit((t - 6.45) / 1.0)
    x = int(78 + enter * 285 - retreat * 42)
    y = 872
    speaking = 1.45 <= t <= 4.1 and int(t * 12) % 3 != 0
    mood = "shocked" if t >= 6.15 else "anxious"

    draw = ImageDraw.Draw(layer)
    draw_soft_shadow(layer, (x - 52, y + 602, x + 292, y + 696), 70, 20)

    draw.polygon(
        [(x + 92, y + 190), (x + 210, y + 190), (x + 246, y + 508), (x + 55, y + 508)],
        fill=COLORS["darcy_coat"],
        outline=(22, 28, 40, 255),
    )
    draw.polygon([(x + 128, y + 198), (x + 184, y + 198), (x + 198, y + 404), (x + 108, y + 404)], fill=COLORS["darcy_vest"])
    draw.polygon([(x + 92, y + 208), (x + 146, y + 380), (x + 72, y + 520)], fill=(28, 35, 50, 255))
    draw.polygon([(x + 210, y + 208), (x + 160, y + 380), (x + 242, y + 520)], fill=(28, 35, 50, 255))
    draw.polygon([(x + 122, y + 508), (x + 168, y + 508), (x + 158, y + 660), (x + 106, y + 660)], fill=COLORS["darcy_breeches"])
    draw.polygon([(x + 184, y + 508), (x + 228, y + 508), (x + 238, y + 660), (x + 186, y + 660)], fill=COLORS["darcy_breeches"])
    draw.rounded_rectangle((x + 88, y + 646, x + 164, y + 684), radius=14, fill=(30, 26, 25, 255))
    draw.rounded_rectangle((x + 182, y + 646, x + 258, y + 684), radius=14, fill=(30, 26, 25, 255))

    arm_shift = int(math.sin(t * math.tau * 0.75) * 6) if speaking else 0
    draw.line((x + 80, y + 238, x + 30, y + 382 - arm_shift), fill=COLORS["darcy_coat"], width=32)
    draw.ellipse((x + 16, y + 366 - arm_shift, x + 50, y + 404 - arm_shift), fill=COLORS["skin"])
    draw.line((x + 222, y + 238, x + 278, y + 358 + arm_shift), fill=COLORS["darcy_coat"], width=32)
    draw.ellipse((x + 260, y + 340 + arm_shift, x + 294, y + 378 + arm_shift), fill=COLORS["skin"])

    draw.ellipse((x + 100, y + 58, x + 210, y + 174), fill=COLORS["skin"], outline=COLORS["skin_shadow"], width=3)
    draw.pieslice((x + 92, y + 38, x + 218, y + 152), 190, 20, fill=COLORS["hair_dark"])
    draw.polygon([(x + 96, y + 86), (x + 122, y + 48), (x + 148, y + 82)], fill=COLORS["hair_dark"])
    draw.rectangle((x + 142, y + 164, x + 168, y + 205), fill=COLORS["skin"])
    draw.polygon([(x + 132, y + 200), (x + 156, y + 240), (x + 184, y + 200)], fill=(248, 246, 232, 255))
    draw_eye(draw, x + 130, y + 112, mood)
    draw_eye(draw, x + 180, y + 112, mood)
    draw.line((x + 156, y + 116, x + 148, y + 138, x + 160, y + 140), fill=COLORS["skin_shadow"], width=2)
    draw_mouth(draw, x + 156, y + 148, speaking, mood)


def draw_elizabeth(layer: Image.Image, t: float) -> None:
    stand = ease_unit((t - 3.55) / 0.75)
    x = int(648 + ease_unit((t - 4.2) / 1.2) * 40)
    y = int(930 - stand * 90)
    speaking = 4.65 <= t <= 6.55 and int(t * 12) % 4 != 0
    if t < 1.45:
        mood = "downcast"
    elif t < 3.9:
        mood = "shocked"
    else:
        mood = "stern"

    draw = ImageDraw.Draw(layer)
    draw_soft_shadow(layer, (x - 84, y + 670, x + 316, y + 770), 62, 20)

    dress_sway = math.sin(t * math.tau * 0.45) * 9
    draw.polygon(
        [
            (x + 88, y + 220),
            (x + 218, y + 220),
            (x + 300 + dress_sway, y + 706),
            (x - 2 + dress_sway, y + 706),
        ],
        fill=COLORS["elizabeth_dress"],
        outline=(190, 174, 143, 255),
    )
    draw.polygon([(x + 94, y + 336), (x + 226, y + 336), (x + 270, y + 706), (x + 44, y + 706)], fill=(228, 213, 178, 255))
    draw.rectangle((x + 88, y + 318, x + 222, y + 346), fill=COLORS["elizabeth_sash"])
    draw.polygon([(x + 92, y + 220), (x + 42, y + 394), (x + 82, y + 404), (x + 126, y + 256)], fill=(232, 220, 190, 255))
    draw.polygon([(x + 218, y + 222), (x + 284, y + 392), (x + 244, y + 408), (x + 188, y + 258)], fill=(232, 220, 190, 255))

    if t < 3.55:
        draw.line((x + 74, y + 398, x - 24, y + 494), fill=COLORS["skin"], width=24)
        draw.polygon([(x - 70, y + 500), (x + 22, y + 482), (x + 12, y + 544)], fill=COLORS["paper"], outline=(194, 164, 126, 255))
    else:
        arm_raise = ease_unit((t - 4.2) / 0.55)
        draw.line((x + 72, y + 396, x + 28, y + 486 - int(arm_raise * 28)), fill=COLORS["skin"], width=24)
        draw.line((x + 232, y + 398, x + 286, y + 456 - int(arm_raise * 30)), fill=COLORS["skin"], width=24)
        draw.ellipse((x + 268, y + 438 - int(arm_raise * 30), x + 304, y + 474 - int(arm_raise * 30)), fill=COLORS["skin"])

    draw.rectangle((x + 138, y + 174, x + 166, y + 226), fill=COLORS["skin"])
    draw.ellipse((x + 96, y + 52, x + 212, y + 178), fill=COLORS["skin"], outline=COLORS["skin_shadow"], width=3)
    draw.pieslice((x + 80, y + 34, x + 218, y + 146), 175, 360, fill=COLORS["hair_brown"])
    draw.ellipse((x + 112, y + 18, x + 192, y + 82), fill=COLORS["hair_brown"])
    draw.arc((x + 94, y + 62, x + 210, y + 160), 182, 350, fill=(57, 31, 23, 255), width=5)
    draw_eye(draw, x + 124, y + 108, mood)
    draw_eye(draw, x + 174, y + 108, mood)
    draw.line((x + 150, y + 116, x + 142, y + 138, x + 154, y + 140), fill=COLORS["skin_shadow"], width=2)
    draw_mouth(draw, x + 150, y + 150, speaking, mood)


def active_voice_line(t: float) -> VoiceLine | None:
    for line in VOICE_LINES:
        if line.start <= t <= line.end:
            return line
    return None


def draw_caption(layer: Image.Image, t: float) -> None:
    draw = ImageDraw.Draw(layer)
    line = active_voice_line(t)
    if line is not None:
        speaker_color = (51, 83, 80, 255) if line.speaker == "Elizabeth" else (63, 72, 98, 255)
        box = (84, 1556, 996, 1766)
        draw.rounded_rectangle(box, radius=30, fill=COLORS["caption"], outline=COLORS["caption_line"], width=3)
        draw.text((132, 1590), f"{line.speaker}:", font=F_SMALL_BOLD, fill=speaker_color)
        lines = wrap_text(draw, line.text, F_BODY_BOLD, 760)
        y = 1636 if len(lines) == 1 else 1622
        for text_line in lines[:2]:
            centered_text(draw, y, text_line, F_BODY_BOLD, COLORS["ink"], x0=112, x1=968)
            y += 54
        return

    if 6.65 <= t <= 8.0:
        box = (116, 1546, 964, 1764)
        draw.rounded_rectangle(box, radius=28, fill=COLORS["caption"], outline=COLORS["caption_line"], width=3)
        centered_text(draw, 1592, "The first proposal is refused.", F_BODY_BOLD, COLORS["ink"], x0=116, x1=964)
        centered_text(draw, 1660, "A turning point in Chapter 34", F_SMALL, COLORS["muted"], x0=116, x1=964)


def draw_camera_vignette(layer: Image.Image, t: float) -> None:
    overlay = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, CANVAS_W, CANVAS_H), outline=(47, 31, 24, 60), width=34)
    if t >= 6.2:
        alpha = int(42 * ease_unit((t - 6.2) / 1.5))
        draw.rectangle((0, 0, CANVAS_W, CANVAS_H), fill=(36, 28, 25, alpha))
    layer.alpha_composite(overlay)


def render_scene(t: float) -> Image.Image:
    layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    draw_room(layer, t)
    draw_desk(layer, t)
    draw_darcy(layer, t)
    draw_elizabeth(layer, t)
    draw_top_labels(layer)
    draw_caption(layer, t)
    draw_title_card(layer, t)
    draw_camera_vignette(layer, t)
    return layer.convert("RGB")


def synthesize_voice_lines() -> list[Path]:
    wav_paths: list[Path] = []
    for index, line in enumerate(VOICE_LINES, start=1):
        raw = AUDIO_DIR / f"{index:02d}-{line.speaker.lower()}-raw.aiff"
        wav = AUDIO_DIR / f"{index:02d}-{line.speaker.lower()}.wav"
        run([SAY, "-v", line.voice, "-r", str(line.rate), "-o", str(raw), line.text], context=f"synthesize {line.speaker}")
        run(
            [
                FFMPEG,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(raw),
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(wav),
            ],
            context=f"convert {line.speaker} voice",
        )
        wav_paths.append(wav)
    return wav_paths


def build_audio() -> None:
    voice_paths = synthesize_voice_lines()
    cmd = [
        FFMPEG,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"anullsrc=r={SAMPLE_RATE}:cl=stereo",
    ]
    for path in voice_paths:
        cmd.extend(["-i", str(path)])
    cmd.extend(
        [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=196:duration={DURATION}:sample_rate={SAMPLE_RATE}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=293.66:duration={DURATION}:sample_rate={SAMPLE_RATE}",
        ]
    )

    filters = [f"[0:a]atrim=0:{DURATION},volume=0[base]"]
    labels = ["[base]"]
    for index, line in enumerate(VOICE_LINES, start=1):
        delay = int(line.start * 1000)
        filters.append(
            f"[{index}:a]volume=1.08,adelay={delay}|{delay},apad,atrim=0:{DURATION}[voice{index}]"
        )
        labels.append(f"[voice{index}]")

    tone_start = len(VOICE_LINES) + 1
    filters.append(f"[{tone_start}:a]volume=0.022,afade=t=in:st=0:d=0.4,afade=t=out:st=7.1:d=0.8[tone1]")
    filters.append(f"[{tone_start + 1}:a]volume=0.014,afade=t=in:st=0:d=0.7,afade=t=out:st=6.8:d=1.0[tone2]")
    labels.extend(["[tone1]", "[tone2]"])
    filter_complex = (
        ";".join(filters)
        + ";"
        + "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0,atrim=0:{DURATION},loudnorm=I=-18:TP=-2:LRA=9[out]"
    )
    cmd.extend(["-filter_complex", filter_complex, "-map", "[out]", "-c:a", "pcm_s16le", str(FINAL_AUDIO)])
    run(cmd, context="mix final audio")


def render_video() -> None:
    cmd = [
        FFMPEG,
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
        str(FINAL_AUDIO),
        "-t",
        str(DURATION),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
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
            frame = render_scene(frame_index / FPS)
            proc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        print("[error] ffmpeg video pipe closed while rendering", file=sys.stderr)
        raise
    finally:
        proc.stdin.close()
    return_code = proc.wait()
    if return_code != 0:
        raise RuntimeError(f"render video failed with exit code {return_code}")


def create_storyboard() -> None:
    times = [0.75, 2.35, 4.9, 6.95]
    thumb_w, thumb_h = 250, 444
    margin = 28
    label_h = 54
    sheet = Image.new("RGB", (margin * 5 + thumb_w * 4, margin * 2 + thumb_h + label_h), (235, 222, 197))
    draw = ImageDraw.Draw(sheet)
    label_font = load_font(FONT_SANS_BOLD, 24)
    for index, time_value in enumerate(times):
        frame = render_scene(time_value)
        keyframe_path = KEYFRAME_DIR / f"darcy-rejection-8s-{index + 1:02d}.png"
        frame.save(keyframe_path, optimize=True)
        thumb = frame.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        x = margin + index * (thumb_w + margin)
        y = margin
        sheet.paste(thumb, (x, y))
        draw.text((x + 8, y + thumb_h + 12), f"{time_value:.2f}s", font=label_font, fill=COLORS["ink"])
    sheet.save(STORYBOARD, optimize=True)


def probe_media(path: Path) -> dict[str, object]:
    result = run(
        [
            FFPROBE,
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


def write_player() -> None:
    PLAYER_HTML.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Darcy Rejected - 8s Clip</title>
  <style>
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #ded0b8;
      color: #302722;
      font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    }}
    main {{
      width: min(520px, 92vw);
      padding: 28px 0;
    }}
    h1 {{
      margin: 0 0 14px;
      font-size: 22px;
      letter-spacing: 0;
      font-weight: 700;
    }}
    video {{
      display: block;
      width: 100%;
      aspect-ratio: 9 / 16;
      background: #000;
      border-radius: 8px;
      box-shadow: 0 18px 56px rgba(48, 39, 34, 0.28);
    }}
    p {{
      margin: 12px 0 0;
      font-size: 14px;
      line-height: 1.5;
      color: #5c4c42;
    }}
    a {{
      color: #345f5a;
    }}
  </style>
</head>
<body>
  <main>
    <h1>Darcy Rejected - 8s Clip</h1>
    <video controls playsinline preload="metadata" poster="{STORYBOARD.name}" src="{VIDEO.name}"></video>
    <p>Based on <em>Pride and Prejudice</em>, Chapter 34. <a href="{VIDEO.name}">Open MP4</a></p>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def write_metadata(media_info: dict[str, object], audio_info: dict[str, object]) -> None:
    METADATA.write_text(
        json.dumps(
            {
                "title": "Darcy Rejected - 8s Clip",
                "source": {
                    "book": "Pride and Prejudice",
                    "author": "Jane Austen",
                    "chapter": "Volume II, Chapter XI / Chapter 34",
                    "scene_summary": "Darcy proposes to Elizabeth at Rosings; she refuses after his proud proposal and her anger over Jane and Wickham.",
                    "references": [
                        "https://www.gutenberg.org/files/1342/1342-h/1342-h.htm",
                        "https://pemberley.com/janeinfo/ppv2n34.html",
                    ],
                },
                "duration_seconds": DURATION,
                "fps": FPS,
                "resolution": f"{CANVAS_W}x{CANVAS_H}",
                "voice_lines": [asdict(line) for line in VOICE_LINES],
                "visual_style": "Programmatic Regency cartoon scene rendered with PIL and ffmpeg.",
                "outputs": {
                    "video": str(VIDEO),
                    "player_html": str(PLAYER_HTML),
                    "storyboard": str(STORYBOARD),
                    "audio": str(FINAL_AUDIO),
                    "keyframes_dir": str(KEYFRAME_DIR),
                },
                "media_probe": media_info,
                "audio_probe": audio_info,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    ensure_dirs()
    build_audio()
    render_video()
    create_storyboard()
    write_player()
    media_info = probe_media(VIDEO)
    audio_info = probe_media(FINAL_AUDIO)
    write_metadata(media_info, audio_info)
    print(VIDEO)
    print(PLAYER_HTML)
    print(STORYBOARD)
    print(METADATA)


if __name__ == "__main__":
    main()
