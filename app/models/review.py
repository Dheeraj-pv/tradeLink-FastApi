from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from ..core.database import Base
from .job import MediaType


class Review(Base):
    __tablename__ = "reviews"

    id = Column(String, primary_key=True, index=True)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    job_id = Column(String, ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    customer_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Relationships
    customer = relationship("User", foreign_keys=[customer_id], back_populates="customer_reviews")
    provider = relationship("User", foreign_keys=[provider_id], back_populates="provider_reviews")
    job = relationship("Job", back_populates="review")
    media = relationship("ReviewMedia", back_populates="review", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_reviews_customer_id", "customer_id"),
        Index("idx_reviews_provider_id", "provider_id"),
    )


class ReviewMedia(Base):
    __tablename__ = "review_media"

    id = Column(String, primary_key=True, index=True)
    media_type = Column(Enum(MediaType), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    review_id = Column(String, ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False)

    review = relationship("Review", back_populates="media")

    __table_args__ = (Index("idx_review_media_review_id", "review_id"),)
