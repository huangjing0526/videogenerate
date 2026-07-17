from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from html import escape
from pathlib import Path


ROOT = Path("/Users/kp/workspace/video/ai-generated/cartoon-video")
OUT = ROOT / "output" / "snack-time-pilot" / "snack-EP01-voice-style-pack"
V2_DEPS = ROOT / "output" / "snack-time-pilot" / "snack-EP01-v2" / ".deps"
AUDIO_DIR = OUT / "audio"
CLIP_DIR = AUDIO_DIR / "clips"
WAVEFORM_DIR = OUT / "waveforms"
HTML = OUT / "EP01-voice-style-pack-player.html"
NOTES = OUT / "EP01-voice-style-pack-notes.md"
METADATA = OUT / "EP01-voice-style-pack-metadata.json"

DURATION_SECONDS = 60.0
SAMPLE_RATE = 44100


@dataclass(frozen=True)
class Cue:
    cue_id: str
    start: float
    display_text: str
    language: str
    delivery: str
    purpose: str
    tts_text: str | None = None
    style_text: dict[str, str] = field(default_factory=dict)
    rate_adjust: int = 0
    pitch_adjust: int = 0
    volume_adjust: int = 0


@dataclass(frozen=True)
class ToneEvent:
    start: float
    frequency: int
    duration: float = 0.16
    volume: float = 0.055


@dataclass(frozen=True)
class VoiceStyle:
    style_id: str
    title: str
    summary: str
    best_for: str
    english_voice: str
    chinese_voice: str
    base_rate: int
    base_pitch_hz: int
    chinese_rate: int
    chinese_pitch_hz: int
    base_volume: int
    performance_notes: list[str]
    tone_events: list[ToneEvent] = field(default_factory=list)


@dataclass(frozen=True)
class RenderedEvent:
    cue_id: str
    style_id: str
    start: float
    display_text: str
    tts_text: str
    language: str
    voice: str
    rate: str
    pitch: str
    volume: str
    delivery: str
    purpose: str
    clip_mp3: str
    clip_duration: float


CUES: list[Cue] = [
    Cue(
        "hello_a",
        0.35,
        "Hello, hello!",
        "en",
        "Bright smile, lifted pitch on the second hello.",
        "opening routine",
        rate_adjust=-2,
        pitch_adjust=2,
    ),
    Cue(
        "hello_b",
        3.15,
        "Hi, Mila!",
        "en",
        "Warm greeting; pronounce Mila as Mee-lah, not My-lah.",
        "character greeting",
        tts_text="Hi, Meela!",
        pitch_adjust=1,
    ),
    Cue(
        "apple_word",
        6.00,
        "Apple!",
        "en",
        "Discovery pop: quick smile before the word, upward final contour.",
        "target word reveal",
        rate_adjust=3,
        pitch_adjust=5,
        volume_adjust=2,
    ),
    Cue(
        "apple_phrase",
        8.15,
        "I see an apple.",
        "en",
        "Slow model; link an apple naturally, then land softly.",
        "target phrase model",
        rate_adjust=-4,
        pitch_adjust=-1,
    ),
    Cue(
        "apple_echo",
        11.60,
        "Apple.",
        "en",
        "Softer echo after a listen pause; inviting, not drilled.",
        "child response echo",
        rate_adjust=-6,
        pitch_adjust=1,
        volume_adjust=-1,
    ),
    Cue(
        "banana_word",
        15.35,
        "Banana!",
        "en",
        "Playful three-beat word; keep the second syllable light.",
        "target word reveal",
        rate_adjust=1,
        pitch_adjust=5,
        volume_adjust=2,
    ),
    Cue(
        "banana_phrase",
        17.65,
        "I see a banana.",
        "en",
        "Model sentence with a clear but natural schwa in a banana.",
        "target phrase model",
        rate_adjust=-4,
        pitch_adjust=-1,
    ),
    Cue(
        "banana_echo",
        20.95,
        "Banana.",
        "en",
        "Friendly repeat after the pause; smile through the last syllable.",
        "child response echo",
        rate_adjust=-6,
        pitch_adjust=1,
        volume_adjust=-1,
    ),
    Cue(
        "cup_word",
        25.35,
        "Cup!",
        "en",
        "Short and crisp, with a tiny excited lift.",
        "target word reveal",
        rate_adjust=2,
        pitch_adjust=5,
        volume_adjust=2,
    ),
    Cue(
        "cup_phrase",
        27.45,
        "I see a cup.",
        "en",
        "Clear model sentence; do not over-stress a.",
        "target phrase model",
        rate_adjust=-4,
        pitch_adjust=-1,
    ),
    Cue(
        "cup_echo",
        30.55,
        "Cup.",
        "en",
        "Small soft repeat; leave room after it.",
        "child response echo",
        rate_adjust=-6,
        pitch_adjust=1,
        volume_adjust=-1,
    ),
    Cue(
        "review_words",
        35.35,
        "Apple. Banana. Cup.",
        "en",
        "Gentle rhythm, three separate beats, no rush.",
        "review loop",
        style_text={
            "rhythmic_song_speech": "Apple... banana... cup!",
        },
        rate_adjust=-3,
        pitch_adjust=2,
    ),
    Cue(
        "review_question",
        39.65,
        "What do you see?",
        "en",
        "Real question contour; rise at the end and wait.",
        "serve-and-return prompt",
        rate_adjust=-4,
        pitch_adjust=4,
    ),
    Cue(
        "review_model",
        44.25,
        "I see a cup.",
        "en",
        "Answer model after the waiting space; satisfied falling contour.",
        "answer model",
        rate_adjust=-4,
        pitch_adjust=0,
    ),
    Cue(
        "caregiver_zh_a",
        50.35,
        "家长提示：拿苹果给宝宝看，等他看。",
        "zh",
        "Switch to parent-facing Chinese; warm and concise.",
        "caregiver transfer prompt",
        rate_adjust=8,
        pitch_adjust=0,
    ),
    Cue(
        "caregiver_en_a",
        55.10,
        "Apple.",
        "en",
        "Keep the English model native even inside the Chinese prompt.",
        "caregiver English model",
        rate_adjust=12,
        pitch_adjust=1,
    ),
    Cue(
        "caregiver_en_b",
        57.15,
        "I see an apple.",
        "en",
        "Final clear model; link an apple naturally.",
        "caregiver English model",
        rate_adjust=12,
        pitch_adjust=0,
    ),
]


STYLES: list[VoiceStyle] = [
    VoiceStyle(
        "parentese_teacher",
        "A. Parentese Teacher",
        "高表情度的亲子英语老师：更慢、更亮、更会等待，适合 1-3 岁抓注意力。",
        "正式 EP01 主线首选，尤其适合短词和看物回应。",
        "en-US-AvaMultilingualNeural",
        "zh-CN-XiaoxiaoNeural",
        -18,
        10,
        -4,
        2,
        0,
        [
            "Keywords are brighter than model sentences.",
            "Model sentences are slower with a clean final fall.",
            "Question cue has a clear upward contour followed by silence.",
        ],
    ),
    VoiceStyle(
        "rhythmic_song_speech",
        "B. Rhythmic Song-Speech",
        "轻微儿歌感，但不复制旋律：用更明显的节拍、短停顿和低音量提示音制造记忆点。",
        "开头、复习段或短视频切片；全片使用时要控制甜度。",
        "en-US-AnaNeural",
        "zh-CN-XiaoyiNeural",
        -14,
        8,
        -3,
        3,
        0,
        [
            "Use separated word beats for Apple / Banana / Cup.",
            "Tiny chimes mark object reveals and review, kept under the voice.",
            "Avoid singing the whole line; the sentence model stays spoken.",
        ],
        tone_events=[
            ToneEvent(4.92, 988),
            ToneEvent(14.92, 880),
            ToneEvent(24.92, 1046),
            ToneEvent(34.92, 784),
        ],
    ),
    VoiceStyle(
        "calm_bilingual_guide",
        "C. Calm Bilingual Guide",
        "更克制的亲子共看旁白：英文自然、中文清楚，不抢画面。",
        "如果画面动作已经很丰富，这版更耐听，也更适合作为家长提示基准。",
        "en-US-EmmaMultilingualNeural",
        "zh-CN-XiaoxiaoNeural",
        -12,
        4,
        -2,
        1,
        0,
        [
            "Keep the energy warm but less theatrical.",
            "Use native English for English phrases and native Chinese for parent prompts.",
            "Let pauses do more teaching work than extra explanation.",
        ],
    ),
]


RESEARCH_BASIS = [
    {
        "label": "Super Simple teaching guidance",
        "url": "https://supersimple.com/how-to-teach-super-simple-songs/",
        "adapted_pattern": "routine, repetition, gesture, simple language",
    },
    {
        "label": "Lingokids food vocabulary examples",
        "url": "https://lingokids.com/english-for-kids/videos/food-names",
        "adapted_pattern": "clear topic grouping and simple food words",
    },
    {
        "label": "Harvard serve-and-return",
        "url": "https://developingchild.harvard.edu/key-concept/serve-and-return/",
        "adapted_pattern": "show, wait, respond, model again",
    },
    {
        "label": "ZERO TO THREE talking tips",
        "url": "https://www.zerotothree.org/resource/tips-on-learning-to-talk/",
        "adapted_pattern": "caregiver-facing prompts and real-life transfer",
    },
    {
        "label": "UW I-LABS parentese research",
        "url": "https://ilabs.uw.edu/i-labs-news/parent-coaching-advances-infant-language-development/",
        "adapted_pattern": "slower pace, higher pitch, clearer intonation",
    },
]


def ensure_dirs() -> None:
    for path in (OUT, AUDIO_DIR, CLIP_DIR, WAVEFORM_DIR):
        path.mkdir(parents=True, exist_ok=True)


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


def signed_percent(value: int) -> str:
    return f"{value:+d}%"


def signed_hz(value: int) -> str:
    return f"{value:+d}Hz"


def style_for_id(style_id: str) -> VoiceStyle:
    for style in STYLES:
        if style.style_id == style_id:
            return style
    raise ValueError(f"Unknown style_id: {style_id}")


def clip_duration(path: Path) -> float:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        context=f"probe duration for {path.name}",
    )
    return float(result.stdout.strip())


def media_probe(path: Path) -> dict[str, object]:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            str(path),
        ],
        context=f"probe media for {path.name}",
    )
    return json.loads(result.stdout)


def volume_probe(path: Path) -> dict[str, str]:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        print(f"[error] volume probe failed for {path}", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"volume probe failed for {path.name}")
    data: dict[str, str] = {}
    for line in result.stderr.splitlines():
        if "mean_volume" in line:
            data["mean_volume"] = line.rsplit(":", 1)[-1].strip()
        if "max_volume" in line:
            data["max_volume"] = line.rsplit(":", 1)[-1].strip()
    return data


def import_edge_tts():
    if str(V2_DEPS) not in sys.path:
        sys.path.insert(0, str(V2_DEPS))
    try:
        import edge_tts
    except Exception as exc:  # pragma: no cover - surfaced to CLI with context
        raise RuntimeError(f"edge-tts is unavailable. Expected local dependency at {V2_DEPS}") from exc
    return edge_tts


def cue_text_for_style(cue: Cue, style: VoiceStyle) -> str:
    return cue.style_text.get(style.style_id) or cue.tts_text or cue.display_text


def voice_for_cue(cue: Cue, style: VoiceStyle) -> str:
    return style.chinese_voice if cue.language == "zh" else style.english_voice


def event_controls(cue: Cue, style: VoiceStyle) -> tuple[str, str, str]:
    base_rate = style.chinese_rate if cue.language == "zh" else style.base_rate
    base_pitch = style.chinese_pitch_hz if cue.language == "zh" else style.base_pitch_hz
    rate = base_rate + cue.rate_adjust
    pitch = base_pitch + cue.pitch_adjust
    volume = style.base_volume + cue.volume_adjust
    return signed_percent(rate), signed_hz(pitch), signed_percent(volume)


async def synthesize_clip(cue: Cue, style: VoiceStyle) -> RenderedEvent:
    edge_tts = import_edge_tts()
    style_clip_dir = CLIP_DIR / style.style_id
    style_clip_dir.mkdir(parents=True, exist_ok=True)
    clip_mp3 = style_clip_dir / f"{cue.cue_id}.mp3"
    text = cue_text_for_style(cue, style)
    voice = voice_for_cue(cue, style)
    rate, pitch, volume = event_controls(cue, style)

    if not clip_mp3.exists() or clip_mp3.stat().st_size == 0:
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume)
            await communicate.save(str(clip_mp3))
        except Exception as exc:
            raise RuntimeError(
                f"TTS failed: style={style.style_id}, cue={cue.cue_id}, voice={voice}, text={text!r}"
            ) from exc

    return RenderedEvent(
        cue_id=cue.cue_id,
        style_id=style.style_id,
        start=cue.start,
        display_text=cue.display_text,
        tts_text=text,
        language=cue.language,
        voice=voice,
        rate=rate,
        pitch=pitch,
        volume=volume,
        delivery=cue.delivery,
        purpose=cue.purpose,
        clip_mp3=str(clip_mp3),
        clip_duration=clip_duration(clip_mp3),
    )


async def synthesize_style(style: VoiceStyle) -> list[RenderedEvent]:
    rendered: list[RenderedEvent] = []
    for cue in CUES:
        rendered.append(await synthesize_clip(cue, style))
    return rendered


def mix_style(style: VoiceStyle, events: list[RenderedEvent]) -> tuple[Path, Path]:
    wav_path = AUDIO_DIR / f"{style.style_id}.wav"
    mp3_path = AUDIO_DIR / f"{style.style_id}.mp3"

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for event in events:
        cmd.extend(["-i", event.clip_mp3])
    for tone in style.tone_events:
        cmd.extend(
            [
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency={tone.frequency}:duration={tone.duration}:sample_rate={SAMPLE_RATE}",
            ]
        )

    filters: list[str] = []
    labels: list[str] = []
    for index, event in enumerate(events):
        delay_ms = int(event.start * 1000)
        label = f"a{index}"
        filters.append(
            f"[{index}:a]adelay={delay_ms}|{delay_ms},"
            f"apad,atrim=0:{DURATION_SECONDS},volume=1.0[{label}]"
        )
        labels.append(f"[{label}]")

    tone_offset = len(events)
    for offset, tone in enumerate(style.tone_events):
        input_index = tone_offset + offset
        delay_ms = int(tone.start * 1000)
        label = f"t{offset}"
        fade_out_start = max(0.02, tone.duration - 0.055)
        filters.append(
            f"[{input_index}:a]afade=t=in:st=0:d=0.015,"
            f"afade=t=out:st={fade_out_start:.3f}:d=0.055,"
            f"volume={tone.volume:.3f},adelay={delay_ms}|{delay_ms},"
            f"apad,atrim=0:{DURATION_SECONDS}[{label}]"
        )
        labels.append(f"[{label}]")

    filter_complex = (
        ";".join(filters)
        + ";"
        + "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0,"
        + f"atrim=0:{DURATION_SECONDS},loudnorm=I=-18:TP=-2:LRA=10[out]"
    )
    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
    )
    run(cmd, context=f"mix style {style.style_id}")

    run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "160k",
            str(mp3_path),
        ],
        context=f"encode mp3 for {style.style_id}",
    )
    return wav_path, mp3_path


def write_waveform(audio_path: Path, style_id: str) -> Path:
    waveform_path = WAVEFORM_DIR / f"{style_id}.png"
    run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(audio_path),
            "-filter_complex",
            "aformat=channel_layouts=mono,showwavespic=s=1400x260:colors=0x2E7F76",
            "-frames:v",
            "1",
            str(waveform_path),
        ],
        context=f"render waveform for {style_id}",
    )
    return waveform_path


def seconds_label(value: float) -> str:
    return f"{value:05.2f}s"


def relative(path: str | Path) -> str:
    return Path(path).relative_to(OUT).as_posix()


def render_cue_rows(events: list[RenderedEvent]) -> str:
    rows: list[str] = []
    for event in events:
        rows.append(
            "<tr>"
            f"<td>{seconds_label(event.start)}</td>"
            f"<td>{escape(event.display_text)}</td>"
            f"<td>{escape(event.purpose)}</td>"
            f"<td>{escape(event.delivery)}</td>"
            f"<td><code>{escape(event.rate)} / {escape(event.pitch)}</code></td>"
            "</tr>"
        )
    return "\n".join(rows)


def render_html(manifest: dict[str, object]) -> None:
    style_sections: list[str] = []
    for style_info in manifest["styles"]:
        style = style_for_id(str(style_info["style_id"]))
        events = [RenderedEvent(**event) for event in style_info["events"]]
        waveform = relative(style_info["waveform"])
        mp3 = relative(style_info["mp3"])
        notes = "".join(f"<li>{escape(note)}</li>" for note in style.performance_notes)
        style_sections.append(
            f"""
      <section class="style-block">
        <div class="style-head">
          <div>
            <h2>{escape(style.title)}</h2>
            <p>{escape(style.summary)}</p>
          </div>
          <span>{escape(style.best_for)}</span>
        </div>
        <audio controls preload="metadata" src="{escape(mp3)}"></audio>
        <img class="waveform" src="{escape(waveform)}" alt="{escape(style.title)} waveform">
        <ul class="notes">{notes}</ul>
        <details>
          <summary>逐句导演表</summary>
          <table>
            <thead>
              <tr><th>Start</th><th>Line</th><th>Purpose</th><th>Delivery</th><th>Rate / Pitch</th></tr>
            </thead>
            <tbody>
              {render_cue_rows(events)}
            </tbody>
          </table>
        </details>
      </section>
"""
        )

    HTML.write_text(
        f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>EP01 Voice Style Pack</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #342f29;
      --muted: #70675c;
      --paper: #fffaf0;
      --line: #eadbc4;
      --teal: #2e7f76;
      --gold: #d99a2b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #f6efe0;
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", sans-serif;
    }}
    main {{
      width: min(1120px, calc(100% - 36px));
      margin: 0 auto;
      padding: 34px 0 48px;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      gap: 24px;
      align-items: end;
      border-bottom: 1px solid var(--line);
      padding-bottom: 20px;
      margin-bottom: 22px;
    }}
    h1 {{ margin: 0; font-size: clamp(28px, 4vw, 44px); line-height: 1.05; letter-spacing: 0; }}
    h2 {{ margin: 0 0 8px; font-size: 22px; letter-spacing: 0; }}
    p {{ margin: 0; color: var(--muted); line-height: 1.6; }}
    .meta {{ text-align: right; min-width: 190px; font-size: 14px; color: var(--muted); line-height: 1.5; }}
    .style-block {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 20px;
      margin-top: 18px;
      box-shadow: 0 10px 28px rgba(85, 64, 34, .07);
    }}
    .style-head {{
      display: flex;
      justify-content: space-between;
      gap: 24px;
      align-items: start;
      margin-bottom: 16px;
    }}
    .style-head span {{
      color: var(--teal);
      border-left: 3px solid var(--gold);
      padding-left: 12px;
      line-height: 1.5;
      max-width: 310px;
      font-size: 14px;
    }}
    audio {{ width: 100%; display: block; margin: 8px 0 12px; }}
    .waveform {{
      width: 100%;
      height: auto;
      display: block;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 6px;
    }}
    .notes {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      padding: 0;
      margin: 16px 0;
      list-style: none;
    }}
    .notes li {{
      background: #f7ecd7;
      border-radius: 6px;
      padding: 10px 12px;
      color: var(--muted);
      line-height: 1.45;
      font-size: 14px;
    }}
    details {{ margin-top: 10px; }}
    summary {{ cursor: pointer; color: var(--teal); font-weight: 700; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 12px;
      font-size: 13px;
    }}
    th, td {{
      text-align: left;
      vertical-align: top;
      border-bottom: 1px solid var(--line);
      padding: 9px 8px;
      line-height: 1.45;
    }}
    th {{ color: var(--muted); font-weight: 700; }}
    code {{
      background: #f2e4cc;
      border-radius: 5px;
      padding: 2px 5px;
      white-space: nowrap;
    }}
    a {{ color: var(--teal); }}
    @media (max-width: 760px) {{
      header, .style-head {{ display: block; }}
      .meta {{ text-align: left; margin-top: 14px; }}
      .style-head span {{ display: block; margin-top: 12px; max-width: none; }}
      .notes {{ grid-template-columns: 1fr; }}
      table {{ font-size: 12px; }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>EP01 Voice Style Pack</h1>
        <p>Apple / Banana / Cup 的 3 个声音表演方向。重点听：关键词是否抓耳、句子是否地道、停顿是否能让孩子回应。</p>
      </div>
      <div class="meta">
        <div>Duration: 60s each</div>
        <div>Styles: 3</div>
        <div><a href="{escape(relative(NOTES))}">查看说明文档</a></div>
      </div>
    </header>
    {"".join(style_sections)}
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )


def markdown_table_row(values: list[str]) -> str:
    return "| " + " | ".join(value.replace("\n", " ") for value in values) + " |"


def render_notes(manifest: dict[str, object]) -> None:
    lines = [
        "# EP01 Voice Style Pack",
        "",
        "这不是最终配音，而是声音导演样板：用同一集内容做三种可试听方向，先解决“语音不地道、语调太平、没有停顿设计”的问题。",
        "",
        "## 关键调整",
        "",
        "- 把 `Apple!` / `Banana!` / `Cup!` 做成发现式重音，而不是平读单词。",
        "- `I see an apple.` 明确处理 `an apple` 的自然连读；`I see a banana.` 和 `I see a cup.` 不把冠词读成中文式重音。",
        "- 每个目标词后留出可回应的空白，避免整条音轨一直讲。",
        "- 中英切换分开配音：中文提示用中文声音，英文示范仍用英文声音。",
        "- `Mila` 在 TTS 文本中用 `Meela` 作为发音提示，播放器里仍显示 `Mila`。",
        "",
        "## 三个方向",
        "",
    ]

    for style_info in manifest["styles"]:
        style = style_for_id(str(style_info["style_id"]))
        volume = style_info["volume"]
        lines.extend(
            [
                f"### {style.title}",
                "",
                style.summary,
                "",
                f"- 适合：{style.best_for}",
                f"- English voice: `{style.english_voice}`",
                f"- Chinese voice: `{style.chinese_voice}`",
                f"- Output: `{relative(style_info['mp3'])}`",
                f"- Volume check: mean `{volume.get('mean_volume', 'n/a')}`, max `{volume.get('max_volume', 'n/a')}`",
                "",
                "| Start | Line | Purpose | Delivery |",
                "| --- | --- | --- | --- |",
            ]
        )
        for event in style_info["events"]:
            lines.append(
                markdown_table_row(
                    [
                        seconds_label(float(event["start"])),
                        f"`{event['display_text']}`",
                        str(event["purpose"]),
                        str(event["delivery"]),
                    ]
                )
            )
        lines.append("")

    lines.extend(
        [
            "## 审听标准",
            "",
            "- 关键词：孩子只听一次时，是否能马上听出核心词。",
            "- 句子：是否像英语母语者给幼儿做示范，而不是逐字翻读。",
            "- 停顿：家长和孩子是否有空间看物体、指物体、跟读一个词。",
            "- 能量曲线：开头抓耳，中段不疲劳，复习段重新抬起来。",
            "- 中文提示：是否短、暖、可执行，而不是课程说明书。",
            "",
            "## 调研依据",
            "",
        ]
    )
    for item in RESEARCH_BASIS:
        lines.append(f"- [{item['label']}]({item['url']}): {item['adapted_pattern']}")

    lines.extend(
        [
            "",
            "## 下一步建议",
            "",
            "我建议优先选 A 作为 EP01 正片主线，B 的节奏提示只保留在开头和复习段，C 作为家长提示和低刺激版本参考。正式成片如果要达到优秀儿童英语教程水平，最终仍建议用真人或高表现力商业配音按这份导演表录制。",
        ]
    )
    NOTES.write_text("\n".join(lines) + "\n", encoding="utf-8")


def summarize_timing(events: list[RenderedEvent]) -> list[dict[str, object]]:
    summary: list[dict[str, object]] = []
    for index, event in enumerate(events):
        next_start = events[index + 1].start if index + 1 < len(events) else DURATION_SECONDS
        gap_after = max(0.0, next_start - (event.start + event.clip_duration))
        overlaps_next = event.start + event.clip_duration > next_start
        summary.append(
            {
                "cue_id": event.cue_id,
                "start": event.start,
                "duration": round(event.clip_duration, 3),
                "gap_after": round(gap_after, 3),
                "overlaps_next": overlaps_next,
            }
        )
    return summary


async def build_pack() -> dict[str, object]:
    ensure_dirs()
    styles_payload: list[dict[str, object]] = []
    for style in STYLES:
        events = await synthesize_style(style)
        wav_path, mp3_path = mix_style(style, events)
        waveform_path = write_waveform(mp3_path, style.style_id)
        styles_payload.append(
            {
                "style_id": style.style_id,
                "title": style.title,
                "summary": style.summary,
                "best_for": style.best_for,
                "english_voice": style.english_voice,
                "chinese_voice": style.chinese_voice,
                "base_rate": signed_percent(style.base_rate),
                "base_pitch": signed_hz(style.base_pitch_hz),
                "chinese_rate": signed_percent(style.chinese_rate),
                "chinese_pitch": signed_hz(style.chinese_pitch_hz),
                "mp3": str(mp3_path),
                "wav": str(wav_path),
                "waveform": str(waveform_path),
                "media": media_probe(mp3_path),
                "volume": volume_probe(mp3_path),
                "events": [asdict(event) for event in events],
                "timing_summary": summarize_timing(events),
            }
        )

    manifest: dict[str, object] = {
        "episode_id": "snack-EP01",
        "pack_id": "EP01-voice-style-pack",
        "duration_seconds": DURATION_SECONDS,
        "sample_rate": SAMPLE_RATE,
        "research_basis": RESEARCH_BASIS,
        "source_lesson": str(ROOT / "lessons" / "snack-time-pilot" / "snack-time-pilot.md"),
        "styles": styles_payload,
        "outputs": {
            "player_html": str(HTML),
            "notes": str(NOTES),
            "metadata": str(METADATA),
            "audio_dir": str(AUDIO_DIR),
            "waveform_dir": str(WAVEFORM_DIR),
        },
    }
    render_html(manifest)
    render_notes(manifest)
    METADATA.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    manifest = asyncio.run(build_pack())
    print(manifest["outputs"]["player_html"])
    print(manifest["outputs"]["notes"])
    for style in manifest["styles"]:
        print(style["mp3"])


if __name__ == "__main__":
    main()
