# 用户编辑指南

这份指南说明普通用户拿到 AI 初稿以后，应该如何继续调整。

这个智能体不是为了“一键替你完成全部创作”，而是先完成 80%~90% 的机械工作，包括视频分析、ASR、剪辑建议、初步 Timeline、字幕和渲染。你需要做的，是最后少量人工修正。

## 1. 去哪里看成片

每个任务完成后，到当前 job 目录查看：

```text
data/jobs/{job_id}/output/final_with_subtitle.mp4
```

这是带字幕的初稿成片。

如果你想只检查剪辑，不受字幕影响，查看：

```text
data/jobs/{job_id}/output/final_no_subtitle.mp4
```

建议先完整看一遍 `final_with_subtitle.mp4`，记录：

- 字幕错字
- 繁体字
- 品牌词错误
- 专有名词错误
- 字幕错位
- 剪辑删多了
- 剪辑没删干净

## 2. 去哪里改字幕

AI 初稿字幕在：

```text
data/jobs/{job_id}/work/subtitles/subtitle_draft.srt
```

人工修改版应该保存为：

```text
data/jobs/{job_id}/work/subtitles/subtitle_edited.srt
```

系统重新烧录字幕时，会优先读取 `subtitle_edited.srt`。如果没有这个文件，才会使用 `subtitle_draft.srt`。

## 3. 怎么把 subtitle_draft.srt 复制成 subtitle_edited.srt

在 PowerShell 里执行：

```powershell
Copy-Item -LiteralPath "data/jobs/{job_id}/work/subtitles/subtitle_draft.srt" -Destination "data/jobs/{job_id}/work/subtitles/subtitle_edited.srt" -Force
```

然后用文本编辑器打开 `subtitle_edited.srt` 修改字幕。

建议只修改字幕文字，不要随意改时间码。只有当你明确发现字幕提前或延后时，再调整时间码。

## 4. 怎么重新生成带字幕视频

字幕修改完成后，执行：

```powershell
# 在项目根目录下执行：
.venv\Scripts\python.exe app\pipeline\tools\rerender_subtitles.py --job_id {job_id}
```

这个命令只会重新生成：

```text
data/jobs/{job_id}/output/final_with_subtitle.mp4
```

它不会重新 ASR，也不会重新剪辑。

## 5. 去哪里改剪辑方案

剪辑方案在：

```text
data/jobs/{job_id}/work/cuts/confirmed_cut_plan.json
```

你可以查看每个候选片段的 `confirmed_action`。

- `delete` 表示删除这个片段。
- `keep` 表示保留这个片段。

如果你觉得 AI 删除多了，就把对应项改成 `keep`。

如果你觉得某个明显废片还没删，就把对应项改成 `delete`。

修改前建议备份 `confirmed_cut_plan.json`。

## 6. 怎么重新生成无字幕/带字幕成片

修改剪辑方案后，从 Timeline 阶段重新生成：

```powershell
# 在项目根目录下执行：
.venv\Scripts\python.exe app\pipeline\run_pipeline.py --use_regression_inputs --job_id {job_id} --from 09_timeline_building
```

它会重新生成：

```text
data/jobs/{job_id}/output/final_no_subtitle.mp4
data/jobs/{job_id}/work/subtitles/subtitle_draft.srt
data/jobs/{job_id}/output/final_with_subtitle.mp4
```

它不应该重新 ASR。

## 7. 推荐调整顺序

1. 先看 `final_with_subtitle.mp4`。
2. 标记字幕错误、繁体字、错位位置。
3. 复制 `subtitle_draft.srt` 为 `subtitle_edited.srt`。
4. 修改 `subtitle_edited.srt`。
5. 重新烧录字幕。
6. 如果剪辑不满意，再修改 `confirmed_cut_plan.json`。
7. 从 `09_timeline_building` 重新生成视频。
8. 查看 `quality_report.md` 和 `final_report.md`。
