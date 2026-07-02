from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user, get_db, require_role
from app.db.models.annotation import Annotation
from app.db.models.dataset import CTFile
from app.db.models.job import Job, JobCTFile
from app.db.models.user import User
from app.schemas.job import (
    CTFileRef,
    AnnotationRef,
    JobAssign,
    JobConfigUpdate,
    JobCreate,
    JobDetailOut,
    JobOut,
    JobStatusUpdate,
)
from app.services import job_service

router = APIRouter()


@router.get("/", response_model=list[JobOut])
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[JobOut]:
    query = select(Job).order_by(Job.created_at.desc())
    if current_user.role == "annotator":
        query = query.where(Job.assignee_id == current_user.id)
    result = await db.execute(query)
    return [JobOut.model_validate(j) for j in result.scalars().all()]


@router.post("/", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(
    body: JobCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("admin", "project_manager")),
) -> JobOut:
    if not body.ct_file_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one CT file must be specified",
        )
    # Validate all ct_file_ids exist
    for ct_id in body.ct_file_ids:
        res = await db.execute(select(CTFile).where(CTFile.id == ct_id))
        if res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"CTFile {ct_id} not found",
            )
    job = await job_service.create_job(db, body, current_user)
    return JobOut.model_validate(job)


@router.get("/{job_id}", response_model=JobDetailOut)
async def get_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobDetailOut:
    result = await db.execute(
        select(Job)
        .options(selectinload(Job.job_ct_files_assoc).selectinload(JobCTFile.ct_file))
        .where(Job.id == job_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    if current_user.role == "annotator" and job.assignee_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    ann_result = await db.execute(
        select(Annotation).where(Annotation.job_id == job_id)
    )
    annotation_rows = ann_result.scalars().all()

    ct_files = [CTFileRef.model_validate(jcf.ct_file) for jcf in job.job_ct_files_assoc]

    return JobDetailOut(
        id=job.id,
        name=job.name,
        description=job.description,
        status=job.status,
        layer_preset=job.layer_preset,
        annotation_form=job.annotation_form,
        ct_files=ct_files,
        assignee_id=job.assignee_id,
        created_by_id=job.created_by_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        annotations=[AnnotationRef.model_validate(a) for a in annotation_rows],
    )


@router.patch("/{job_id}/config", response_model=JobDetailOut)
async def update_job_config(
    job_id: int,
    body: JobConfigUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> JobDetailOut:
    result = await db.execute(
        select(Job)
        .options(selectinload(Job.job_ct_files_assoc).selectinload(JobCTFile.ct_file))
        .where(Job.id == job_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    if body.layer_preset is not None:
        job.layer_preset = body.layer_preset
    if body.annotation_form is not None:
        job.annotation_form = body.annotation_form

    await db.commit()
    await db.refresh(job)

    ann_result = await db.execute(select(Annotation).where(Annotation.job_id == job_id))
    annotation_rows = ann_result.scalars().all()
    ct_files = [CTFileRef.model_validate(jcf.ct_file) for jcf in job.job_ct_files_assoc]

    return JobDetailOut(
        id=job.id,
        name=job.name,
        description=job.description,
        status=job.status,
        layer_preset=job.layer_preset,
        annotation_form=job.annotation_form,
        ct_files=ct_files,
        assignee_id=job.assignee_id,
        created_by_id=job.created_by_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        annotations=[AnnotationRef.model_validate(a) for a in annotation_rows],
    )


@router.post("/{job_id}/assign", response_model=JobOut)
async def assign_job(
    job_id: int,
    body: JobAssign,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> JobOut:
    job = await job_service.assign_job(db, job_id, body.assignee_id)
    return JobOut.model_validate(job)


@router.patch("/{job_id}/status", response_model=JobOut)
async def update_job_status(
    job_id: int,
    body: JobStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobOut:
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    reviewer_roles = {"reviewer", "admin", "project_manager"}
    annotator_roles = {"annotator", "admin"}

    new_status = body.status
    if new_status in ("approved", "returned") and current_user.role not in reviewer_roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reviewer role required")
    if new_status in ("completed", "under_review", "in_progress") and current_user.role not in annotator_roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Annotator/Admin role required")

    job = await job_service.transition_status(db, job_id, new_status)
    return JobOut.model_validate(job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    await db.delete(job)
    await db.commit()
