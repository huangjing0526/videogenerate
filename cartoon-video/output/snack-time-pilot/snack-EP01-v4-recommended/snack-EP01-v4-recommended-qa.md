# Snack EP01 v4 Recommended QA

## What Changed

- Voice: uses A Parentese Teacher as the main track.
- Rhythm: adds only tiny chime cues in hello and review; object teaching remains spoken, not sung.
- Action: uses approved full-body Mila poses from the v3 action pack instead of one static portrait.
- Objects: uses v3 apple, banana, and cup sprites; banana is the clearer closed crescent version.
- Mouth: mouth shapes now follow the voice-event timing while full-body pose changes carry the main motion.

## Checks

- Video probe: `{"programs": [], "stream_groups": [], "streams": [{"index": 0, "codec_name": "h264", "codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "24/1"}, {"index": 1, "codec_name": "aac", "codec_type": "audio", "avg_frame_rate": "0/0"}], "format": {"duration": "60.000000", "size": "2852545"}}`
- Audio probe: `{"programs": [], "stream_groups": [], "streams": [{"index": 0, "codec_name": "mp3", "codec_type": "audio", "avg_frame_rate": "0/0"}], "format": {"duration": "60.000000", "size": "1201155"}}`
- Volume: `{"mean_volume": "-25.7 dB", "max_volume": "-3.0 dB"}`
- Voice-event overlap: 0 in the source voice pack.

## Remaining Production Notes

- This is still a programmatic draft, not final hand-drawn animation.
- For publish-level quality, final pass should add two or three approved in-between poses per object shot.
- Final voice should ideally be recorded by a native children's English teacher using this timing and delivery map.
