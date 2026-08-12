import enum

from sqlalchemy import (
    DECIMAL,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from ..core.database import Base


class JobStatus(enum.StrEnum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"


class BidStatus(enum.StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class MediaType(enum.StrEnum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    address = Column(String, nullable=False)
    status = Column(Enum(JobStatus), default=JobStatus.OPEN)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    customer_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    assigned_provider_id = Column(
        String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)

    # Relationships
    customer = relationship("User", foreign_keys=[customer_id], back_populates="jobs_created")
    assigned_provider = relationship(
        "User", foreign_keys=[assigned_provider_id], back_populates="assigned_jobs"
    )
    category = relationship("Category", back_populates="jobs")
    bids = relationship("Bid", back_populates="job", cascade="all, delete-orphan")
    media = relationship("JobMedia", back_populates="job", cascade="all, delete-orphan")
    review = relationship(
        "Review", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_jobs_customer_id", "customer_id"),
        Index("idx_jobs_assigned_provider_id", "assigned_provider_id"),
        Index("idx_jobs_category_id", "category_id"),
        Index("idx_jobs_status", "status"),
    )


class Bid(Base):
    __tablename__ = "bids"

    id = Column(String, primary_key=True, index=True)
    amount = Column(DECIMAL(10, 2), nullable=False)
    status = Column(Enum(BidStatus), default=BidStatus.PENDING)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    job_id = Column(String, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    provider_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message = Column(Text, nullable=True)

    job = relationship("Job", back_populates="bids")
    provider = relationship("User", back_populates="bids")

    __table_args__ = (
        Index("idx_bids_provider_id", "provider_id"),
        Index("idx_bids_job_id", "job_id"),
        Index("idx_bids_status", "status"),
    )


class JobMedia(Base):
    __tablename__ = "job_media"

    id = Column(String, primary_key=True, index=True)
    media_type = Column(Enum(MediaType), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    job_id = Column(String, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)

    job = relationship("Job", back_populates="media")

    __table_args__ = (Index("idx_job_media_job_id", "job_id"),)
