import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user, get_db, require_role
from app.db.models.dataset import CTFile, Dataset
from app.db.models.user import User
from app.schemas.dataset import CTFileOut, DatasetCreate, DatasetDetailOut, DatasetOut, DatasetUpdate
from app.services.file_service import save_uploaded_ct_file
from app.utils.npz import is_valid_npz

router = APIRouter()


@router.get("/", response_model=list[DatasetOut])
async def list_datasets(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[DatasetOut]:
    result = await db.execute(select(Dataset))
    datasets = result.scalars().all()
    return [DatasetOut.model_validate(d) for d in datasets]


@router.post("/", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def create_dataset(
    body: DatasetCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> DatasetOut:
    dataset = Dataset(name=body.name, description=body.description)
    db.add(dataset)
    await db.commit()
    await db.refresh(dataset)
    return DatasetOut.model_validate(dataset)


@router.get("/{dataset_id}", response_model=DatasetDetailOut)
async def get_dataset(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DatasetDetailOut:
    result = await db.execute(
        select(Dataset).options(selectinload(Dataset.files)).where(Dataset.id == dataset_id)
    )
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return DatasetDetailOut.model_validate(dataset)


@router.patch("/{dataset_id}", response_model=DatasetOut)
async def update_dataset(
    dataset_id: int,
    body: DatasetUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> DatasetOut:
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    if body.name is not None:
        dataset.name = body.name
    if body.description is not None:
        dataset.description = body.description
    await db.commit()
    await db.refresh(dataset)
    return DatasetOut.model_validate(dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    result = await db.execute(
        select(Dataset).options(selectinload(Dataset.files)).where(Dataset.id == dataset_id)
    )
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    # Delete files from disk
    for ct_file in dataset.files:
        try:
            Path(ct_file.filepath).unlink(missing_ok=True)
        except Exception:
            pass
    await db.delete(dataset)
    await db.commit()


@router.post("/{dataset_id}/files", response_model=CTFileOut, status_code=status.HTTP_201_CREATED)
async def upload_ct_file(
    dataset_id: int,
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager")),
) -> CTFileOut:
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    data = await file.read()
    if not is_valid_npz(data):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file is not a valid NPZ archive",
        )

    filepath = save_uploaded_ct_file(file.filename or "upload.npz", data)

    ct_file = CTFile(
        dataset_id=dataset_id,
        original_filename=file.filename or "upload.npz",
        filepath=filepath,
        file_size_bytes=len(data),
    )
    db.add(ct_file)
    await db.commit()
    await db.refresh(ct_file)
    return CTFileOut.model_validate(ct_file)


@router.get("/{dataset_id}/files", response_model=list[CTFileOut])
async def list_ct_files(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[CTFileOut]:
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    files_result = await db.execute(select(CTFile).where(CTFile.dataset_id == dataset_id))
    files = files_result.scalars().all()
    return [CTFileOut.model_validate(f) for f in files]


@router.delete(
    "/{dataset_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_ct_file(
    dataset_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
) -> None:
    result = await db.execute(
        select(CTFile).where(CTFile.id == file_id, CTFile.dataset_id == dataset_id)
    )
    ct_file = result.scalar_one_or_none()
    if ct_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CT file not found")
    try:
        Path(ct_file.filepath).unlink(missing_ok=True)
    except Exception:
        pass
    await db.delete(ct_file)
    await db.commit()
