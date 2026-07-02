import io
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.dependencies import get_current_user, get_db, require_role
from app.db.models.series import Series
from app.db.models.dataset import CTFile
from app.db.models.user import User
from app.schemas.study import SeriesUpdate, SeriesDetailOut, SeriesOut, CTFileOut
from app.services.file_service import save_uploaded_ct_file
from app.utils.npz import is_valid_npz

router = APIRouter()


async def _get_series_or_404(series_id: int, db: AsyncSession) -> Series:
    result = await db.execute(select(Series).where(Series.id == series_id))
    series = result.scalar_one_or_none()
    if series is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")
    return series


@router.get("/{series_id}", response_model=SeriesDetailOut)
async def get_series(
    series_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> SeriesDetailOut:
    result = await db.execute(
        select(Series)
        .options(selectinload(Series.ct_files))
        .where(Series.id == series_id)
    )
    series = result.scalar_one_or_none()
    if series is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Series not found")
    return SeriesDetailOut(
        **SeriesOut.model_validate(series).model_dump(),
        ct_files=[CTFileOut.model_validate(f) for f in series.ct_files],
    )


@router.patch("/{series_id}", response_model=SeriesOut)
async def update_series(
    series_id: int,
    body: SeriesUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> SeriesOut:
    series = await _get_series_or_404(series_id, db)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(series, k, v)
    await db.commit()
    await db.refresh(series)
    return SeriesOut.model_validate(series)


@router.delete("/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_series(
    series_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    series = await _get_series_or_404(series_id, db)
    await db.delete(series)
    await db.commit()


@router.get("/{series_id}/files", response_model=list[CTFileOut])
async def list_ct_files(
    series_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[CTFileOut]:
    await _get_series_or_404(series_id, db)
    result = await db.execute(select(CTFile).where(CTFile.series_id == series_id))
    return [CTFileOut.model_validate(f) for f in result.scalars().all()]


@router.post("/{series_id}/files", response_model=CTFileOut, status_code=status.HTTP_201_CREATED)
async def upload_ct_file(
    series_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> CTFileOut:
    await _get_series_or_404(series_id, db)

    data = await file.read()
    if not is_valid_npz(data):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File is not a valid NPZ archive",
        )

    filepath = save_uploaded_ct_file(file.filename or "upload.npz", data)
    ct = CTFile(
        series_id=series_id,
        original_filename=file.filename or "upload.npz",
        filepath=filepath,
        file_size_bytes=len(data),
    )
    db.add(ct)
    await db.commit()
    await db.refresh(ct)
    return CTFileOut.model_validate(ct)


@router.delete("/{series_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ct_file(
    series_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    result = await db.execute(
        select(CTFile).where(CTFile.id == file_id, CTFile.series_id == series_id)
    )
    ct = result.scalar_one_or_none()
    if ct is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CT file not found")
    Path(ct.filepath).unlink(missing_ok=True)
    await db.delete(ct)
    await db.commit()
