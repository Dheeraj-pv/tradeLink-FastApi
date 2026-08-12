import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..core.dependencies import get_current_provider
from ..core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..schemas.provider import (
    AssignedJobResponse,
    AssignedJobsResponse,
    BidHistoryResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    CompleteJobResponse,
    DashboardResponse,
    DeleteAccountResponse,
    DeleteCertificationResponse,
    ProviderJobResponse,
    ProviderReviewsResponse,
    ProviderSettingsResponse,
    StartJobResponse,
    SubmitBidRequest,
    SubmitBidResponse,
    UpdateProfileRequest,
    UpdateProfileResponse,
    UploadCertificationResponse,
)
from ..services.provider_service import ProviderService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/provider", tags=["Provider"])

# ── Dashboard ──────────────────────────────────────────────────────


@router.get("/dashboard", response_model=DashboardResponse)
async def get_provider_dashboard(
    page: int = 1,
    limit: int = 5,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get provider dashboard with stats and recent jobs."""
    try:
        result = await ProviderService.get_dashboard(
            db=db,
            provider_id=current_user["id"],
            page=page,
            limit=limit,
        )
        return DashboardResponse(
            provider=result["provider"],
            stats=result["stats"],
            recent_jobs=result["recent_jobs"],
            pagination=result["pagination"],
        )
    except Exception as e:
        logger.error(f"Get provider dashboard error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Assigned Jobs ──────────────────────────────────────────────────


@router.get("/assigned-jobs", response_model=AssignedJobsResponse)
async def get_assigned_jobs(
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get all assigned jobs for the provider."""
    try:
        result = await ProviderService.get_assigned_jobs(
            db=db,
            provider_id=current_user["id"],
        )
        return AssignedJobsResponse(
            jobs=result["jobs"],
            summary=result["summary"],
        )
    except Exception as e:
        logger.error(f"Get assigned jobs error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/assigned-jobs/{job_id}", response_model=AssignedJobResponse)
async def get_assigned_job(
    job_id: str,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific assigned job by ID."""
    try:
        job = await ProviderService.get_assigned_job(
            db=db,
            job_id=job_id,
            provider_id=current_user["id"],
        )
        return AssignedJobResponse(**job)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get assigned job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/assigned-jobs", response_model=StartJobResponse)
async def update_assigned_job(
    job_id: str,
    action: str,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Start a job or request completion."""
    try:
        if action == "start":
            job = await ProviderService.start_job(
                db=db,
                job_id=job_id,
                provider_id=current_user["id"],
            )
            return StartJobResponse(
                message="Job started successfully.",
                data={"job": job},
            )
        elif action == "complete":
            job = await ProviderService.request_job_completion(
                db=db,
                job_id=job_id,
                provider_id=current_user["id"],
            )
            return CompleteJobResponse(
                message="Completion request sent successfully.",
                data={"job": job},
            )
        else:
            raise ValidationError("Invalid action. Use 'start' or 'complete'.")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Update assigned job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Bids ──────────────────────────────────────────────────────


@router.get("/bids", response_model=BidHistoryResponse)
async def get_provider_bids(
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get provider's bid history."""
    try:
        result = await ProviderService.get_provider_bids(
            db=db,
            provider_id=current_user["id"],
        )
        return BidHistoryResponse(
            bids=result["bids"],
            summary=result["summary"],
        )
    except Exception as e:
        logger.error(f"Get provider bids error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jobs/{job_id}/bid", response_model=SubmitBidResponse, status_code=201)
async def submit_bid(
    job_id: str,
    request: SubmitBidRequest,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Submit a bid on a job."""
    try:
        bid = await ProviderService.submit_bid(
            db=db,
            job_id=job_id,
            provider_id=current_user["id"],
            amount=request.amount,
            message=request.message,
        )
        return SubmitBidResponse(
            message="Bid submitted successfully.",
            data={"bid": bid},
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Submit bid error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Details ──────────────────────────────────────────────────


@router.get("/jobs/{job_id}", response_model=ProviderJobResponse)
async def get_provider_job(
    job_id: str,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get job details for a provider."""
    try:
        job = await ProviderService.get_provider_job(
            db=db,
            job_id=job_id,
        )
        return ProviderJobResponse(**job)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Get provider job error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Job Media ──────────────────────────────────────────────────


@router.get("/jobs/{job_id}/media")
async def get_provider_job_media(
    job_id: str,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get media for a job."""
    try:
        media = await ProviderService.get_provider_job_media(
            db=db,
            job_id=job_id,
            provider_id=current_user["id"],
        )
        return {
            "message": "Job media loaded successfully.",
            "data": {"media": media},
        }
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Get provider job media error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Reviews ──────────────────────────────────────────────────────


@router.get("/reviews", response_model=ProviderReviewsResponse)
async def get_provider_reviews(
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get provider's reviews."""
    try:
        result = await ProviderService.get_provider_reviews(
            db=db,
            provider_id=current_user["id"],
        )
        return ProviderReviewsResponse(
            reviews=result["reviews"],
            summary=result["summary"],
        )
    except Exception as e:
        logger.error(f"Get provider reviews error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Certifications ──────────────────────────────────────────────


@router.post("/certifications", response_model=UploadCertificationResponse, status_code=201)
async def upload_certification(
    title: str = Form(...),
    image: UploadFile = File(...),
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Upload a provider certification."""
    try:
        certification = await ProviderService.upload_certification(
            db=db,
            provider_id=current_user["id"],
            title=title,
            file=image,
        )
        return UploadCertificationResponse(
            message="Certification uploaded successfully.",
            data={"certification": certification},
        )
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload certification error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/certifications", response_model=DeleteCertificationResponse)
async def delete_certification(
    certification_id: str,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Delete a provider certification."""
    try:
        await ProviderService.delete_certification(
            db=db,
            certification_id=certification_id,
            provider_id=current_user["id"],
        )
        return DeleteCertificationResponse(
            message="Certification deleted successfully.",
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AuthorizationError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Delete certification error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


# ── Settings ────────────────────────────────────────────────────


@router.get("/settings", response_model=ProviderSettingsResponse)
async def get_provider_settings(
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Get provider settings and profile."""
    try:
        result = await ProviderService.get_provider_settings(
            db=db,
            provider_id=current_user["id"],
        )
        return ProviderSettingsResponse(
            profile=result["profile"],
            certifications=result["certifications"],
            categories=result["categories"],
        )
    except Exception as e:
        logger.error(f"Get provider settings error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/settings/profile", response_model=UpdateProfileResponse)
async def update_provider_profile(
    request: UpdateProfileRequest,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Update provider profile and categories."""
    try:
        await ProviderService.update_provider_profile(
            db=db,
            provider_id=current_user["id"],
            name=request.name,
            phone=request.phone,
            category_ids=request.category_ids,
        )
        return UpdateProfileResponse(
            message="Provider profile updated successfully.",
        )
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Update provider profile error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/settings/password", response_model=ChangePasswordResponse)
async def change_provider_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Change provider password with 2FA support."""
    try:
        await ProviderService.change_password(
            db=db,
            provider_id=current_user["id"],
            current_password=request.current_password,
            new_password=request.new_password,
            two_factor_code=request.two_factor_code,
        )
        return ChangePasswordResponse(
            message="Password changed successfully.",
        )
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Change provider password error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/settings", response_model=DeleteAccountResponse)
async def delete_provider_account(
    current_user: dict = Depends(get_current_provider),
    db: AsyncSession = Depends(get_db),
):
    """Delete provider account permanently."""
    try:
        await ProviderService.delete_account(
            db=db,
            provider_id=current_user["id"],
        )
        return DeleteAccountResponse(
            message="Provider account deleted successfully.",
        )
    except Exception as e:
        logger.error(f"Delete provider account error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
