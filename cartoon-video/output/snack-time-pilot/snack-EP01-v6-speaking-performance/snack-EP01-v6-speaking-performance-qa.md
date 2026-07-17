# Snack EP01 v6 Speaking Performance QA

## What Changed

- Voice: uses A Parentese Teacher as the main track.
- Rhythm: adds only tiny chime cues in hello and review; object teaching remains spoken, not sung.
- Action: uses approved full-body Mila poses from the v3 action pack instead of one static portrait.
- Scene depth: Mila is drawn behind the table; the table is then drawn as a foreground layer so her feet are not on the tabletop.
- Objects: apple and cup use v3 sprites; banana uses the v6 short, thick crescent sprite to avoid the long-stick/arrow look.
- Mouth: mouth shapes now follow syllable-like pulses per voice event instead of cycling at a constant rate.
- Performance: Mila gets subtle speaking nods and steadier waiting pauses, so she no longer looks like only the mouth is moving.
- Muzzle repaint: a small soft patch covers the original closed-mouth line only while speaking, reducing the black-sticker mouth effect.

## Checks

- Video probe: `{"programs": [], "stream_groups": [], "streams": [{"index": 0, "codec_name": "h264", "codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "24/1"}, {"index": 1, "codec_name": "aac", "codec_type": "audio", "avg_frame_rate": "0/0"}], "format": {"duration": "60.000000", "size": "2591214"}}`
- Audio probe: `{"programs": [], "stream_groups": [], "streams": [{"index": 0, "codec_name": "mp3", "codec_type": "audio", "avg_frame_rate": "0/0"}], "format": {"duration": "60.000000", "size": "1201155"}}`
- Volume: `{"mean_volume": "-25.7 dB", "max_volume": "-3.0 dB"}`
- Voice-event overlap: 0 in the source voice pack.

## Remaining Production Notes

- This is still a programmatic draft, not final hand-drawn animation.
- For publish-level quality, final pass should add two or three approved in-between poses per object shot.
- A final art pass should replace deterministic fruit drawings with one consistent illustrated snack-object set.
- Final voice should ideally be recorded by a native children's English teacher using this timing and delivery map.
