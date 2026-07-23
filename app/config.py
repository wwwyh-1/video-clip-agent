"""
应用配置 — 统一管理所有路径和参数
=====================================
所有模块必须从此处获取配置，禁止硬编码路径。
"""
from __future__ import annotations
import os
from pathlib import Path
from typing import Optional

REGRESSION_INPUT_DIR = str(Path(__file__).resolve().parent.parent / "test_data" / "input" / "regression_口播剪辑")

REGRESSION_CLIPS = [
    "clip01.mp4",
    "clip02.mp4",
    "clip03.mp4",
    "clip04.mp4",
    "clip05.mp4",
    "clip06.mp4",
    "clip07.mp4",
]
class Config:
    """全局配置类"""
    
    # ============================================================
    # 基础路径
    # ============================================================
    PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = PROJECT_ROOT / "data"
    JOBS_DIR: Path = DATA_DIR / "jobs"
    UPLOADS_DIR: Path = DATA_DIR / "uploads"
    CACHE_DIR: Path = DATA_DIR / "cache"
    TEST_INPUT_DIR: Path = PROJECT_ROOT / "test_data" / "input"

    # ============================================================
    # 支持的文件格式
    # ============================================================
    SUPPORTED_VIDEO_EXTENSIONS: list = [
        ".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv", ".webm"
    ]
    SUPPORTED_IMAGE_EXTENSIONS: list = [
        ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"
    ]
    
    # ============================================================
    # Job 目录结构
    # ============================================================
    JOB_INPUT_DIR: str = "input"
    JOB_METADATA_DIR: str = "metadata"
    JOB_WORK_DIR: str = "work"
    JOB_OUTPUT_DIR: str = "output"
    JOB_LOGS_DIR: str = "logs"
    JOB_CACHE_DIR: str = "cache"
    
    # ============================================================
    # 中间产物子目录
    # ============================================================
    TRANSCRIPT_DIR: str = "work/asr"
    SEGMENTS_DIR: str = "work/segments"
    DEDUPE_DIR: str = "work/dedupe"
    SCRIPT_MATCH_DIR: str = "work/script_match"
    TIMELINE_DIR: str = "work/timeline"
    SUBTITLES_DIR: str = "work/subtitles"
    RENDER_DIR: str = "work/render"
    
    # ============================================================
    # ASR 配置
    # ============================================================
    ASR_ENGINE: str = "faster-whisper"
    ASR_MODEL_SIZE: str = "medium"
    ASR_LANGUAGE: Optional[str] = "zh"
    ASR_DEVICE: str = "cpu"
    ASR_COMPUTE_TYPE: str = "int8"
    ASR_TIMEOUT_SECONDS: int = 300
    ASR_VAD_FILTER: bool = True
    ASR_WORD_TIMESTAMPS: bool = True
    ASR_BEAM_SIZE: int = 5
    ASR_BEST_OF: int = 5
    ASR_TEMPERATURE: float = 0.0
    
    # ============================================================
    # FFmpeg 路径
    # ============================================================
    FFMPEG_EXE: str = "ffmpeg"
    FFPROBE_EXE: str = "ffprobe"
    
    @classmethod
    def check_ffmpeg(cls) -> bool:
        """检查 FFmpeg 是否可用"""
        import subprocess
        try:
            r = subprocess.run([cls.FFMPEG_EXE, "-version"], capture_output=True, timeout=10)
            return r.returncode == 0
        except Exception:
            return False
    
    # ============================================================
    # Phase 3.2: Segment Builder 配置
    # ============================================================
    SEGMENT_MIN_DURATION: float = 1.0
    SEGMENT_MAX_DURATION: float = 15.0
    SEGMENT_MERGE_GAP_THRESHOLD: float = 0.35
    SEGMENT_SPLIT_GAP_THRESHOLD: float = 0.8
    SEGMENT_MAX_CHARS: int = 80
    SEGMENT_ALLOW_PLACEHOLDER: bool = False
    
    # ============================================================
    # Phase 3.3: Duplicate Detector 配置
    # ============================================================
    # 检测开关
    DUPLICATE_ENABLE_TEXT: bool = True
    DUPLICATE_ENABLE_AUDIO: bool = True
    DUPLICATE_ENABLE_SSIM: bool = False
    DUPLICATE_ENABLE_CLIP: bool = False
    # 文本相似度阈值
    DUPLICATE_TEXT_STRONG_THRESHOLD: float = 0.95
    DUPLICATE_TEXT_POSSIBLE_THRESHOLD: float = 0.85
    # 音频相似度阈值
    DUPLICATE_AUDIO_STRONG_THRESHOLD: float = 0.92
    DUPLICATE_AUDIO_POSSIBLE_THRESHOLD: float = 0.82
    # 来源重叠阈值
    DUPLICATE_SOURCE_OVERLAP_THRESHOLD: float = 0.95
    # 其他
    DUPLICATE_MAX_PAIR_DISTANCE_SEC: float = 0
    DUPLICATE_SKIP_PLACEHOLDER: bool = True
    # 兼容旧配置
    DEDUPE_SIMILARITY_THRESHOLD: float = 0.85
    DEDUPE_MIN_SEGMENT_DURATION: float = 1.0
    
    # ============================================================
    # Phase 3.4: Script Matcher 配置
    # ============================================================
    SCRIPT_MATCH_ENABLE_SEMANTIC: bool = True
    SCRIPT_MATCH_MODEL: str = "paraphrase-multilingual-MiniLM-L12-v2"
    SCRIPT_MATCH_STRONG_THRESHOLD: float = 0.88
    SCRIPT_MATCH_POSSIBLE_THRESHOLD: float = 0.70
    SCRIPT_MATCH_LOW_THRESHOLD: float = 0.50
    SCRIPT_MATCH_TEXT_WEIGHT: float = 0.45
    SCRIPT_MATCH_SEMANTIC_WEIGHT: float = 0.35
    SCRIPT_MATCH_CONTINUITY_WEIGHT: float = 0.10
    SCRIPT_MATCH_CONTEXT_WEIGHT: float = 0.10
    SCRIPT_MATCH_DUPLICATE_PENALTY: float = 0.08
    
    # ============================================================
    # Phase 3.4.1: Script Parser 配置
    # ============================================================
    SCRIPT_PARSE_SPLIT_BY_PUNCTUATION: bool = True
    SCRIPT_PARSE_REMOVE_NUMBERING: bool = True
    SCRIPT_PARSE_TIME_RANGE: bool = True
    SCRIPT_PARSE_KEEP_RAW_TEXT: bool = True
    SCRIPT_PARSE_MAX_ITEM_CHARS: int = 45
    
    # ============================================================
    # Phase 3.4.2: RapidFuzz Candidate Builder 配置
    # ============================================================
    FUZZY_TOP_K: int = 5
    FUZZY_MIN_SCORE: float = 0.25
    FUZZY_USE_WRATIO: bool = True
    FUZZY_USE_TOKEN_SET: bool = True
    FUZZY_USE_TOKEN_SORT: bool = True
    # ============================================================
    # Phase 3.4.3: Semantic Candidate Builder
    # ============================================================
    SEMANTIC_MODEL_NAME: str = "paraphrase-multilingual-MiniLM-L12-v2"
    SEMANTIC_TOP_K: int = 5
    SEMANTIC_MIN_SCORE: float = 0.35
    # ============================================================
    # Phase 3.4.4: Candidate Fusion & Ranking Engine
    # ============================================================
    FUSION_WEIGHT_FUZZY: float = 0.45
    FUSION_WEIGHT_SEMANTIC: float = 0.55
    FUSION_DUPLICATE_PENALTY: float = 0.08
    FUSION_CONTINUITY_BONUS: float = 0.05
    FUSION_STRONG_THRESHOLD: float = 0.88
    FUSION_POSSIBLE_THRESHOLD: float = 0.70
    FUSION_LOW_THRESHOLD: float = 0.30
    FUSION_ASSIGNMENT_METHOD: str = "greedy"
    
    # ============================================================
    # Phase 3.4.5: Script Match Debug 配置
    # ============================================================
    DEBUG_SCRIPT_MATCH_DIR: str = "work/debug/script_match"
    DEBUG_SCRIPT_MATCH_HTML: str = "script_match_report.html"
    DEBUG_SCRIPT_MATCH_MD: str = "script_match_report.md"
    DEBUG_SCRIPT_MATCH_JSON: str = "script_match_report.json"
    DEBUG_SCRIPT_MATCH_CSV: str = "script_match_matrix.csv"
    DEBUG_SCORE_DIVERGENCE_THRESHOLD: float = 0.4
    DEBUG_LOW_FINAL_SCORE_THRESHOLD: float = 0.5
    
    # ============================================================
    # 渲染配置
    # ============================================================
    RENDER_FPS: int = 30
    RENDER_CODEC: str = "libx264"

    # ============================================================
    # 音频提取配置
    # ============================================================
    AUDIO_FORMAT: str = "wav"
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CHANNELS: int = 1

    # ============================================================
    # 渲染输出配置
    # ============================================================
    RENDER_OUTPUT_WIDTH: int = 720
    RENDER_OUTPUT_HEIGHT: int = 1280
    RENDER_CRF: int = 23
    RENDER_MIN_FILE_SIZE_BYTES: int = 10000
    RENDER_BURN_SUBTITLES: bool = True
    RENDER_KEEP_CLEAN_COPY: bool = True
    RENDER_CONTAIN_SOURCE_FRAME: bool = True
    RENDER_TRANSITION_FADE: float = 0.12
    RENDER_BRAND_LOGO: str = "data/assets/knownsec_logo.jpg"
    RENDER_SPEAKER_NAME: str = "李哲"
    RENDER_SPEAKER_TITLE: str = "知道创宇技术总监"
    TIMELINE_START_PADDING: float = 0.25
    TIMELINE_END_PADDING: float = 0.25
    TIMELINE_MERGE_GAP_THRESHOLD: float = 0.35
    TIMELINE_ALLOW_REVIEW_FALLBACK: bool = False
    RENDER_NAMEPLATE_DURATION: float = 4.0
    QUALITY_HIGH_OVERLAP_RATIO: float = 0.50
    QUALITY_FREEZE_DURATION: float = 0.8
    QUALITY_BLACK_DURATION: float = 0.5
    QUALITY_NO_SPEECH_HIGH_SEC: float = 4.0
    VERIFY_MAX_DURATION偏差_PERCENT: float = 0.05
    CONTINUOUS_OVERLAP_COMPARE_SEC: float = 10.0
    CONTINUOUS_OVERLAP_MIN_SEC: float = 2.0
    CONTINUOUS_OVERLAP_MAX_SEC: float = 8.0
    CONTINUOUS_OVERLAP_STEP_SEC: float = 0.25
    CONTINUOUS_OVERLAP_CONFIDENCE_THRESHOLD: float = 0.82
    CONTINUOUS_MIN_CLIP_KEEP_RATIO: float = 0.65
    CONTINUOUS_VERIFY_MAX_EXTRA_LOSS_SEC: float = 1.0
    SUBTITLE_MIN_CHARS: int = 8
    SUBTITLE_MAX_CHARS: int = 20
    CONTINUOUS_EDGE_SPEECH_PADDING: float = 0.35
    CONTINUOUS_EDGE_SILENCE_TRIM_THRESHOLD: float = 1.5
    CONTINUOUS_REPEAT_TEXT_THRESHOLD: float = 0.88
    CUT_MODE: str = "safe"
    REGRESSION_OFFICIAL_INPUT_DIR: str = "test_data/input/regression_口播剪辑"
    
    # ============================================================
    # Schema 版本
    # ============================================================
    SCHEMA_VERSION: str = "1.0"
    
    # ============================================================
    # 方法
    # ============================================================
    @classmethod
    def get_job_dir(cls, job_id: str) -> Path:
        """获取 job 目录路径"""
        return cls.JOBS_DIR / job_id
    
    # ============================================================
    # 环境变量加载
    # ============================================================
    @classmethod
    def ensure_dirs(cls) -> None:
        """确保关键目录存在"""
        cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.JOBS_DIR.mkdir(parents=True, exist_ok=True)
        cls.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        cls.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls) -> None:
        """从 .env 文件和环境变量覆盖配置"""
        # 自动加载 .env 文件
        env_file = cls.PROJECT_ROOT / ".env"
        if env_file.exists():
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        key, value = line.split("=", 1)
                        key = key.strip()
                        value = value.strip()
                        if key and value and os.getenv(key) is None:
                            os.environ[key] = value
        # FFmpeg 路径
        if os.getenv("FFMPEG_PATH"):
            cls.FFMPEG_EXE = os.getenv("FFMPEG_PATH")
        if os.getenv("FFPROBE_PATH"):
            cls.FFPROBE_EXE = os.getenv("FFPROBE_PATH")
        # ASR 配置
        if os.getenv("ASR_ENGINE"):
            cls.ASR_ENGINE = os.getenv("ASR_ENGINE")
        if os.getenv("ASR_MODEL_SIZE"):
            cls.ASR_MODEL_SIZE = os.getenv("ASR_MODEL_SIZE")
        if os.getenv("ASR_LANGUAGE"):
            cls.ASR_LANGUAGE = os.getenv("ASR_LANGUAGE")
        if os.getenv("ASR_DEVICE"):
            cls.ASR_DEVICE = os.getenv("ASR_DEVICE")
        if os.getenv("DATA_DIR"):
            cls.DATA_DIR = Path(os.getenv("DATA_DIR"))
            cls.JOBS_DIR = cls.DATA_DIR / "jobs"
            cls.UPLOADS_DIR = cls.DATA_DIR / "uploads"
        if os.getenv("VIDEO_EDIT_JOBS_DIR"):
            cls.JOBS_DIR = Path(os.getenv("VIDEO_EDIT_JOBS_DIR"))
