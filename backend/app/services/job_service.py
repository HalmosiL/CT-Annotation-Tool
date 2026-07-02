from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.annotation import Annotation
from app.db.models.job import Job, JobCTFile
from app.db.models.user import User
from app.schemas.job import JobCreate

VALID_TRANSITIONS: dict[str, list[str]] = {
    "open": ["assigned"],
    "assigned": ["in_progress"],
    "in_progress": ["completed"],
    "completed": ["under_review"],
    "under_review": ["approved", "returned"],
    "returned": ["in_progress"],
    "approved": [],
}


async def create_job(db: AsyncSession, data: JobCreate, creator: User) -> Job:
    job = Job(
        name=data.name,
        description=data.description,
        status="open",
        created_by_id=creator.id,
    )
    db.add(job)
    await db.flush()  # get job.id before inserting associations
    for ct_file_id in data.ct_file_ids:
        db.add(JobCTFile(job_id=job.id, ct_file_id=ct_file_id))
    await db.commit()
    await db.refresh(job)
    return job


async def assign_job(db: AsyncSession, job_id: int, assignee_id: int) -> Job:
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    user_result = await db.execute(select(User).where(User.id == assignee_id))
    if user_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignee not found")

    job.assignee_id = assignee_id
    if job.status == "open":
        job.status = "assigned"

    await db.commit()
    await db.refresh(job)
    return job


async def transition_status(db: AsyncSession, job_id: int, new_status: str) -> Job:
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    allowed = VALID_TRANSITIONS.get(job.status, [])
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition from '{job.status}' to '{new_status}'. Allowed: {allowed}",
        )

    job.status = new_status
    await db.commit()
    await db.refresh(job)
    return job
