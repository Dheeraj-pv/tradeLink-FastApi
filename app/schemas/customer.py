from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

# ── Enums ──────────────────────────────────────────────────────────────


class JobStatus(StrEnum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"


class BidStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class MediaType(StrEnum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"


# ── Request Schemas ─────────────────────────────────────────────────


class CreateJobRequest(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    address: str = Field(..., min_length=1)
    category_id: int = Field(..., gt=0)


class UpdateJobRequest(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    address: str = Field(..., min_length=1)
    category_id: int = Field(..., gt=0)


class UpdateProfileRequest(BaseModel):
    name: str = Field(..., min_length=1)
    phone: str | None = None


class UpdatePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)
    two_factor_code: str | None = None


class SubmitReviewRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = None


# ── Response Schemas ────────────────────────────────────────────────


class JobResponse(BaseModel):
    id: str
    title: str
    description: str
    address: str
    status: JobStatus
    category_id: int
    customer_id: str
    assigned_provider_id: str | None
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    id: str
    title: str
    status: JobStatus
    address: str
    created_at: datetime
    bid_count: int


class JobDetailResponse(BaseModel):
    id: str
    title: str
    description: str
    address: str
    status: JobStatus
    category: str
    bid_count: int
    created_at: str


class JobStatsResponse(BaseModel):
    open_jobs: int
    assigned_jobs: int
    completed_jobs: int
    total_jobs: int
    in_progress_jobs: int


class PaginationResponse(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int


class GetJobsResponse(BaseModel):
    message: str
    data: dict


class CreateJobResponse(BaseModel):
    message: str
    data: dict


class JobDetailsResponse(BaseModel):
    message: str
    data: dict


class CancelJobResponse(BaseModel):
    message: str
    data: dict


class GetBidsResponse(BaseModel):
    message: str
    data: dict


class MediaItemResponse(BaseModel):
    id: str
    url: str
    type: str


class MediaListResponse(BaseModel):
    message: str
    data: dict


class ProfileResponse(BaseModel):
    id: str
    name: str
    email: str
    phone: str
    member_since: str


class ProfileUpdateResponse(BaseModel):
    message: str


class PasswordUpdateResponse(BaseModel):
    message: str


class DeleteAccountResponse(BaseModel):
    message: str


class ReviewResponse(BaseModel):
    id: str
    rating: int
    comment: str | None
    customer_id: str
    provider_id: str
    job_id: str
    created_at: datetime
    updated_at: datetime


class SubmitReviewResponse(BaseModel):
    message: str
    data: dict


class AcceptBidResponse(BaseModel):
    message: str


class ApproveJobResponse(BaseModel):
    message: str
    data: dict
