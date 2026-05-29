from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Team(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    seed: int = Field(ge=1, le=16)
    hltv_rank: int | None = Field(default=None, ge=1)
    vrs_rank: int | None = Field(default=None, ge=1)
    region: str = "Unknown"


class OpeningMatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    team_a: str
    team_b: str
    best_of: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def teams_must_differ(self) -> "OpeningMatch":
        if self.team_a == self.team_b:
            raise ValueError("Opening match cannot contain the same team twice")
        return self


class MatchOdds(BaseModel):
    model_config = ConfigDict(extra="ignore")

    team_a: str
    team_b: str
    team_a_american: int
    team_b_american: int
    source: str = "manual"
    note: str = ""

    @model_validator(mode="after")
    def teams_must_differ(self) -> "MatchOdds":
        if self.team_a == self.team_b:
            raise ValueError("Odds row cannot contain the same team twice")
        return self


class TeamOverride(BaseModel):
    model_config = ConfigDict(extra="ignore")

    team: str
    rating_adjustment: float = 0.0
    note: str = ""


class TeamFeatures(BaseModel):
    model_config = ConfigDict(extra="ignore")

    team: str
    elo_rating: float | None = Field(default=None, ge=0)
    recent_match_win_rate: float | None = Field(default=None, ge=0, le=1)
    recent_map_win_rate: float | None = Field(default=None, ge=0, le=1)
    bo1_win_rate: float | None = Field(default=None, ge=0, le=1)
    bo3_win_rate: float | None = Field(default=None, ge=0, le=1)
    map_pool_score: float | None = Field(default=None, ge=0, le=1)
    lan_win_rate: float | None = Field(default=None, ge=0, le=1)
    roster_stability: float | None = Field(default=None, ge=0, le=1)
    matches_sample: int | None = Field(default=0, ge=0)
    maps_sample: int | None = Field(default=0, ge=0)
    note: str | None = ""

    @model_validator(mode="after")
    def blank_samples_are_zero(self) -> "TeamFeatures":
        self.matches_sample = self.matches_sample or 0
        self.maps_sample = self.maps_sample or 0
        self.note = self.note or ""
        return self


class StageData(BaseModel):
    teams: list[Team]
    opening_matches: list[OpeningMatch]
    odds: list[MatchOdds] = Field(default_factory=list)
    overrides: list[TeamOverride] = Field(default_factory=list)
    features: list[TeamFeatures] = Field(default_factory=list)


class ValidationResult(BaseModel):
    team_count: int
    opening_match_count: int
    has_duplicate_teams: bool
    unmatched_references: list[str]
    missing_opening_odds: list[str]
    opening_teams_missing: list[str] = Field(default_factory=list)
    opening_teams_repeated: list[str] = Field(default_factory=list)
    duplicate_odds_pairs: list[str] = Field(default_factory=list)
    duplicate_feature_rows: list[str] = Field(default_factory=list)


class MatchExplanation(BaseModel):
    team_a: str
    team_b: str
    best_of: int
    probability: float
    stats_probability: float
    market_probability: float | None
    source: Literal["stats", "market+stats"]


class TeamRun(BaseModel):
    team: str
    wins: int = 0
    losses: int = 0
    opponents: list[str] = Field(default_factory=list)

    @property
    def record(self) -> str:
        return f"{self.wins}-{self.losses}"

    @property
    def advanced(self) -> bool:
        return self.wins >= 3

    @property
    def eliminated(self) -> bool:
        return self.losses >= 3


class StageOutcome(BaseModel):
    teams: dict[str, TeamRun]

    def record_bucket_counts(self) -> dict[str, int]:
        buckets = {"3-0": 0, "3-1": 0, "3-2": 0, "2-3": 0, "1-3": 0, "0-3": 0}
        for run in self.teams.values():
            if run.record not in buckets:
                raise ValueError(f"Unexpected terminal record {run.team}: {run.record}")
            buckets[run.record] += 1
        return buckets

    def correct_pick_count(
        self,
        three_zero: list[str],
        zero_three: list[str],
        mixed_advance: list[str],
    ) -> int:
        score = 0
        for team in three_zero:
            score += int(self.teams[team].record == "3-0")
        for team in zero_three:
            score += int(self.teams[team].record == "0-3")
        for team in mixed_advance:
            score += int(self.teams[team].record in {"3-1", "3-2"})
        return score


class PickemSlate(BaseModel):
    three_zero: list[str]
    zero_three: list[str]
    advance: list[str]
    expected_correct: float
    pass_probability: float
    objective: str
    evaluated_slates: int
