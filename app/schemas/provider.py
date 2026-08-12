from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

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


# ── Request Schemas ─────────────────────────────────────────────────


class SubmitBidRequest(BaseModel):
    amount: float = Field(..., gt=0)
    message: str = Field(..., min_length=1)


class StartJobRequest(BaseModel):
    job_id: str
    action: str = Field(..., pattern="^(start|complete)$")


class UpdateProfileRequest(BaseModel):
    name: str = Field(..., min_length=1)
    phone: str | None = None
    category_ids: list[int] = Field(..., min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=1)
    two_factor_code: str | None = None

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class DeleteCertificationRequest(BaseModel):
    id: str


class DashboardQueryParams(BaseModel):
    page: int = Field(1, ge=1)
    limit: int = Field(5, ge=1, le=100)


# ── Response Schemas ────────────────────────────────────────────────


class ProviderProfileResponse(BaseModel):
    id: str
    name: str
    email: str
    phone: str
    profile_image: str | None
    member_since: str
    avg_rating: float
    review_count: int
    category_ids: list[int]


class CertificationResponse(BaseModel):
    id: str
    title: str
    file_path: str
    url: str | None


class CategoryResponse(BaseModel):
    id: int
    name: str


class ProviderSettingsResponse(BaseModel):
    profile: ProviderProfileResponse
    certifications: list[CertificationResponse]
    categories: list[CategoryResponse]


class AssignedJobResponse(BaseModel):
    id: str
    title: str
    description: str
    address: str
    status: JobStatus
    category: str
    customer_id: str
    customer_name: str
    created_at: str
    agreed_amount: float | None


class AssignedJobListResponse(BaseModel):
    id: str
    title: str
    description: str
    address: str
    status: JobStatus
    category: str
    customer_name: str
    agreed_amount: float | None


class AssignedJobsSummaryResponse(BaseModel):
    active_count: int
    total_earnings: float


class AssignedJobsResponse(BaseModel):
    jobs: list[AssignedJobListResponse]
    summary: AssignedJobsSummaryResponse


class BidSummaryResponse(BaseModel):
    id: str
    amount: float
    status: BidStatus
    created_at: str
    job: dict


class BidHistorySummaryResponse(BaseModel):
    total: int
    pending_count: int
    accepted_count: int
    rejected_count: int
    win_rate: int
    confirmed_earnings: float
    pending_earnings: float


class BidHistoryResponse(BaseModel):
    bids: list[BidSummaryResponse]
    summary: BidHistorySummaryResponse


class ProviderJobResponse(BaseModel):
    id: str
    title: str
    description: str
    address: str
    status: JobStatus
    category: str
    bid_count: int
    created_at: str


class JobMediaResponse(BaseModel):
    id: str
    media_type: str
    url: str


class ReviewMediaResponse(BaseModel):
    id: str
    media_type: str
    url: str


class ProviderReviewResponse(BaseModel):
    id: str
    rating: int
    comment: str | None
    customer_name: str
    created_at: str
    media: list[ReviewMediaResponse]


class ProviderReviewSummaryResponse(BaseModel):
    total: int
    avg_rating: float
    breakdown: dict


class ProviderReviewsResponse(BaseModel):
    reviews: list[ProviderReviewResponse]
    summary: ProviderReviewSummaryResponse


class DashboardStatsResponse(BaseModel):
    available_jobs: int
    pending_bids: int
    assigned_jobs: int
    avg_rating: float


class DashboardPaginationResponse(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int


class DashboardJobResponse(BaseModel):
    id: str
    title: str
    address: str
    status: JobStatus
    category: str
    customer_name: str


class DashboardResponse(BaseModel):
    provider: dict
    stats: DashboardStatsResponse
    recent_jobs: list[DashboardJobResponse]
    pagination: DashboardPaginationResponse


class SubmitBidResponse(BaseModel):
    message: str
    data: dict


class StartJobResponse(BaseModel):
    message: str
    data: dict


class CompleteJobResponse(BaseModel):
    message: str
    data: dict


class UploadCertificationResponse(BaseModel):
    message: str
    data: dict


class DeleteCertificationResponse(BaseModel):
    message: str


class UpdateProfileResponse(BaseModel):
    message: str


class ChangePasswordResponse(BaseModel):
    message: str


class DeleteAccountResponse(BaseModel):
    message: str
