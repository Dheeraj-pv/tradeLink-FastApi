import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.category import Category
from ..models.job import Bid, BidStatus, Job, JobMedia, JobStatus
from ..models.review import Review, ReviewMedia
from ..models.user import ProviderCertification, ProviderDetails, User


class CustomerRepository:
    # ── Job Management ──────────────────────────────────────────────

    @staticmethod
    async def get_customer_jobs(
        db: AsyncSession,
        customer_id: str,
        status: str | None = None,
        skip: int = 0,
        limit: int = 5,
    ) -> tuple[list[dict[str, Any]], dict[str, int], int]:
        """Get customer's jobs with pagination and stats."""
        # Base query
        stmt = select(Job).where(Job.customer_id == customer_id)
        if status:
            stmt = stmt.where(Job.status == status)

        # Count total
        count_stmt = select(func.count()).select_from(Job).where(Job.customer_id == customer_id)
        if status:
            count_stmt = count_stmt.where(Job.status == status)
        total_result = await db.execute(count_stmt)
        total = total_result.scalar() or 0

        # Get jobs
        stmt = stmt.order_by(desc(Job.created_at)).offset(skip).limit(limit)
        result = await db.execute(stmt)
        jobs = result.scalars().all()

        # Get stats
        stats = await CustomerRepository.get_job_stats(db, customer_id)

        job_list = []
        for job in jobs:
            # Get bid count
            bid_count_stmt = select(func.count()).select_from(Bid).where(Bid.job_id == job.id)
            bid_count_result = await db.execute(bid_count_stmt)
            bid_count = bid_count_result.scalar() or 0

            job_list.append(
                {
                    "id": job.id,
                    "title": job.title,
                    "status": job.status,
                    "address": job.address,
                    "created_at": job.created_at,
                    "bid_count": bid_count,
                }
            )

        return job_list, stats, total

    @staticmethod
    async def get_job_stats(
        db: AsyncSession,
        customer_id: str,
    ) -> dict[str, int]:
        """Get job statistics for a customer."""
        stats = {
            "open_jobs": 0,
            "assigned_jobs": 0,
            "completed_jobs": 0,
            "total_jobs": 0,
            "in_progress_jobs": 0,
        }

        for status in JobStatus:
            count_stmt = (
                select(func.count())
                .select_from(Job)
                .where(and_(Job.customer_id == customer_id, Job.status == status))
            )
            result = await db.execute(count_stmt)
            count = result.scalar() or 0

            if status == JobStatus.OPEN:
                stats["open_jobs"] = count
            elif status == JobStatus.ASSIGNED:
                stats["assigned_jobs"] = count
            elif status == JobStatus.COMPLETED:
                stats["completed_jobs"] = count
            elif status == JobStatus.IN_PROGRESS:
                stats["in_progress_jobs"] = count
            stats["total_jobs"] += count

        return stats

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
        job_id = str(uuid.uuid4())
        job = Job(
            id=job_id,
            customer_id=customer_id,
            title=title,
            description=description,
            address=address,
            category_id=category_id,
            status=JobStatus.OPEN,
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)

        return {
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "address": job.address,
            "status": job.status,
            "category_id": job.category_id,
            "customer_id": job.customer_id,
            "assigned_provider_id": job.assigned_provider_id,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        }

    @staticmethod
    async def get_job_detail(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:
        """Get detailed job information."""
        stmt = (
            select(
                Job.id,
                Job.title,
                Job.description,
                Job.address,
                Job.status,
                Job.created_at,
                Category.name.label("category"),
            )
            .join(Category, Job.category_id == Category.id)
            .where(
                and_(
                    Job.id == job_id,
                    Job.customer_id == customer_id,
                )
            )
        )
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None

        # Get bid count
        bid_count_stmt = select(func.count()).select_from(Bid).where(Bid.job_id == job_id)
        bid_count_result = await db.execute(bid_count_stmt)
        bid_count = bid_count_result.scalar() or 0

        return {
            "id": row.id,
            "title": row.title,
            "description": row.description,
            "address": row.address,
            "status": row.status,
            "category": row.category,
            "bid_count": bid_count,
            "created_at": row.created_at.strftime("%Y-%m-%d"),
        }

    @staticmethod
    async def get_job_owner(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job owner information."""
        stmt = select(Job.customer_id, Job.status).where(Job.id == job_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {"customer_id": row.customer_id, "status": row.status}

    @staticmethod
    async def cancel_job(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:
        """Cancel an open job."""
        stmt = select(Job).where(
            and_(
                Job.id == job_id,
                Job.customer_id == customer_id,
                Job.status == JobStatus.OPEN,
            )
        )
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        job.status = JobStatus.CANCELLED
        await db.commit()
        await db.refresh(job)

        return {"id": job.id, "status": job.status}

    @staticmethod
    async def get_job_status(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job status."""
        stmt = select(Job.customer_id, Job.status, Job.assigned_provider_id).where(Job.id == job_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "customer_id": row.customer_id,
            "status": row.status,
            "assigned_provider_id": row.assigned_provider_id,
        }

    @staticmethod
    async def mark_job_completed(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any]:
        """Mark a job as completed."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one()
        job.status = JobStatus.COMPLETED
        await db.commit()
        await db.refresh(job)
        return {"id": job.id, "status": job.status}

    # ── Job Bids ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_bids(
        db: AsyncSession,
        job_id: str,
    ) -> list[dict[str, Any]]:
        """Get all bids for a job."""
        stmt = (
            select(
                Bid.id,
                Bid.amount,
                Bid.message,
                Bid.status,
                User.id.label("provider_id"),
                User.name.label("provider_name"),
                ProviderDetails.avg_rating,
                ProviderDetails.review_count,
            )
            .join(User, Bid.provider_id == User.id)
            .outerjoin(ProviderDetails, User.id == ProviderDetails.user_id)
            .where(Bid.job_id == job_id)
            .order_by(Bid.amount)
        )

        result = await db.execute(stmt)
        rows = result.all()

        return [
            {
                "id": row.id,
                "amount": float(row.amount),
                "message": row.message,
                "status": row.status,
                "provider": {
                    "id": row.provider_id,
                    "name": row.provider_name,
                    "avg_rating": float(row.avg_rating) if row.avg_rating else 0,
                    "review_count": row.review_count or 0,
                },
            }
            for row in rows
        ]

    @staticmethod
    async def get_job_with_bids(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job with all bids."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        bids_stmt = select(Bid).where(Bid.job_id == job_id)
        bids_result = await db.execute(bids_stmt)
        bids = bids_result.scalars().all()

        return {
            "id": job.id,
            "customer_id": job.customer_id,
            "status": job.status,
            "bids": [{"id": b.id, "provider_id": b.provider_id} for b in bids],
        }

    @staticmethod
    async def accept_bid_transaction(
        db: AsyncSession,
        job_id: str,
        bid_id: str,
        provider_id: str,
    ) -> None:
        """Accept a bid and assign the job in a transaction."""
        # Accept the bid
        stmt = select(Bid).where(Bid.id == bid_id)
        result = await db.execute(stmt)
        bid = result.scalar_one()
        bid.status = BidStatus.ACCEPTED

        # Reject other bids
        reject_stmt = select(Bid).where(
            and_(
                Bid.job_id == job_id,
                Bid.id != bid_id,
            )
        )
        reject_result = await db.execute(reject_stmt)
        for b in reject_result.scalars().all():
            b.status = BidStatus.REJECTED

        # Assign the job
        job_stmt = select(Job).where(Job.id == job_id)
        job_result = await db.execute(job_stmt)
        job = job_result.scalar_one()
        job.status = JobStatus.ASSIGNED
        job.assigned_provider_id = provider_id

        await db.commit()

    # ── Job Media ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_media(
        db: AsyncSession,
        job_id: str,
    ) -> list[dict[str, Any]]:
        """Get media files for a job."""
        stmt = select(JobMedia).where(JobMedia.job_id == job_id).order_by(JobMedia.created_at)
        result = await db.execute(stmt)
        media = result.scalars().all()

        return [
            {
                "id": m.id,
                "url": f"/media/jobs/{m.file_path}",  # In production, use actual URL
                "media_type": m.media_type,
            }
            for m in media
        ]

    @staticmethod
    async def create_job_media(
        db: AsyncSession,
        job_id: str,
        file_name: str,
        content_type: str,
        file_size: int,
    ) -> dict[str, Any]:
        """Create a job media record."""
        media_id = str(uuid.uuid4())
        file_path = f"jobs/{job_id}/{media_id}_{file_name}"
        media_type = "VIDEO" if content_type.startswith("video/") else "IMAGE"

        media = JobMedia(
            id=media_id,
            job_id=job_id,
            file_path=file_path,
            media_type=media_type,
        )
        db.add(media)
        await db.commit()
        await db.refresh(media)

        return {
            "id": media.id,
            "url": f"/media/{media.file_path}",
            "media_type": media.media_type,
        }

    @staticmethod
    async def get_job_media_by_id(
        db: AsyncSession,
        media_id: str,
    ) -> dict[str, Any] | None:
        """Get a media record by ID."""
        stmt = select(JobMedia).where(JobMedia.id == media_id)
        result = await db.execute(stmt)
        media = result.scalar_one_or_none()
        if not media:
            return None
        return {"id": media.id, "job_id": media.job_id, "file_path": media.file_path}

    @staticmethod
    async def delete_job_media(
        db: AsyncSession,
        media_id: str,
    ) -> None:
        """Delete a media record."""
        stmt = select(JobMedia).where(JobMedia.id == media_id)
        result = await db.execute(stmt)
        media = result.scalar_one()
        await db.delete(media)
        await db.commit()

    # ── Job Editing ──────────────────────────────────────────────

    @staticmethod
    async def get_job_for_edit(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job for editing."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        # Get media
        media_stmt = select(JobMedia).where(JobMedia.job_id == job_id)
        media_result = await db.execute(media_stmt)
        media = media_result.scalars().all()

        return {
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "address": job.address,
            "category_id": job.category_id,
            "customer_id": job.customer_id,
            "status": job.status,
            "media": [
                {
                    "id": m.id,
                    "url": f"/media/{m.file_path}",
                    "type": "image" if m.media_type == "IMAGE" else "video",
                }
                for m in media
            ],
        }

    @staticmethod
    async def update_job(
        db: AsyncSession,
        job_id: str,
        title: str,
        description: str,
        address: str,
        category_id: int,
    ) -> dict[str, Any]:
        """Update a job."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one()
        job.title = title
        job.description = description
        job.address = address
        job.category_id = category_id
        job.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(job)

        return {
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "address": job.address,
            "category_id": job.category_id,
            "status": job.status,
        }

    # ── Reviews ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_for_review(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job details for review."""
        stmt = select(
            Job.customer_id,
            Job.status,
            Job.assigned_provider_id,
        ).where(Job.id == job_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "customer_id": row.customer_id,
            "status": row.status,
            "assigned_provider_id": row.assigned_provider_id,
        }

    @staticmethod
    async def get_review_by_job(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get review by job ID."""
        stmt = select(Review).where(Review.job_id == job_id)
        result = await db.execute(stmt)
        review = result.scalar_one_or_none()
        if not review:
            return None
        return {
            "id": review.id,
            "customer_id": review.customer_id,
            "provider_id": review.provider_id,
            "rating": review.rating,
            "comment": review.comment,
        }

    @staticmethod
    async def create_review(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        provider_id: str,
        rating: int,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """Create a review."""
        review_id = str(uuid.uuid4())
        review = Review(
            id=review_id,
            job_id=job_id,
            customer_id=customer_id,
            provider_id=provider_id,
            rating=rating,
            comment=comment,
        )
        db.add(review)
        await db.commit()
        await db.refresh(review)

        return {
            "id": review.id,
            "rating": review.rating,
            "comment": review.comment,
            "customer_id": review.customer_id,
            "provider_id": review.provider_id,
            "job_id": review.job_id,
            "created_at": review.created_at,
            "updated_at": review.updated_at,
        }

    @staticmethod
    async def get_provider_rating_stats(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider rating stats."""
        result = await db.execute(
            select(
                func.avg(Review.rating).label("avg_rating"),
                func.count(Review.id).label("review_count"),
            ).where(Review.provider_id == provider_id)
        )
        row = result.first()
        return {
            "_avg": {"rating": row.avg_rating or 0},
            "_count": {"rating": row.review_count or 0},
        }

    @staticmethod
    async def update_provider_rating(
        db: AsyncSession,
        provider_id: str,
        avg_rating: float,
        review_count: int,
    ) -> None:
        """Update provider rating."""
        stmt = select(ProviderDetails).where(ProviderDetails.user_id == provider_id)
        result = await db.execute(stmt)
        details = result.scalar_one_or_none()
        if details:
            details.avg_rating = avg_rating
            details.review_count = review_count
            await db.commit()

    # ── Review Media ─────────────────────────────────────────────

    @staticmethod
    async def get_review_media(
        db: AsyncSession,
        review_id: str,
    ) -> list[dict[str, Any]]:
        """Get review media."""
        stmt = select(ReviewMedia).where(ReviewMedia.review_id == review_id)
        result = await db.execute(stmt)
        media = result.scalars().all()
        return [
            {
                "id": m.id,
                "url": f"/media/reviews/{m.file_path}",
                "media_type": m.media_type,
            }
            for m in media
        ]

    @staticmethod
    async def create_review_media(
        db: AsyncSession,
        review_id: str,
        file_name: str,
        content_type: str,
        file_size: int,
    ) -> dict[str, Any]:
        """Create review media."""
        media_id = str(uuid.uuid4())
        file_path = f"reviews/{review_id}/{media_id}_{file_name}"
        media_type = "VIDEO" if content_type.startswith("video/") else "IMAGE"

        media = ReviewMedia(
            id=media_id,
            review_id=review_id,
            file_path=file_path,
            media_type=media_type,
        )
        db.add(media)
        await db.commit()
        await db.refresh(media)

        return {
            "id": media.id,
            "url": f"/media/{media.file_path}",
            "media_type": media.media_type,
        }

    # ── Provider Profile ─────────────────────────────────────────

    @staticmethod
    async def get_provider_profile(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any] | None:
        """Get provider profile."""
        # Get provider user
        user_stmt = select(User).where(
            and_(
                User.id == provider_id,
                User.user_role == "PROVIDER",
            )
        )
        result = await db.execute(user_stmt)
        user = result.scalar_one_or_none()
        if not user:
            return None

        # Get provider details
        details_stmt = select(ProviderDetails).where(ProviderDetails.user_id == provider_id)
        result = await db.execute(details_stmt)
        details = result.scalar_one_or_none()

        # Get rating stats
        stats = await CustomerRepository.get_provider_rating_stats(db, provider_id)

        # Get certifications
        cert_stmt = select(ProviderCertification).where(
            ProviderCertification.user_id == provider_id
        )
        cert_result = await db.execute(cert_stmt)
        certifications = cert_result.scalars().all()

        return {
            "provider": {
                "id": user.id,
                "name": user.name,
                "phone": user.phone,
                "rating": stats["_avg"]["rating"] or 0,
                "review_count": stats["_count"]["rating"] or 0,
                "profile_image": details.profile_image if details else None,
                "certifications": [
                    {
                        "id": c.id,
                        "title": c.title,
                        "url": f"/media/{c.file_path}",
                    }
                    for c in certifications
                ],
            },
            "reviews": [],  # Would fetch reviews here
        }

    # ── Customer Settings ────────────────────────────────────────

    @staticmethod
    async def get_customer_profile(
        db: AsyncSession,
        customer_id: str,
    ) -> dict[str, Any] | None:
        """Get customer profile."""
        stmt = select(
            User.id,
            User.name,
            User.email,
            User.phone,
            User.created_at,
        ).where(User.id == customer_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "id": row.id,
            "name": row.name,
            "email": row.email,
            "phone": row.phone,
            "created_at": row.created_at,
        }

    @staticmethod
    async def update_customer_profile(
        db: AsyncSession,
        customer_id: str,
        name: str,
        phone: str | None = None,
    ) -> None:
        """Update customer profile."""
        stmt = select(User).where(User.id == customer_id)
        result = await db.execute(stmt)
        user = result.scalar_one()
        user.name = name
        user.phone = phone
        user.updated_at = datetime.utcnow()
        await db.commit()

    @staticmethod
    async def get_user_password_details(
        db: AsyncSession,
        user_id: str,
    ) -> dict[str, Any] | None:
        """Get user password and 2FA details."""
        stmt = select(
            User.password,
            User.two_factor_enabled,
            User.two_factor_secret,
        ).where(User.id == user_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "password": row.password,
            "two_factor_enabled": row.two_factor_enabled,
            "two_factor_secret": row.two_factor_secret,
        }

    @staticmethod
    async def update_password(
        db: AsyncSession,
        customer_id: str,
        hashed_password: str,
    ) -> None:
        """Update user password."""
        stmt = select(User).where(User.id == customer_id)
        result = await db.execute(stmt)
        user = result.scalar_one()
        user.password = hashed_password
        user.password_version += 1
        user.updated_at = datetime.utcnow()
        await db.commit()

    @staticmethod
    async def delete_account(
        db: AsyncSession,
        customer_id: str,
    ) -> None:
        """Delete customer account."""
        stmt = select(User).where(User.id == customer_id)
        result = await db.execute(stmt)
        user = result.scalar_one()
        await db.delete(user)
        await db.commit()
