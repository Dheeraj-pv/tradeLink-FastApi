import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from ..core.database import Base


class UserRole(enum.StrEnum):
    CUSTOMER = "CUSTOMER"
    PROVIDER = "PROVIDER"


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    user_role: UserRole = Column(Enum(UserRole), nullable=False)
    phone = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    password_version = Column(Integer, default=0)
    two_factor_enabled = Column(Boolean, default=False)
    two_factor_secret = Column(String, nullable=True)

    # Relationships
    backup_codes = relationship("BackupCode", back_populates="user", cascade="all, delete-orphan")
    bids = relationship("Bid", back_populates="provider", cascade="all, delete-orphan")
    device_tokens = relationship("DeviceToken", back_populates="user", cascade="all, delete-orphan")
    assigned_jobs = relationship(
        "Job",
        foreign_keys="Job.assigned_provider_id",
        back_populates="assigned_provider",
    )
    jobs_created = relationship("Job", foreign_keys="Job.customer_id", back_populates="customer")
    notifications = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    password_reset_tokens = relationship(
        "PasswordResetToken", back_populates="user", cascade="all, delete-orphan"
    )
    provider_categories = relationship(
        "ProviderCategory", back_populates="user", cascade="all, delete-orphan"
    )
    certifications = relationship(
        "ProviderCertification", back_populates="user", cascade="all, delete-orphan"
    )
    provider_details = relationship(
        "ProviderDetails",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    customer_reviews = relationship(
        "Review", foreign_keys="Review.customer_id", back_populates="customer"
    )
    provider_reviews = relationship(
        "Review", foreign_keys="Review.provider_id", back_populates="provider"
    )


class BackupCode(Base):
    __tablename__ = "backup_codes"

    id = Column(String, primary_key=True, index=True)
    code = Column(String, nullable=False)
    used = Column(Boolean, default=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="backup_codes")

    __table_args__ = (
        Index("idx_backup_codes_user_id", "user_id"),
        Index("idx_backup_codes_used", "used"),
    )


class ProviderDetails(Base):
    __tablename__ = "provider_details"

    id = Column(String, primary_key=True, index=True)
    profile_image = Column(String, nullable=True)
    avg_rating = Column(Float, default=0)
    review_count = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    user_id = Column(
        String, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    user = relationship("User", back_populates="provider_details")


class ProviderCertification(Base):
    __tablename__ = "provider_certifications"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    user = relationship("User", back_populates="certifications")

    __table_args__ = (Index("idx_provider_certifications_user_id", "user_id"),)


class ProviderCategory(Base):
    __tablename__ = "provider_categories"

    id = Column(String, primary_key=True, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)

    user = relationship("User", back_populates="provider_categories")
    category = relationship("Category", back_populates="providers")

    __table_args__ = (
        UniqueConstraint("user_id", "category_id", name="uq_user_category"),
        Index("idx_provider_categories_user_id", "user_id"),
        Index("idx_provider_categories_category_id", "category_id"),
    )
