# video — 视频内容生产

视频生产的单一入口（2026-07-17 建），按**技术栈**分三条产线。找任何「视频怎么做/用什么做」先看这一页。

## 三条产线

| 产线 | 目录 | 适用 | 技术 |
|---|---|---|---|
| AI 生成 | [`ai-generated/`](ai-generated/) | 数字人口播、剧情带货、图文视频、动画短片 | 即梦、可灵、豆包、TTS+口型工具链 |
| HyperFrames | [`hyperframes/`](hyperframes/) | 讲解视频、图书拆解、标题卡、HTML 合成动效 | HyperFrames CLI（`/hyperframes` skill） |
| Remotion | [`remotion/`](remotion/) | 程序化批量渲染（脚本/分镜/字幕 → mp4） | Remotion + React |

**选型**：要真人感/生成式画面 → AI 生成；要设计感动效/讲解 → HyperFrames；要数据驱动批量出片 → Remotion。

## 目录内容

### ai-generated/
- [`SOP/`](ai-generated/SOP/) —— 8 篇视频生产 SOP（2026-07-17 从 `content/SOP/` 迁入）：
  - 全流程：AI视频制作全流程 · AI短片制作协作 · AI图文视频制作
  - 带货/数字人：AI剧情带货实操 · AI带货数字人批量制作 · 植护抽纸数字人口播案例
  - 工具专项：可灵 · 即梦
- [`cartoon-video/`](ai-generated/cartoon-video/) —— 英语学习动画视频产线（2026-07-17 从 `english/` 迁入，内部绝对路径已批量更新）：角色母图工作流、分镜生成脚本、成片输出

### hyperframes/
见 [`hyperframes/README.md`](hyperframes/README.md)——现有 4 个项目在 `codex训练营/`（课程交付物，留原地索引）；**新 HyperFrames 项目直接建在本目录下**。

### remotion/
- [`video-renderer/`](remotion/video-renderer/) —— 竖版图文快闪渲染服务（2026-07-17 复制自 `projects/内容工作台/services/video-renderer/`，独立演进；产品内原版继续服务内容工作台）

## 外部关联（不搬，只索引）

| 位置 | 内容 | 不搬原因 |
|---|---|---|
| `带货/` | 视频案例与素材：植护抽纸（数字人口播+口型工具测试）、刘若男（直播切片）、6.18新泉镇探店、视觉风格参考、风格总库 | 36G 媒体域，`projects/带货工作流` 按 `带货/<产品>/` 路径契约寻址，标注「不搬动」 |
| `projects/带货工作流/` | 带货视频产线编排（pipeline/ledger/skills） | 独立 Git 仓 |
| `projects/内容工作台/services/video-renderer/` | Remotion 渲染服务生产原版 | 产品组成部分 |
| `codex训练营/` | hyperframes_book_atomic_habits · hyperframes_book_asking_questions · hyperframes_video_workflow · hotpot_case_video · 飞书视频案例 | 课程交付物，保留课程上下文 |
| `tools/` | GPT-SoVITS / index-tts（配音）· MuseTalk / Wav2Lip / LatentSync（口型）· clip-pipeline（剪辑） | 大体积工具仓，多产线共用 |
| `research/short-video/`、`research/2026-07-11-*-video-sop.md` | 短视频研究、企业宣传片/知识口播 SOP 调研 | 研究资料归 research |
| `knowledge/staging/kb_*video*` | 即梦/可灵/AI视频课程笔记 | 知识沉淀归 knowledge |
