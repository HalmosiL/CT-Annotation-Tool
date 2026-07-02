from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.series import Series


class Study(Base):
    __tablename__ = "studies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    study_uid: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    patient_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    modality: Mapped[str] = mapped_column(String(32), default="CT", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    study_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    series: Mapped[List["Series"]] = relationship(
        "Series", back_populates="study", cascade="all, delete-orphan"
    )
