from pathlib import Path

from typer.testing import CliRunner

from cologne_pickems.cli import app


def test_recommend_command_writes_pickem_outputs(tmp_path: Path) -> None:
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "recommend",
            "--runs",
            "50",
            "--seed",
            "11",
            "--output-dir",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert (tmp_path / "stage1_probabilities.csv").exists()
    assert (tmp_path / "stage1_simulation_summary.csv").exists()
    assert (tmp_path / "stage1_pickems.md").exists()
    assert "IEM Cologne Major 2026 Stage 1 Pick'Ems" in (
        tmp_path / "stage1_pickems.md"
    ).read_text(encoding="utf-8")
