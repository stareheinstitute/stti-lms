"""The rules of teaching, and how layers of them combine. Pure: no database.

Layers run from general to specific (institute, then course or path, then
class). Each sets only what it wants to change; ``resolve_settings`` fills the
rest from the layer above, down to the defaults declared here.
"""

from datetime import datetime
from typing import Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class _Group(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Delivery(_Group):
    live_classes: bool = False
    timezone: str = "Africa/Nairobi"

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception:
            raise ValueError("Unknown time zone")
        return value


class Attendance(_Group):
    counts_as_attended: list[Literal["present", "late", "excused", "absent"]] = ["present", "late"]
    excused: Literal["excluded", "attended", "absent"] = "excluded"
    auto_mark: bool = False
    rep_can_mark: bool = False


class Assessment(_Group):
    pass_mark: int = Field(default=50, ge=0, le=100)
    grade_scale: Literal["percentage", "letter", "pass_fail"] = "percentage"
    ai_grading_mode: Literal["off", "suggest", "automatic"] = "suggest"


class LateWork(_Group):
    allow_late: bool = False
    grace_minutes: int = Field(default=1, ge=0, le=60 * 24 * 30)
    penalty_percent_per_day: int = Field(default=0, ge=0, le=100)
    max_penalty_percent: int = Field(default=100, ge=0, le=100)


class Graduation(_Group):
    min_attendance_percent: Optional[int] = Field(default=None, ge=0, le=100)
    require_all_lessons: bool = True
    require_checkpoints: bool = True
    require_quizzes: bool = True
    require_assignments: bool = True
    require_final: bool = True
    min_overall_percent: Optional[int] = Field(default=None, ge=0, le=100)
    allow_early: bool = False


class Groups(_Group):
    min_size: int = Field(default=2, ge=1, le=500)
    max_size: int = Field(default=6, ge=1, le=500)

    @model_validator(mode="after")
    def sizes_are_ordered(self):
        if {"min_size", "max_size"} <= self.model_fields_set and self.min_size > self.max_size:
            raise ValueError("The smallest group size is larger than the largest")
        return self


class Enrollment(_Group):
    self_enroll: bool = False
    capacity: Optional[int] = Field(default=None, ge=1, le=100_000)
    opens_at: Optional[datetime] = None
    closes_at: Optional[datetime] = None


class Certificate(_Group):
    enabled: bool = True
    template: str = Field(default="", max_length=120)
    signer_name: str = Field(default="", max_length=120)


GROUPS: dict[str, type[_Group]] = {
    "delivery": Delivery,
    "attendance": Attendance,
    "assessment": Assessment,
    "late_work": LateWork,
    "graduation": Graduation,
    "groups": Groups,
    "enrollment": Enrollment,
    "certificate": Certificate,
}
# Only administrators change these; teaching staff change the rest.
ADMIN_ONLY_GROUPS = frozenset({"enrollment", "certificate"})
# Copied onto an enrollment, so changing them later does not move the goalposts.
SNAPSHOT_GROUPS = ("graduation", "assessment", "late_work")


def clean_layer(layer: dict) -> dict:
    """Validate what one scope sets, keeping only what it sets.

    Raises ``ValueError`` for an unknown group or field, or a value out of range.
    """
    cleaned = {}
    for name, values in layer.items():
        if name not in GROUPS:
            raise ValueError(f"Unknown settings group: {name}")
        try:
            group = GROUPS[name].model_validate(values)
        except ValidationError as error:
            first = error.errors()[0]
            where = ".".join(str(part) for part in (name, *first["loc"]))
            raise ValueError(f"{where}: {first['msg']}")
        set_here = group.model_dump(mode="json", exclude_unset=True)
        if set_here:
            cleaned[name] = set_here
    return cleaned


def resolve_settings(layers: list[dict]) -> dict:
    """The value of every setting after applying ``layers`` in order."""
    resolved = {name: model().model_dump(mode="json") for name, model in GROUPS.items()}
    for layer in layers:
        for name, values in layer.items():
            resolved[name].update(values)
    return resolved
