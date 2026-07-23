# Contributing Guide
Thank you for your interest in Video Edit Agent!
## Branch Conventions
| Branch | Purpose |
|--------|---------|
| `main` | Stable releases, only accepts merges from `develop` |
| `develop` | Development trunk |
| `feature/*` | Feature branches (e.g. `feature/script-matcher`) |
| `fix/*` | Bug fix branches |
| `docs/*` | Documentation branches |
## Commit Conventions
Follow [Conventional Commits](https://www.conventionalcommits.org/):
| Type | Description | Example |
|------|-------------|---------|
| `feat:` | New feature | `feat: implement script matcher` |
| `fix:` | Bug fix | `fix: resolve path normalization issue` |
| `docs:` | Documentation | `docs: update roadmap` |
| `test:` | Testing | `test: add duplicate detector tests` |
| `refactor:` | Refactoring | `refactor: extract schema validator` |
| `chore:` | Maintenance | `chore: update dependencies` |
## Development Workflow
```bash
# 1. Create branch from develop
git checkout develop
git checkout -b feature/your-feature
# 2. Develop and test
pytest tests -v
python scripts/run_benchmark.py
# 3. Commit only after Benchmark passes
git add .
git commit -m "feat: your feature description"
# 4. Push and create Pull Request
git push origin feature/your-feature
```
## Benchmark Gate
Every development task must follow this gate:

```text
Develop module
  -> run Benchmark
  -> Benchmark passes
  -> commit
  -> push
  -> next phase
```

If the Benchmark does not pass, do not continue feature development and do not commit the module change. Timeline Builder, Timeline Optimizer, Subtitle Mapper, Subtitle Debug, Render, Frontend, and AiPy integration must all use `benchmark/benchmark_v1`.

Forbidden during Golden Acceptance:

- Random videos
- Random scripts
- Temporary materials
- Overwriting `benchmark_v1`
- Editing `expected_match.json` only to improve a score
## Pre-commit Checklist
```bash
# Check workspace status
git status
# Run tests
pytest tests -v
# Run benchmark
python scripts/run_benchmark.py
# Environment check
python scripts/check_project_environment.py
```
## Forbidden Commits
The following must **NEVER** be committed:
- `.env` file (contains API keys)
- `work/` directory (runtime artifacts)
- `output/` directory
- `cache/` directory
- `reports/` directory
- Video files (`*.mp4`, `*.mov`, `*.mkv`, etc.)
- Audio files (`*.wav`, `*.mp3`, etc.)
- Large model files (`*.pt`, `*.bin`, `*.onnx`, etc.)
## Code Standards
- Use Python type annotations
- Follow PEP 8
- All JSON outputs must include `schema_version`
- All modules communicate via standard JSON
- Never delete original assets
- Timeline is the single source of truth
