# Snack EP01 v2 QA

## Media Check

- File: `/Users/kp/workspace/video/ai-generated/cartoon-video/output/snack-time-pilot/snack-EP01-v2/snack-EP01-v2.mp4`
- Probe: `{"programs": [], "stream_groups": [], "streams": [{"index": 0, "codec_name": "h264", "codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "24/1"}, {"index": 1, "codec_name": "aac", "codec_type": "audio", "avg_frame_rate": "0/0"}], "format": {"duration": "60.000000", "size": "3008642"}}`
- Volume: `[Parsed_volumedetect_0 @ 0xc6d045980] mean_volume: -27.2 dB
[Parsed_volumedetect_0 @ 0xc6d045980] max_volume: -2.7 dB`

## Review Rubric

- 教学目标: 5/5 - 只保留 apple / banana / cup 与 I see a/an ___，没有新增额外句型。
- 互动停顿: 4/5 - 每个目标词后留有视觉等待点和点状节奏提示；后续可用真人配音进一步强化停顿。
- 画面融合: 4/5 - 取消白卡贴片，物件放入桌面并使用遮挡关系和柔和焦点光；仍是确定性草稿，非最终手绘镜头。
- 角色一致性: 5/5 - Mila 主体来自批准立绘，只局部覆盖嘴形。
- 口型动作: 4/5 - 英文与家长提示语音段有 3 个开口形态循环，静默段闭嘴；未做逐音素精确对齐。
- 音频: 4/5 - 使用 edge neural TTS 事件式排布。
- 字幕: 4/5 - 英文字幕短句同步，中文只在家长提示段出现。
- 年龄适配: 5/5 - 日常 snack table 场景、低干扰、亲子共看提示。
- 亲子迁移: 5/5 - 结尾明确家长拿真实苹果、等待宝宝看向物体后再说句子。

## Improvement Notes

- 下一版若要达到正式发布级，建议换真人儿童英语旁白或已授权商业 TTS，并做逐句审音。
- 物件与桌面已从白卡贴片改为融合草稿；正式版建议用同风格分镜图或动画资产重绘每个镜头。
- 当前口型是轻量级说话感，适合审片样板；正式版建议基于最终音频做音素级或至少音节级嘴形时间表。
