<div align="center">

# 🎬 Video Clip Agent

### 智能视频剪辑智能体 · AI-Powered Video Editing Pipeline

将多段口播素材自动转化为结构完整、字幕同步、可追溯的成片。  
Turn raw talking-head footage into an edited, subtitled, and traceable final video.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Media%20Pipeline-007808?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![faster--whisper](https://img.shields.io/badge/ASR-faster--whisper-6C63FF)](https://github.com/SYSTRAN/faster-whisper)
[![Pydantic](https://img.shields.io/badge/Pydantic-Validated%20Schemas-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

</div>

---

## 项目简介 · Overview

Video Clip Agent 是一个面向口播与企业内容生产场景的端到端智能剪辑系统。它将素材接入、媒体分析、ASR 转写、语义分段、重复检测、脚本匹配、时间线构建、字幕映射、成片渲染和质量检查整合为 **15 阶段流水线**。

Video Clip Agent is an end-to-end editing system for talking-head and enterprise content. It combines media ingestion, ASR transcription, semantic segmentation, duplicate detection, script matching, timeline assembly, subtitle remapping, rendering, and quality checks in a **15-stage pipeline**.

> 本项目专注于 AI 辅助剪辑，而非视频生成。原始素材保持不变，中间结果通过结构化文件记录，便于调试、复现与断点续跑。

## 核心能力 · Key Features

| 能力 | 实现方式 | 价值 |
|---|---|---|
| 多素材接入 | 统一探测编码、分辨率、帧率和音轨 | 降低异构素材处理成本 |
| 语音识别 | faster-whisper + 词级时间戳 + VAD | 为精确剪辑和字幕生成提供时间依据 |
| 语义分段 | 结合文本语义、停顿和时长约束 | 生成可编辑的自然语言片段 |
| 重复检测 | 多级相似度判断与删除保护规则 | 识别重复表达并避免过度删除 |
| 脚本匹配 | 将目标脚本映射到候选语义片段 | 按脚本顺序自动组织内容 |
| 时间线构建 | 以结构化 Timeline 作为唯一数据源 | 保证剪辑、字幕与渲染结果一致 |
| 字幕处理 | 时间戳重映射、术语规范化和版式控制 | 输出与成片同步的字幕 |
| 自动质检 | 对时长、音视频、字幕和输出结构进行检查 | 在交付前发现流水线异常 |
| 可恢复执行 | Checkpoint、缓存和阶段性结果 | 支持失败重试与单阶段调试 |

## 处理流程 · Pipeline

```mermaid
flowchart LR
    A[Raw Videos] --> B[Media Ingest]
    B --> C[Clip Analysis]
    C --> D[ASR Transcription]
    D --> E[Segment Database]
    E --> F[Duplicate Detection]
    F --> G[Cut Plan]
    G --> H[Timeline]
    H --> I[Subtitle Remapping]
    I --> J[Video Rendering]
    J --> K[Quality Check]
    K --> L[Final Report]
```

<details>
<summary><strong>查看完整 15 阶段 / View all 15 stages</strong></summary>

1. Create Job
2. Media Ingest
3. Clip Analysis
4. ASR Transcription
5. Segment Database
6. Cut Candidate Detection
7. Cut Plan Generation
8. Cut Plan Confirmation
9. Timeline Building
10. Subtitle Remapping
11. Render Without Subtitles
12. Export Subtitles
13. Render With Subtitles
14. Quality Check
15. Final Report

</details>

## 工程设计 · Engineering Design

- **Schema-first**：通过 Pydantic 定义媒体、转写、分段、剪辑、字幕、时间线和报告模型。
- **Timeline as source of truth**：下游字幕与渲染统一读取时间线，减少跨模块状态不一致。
- **Guardrails**：对自动删除比例设置项目级与片段级保护，避免重复检测造成过度裁剪。
- **Traceable artifacts**：每个阶段保存 JSON、Markdown 或可视化报告，支持定位问题。
- **Idempotent workflow**：已完成步骤可跳过，计算结果可缓存，失败后可从检查点恢复。
- **Non-destructive editing**：不覆盖或删除原始素材，所有输出写入独立任务目录。

## 项目应用 · Deployment

- 已接入公司 AiPy 产品，作为内部视频生产能力投入使用。
- 用于公司微信公众号视频的自动化剪辑与字幕制作。
- 在客户来访场景中作为 AiPy 产品能力示例进行展示。
- 真实素材验收任务支持单次处理 7 段视频并生成约 221 秒成片；27 个脚本项均完成片段匹配，其中 26 个强匹配、1 个可能匹配、未匹配项为 0，5 项质量检查全部通过。

The agent has been integrated into AiPy for internal content production, official WeChat video editing, and customer-facing product demonstrations. In a real-footage acceptance task, it processed seven source videos, matched all 27 script items, generated an approximately 221-second final cut, and passed all five quality checks.

## 技术栈 · Tech Stack

```text
Python · Pydantic · faster-whisper · FFmpeg / FFprobe
Sentence Transformers · RapidFuzz · JSON Schema · Node.js
```

## 目录结构 · Repository Structure

```text
video-clip-agent/
├── app/
│   ├── pipeline/
│   │   ├── core/       # Media, ASR, subtitle and workflow utilities
│   │   ├── models/     # Pydantic data contracts
│   │   ├── steps/      # 15-stage editing pipeline
│   │   └── tools/      # Inspection and rerendering tools
│   └── config.py
├── config/             # Subtitle terminology and runtime configuration
├── docs/               # Design and usage documentation
├── tests/              # Automated tests
├── server.js           # AiPy integration service
├── requirements.txt
└── .env.example
```

## 快速开始 · Quick Start

### 1. 准备环境

```bash
git clone https://github.com/wwwyh-1/video-clip-agent.git
cd video-clip-agent
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS / Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

FFmpeg 与 FFprobe 需要位于系统 `PATH`，也可以在 `.env` 中配置其本地路径。

### 2. 准备任务输入

任务目录包含原始视频、目标脚本和可选封面。具体格式请参考 [`docs/user_edit_guide.md`](./docs/user_edit_guide.md)。

### 3. 运行流水线

```bash
python app/pipeline/run_pipeline.py --help
```

### 4. 运行测试

```bash
pytest tests -v
```

## 输出结果 · Outputs

每个任务会生成结构化中间产物和最终结果，包括：

```text
transcript.json       # ASR transcription
segments.json         # Semantic segments
cut_plan.json         # Editing decisions
timeline.json         # Canonical timeline
subtitles.srt         # Remapped subtitles
final.mp4             # Final rendered video
quality_report.json   # Automated validation
```

## 安全与隐私 · Security

示例仓库不包含真实业务素材、客户数据、模型文件、运行日志或 API 密钥。请仅通过本地 `.env` 管理环境配置，并在公开演示前对输入素材进行授权和脱敏。

## License

Released under the [MIT License](./LICENSE).

---

<div align="center">

Built for reproducible, explainable, and production-oriented AI video editing.

</div>

