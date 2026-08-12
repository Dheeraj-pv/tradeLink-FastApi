import logging
from typing import Any

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.crypto import decrypt
from ..core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..core.security import hash_password, verify_password, verify_totp_code
from ..repositories.provider_repository import ProviderRepository

logger = logging.getLogger(__name__)


class ProviderService:
    # ── Dashboard ──────────────────────────────────────────────────────

    @staticmethod
    async def get_dashboard(
        db: AsyncSession,
        provider_id: str,
        page: int = 1,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Get provider dashboard with stats and recent jobs."""
        result = await ProviderRepository.get_dashboard_data(
            db=db,
            provider_id=provider_id,
            page=page,
            limit=limit,
        )
        return result

    # ── Assigned Jobs ──────────────────────────────────────────────────

    @staticmethod
    async def get_assigned_jobs(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get all assigned jobs for a provider."""
        jobs = await ProviderRepository.get_assigned_jobs(
            db=db,
            provider_id=provider_id,
        )

        total_earnings = sum(job.get("agreed_amount", 0) or 0 for job in jobs)

        return {
            "jobs": jobs,
            "summary": {
                "active_count": len(jobs),
                "total_earnings": total_earnings,
            },
        }

    @staticmethod
    async def get_assigned_job(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get a specific assigned job."""
        job = await ProviderRepository.get_assigned_job(
            db=db,
            job_id=job_id,
            provider_id=provider_id,
        )
        if not job:
            raise NotFoundError("Assigned job not found")
        return job

    @staticmethod
    async def start_job(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> dict[str, Any]:
        """Start an assigned job."""
        job = await ProviderRepository.get_assigned_job_for_update(
            db=db,
            job_id=job_id,
            provider_id=provider_id,
        )
        if not job:
            raise NotFoundError("Job not found")

        if job["status"] != "ASSIGNED":
            raise ValidationError("Job cannot be started in its current state")

        return await ProviderRepository.start_job(db=db, job_id=job_id)

    @staticmethod
    async def request_job_completion(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> dict[str, Any]:
        """Request job completion approval from customer."""
        job = await ProviderRepository.get_assigned_job_for_update(
            db=db,
            job_id=job_id,
            provider_id=provider_id,
        )
        if not job:
            raise NotFoundError("Job not found")

        if job["status"] != "IN_PROGRESS":
            raise ValidationError("Job must be in progress to request completion")

        return await ProviderRepository.request_job_completion(
            db=db,
            job_id=job_id,
            customer_id=job["customer_id"],
            provider_name=job.get("provider_name", "Provider"),
            job_title=job.get("title", "Job"),
        )

    # ── Bids ──────────────────────────────────────────────────────────

    @staticmethod
    async def get_provider_bids(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider's bid history."""
        return await ProviderRepository.get_provider_bids(db=db, provider_id=provider_id)

    @staticmethod
    async def submit_bid(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
        amount: float,
        message: str,
    ) -> dict[str, Any]:
        """Submit a bid on a job."""
        # Check if job exists and is open
        job = await ProviderRepository.get_job_for_bid(db=db, job_id=job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["status"] != "OPEN":
            raise ValidationError("Job is not open for bidding")

        # Check for existing bid
        existing = await ProviderRepository.get_existing_bid(
            db=db,
            provider_id=provider_id,
            job_id=job_id,
        )
        if existing:
            raise ConflictError("You have already submitted a bid for this job")

        return await ProviderRepository.create_bid(
            db=db,
            job_id=job_id,
            provider_id=provider_id,
            amount=amount,
            message=message,
            customer_id=job["customer_id"],
            provider_name=job.get("provider_name", "Provider"),
        )

    # ── Job Details ──────────────────────────────────────────────────

    @staticmethod
    async def get_provider_job(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any]:
        """Get job details for a provider."""
        job = await ProviderRepository.get_job_details(db=db, job_id=job_id)
        if not job:
            raise NotFoundError("Job not found")
        return job

    # ── Job Media ──────────────────────────────────────────────────

    @staticmethod
    async def get_provider_job_media(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> list[dict[str, Any]]:
        """Get media for a job."""
        # Verify job exists and is assigned to provider
        job = await ProviderRepository.get_assigned_job_for_update(
            db=db,
            job_id=job_id,
            provider_id=provider_id,
        )
        if not job:
            raise NotFoundError("Job not found or not assigned to you")

        return await ProviderRepository.get_job_media(db=db, job_id=job_id)

    # ── Reviews ──────────────────────────────────────────────────

    @staticmethod
    async def get_provider_reviews(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider's reviews."""
        return await ProviderRepository.get_provider_reviews(db=db, provider_id=provider_id)

    # ── Certifications ──────────────────────────────────────────────

    @staticmethod
    async def upload_certification(
        db: AsyncSession,
        provider_id: str,
        title: str,
        file: UploadFile,
    ) -> dict[str, Any]:
        """Upload a certification."""
        # Validate file
        allowed_types = ["image/jpeg", "image/png", "image/webp", "image/gif"]
        max_size = 5 * 1024 * 1024  # 5MB

        if file.content_type not in allowed_types:
            raise ValidationError(f"Unsupported file type: {file.content_type}")

        if file.size > max_size:
            raise ValidationError("File size exceeds 5MB limit")

        # In production, upload to S3/MinIO here
        # For now, we'll store the file info
        return await ProviderRepository.create_certification(
            db=db,
            provider_id=provider_id,
            title=title,
            file_name=file.filename,
            content_type=file.content_type,
            file_size=file.size,
        )

    @staticmethod
    async def delete_certification(
        db: AsyncSession,
        certification_id: str,
        provider_id: str,
    ) -> None:
        """Delete a certification."""
        cert = await ProviderRepository.get_certification(
            db=db,
            certification_id=certification_id,
            provider_id=provider_id,
        )
        if not cert:
            raise NotFoundError("Certification not found")

        await ProviderRepository.delete_certification(db=db, certification_id=certification_id)

    # ── Settings ────────────────────────────────────────────────────

    @staticmethod
    async def get_provider_settings(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider settings."""
        return await ProviderRepository.get_provider_settings(db=db, provider_id=provider_id)

    @staticmethod
    async def update_provider_profile(
        db: AsyncSession,
        provider_id: str,
        name: str,
        phone: str | None,
        category_ids: list[int],
    ) -> None:
        """Update provider profile."""
        await ProviderRepository.update_provider_profile(
            db=db,
            provider_id=provider_id,
            name=name,
            phone=phone,
            category_ids=category_ids,
        )

    @staticmethod
    async def change_password(
        db: AsyncSession,
        provider_id: str,
        current_password: str,
        new_password: str,
        two_factor_code: str | None = None,
    ) -> None:
        """Change provider password with 2FA support."""
        user = await ProviderRepository.get_user_password_details(db=db, user_id=provider_id)
        if not user:
            raise NotFoundError("User not found")

        # Verify current password
        if not verify_password(current_password, user["password"]):
            raise AuthenticationError("Current password is incorrect")

        # Check 2FA if enabled
        if user["two_factor_enabled"]:
            if not two_factor_code:
                raise ValidationError("2FA code required")

            if user["two_factor_secret"]:
                secret = decrypt(user["two_factor_secret"])
                if not verify_totp_code(secret, two_factor_code):
                    raise AuthenticationError("Invalid 2FA code")

        # Hash and update password
        hashed_password = hash_password(new_password)
        await ProviderRepository.update_password(
            db=db,
            provider_id=provider_id,
            hashed_password=hashed_password,
        )

    @staticmethod
    async def delete_account(
        db: AsyncSession,
        provider_id: str,
    ) -> None:
        """Delete provider account."""
        await ProviderRepository.delete_account(db=db, provider_id=provider_id)
