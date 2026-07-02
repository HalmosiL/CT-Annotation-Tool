from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user, get_db, require_role
from app.db.models.study import Study
from app.db.models.series import Series
from app.db.models.user import User
from app.schemas.study import StudyCreate, StudyUpdate, StudyOut, StudyDetailOut, SeriesOut, SeriesCreate

router = APIRouter()


@router.get("/", response_model=list[StudyOut])
async def list_studies(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[StudyOut]:
    result = await db.execute(select(Study).order_by(Study.created_at.desc()))
    return [StudyOut.model_validate(s) for s in result.scalars().all()]


@router.post("/", response_model=StudyOut, status_code=status.HTTP_201_CREATED)
async def create_study(
    body: StudyCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> StudyOut:
    study = Study(**body.model_dump())
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return StudyOut.model_validate(study)


@router.get("/{study_id}", response_model=StudyDetailOut)
async def get_study(
    study_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> StudyDetailOut:
    result = await db.execute(
        select(Study)
        .options(selectinload(Study.series))
        .where(Study.id == study_id)
    )
    study = result.scalar_one_or_none()
    if study is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study not found")
    return StudyDetailOut(
        **StudyOut.model_validate(study).model_dump(),
        series=[SeriesOut.model_validate(s) for s in study.series],
    )


@router.patch("/{study_id}", response_model=StudyOut)
async def update_study(
    study_id: int,
    body: StudyUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> StudyOut:
    result = await db.execute(select(Study).where(Study.id == study_id))
    study = result.scalar_one_or_none()
    if study is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(study, k, v)
    await db.commit()
    await db.refresh(study)
    return StudyOut.model_validate(study)


@router.delete("/{study_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_study(
    study_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    result = await db.execute(select(Study).where(Study.id == study_id))
    study = result.scalar_one_or_none()
    if study is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study not found")
    await db.delete(study)
    await db.commit()


@router.post("/{study_id}/series", response_model=SeriesOut, status_code=status.HTTP_201_CREATED)
async def create_series(
    study_id: int,
    body: SeriesCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> SeriesOut:
    result = await db.execute(select(Study).where(Study.id == study_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study not found")
    series = Series(study_id=study_id, **body.model_dump())
    db.add(series)
    await db.commit()
    await db.refresh(series)
    return SeriesOut.model_validate(series)
