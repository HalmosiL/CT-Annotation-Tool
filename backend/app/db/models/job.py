from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.user import User
    from app.db.models.dataset import CTFile
    from app.db.models.annotation import Annotation


class JobCTFile(Base):
    __tablename__ = "job_ct_files"

    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    ct_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ct_files.id", ondelete="CASCADE"), primary_key=True
    )

    ct_file: Mapped["CTFile"] = relationship("CTFile")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    layer_preset: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    annotation_form: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    assignee_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )

    job_ct_files_assoc: Mapped[List["JobCTFile"]] = relationship(
        "JobCTFile", cascade="all, delete-orphan"
    )
    assignee: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assignee_id], back_populates="assigned_jobs"
    )
    created_by: Mapped["User"] = relationship(
        "User", foreign_keys=[created_by_id], back_populates="created_jobs"
    )
    annotations: Mapped[List["Annotation"]] = relationship(
        "Annotation", back_populates="job", passive_deletes=True
    )
