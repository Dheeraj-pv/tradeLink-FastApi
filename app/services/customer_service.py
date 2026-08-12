import logging
from typing import Any

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.crypto import decrypt
from ..core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..core.security import hash_password, verify_password, verify_totp_code
from ..repositories.customer_repository import CustomerRepository

logger = logging.getLogger(__name__)


class CustomerService:
    # ── Job Management ──────────────────────────────────────────────

    @staticmethod
    async def get_customer_jobs(
        db: AsyncSession,
        customer_id: str,
        page: int = 1,
        limit: int = 5,
        status: str | None = None,
    ) -> dict[str, Any]:
        """Get customer's jobs with pagination."""
        skip = (page - 1) * limit

        jobs, stats, total = await CustomerRepository.get_customer_jobs(
            db=db,
            customer_id=customer_id,
            status=status,
            skip=skip,
            limit=limit,
        )

        total_pages = (total + limit - 1) // limit if total > 0 else 1

        return {
            "jobs": jobs,
            "stats": stats,
            "pagination": {
                "page": page,
                "limit": limit,
                "total_items": total,
                "total_pages": total_pages,
            },
        }

    @staticmethod
    async def create_job(
        db: AsyncSession,
        customer_id: str,
        title: str,
        description: str,
        address: str,
        category_id: int,
    ) -> dict[str, Any]:
        """Create a new job."""
        job = await CustomerRepository.create_job(
            db=db,
            customer_id=customer_id,
            title=title,
            description=description,
            address=address,
            category_id=category_id,
        )
        return {
            "id": job["id"],
            "title": job["title"],
            "description": job["description"],
            "address": job["address"],
            "status": job["status"],
            "category_id": job["category_id"],
            "customer_id": job["customer_id"],
            "assigned_provider_id": job.get("assigned_provider_id"),
            "created_at": job["created_at"],
            "updated_at": job["updated_at"],
        }

    @staticmethod
    async def get_job_detail(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any]:
        """Get detailed job information."""
        job = await CustomerRepository.get_job_detail(
            db=db,
            job_id=job_id,
            customer_id=customer_id,
        )
        if not job:
            raise NotFoundError("Job not found")
        return job

    @staticmethod
    async def cancel_job(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any]:
        """Cancel an open job."""
        job = await CustomerRepository.cancel_job(
            db=db,
            job_id=job_id,
            customer_id=customer_id,
        )
        if not job:
            raise NotFoundError("Job not found")
        return {"id": job["id"], "status": job["status"]}

    # ── Job Bids ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_bids(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> list[dict[str, Any]]:
        """Get all bids for a job."""
        # Verify ownership
        job = await CustomerRepository.get_job_owner(db, job_id)
        if not job or job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        return await CustomerRepository.get_job_bids(db=db, job_id=job_id)

    @staticmethod
    async def accept_bid(
        db: AsyncSession,
        job_id: str,
        bid_id: str,
        customer_id: str,
    ) -> None:
        """Accept a bid and assign the job."""
        # Get job with bids
        job = await CustomerRepository.get_job_with_bids(db, job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        if job["status"] != "OPEN":
            raise ValidationError("Job is not open for bidding")

        # Find the bid
        bid = None
        for b in job["bids"]:
            if b["id"] == bid_id:
                bid = b
                break

        if not bid:
            raise NotFoundError("Bid not found")

        provider_id = bid["provider_id"]

        # Accept bid and assign job
        await CustomerRepository.accept_bid_transaction(
            db=db,
            job_id=job_id,
            bid_id=bid_id,
            provider_id=provider_id,
        )

        # Note: Notification would be sent here via a service
        logger.info(f"Bid {bid_id} accepted for job {job_id} by provider {provider_id}")

    # ── Job Approval ─────────────────────────────────────────────

    @staticmethod
    async def approve_job_completion(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any]:
        """Approve job completion."""
        job = await CustomerRepository.get_job_status(db, job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        if job["status"] != "IN_PROGRESS":
            raise ValidationError("Job is not in progress")

        return await CustomerRepository.mark_job_completed(db, job_id)

    # ── Job Media ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_media(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> list[dict[str, Any]]:
        """Get media files for a job."""
        # Verify ownership
        job = await CustomerRepository.get_job_owner(db, job_id)
        if not job or job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        media = await CustomerRepository.get_job_media(db, job_id)
        return [{"id": m["id"], "url": m["url"], "media_type": m["media_type"]} for m in media]

    @staticmethod
    async def upload_job_media(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        files: list[UploadFile],
    ) -> list[dict[str, Any]]:
        """Upload media files for a job."""
        # Verify ownership
        job = await CustomerRepository.get_job_owner(db, job_id)
        if not job or job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        # Validate files
        allowed_types = [
            "image/jpeg",
            "image/png",
            "image/webp",
            "image/gif",
            "video/mp4",
            "video/webm",
        ]
        max_size = 10 * 1024 * 1024  # 10MB

        for file in files:
            if file.content_type not in allowed_types:
                raise ValidationError(f"Unsupported file type: {file.content_type}")
            if file.size > max_size:
                raise ValidationError(f"File too large: {file.filename}")

        uploaded = []
        for file in files:
            # In production, upload to S3/MinIO here
            # For now, we'll just store the file info
            media = await CustomerRepository.create_job_media(
                db=db,
                job_id=job_id,
                file_name=file.filename,
                content_type=file.content_type,
                file_size=file.size,
            )
            uploaded.append(media)

        return uploaded

    @staticmethod
    async def delete_job_media(
        db: AsyncSession,
        job_id: str,
        media_id: str,
        customer_id: str,
    ) -> None:
        """Delete a media file from a job."""
        # Verify ownership
        job = await CustomerRepository.get_job_owner(db, job_id)
        if not job or job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        # Verify media exists and belongs to job
        media = await CustomerRepository.get_job_media_by_id(db, media_id)
        if not media or media["job_id"] != job_id:
            raise NotFoundError("Media not found")

        # Delete from database (and storage in production)
        await CustomerRepository.delete_job_media(db, media_id)

    # ── Job Editing ──────────────────────────────────────────────

    @staticmethod
    async def get_job_for_edit(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any]:
        """Get job details for editing."""
        job = await CustomerRepository.get_job_for_edit(db, job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        return job

    @staticmethod
    async def update_job(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        title: str,
        description: str,
        address: str,
        category_id: int,
    ) -> dict[str, Any]:
        """Update an existing job."""
        job = await CustomerRepository.get_job_owner(db, job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        return await CustomerRepository.update_job(
            db=db,
            job_id=job_id,
            title=title,
            description=description,
            address=address,
            category_id=category_id,
        )

    # ── Reviews ──────────────────────────────────────────────────

    @staticmethod
    async def submit_review(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        rating: int,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """Submit a review for a completed job."""
        # Get job details
        job = await CustomerRepository.get_job_for_review(db, job_id)
        if not job:
            raise NotFoundError("Job not found")

        if job["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        if job["status"] != "COMPLETED":
            raise ValidationError("Job is not completed")

        # Check if review already exists
        existing = await CustomerRepository.get_review_by_job(db, job_id)
        if existing:
            raise ConflictError("Review already submitted")

        # Create review
        review = await CustomerRepository.create_review(
            db=db,
            job_id=job_id,
            customer_id=customer_id,
            provider_id=job["assigned_provider_id"],
            rating=rating,
            comment=comment,
        )

        # Update provider rating
        stats = await CustomerRepository.get_provider_rating_stats(db, job["assigned_provider_id"])
        avg_rating = stats["_avg"]["rating"] if stats["_avg"]["rating"] else 0
        review_count = stats["_count"]["rating"]

        await CustomerRepository.update_provider_rating(
            db=db,
            provider_id=job["assigned_provider_id"],
            avg_rating=avg_rating,
            review_count=review_count,
        )

        return review

    # ── Review Media ─────────────────────────────────────────────

    @staticmethod
    async def get_review_media(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> list[dict[str, Any]]:
        """Get media for a review."""
        # Get review
        review = await CustomerRepository.get_review_by_job(db, job_id)
        if not review:
            raise NotFoundError("Review not found")

        if review["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        return await CustomerRepository.get_review_media(db, review["id"])

    @staticmethod
    async def upload_review_media(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        files: list[UploadFile],
    ) -> list[dict[str, Any]]:
        """Upload media for a review."""
        # Get review
        review = await CustomerRepository.get_review_by_job(db, job_id)
        if not review:
            raise NotFoundError("Review not found")

        if review["customer_id"] != customer_id:
            raise AuthorizationError("Access denied")

        # Validate files
        allowed_types = ["image/jpeg", "image/png", "image/webp", "image/gif"]
        max_size = 10 * 1024 * 1024

        uploaded = []
        for file in files:
            if file.content_type not in allowed_types:
                raise ValidationError(f"Unsupported file type: {file.content_type}")
            if file.size > max_size:
                raise ValidationError(f"File too large: {file.filename}")

            media = await CustomerRepository.create_review_media(
                db=db,
                review_id=review["id"],
                file_name=file.filename,
                content_type=file.content_type,
                file_size=file.size,
            )
            uploaded.append(media)

        return uploaded

    # ── Provider Profile ─────────────────────────────────────────

    @staticmethod
    async def get_provider_profile(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider profile."""
        provider = await CustomerRepository.get_provider_profile(db, provider_id)
        if not provider:
            raise NotFoundError("Provider not found")

        return provider

    # ── Customer Settings ────────────────────────────────────────

    @staticmethod
    async def get_customer_settings(
        db: AsyncSession,
        customer_id: str,
    ) -> dict[str, Any]:
        """Get customer profile settings."""
        profile = await CustomerRepository.get_customer_profile(db, customer_id)
        if not profile:
            raise NotFoundError("Customer not found")

        return {
            "id": profile["id"],
            "name": profile["name"],
            "email": profile["email"],
            "phone": profile["phone"] or "",
            "member_since": profile["created_at"].strftime("%b %Y"),
        }

    @staticmethod
    async def update_customer_profile(
        db: AsyncSession,
        customer_id: str,
        name: str,
        phone: str | None = None,
    ) -> None:
        """Update customer profile."""
        await CustomerRepository.update_customer_profile(
            db=db,
            customer_id=customer_id,
            name=name,
            phone=phone,
        )

    @staticmethod
    async def update_customer_password(
        db: AsyncSession,
        customer_id: str,
        current_password: str,
        new_password: str,
        two_factor_code: str | None = None,
    ) -> None:
        """Update customer password with 2FA support."""
        # Get user password details
        user = await CustomerRepository.get_user_password_details(db, customer_id)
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
                # Verify TOTP code
                secret = decrypt(user["two_factor_secret"])
                if not verify_totp_code(secret, two_factor_code):
                    raise AuthenticationError("Invalid 2FA code")
            else:
                # Check backup codes here if implemented
                pass

        # Hash and update password
        hashed_password = hash_password(new_password)
        await CustomerRepository.update_password(
            db=db,
            customer_id=customer_id,
            hashed_password=hashed_password,
        )

    @staticmethod
    async def delete_customer_account(
        db: AsyncSession,
        customer_id: str,
    ) -> None:
        """Delete customer account."""
        await CustomerRepository.delete_account(db, customer_id)
