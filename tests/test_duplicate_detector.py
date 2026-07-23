import importlib.util
import sys
from pathlib import Path


MODULE = Path(__file__).with_name("duplicate_detector.py")
spec = importlib.util.spec_from_file_location("duplicate_detector_under_test", MODULE)
dedup = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = dedup
spec.loader.exec_module(dedup)


def seg(clip, start, end, text, sid):
    return {"clip_id": clip, "start": start, "end": end, "text": text, "segment_id": sid}


def detect(items, durations=None):
    clips = []
    for item in items:
        if item["clip_id"] not in clips:
            clips.append(item["clip_id"])
    order = {clip: index for index, clip in enumerate(clips)}
    durations = durations or {clip: max(x["end"] for x in items if x["clip_id"] == clip) for clip in clips}
    return dedup.detect_duplicates(items, order, durations)


def strong(items, durations=None):
    return [x for x in detect(items, durations) if x["duplicate_status"] == "strong_duplicate"]


def test_exact_sentence_keeps_one():
    pairs = strong([seg("c1", 0, 2, "今天我们介绍 AiPy。", "s1"), seg("c1", 3, 5, "今天我们介绍 AiPy。", "s2")])
    assert pairs and pairs[0]["recommended_remove"]["segment_ids"] == ["s1"]


def test_short_then_complete_keeps_complete():
    pairs = strong([seg("c1", 0, 2, "今天介绍知识库。", "s1"), seg("c1", 3, 7, "今天介绍知识库的构建和检索流程。", "s2")])
    assert pairs and "构建和检索" in pairs[0]["recommended_keep"]["text"]


def test_adjacent_tail_head_overlap_removes_short_tail():
    items = [seg("c1", 18, 20, "接下来我们来看工作流。", "s1"), seg("c2", 0.2, 4, "接下来我们来看工作流。首先创建一个任务。", "s2")]
    pairs = strong(items, {"c1": 20, "c2": 10})
    assert pairs and pairs[0]["adjacent_clips"] and pairs[0]["recommended_remove"]["clip_id"] == "c1"


def test_new_information_is_not_removed():
    items = [seg("c1", 0, 2, "系统可以上传文档。", "s1"), seg("c1", 3, 6, "系统可以上传文档，还能返回引用来源。", "s2")]
    pairs = strong(items)
    assert pairs and "引用来源" in pairs[0]["recommended_keep"]["text"]
    assert "引用来源" not in pairs[0]["recommended_remove"]["text"]


def test_fixed_camera_different_text_is_unique():
    assert not detect([seg("c1", 0, 2, "介绍知识库功能。", "s1"), seg("c2", 0, 2, "下面演示任务调度。", "s2")], {"c1": 2, "c2": 2})


def test_restart_cue_removes_wrong_version():
    items = [seg("c1", 0, 3, "它可以调用一个……不对。", "s1"), seg("c1", 3.4, 7, "它可以调用多个工具完成任务。", "s2")]
    pairs = strong(items)
    assert pairs and pairs[0]["duplicate_type"] == "restart_after_error" and pairs[0]["recommended_remove"]["segment_ids"] == ["s1"]


def test_internal_aborted_opening_removed():
    items = [seg("c1", 0, 1.5, "这个功能主要……", "s1"), seg("c1", 2, 5, "这个功能主要用于管理工作流。", "s2")]
    pairs = strong(items)
    assert pairs and pairs[0]["recommended_remove"]["segment_ids"] == ["s1"]


def test_multi_segment_window_detected():
    items = [seg("c1", 0, 1, "接下来我们", "a1"), seg("c1", 1, 2, "来看工作流", "a2"),
             seg("c2", 0, 0.8, "接下来", "b1"), seg("c2", 0.8, 1.5, "我们来看", "b2"), seg("c2", 1.5, 3, "工作流", "b3")]
    pairs = strong(items, {"c1": 2, "c2": 3})
    assert any(len(p["evidence"]["window_sizes"]) == 2 and max(p["evidence"]["window_sizes"]) >= 2 for p in pairs)


def test_shared_keyword_different_semantics_is_unique():
    items = [seg("c1", 0, 2, "AiPy 支持工作流编排。", "s1"), seg("c1", 5, 8, "AiPy 的知识库需要先上传文档。", "s2")]
    assert not detect(items)


def test_low_confidence_similar_is_not_safe_to_remove():
    items = [seg("c1", 0, 3, "系统支持上传文档并建立索引。", "s1"), seg("c1", 5, 8, "系统支持管理文档并查询数据。", "s2")]
    pairs = detect(items)
    assert all(not p["safe_to_remove"] for p in pairs if p["duplicate_status"] == "possible_duplicate")
