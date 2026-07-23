from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.pipeline.core.workflow import JOBS_DIR, PipelineContext, build_project_index, read_json, write_user_summary
from app.config import REGRESSION_CLIPS, REGRESSION_INPUT_DIR


def main() -> None:
    parser = argparse.ArgumentParser(description="查看视频剪辑工程状态，面向普通用户输出中文摘要")
    parser.add_argument("--job_id", required=True)
    parser.add_argument("--json", action="store_true", help="输出完整 project.json")
    args = parser.parse_args()
    job_dir = JOBS_DIR / args.job_id
    if not job_dir.exists():
        print(json.dumps({"错误": "任务不存在", "job_id": args.job_id}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    project = read_json(job_dir / "project.json", None)
    if not project:
        ctx = PipelineContext(args.job_id, job_dir, Path(REGRESSION_INPUT_DIR), list(REGRESSION_CLIPS))
        quality = read_json(job_dir / "reports" / "quality_report.json", {}) or {}
        project = build_project_index(ctx, status="已从现有产物恢复工程索引", quality=quality)
        write_user_summary(ctx, project)

    if args.json:
        print(json.dumps(project, ensure_ascii=False, indent=2))
        return

    print(f"任务 ID：{project.get('job_id')}")
    print(f"当前状态：{project.get('status')}")
    print(f"产品定位：{project.get('product_positioning')}")
    print("")
    print("当前进度：")
    for name, ok in project.get("progress", {}).items():
        print(f"  - {name}：{'已完成' if ok else '未完成'}")
    print("")
    print("可下载结果：")
    for name, path in project.get("deliverables", {}).items():
        print(f"  - {name}：{path or '暂未生成'}")
    print("")
    print("质量摘要：")
    for name, value in project.get("quality_summary", {}).items():
        print(f"  - {name}：{value}")
    print("")
    print("下一步建议：")
    for action in project.get("next_actions_for_user", []):
        print(f"  - {action}")


if __name__ == "__main__":
    main()
