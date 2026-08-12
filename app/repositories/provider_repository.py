import logging
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..models.category import Category
from ..models.job import Bid, BidStatus, Job, JobMedia, JobStatus
from ..models.review import Review, ReviewMedia
from ..models.user import ProviderCategory, ProviderCertification, ProviderDetails, User

# Configure logging
logging.basicConfig(
    level=logging.INFO if settings.APP_ENV == "production" else logging.DEBUG,
    format="[%(asctime)s] %(levelname)s - %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


class ProviderRepository:
    # ── Dashboard ──────────────────────────────────────────────────────

    @staticmethod
    async def get_dashboard_data(
        db: AsyncSession,
        provider_id: str,
        page: int = 1,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Get provider dashboard data."""
        skip = (page - 1) * limit

        # Get provider categories
        cat_stmt = select(ProviderCategory.category_id).where(
            ProviderCategory.user_id == provider_id
        )
        cat_result = await db.execute(cat_stmt)
        category_ids = [row[0] for row in cat_result.all()]

        # Get counts
        available_stmt = (
            select(func.count())
            .select_from(Job)
            .where(
                and_(
                    Job.status == JobStatus.OPEN,
                    Job.category_id.in_(category_ids) if category_ids else False,
                )
            )
        )
        available_result = await db.execute(available_stmt)
        available_jobs = available_result.scalar() or 0

        pending_stmt = (
            select(func.count())
            .select_from(Bid)
            .where(
                and_(
                    Bid.provider_id == provider_id,
                    Bid.status == BidStatus.PENDING,
                )
            )
        )
        pending_result = await db.execute(pending_stmt)
        pending_bids = pending_result.scalar() or 0

        assigned_stmt = (
            select(func.count())
            .select_from(Job)
            .where(
                and_(
                    Job.assigned_provider_id == provider_id,
                    Job.status == JobStatus.ASSIGNED,
                )
            )
        )
        assigned_result = await db.execute(assigned_stmt)
        assigned_jobs = assigned_result.scalar() or 0

        # Get provider details
        details_stmt = select(ProviderDetails).where(ProviderDetails.user_id == provider_id)
        details_result = await db.execute(details_stmt)
        provider_details = details_result.scalar_one_or_none()

        # Get recent jobs
        recent_stmt = (
            select(Job)
            .where(
                and_(
                    Job.status == JobStatus.OPEN,
                    Job.category_id.in_(category_ids) if category_ids else False,
                )
            )
            .order_by(desc(Job.created_at))
            .offset(skip)
            .limit(limit)
        )
        recent_result = await db.execute(recent_stmt)
        recent_jobs = recent_result.scalars().all()

        # Get total count for pagination
        total_stmt = (
            select(func.count())
            .select_from(Job)
            .where(
                and_(
                    Job.status == JobStatus.OPEN,
                    Job.category_id.in_(category_ids) if category_ids else False,
                )
            )
        )
        total_result = await db.execute(total_stmt)
        total_items = total_result.scalar() or 0

        # Get provider user
        user_stmt = select(User).where(User.id == provider_id)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()

        # Format recent jobs
        recent_jobs_list = []
        for job in recent_jobs:
            customer_stmt = select(User.name).where(User.id == job.customer_id)
            customer_result = await db.execute(customer_stmt)
            customer_name = customer_result.scalar_one_or_none() or "Unknown"

            category_stmt = select(Category.name).where(Category.id == job.category_id)
            category_result = await db.execute(category_stmt)
            category_name = category_result.scalar_one_or_none() or "Unknown"

            recent_jobs_list.append(
                {
                    "id": job.id,
                    "title": job.title,
                    "address": job.address,
                    "status": job.status,
                    "category": category_name,
                    "customer_name": customer_name,
                }
            )

        total_pages = (total_items + limit - 1) // limit if total_items > 0 else 1

        return {
            "provider": {
                "name": user.name,
                "avg_rating": provider_details.avg_rating if provider_details else 0,
                "review_count": provider_details.review_count if provider_details else 0,
            },
            "stats": {
                "available_jobs": available_jobs,
                "pending_bids": pending_bids,
                "assigned_jobs": assigned_jobs,
                "avg_rating": provider_details.avg_rating if provider_details else 0,
            },
            "recent_jobs": recent_jobs_list,
            "pagination": {
                "page": page,
                "limit": limit,
                "total_items": total_items,
                "total_pages": total_pages,
            },
        }

    # ── Assigned Jobs ──────────────────────────────────────────────────

    @staticmethod
    async def get_assigned_jobs(
        db: AsyncSession,
        provider_id: str,
    ) -> list[dict[str, Any]]:
        """Get all assigned jobs for a provider."""
        stmt = (
            select(Job)
            .where(
                and_(
                    Job.assigned_provider_id == provider_id,
                    Job.status.in_(["ASSIGNED", "IN_PROGRESS", "AWAITING_APPROVAL", "COMPLETED"]),
                )
            )
            .order_by(desc(Job.updated_at))
        )
        result = await db.execute(stmt)
        jobs = result.scalars().all()

        job_list = []
        for job in jobs:
            customer_stmt = select(User.name).where(User.id == job.customer_id)
            customer_result = await db.execute(customer_stmt)
            customer_name = customer_result.scalar_one_or_none() or "Unknown"

            category_stmt = select(Category.name).where(Category.id == job.category_id)
            category_result = await db.execute(category_stmt)
            category_name = category_result.scalar_one_or_none() or "Unknown"

            # Get agreed amount from accepted bid
            bid_stmt = (
                select(Bid.amount)
                .where(
                    and_(
                        Bid.job_id == job.id,
                        Bid.provider_id == provider_id,
                        Bid.status == BidStatus.ACCEPTED,
                    )
                )
                .limit(1)
            )
            bid_result = await db.execute(bid_stmt)
            agreed_amount = bid_result.scalar_one_or_none()

            job_list.append(
                {
                    "id": job.id,
                    "title": job.title,
                    "description": job.description,
                    "address": job.address,
                    "status": job.status,
                    "category": category_name,
                    "customer_name": customer_name,
                    "agreed_amount": float(agreed_amount) if agreed_amount else None,
                }
            )

        return job_list

    @staticmethod
    async def get_assigned_job(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> dict[str, Any] | None:
        """Get a specific assigned job."""
        stmt = select(Job).where(
            and_(
                Job.id == job_id,
                Job.assigned_provider_id == provider_id,
            )
        )
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        customer_stmt = select(User.name).where(User.id == job.customer_id)
        customer_result = await db.execute(customer_stmt)
        customer_name = customer_result.scalar_one_or_none() or "Unknown"

        category_stmt = select(Category.name).where(Category.id == job.category_id)
        category_result = await db.execute(category_stmt)
        category_name = category_result.scalar_one_or_none() or "Unknown"

        bid_stmt = (
            select(Bid.amount)
            .where(
                and_(
                    Bid.job_id == job.id,
                    Bid.provider_id == provider_id,
                    Bid.status == BidStatus.ACCEPTED,
                )
            )
            .limit(1)
        )
        bid_result = await db.execute(bid_stmt)
        agreed_amount = bid_result.scalar_one_or_none()

        return {
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "address": job.address,
            "status": job.status,
            "category": category_name,
            "customer_id": job.customer_id,
            "customer_name": customer_name,
            "created_at": job.created_at.strftime("%Y-%m-%d"),
            "agreed_amount": float(agreed_amount) if agreed_amount else None,
        }

    @staticmethod
    async def get_assigned_job_for_update(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
    ) -> dict[str, Any] | None:
        """Get assigned job for update operations."""
        stmt = select(Job).where(
            and_(
                Job.id == job_id,
                Job.assigned_provider_id == provider_id,
            )
        )
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        return {
            "status": job.status,
            "customer_id": job.customer_id,
            "provider_name": job.assigned_provider.name if job.assigned_provider else "Provider",
            "title": job.title,
        }

    @staticmethod
    async def start_job(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any]:
        """Start a job."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one()
        job.status = JobStatus.IN_PROGRESS
        job.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(job)
        return {"id": job.id, "status": job.status}

    @staticmethod
    async def request_job_completion(
        db: AsyncSession,
        job_id: str,
        customer_id: str,
        provider_name: str,
        job_title: str,
    ) -> dict[str, Any]:
        """Request job completion approval."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one()
        job.status = JobStatus.AWAITING_APPROVAL
        job.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(job)

        # In production, send notification here
        logger.info(f"Completion request sent for job {job_id} to customer {customer_id}")

        return {"id": job.id, "status": job.status}

    # ── Bids ──────────────────────────────────────────────────────────

    @staticmethod
    async def get_provider_bids(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider's bid history."""
        stmt = (
            select(Bid)
            .where(
                and_(
                    Bid.provider_id == provider_id,
                    # Only include jobs that are not completed or cancelled
                    Bid.job.has(Job.status.not_in(["COMPLETED", "CANCELLED"])),
                )
            )
            .order_by(desc(Bid.created_at))
        )
        result = await db.execute(stmt)
        bids = result.scalars().all()

        bid_list = []
        pending = []
        accepted = []
        rejected = []

        for bid in bids:
            job = bid.job
            bid_list.append(
                {
                    "id": bid.id,
                    "amount": float(bid.amount),
                    "status": bid.status,
                    "created_at": bid.created_at.strftime("%Y-%m-%d"),
                    "job": {
                        "id": job.id,
                        "title": job.title,
                        "address": job.address,
                        "status": job.status,
                    },
                }
            )

            if bid.status == BidStatus.PENDING:
                pending.append(bid)
            elif bid.status == BidStatus.ACCEPTED:
                accepted.append(bid)
            elif bid.status == BidStatus.REJECTED:
                rejected.append(bid)

        total = len(bids)
        win_rate = round((len(accepted) / total) * 100) if total > 0 else 0
        confirmed_earnings = sum(float(b.amount) for b in accepted)
        pending_earnings = sum(float(b.amount) for b in pending)

        return {
            "bids": bid_list,
            "summary": {
                "total": total,
                "pending_count": len(pending),
                "accepted_count": len(accepted),
                "rejected_count": len(rejected),
                "win_rate": win_rate,
                "confirmed_earnings": confirmed_earnings,
                "pending_earnings": pending_earnings,
            },
        }

    @staticmethod
    async def get_job_for_bid(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job for bid submission."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        return {
            "status": job.status,
            "customer_id": job.customer_id,
            "provider_name": job.customer.name if job.customer else "Customer",
        }

    @staticmethod
    async def get_existing_bid(
        db: AsyncSession,
        provider_id: str,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Check if provider already submitted a bid."""
        stmt = select(Bid).where(
            and_(
                Bid.provider_id == provider_id,
                Bid.job_id == job_id,
            )
        )
        result = await db.execute(stmt)
        bid = result.scalar_one_or_none()
        if not bid:
            return None
        return {"id": bid.id}

    @staticmethod
    async def create_bid(
        db: AsyncSession,
        job_id: str,
        provider_id: str,
        amount: float,
        message: str,
        customer_id: str,
        provider_name: str,
    ) -> dict[str, Any]:
        """Create a bid."""
        bid_id = str(uuid.uuid4())
        bid = Bid(
            id=bid_id,
            job_id=job_id,
            provider_id=provider_id,
            amount=amount,
            message=message,
            status=BidStatus.PENDING,
        )
        db.add(bid)
        await db.commit()
        await db.refresh(bid)

        # In production, send notification here
        logger.info(f"Bid {bid_id} submitted for job {job_id} by provider {provider_id}")

        return {
            "id": bid.id,
            "amount": float(bid.amount),
            "status": bid.status,
            "created_at": bid.created_at,
            "updated_at": bid.updated_at,
            "job_id": bid.job_id,
            "provider_id": bid.provider_id,
            "message": bid.message,
        }

    # ── Job Details ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_details(
        db: AsyncSession,
        job_id: str,
    ) -> dict[str, Any] | None:
        """Get job details for provider."""
        stmt = select(Job).where(Job.id == job_id)
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            return None

        category_stmt = select(Category.name).where(Category.id == job.category_id)
        category_result = await db.execute(category_stmt)
        category_name = category_result.scalar_one_or_none() or "Unknown"

        bid_count_stmt = select(func.count()).select_from(Bid).where(Bid.job_id == job_id)
        bid_count_result = await db.execute(bid_count_stmt)
        bid_count = bid_count_result.scalar() or 0

        return {
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "address": job.address,
            "status": job.status,
            "category": category_name,
            "bid_count": bid_count,
            "created_at": job.created_at.strftime("%Y-%m-%d"),
        }

    # ── Job Media ──────────────────────────────────────────────────

    @staticmethod
    async def get_job_media(
        db: AsyncSession,
        job_id: str,
    ) -> list[dict[str, Any]]:
        """Get job media."""
        stmt = select(JobMedia).where(JobMedia.job_id == job_id).order_by(JobMedia.created_at)
        result = await db.execute(stmt)
        media = result.scalars().all()

        return [
            {
                "id": m.id,
                "media_type": m.media_type,
                "url": f"/media/jobs/{m.file_path}",  # In production, use actual URL
            }
            for m in media
        ]

    # ── Reviews ──────────────────────────────────────────────────

    @staticmethod
    async def get_provider_reviews(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider's reviews."""
        stmt = (
            select(Review)
            .where(Review.provider_id == provider_id)
            .order_by(desc(Review.created_at))
        )
        result = await db.execute(stmt)
        reviews = result.scalars().all()

        breakdown = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        review_list = []

        for review in reviews:
            breakdown[review.rating] = breakdown.get(review.rating, 0) + 1

            customer_stmt = select(User.name).where(User.id == review.customer_id)
            customer_result = await db.execute(customer_stmt)
            customer_name = customer_result.scalar_one_or_none() or "Anonymous"

            # Get review media
            media_stmt = select(ReviewMedia).where(ReviewMedia.review_id == review.id)
            media_result = await db.execute(media_stmt)
            media = media_result.scalars().all()

            review_list.append(
                {
                    "id": review.id,
                    "rating": review.rating,
                    "comment": review.comment,
                    "customer_name": customer_name,
                    "created_at": review.created_at.strftime("%Y-%m-%d"),
                    "media": [
                        {
                            "id": m.id,
                            "media_type": m.media_type,
                            "url": f"/media/reviews/{m.file_path}",
                        }
                        for m in media
                    ],
                }
            )

        total = len(reviews)
        avg_rating = round(sum(r.rating for r in reviews) / total, 1) if total > 0 else 0

        return {
            "reviews": review_list,
            "summary": {
                "total": total,
                "avg_rating": avg_rating,
                "breakdown": breakdown,
            },
        }

    # ── Certifications ──────────────────────────────────────────────

    @staticmethod
    async def create_certification(
        db: AsyncSession,
        provider_id: str,
        title: str,
        file_name: str,
        content_type: str,
        file_size: int,
    ) -> dict[str, Any]:
        """Create a certification."""
        cert_id = str(uuid.uuid4())
        file_path = f"certifications/{provider_id}/{cert_id}_{file_name}"

        cert = ProviderCertification(
            id=cert_id,
            user_id=provider_id,
            title=title,
            file_path=file_path,
        )
        db.add(cert)
        await db.commit()
        await db.refresh(cert)

        return {
            "id": cert.id,
            "title": cert.title,
            "file_path": cert.file_path,
        }

    @staticmethod
    async def get_certification(
        db: AsyncSession,
        certification_id: str,
        provider_id: str,
    ) -> dict[str, Any] | None:
        """Get a certification."""
        stmt = select(ProviderCertification).where(
            and_(
                ProviderCertification.id == certification_id,
                ProviderCertification.user_id == provider_id,
            )
        )
        result = await db.execute(stmt)
        cert = result.scalar_one_or_none()
        if not cert:
            return None
        return {"id": cert.id}

    @staticmethod
    async def delete_certification(
        db: AsyncSession,
        certification_id: str,
    ) -> None:
        """Delete a certification."""
        stmt = select(ProviderCertification).where(ProviderCertification.id == certification_id)
        result = await db.execute(stmt)
        cert = result.scalar_one()
        await db.delete(cert)
        await db.commit()

    # ── Settings ────────────────────────────────────────────────────

    @staticmethod
    async def get_provider_settings(
        db: AsyncSession,
        provider_id: str,
    ) -> dict[str, Any]:
        """Get provider settings."""
        # Get user
        user_stmt = select(User).where(User.id == provider_id)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()

        # Get provider details
        details_stmt = select(ProviderDetails).where(ProviderDetails.user_id == provider_id)
        details_result = await db.execute(details_stmt)
        details = details_result.scalar_one_or_none()

        # Get certifications
        cert_stmt = (
            select(ProviderCertification)
            .where(ProviderCertification.user_id == provider_id)
            .order_by(ProviderCertification.created_at)
        )
        cert_result = await db.execute(cert_stmt)
        certifications = cert_result.scalars().all()

        # Get all categories
        cat_stmt = select(Category).order_by(Category.name)
        cat_result = await db.execute(cat_stmt)
        categories = cat_result.scalars().all()

        # Get provider categories
        pc_stmt = select(ProviderCategory.category_id).where(
            ProviderCategory.user_id == provider_id
        )
        pc_result = await db.execute(pc_stmt)
        provider_category_ids = [row[0] for row in pc_result.all()]

        return {
            "profile": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone or "",
                "profile_image": details.profile_image if details else None,
                "member_since": user.created_at.strftime("%b %Y"),
                "avg_rating": details.avg_rating if details else 0,
                "review_count": details.review_count if details else 0,
                "category_ids": provider_category_ids,
            },
            "certifications": [
                {
                    "id": c.id,
                    "title": c.title,
                    "file_path": c.file_path,
                    "url": f"/media/{c.file_path}",
                }
                for c in certifications
            ],
            "categories": [
                {
                    "id": c.id,
                    "name": c.name,
                }
                for c in categories
            ],
        }

    @staticmethod
    async def update_provider_profile(
        db: AsyncSession,
        provider_id: str,
        name: str,
        phone: str | None,
        category_ids: list[int],
    ) -> None:
        """Update provider profile."""
        # Update user
        user_stmt = select(User).where(User.id == provider_id)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()
        user.name = name
        user.phone = phone
        user.updated_at = datetime.utcnow()

        # Update categories
        await db.execute(
            ProviderCategory.__table__.delete().where(ProviderCategory.user_id == provider_id)
        )

        for cat_id in category_ids:
            pc = ProviderCategory(
                id=str(uuid.uuid4()),
                user_id=provider_id,
                category_id=cat_id,
            )
            db.add(pc)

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
        provider_id: str,
        hashed_password: str,
    ) -> None:
        """Update user password."""
        user_stmt = select(User).where(User.id == provider_id)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()
        user.password = hashed_password
        user.password_version += 1
        user.updated_at = datetime.utcnow()
        await db.commit()

    @staticmethod
    async def delete_account(
        db: AsyncSession,
        provider_id: str,
    ) -> None:
        """Delete provider account."""
        user_stmt = select(User).where(User.id == provider_id)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()
        await db.delete(user)
        await db.commit()
