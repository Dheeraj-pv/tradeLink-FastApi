import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..core.dependencies import get_current_customer
from ..core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..schemas.customer import (
    AcceptBidResponse,
    ApproveJobResponse,
    CancelJobResponse,
    CreateJobRequest,
    CreateJobResponse,
    DeleteAccountResponse,
    GetBidsResponse,
    GetJobsResponse,
    JobDetailsResponse,
    MediaListResponse,
    PasswordUpdateResponse,
    ProfileResponse,
    ProfileUpdateResponse,
    SubmitReviewRequest,
    SubmitReviewResponse,
    UpdateJobRequest,
    UpdatePasswordRequest,
    UpdateProfileRequest,
)
from ..services.customer_service import CustomerService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/customer", tags=["Customer"])

# ── Authentication Middleware ──────────────────────────────────────
# All routes in this module require customer authentication

# ── Job Management ──────────────────────────────────────────────────


@router.get("/jobs", response_model=GetJobsResponse)
async def get_customer_jobs(
    page: int = 1,
    limit: int = 5,
    status: str | None = None,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get customer's jobs with pagination and status filtering."""
    try:
        result = await CustomerService.get_customer_jobs(
            db=db,
            customer_id=current_user["id"],
            page=page,
            limit=limit,
            status=status,
        )
        return GetJobsResponse(
            message="Jobs fetched successfully.",
            data=result,
        )
    except Exception as e:
        logger.error(f"Get customer jobs error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jobs", response_model=CreateJobResponse, status_code=201)
async def create_job(
    request: CreateJobRequest,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new job."""
    try:
        job = await CustomerService.create_job(
            db=db,
            customer_id=current_user["id"],
            title=request.title,
            description=request.description,
            address=request.address,
            category_id=request.category_id,
        )
        return CreateJobResponse(
            message="Job created successfully.",
            data=job,
        )
    except Exception as e:
        logger.error(f"Create job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/jobs/{job_id}", response_model=JobDetailsResponse)
async def get_job_detail(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed job information."""
    try:
        job = await CustomerService.get_job_detail(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return JobDetailsResponse(
            message="Job loaded successfully.",
            data={"job": job},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get job detail error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/jobs/{job_id}/cancel", response_model=CancelJobResponse)
async def cancel_job(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Cancel an open job."""
    try:
        job = await CustomerService.cancel_job(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return CancelJobResponse(
            message="Job cancelled successfully.",
            data={"job": job},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Cancel job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Bids ──────────────────────────────────────────────────────


@router.get("/jobs/{job_id}/bids", response_model=GetBidsResponse)
async def get_job_bids(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get all bids for a job."""
    try:
        bids = await CustomerService.get_job_bids(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return GetBidsResponse(
            message="Job bids fetched successfully.",
            data={"bids": bids},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get job bids error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Bid Acceptance ────────────────────────────────────────────────


@router.post("/jobs/{job_id}/bids/{bid_id}/accept", response_model=AcceptBidResponse)
async def accept_bid(
    job_id: str,
    bid_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Accept a bid and assign the job to the provider."""
    try:
        await CustomerService.accept_bid(
            db=db,
            job_id=job_id,
            bid_id=bid_id,
            customer_id=current_user["id"],
        )
        return AcceptBidResponse(
            message="Bid accepted successfully.",
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Accept bid error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Approval ──────────────────────────────────────────────────


@router.patch("/jobs/{job_id}/approve", response_model=ApproveJobResponse)
async def approve_job_completion(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Approve job completion."""
    try:
        job = await CustomerService.approve_job_completion(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return ApproveJobResponse(
            message="Job marked as completed.",
            data={"job": job},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Approve job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Media ──────────────────────────────────────────────────────


@router.get("/jobs/{job_id}/media", response_model=MediaListResponse)
async def get_job_media(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get media files for a job."""
    try:
        media = await CustomerService.get_job_media(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return MediaListResponse(
            message="Media fetched successfully.",
            data={"media": media},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get job media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jobs/{job_id}/media", response_model=MediaListResponse)
async def upload_job_media(
    job_id: str,
    files: list[UploadFile] = File(...),
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Upload media files for a job."""
    try:
        media = await CustomerService.upload_job_media(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
            files=files,
        )
        return MediaListResponse(
            message="Media uploaded successfully.",
            data={"media": media},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload job media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/jobs/{job_id}/media/{media_id}")
async def delete_job_media(
    job_id: str,
    media_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Delete a media file from a job."""
    try:
        await CustomerService.delete_job_media(
            db=db,
            job_id=job_id,
            media_id=media_id,
            customer_id=current_user["id"],
        )
        return {"message": "Media deleted successfully."}
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Delete job media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Editing ──────────────────────────────────────────────────


@router.get("/jobs/{job_id}/edit")
async def get_job_for_edit(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get job details for editing."""
    try:
        job = await CustomerService.get_job_for_edit(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return {
            "message": "Job fetched successfully.",
            "data": {"job": job},
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get job for edit error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/jobs/{job_id}")
async def update_job(
    job_id: str,
    request: UpdateJobRequest,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing job."""
    try:
        job = await CustomerService.update_job(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
            title=request.title,
            description=request.description,
            address=request.address,
            category_id=request.category_id,
        )
        return {
            "message": "Job updated successfully.",
            "data": {"job": job},
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Update job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Reviews ──────────────────────────────────────────────────────


@router.post("/jobs/{job_id}/review", response_model=SubmitReviewResponse, status_code=201)
async def submit_review(
    job_id: str,
    request: SubmitReviewRequest,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Submit a review for a completed job."""
    try:
        review = await CustomerService.submit_review(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
            rating=request.rating,
            comment=request.comment,
        )
        return SubmitReviewResponse(
            message="Review submitted successfully.",
            data={"review": review},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Submit review error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Review Media ─────────────────────────────────────────────────


@router.get("/jobs/{job_id}/review/media")
async def get_review_media(
    job_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get media for a review."""
    try:
        media = await CustomerService.get_review_media(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
        )
        return {
            "message": "Review media fetched successfully.",
            "data": {"media": media},
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get review media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jobs/{job_id}/review/media")
async def upload_review_media(
    job_id: str,
    files: list[UploadFile] = File(...),
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Upload media for a review."""
    try:
        media = await CustomerService.upload_review_media(
            db=db,
            job_id=job_id,
            customer_id=current_user["id"],
            files=files,
        )
        return {
            "message": "Review media uploaded successfully.",
            "data": {"media": media},
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload review media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Provider Profile ─────────────────────────────────────────────


@router.get("/providers/{provider_id}")
async def get_provider_profile(
    provider_id: str,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get provider profile."""
    try:
        profile = await CustomerService.get_provider_profile(
            db=db,
            provider_id=provider_id,
        )
        return {
            "message": "Provider profile fetched successfully.",
            "data": profile,
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Get provider profile error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Customer Settings ────────────────────────────────────────────


@router.get("/settings", response_model=ProfileResponse)
async def get_customer_settings(
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get customer profile settings."""
    try:
        profile = await CustomerService.get_customer_settings(
            db=db,
            customer_id=current_user["id"],
        )
        return ProfileResponse(
            id=profile["id"],
            name=profile["name"],
            email=profile["email"],
            phone=profile["phone"],
            member_since=profile["member_since"],
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Get customer settings error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/settings/profile", response_model=ProfileUpdateResponse)
async def update_customer_profile(
    request: UpdateProfileRequest,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Update customer profile."""
    try:
        await CustomerService.update_customer_profile(
            db=db,
            customer_id=current_user["id"],
            name=request.name,
            phone=request.phone,
        )
        return ProfileUpdateResponse(message="Profile updated successfully.")
    except Exception as e:
        logger.error(f"Update profile error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/settings/password", response_model=PasswordUpdateResponse)
async def update_customer_password(
    request: UpdatePasswordRequest,
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Update customer password with 2FA support."""
    try:
        await CustomerService.update_customer_password(
            db=db,
            customer_id=current_user["id"],
            current_password=request.current_password,
            new_password=request.new_password,
            two_factor_code=request.two_factor_code,
        )
        return PasswordUpdateResponse(message="Password updated successfully.")
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Update password error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/settings", response_model=DeleteAccountResponse)
async def delete_customer_account(
    current_user: dict = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Delete customer account."""
    try:
        await CustomerService.delete_customer_account(
            db=db,
            customer_id=current_user["id"],
        )
        return DeleteAccountResponse(message="Account deleted successfully.")
    except Exception as e:
        logger.error(f"Delete account error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
