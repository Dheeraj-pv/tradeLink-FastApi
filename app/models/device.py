from sqlalchemy import Column, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from ..core.database import Base


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id = Column(String, primary_key=True, index=True)
    token = Column(String, unique=True, nullable=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="device_tokens")

    __table_args__ = (Index("idx_device_tokens_user_id", "user_id"),)
