from typing import Optional
from sqlalchemy import JSON, Boolean, Column, ForeignKey, String, UniqueConstraint
from sqlmodel import Field, SQLModel

class CertificationBase(SQLModel):
    course_id: int = Field(sa_column= Column("course_id", ForeignKey("course.id", ondelete="CASCADE")))
    config: dict = Field(default_factory=dict, sa_column= Column("config", JSON))

class Certifications(CertificationBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    certification_uuid: str = Field(unique=True)
    course_id: int = Field(sa_column= Column("course_id", ForeignKey("course.id", ondelete="CASCADE")))
    config: dict = Field(default_factory=dict, sa_column= Column("config", JSON))
    creation_date: str = ""
    update_date: str = ""

class CertificationCreate(SQLModel):
    course_id: int
    config: dict = Field(default_factory=dict)

class CertificationUpdate(SQLModel):
    config: Optional[dict] = None

class CertificationRead(SQLModel):
    id: int
    certification_uuid: str
    course_id: int
    config: dict
    creation_date: str
    update_date: str


class CertificateUserBase(SQLModel):
    user_id: int = Field(sa_column= Column("user_id", ForeignKey("user.id", ondelete="CASCADE")))
    certification_id: int = Field(sa_column= Column("certification_id", ForeignKey("certifications.id", ondelete="CASCADE")))
    user_certification_uuid: str

class CertificateUser(CertificateUserBase, table=True):
    # A user can hold at most one certificate per certification. Enforced in the
    # DB so a race between two concurrent completion checks (e.g. the submit path
    # and a parallel grade) can't create duplicate certificate rows.
    __table_args__ = (
        UniqueConstraint(
            "user_id", "certification_id", name="uq_certificateuser_user_certification"
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column= Column("user_id", ForeignKey("user.id", ondelete="CASCADE")))
    certification_id: int = Field(sa_column= Column("certification_id", ForeignKey("certifications.id", ondelete="CASCADE")))
    user_certification_uuid: str = Field(unique=True, index=True)
    created_at: str = ""
    updated_at: str = ""
    # The class enrollment whose graduation rules earned this certificate; None
    # for a self-paced learner. SET NULL keeps the certificate if the class goes.
    class_enrollment_id: Optional[int] = Field(
        default=None, sa_column=Column("class_enrollment_id", ForeignKey("class_enrollment.id", ondelete="SET NULL"), nullable=True)
    )
    # The graduation rules and checklist as they stood when it was issued.
    rules_snapshot: Optional[dict] = Field(default=None, sa_column=Column("rules_snapshot", JSON, nullable=True))
    # True when staff issued it through an approved graduation exception.
    issued_by_exception: bool = Field(default=False, sa_column=Column("issued_by_exception", Boolean, nullable=False, server_default="false"))
    # A certificate is never deleted. Revoked rows stay and verification says so.
    revoked_at: Optional[str] = Field(default=None, sa_column=Column("revoked_at", String(40), nullable=True))
    revoked_by: Optional[int] = Field(default=None, sa_column=Column("revoked_by", ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    revoke_reason: Optional[str] = Field(default=None, sa_column=Column("revoke_reason", String(500), nullable=True))
    # Set when a grade changed after issue; staff decide whether to revoke.
    review_flag: Optional[str] = Field(default=None, sa_column=Column("review_flag", String(500), nullable=True))

class CertificateUserCreate(SQLModel):
    user_id: int
    certification_id: int
    user_certification_uuid: str

class CertificateUserRead(SQLModel):
    id: int
    user_id: int
    certification_id: int
    user_certification_uuid: str
    created_at: str
    updated_at: str
    class_enrollment_id: Optional[int] = None
    revoked_at: Optional[str] = None
    revoke_reason: Optional[str] = None

class CertificateUserUpdate(SQLModel):
    user_id: Optional[int] = None
    certification_id: Optional[int] = None
    user_certification_uuid: Optional[str] = None

