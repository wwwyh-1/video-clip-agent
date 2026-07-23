# Changelog
本项目遵循 [Keep a Changelog](https://keepachangelog.com/) 规范。
---
## [v0.3.5] - 2026-06-29
### Added
- Phase 3.1 Whisper ASR — faster-whisper 语音识别，支持词级时间戳
- Phase 3.2 Segment Builder — 基于语义和停顿的智能分段
- Phase 3.2.5 Segment Debug — 分段结果可视化 HTML 报告
- Phase 3.3 Duplicate Detector — 多级重复检测（强重复/疑似重复/唯一）
- Phase 3.3.5 Duplicate Debug — 重复检测可视化 HTML 报告
- Schema Validator — 所有 JSON 输出自动校验
- Checkpoint Manager — 断点续跑支持
- Environment Checker — 环境依赖检查脚本
- Debug Report Framework — HTML/Markdown/JSON 三格式报告
- Output Validator — 输出文件完整性校验
### Fixed
- media_manifest 路径一致性问题
- asr_segments.json 命名冲突
- checkpoint 输出校验逻辑
- path_manager work 子目录问题
- app/models 与 .gitignore 冲突
### Tests
- ASR 测试用例
- Segment Builder 测试 — 17/17 通过
- Segment Debug 测试 — 12/12 通过
- Duplicate Debug 测试 — 16/16 通过
### Notes
- Timeline Builder 和 Subtitle Mapper 尚未最终完成
- Script Matcher 正在开发中
---
## [v0.2.0] - 2026-06-26
### Added
- Phase 2 Media Layer — 视频标准化、音频提取
- FFmpeg Processor — 视频转码
- FFprobe Wrapper — 视频信息读取
- Media Scanner — 媒体文件扫描
- Media Manifest 生成
---
## [v0.1.0] - 2026-06-25
### Added
- Phase 1 Project Skeleton
- 项目目录结构
- 数据模型 (Pydantic)
- Pipeline 框架
- Job 管理系统
- 日志系统
- 中间文件规范 (Data Contract)
- CLI 入口
