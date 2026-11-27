"""Command-line entry point. Every command prints one JSON document."""

from __future__ import annotations

import typer

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback()
def main() -> None:
    """Helpers for a detector-gated article pipeline."""
