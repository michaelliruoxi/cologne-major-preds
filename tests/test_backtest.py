from pathlib import Path

from cologne_pickems.backtest import load_actual_outcome, score_slate_against_actual
from cologne_pickems.schemas import PickemSlate


def test_score_slate_against_actual_uses_exact_pickem_records(tmp_path: Path) -> None:
    (tmp_path / "actual_records.csv").write_text(
        "\n".join(
            [
                "team,wins,losses",
                "A,3,0",
                "B,3,0",
                "C,3,1",
                "D,3,2",
                "E,0,3",
                "F,0,3",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    actual = load_actual_outcome(tmp_path)
    slate = PickemSlate(
        three_zero=["A", "C"],
        zero_three=["E", "D"],
        advance=["B", "C", "D", "F", "A", "E"],
        expected_correct=0.0,
        pass_probability=0.0,
        objective="pass-threshold",
        evaluated_slates=1,
    )

    result = score_slate_against_actual(slate, actual)

    assert result.correct_picks == 4
    assert result.passed is False
    assert result.slot_hits == {
        "3-0": ["A"],
        "0-3": ["E"],
        "3-1/3-2": ["C", "D"],
    }
