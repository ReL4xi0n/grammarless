# grammarless

CLI helpers for a detector-gated article pipeline: read a content sheet, sample keywords, validate drafts against editorial rules, track detector score rounds in SQLite, and package finished articles as `.docx`.

All inputs, settings (`config.toml`), data and outputs are private and git-ignored.

```
uv run grammarless --help
uv run pytest
```
