import base64
import io
import json
import os
from pathlib import Path

import nibabel as nib
import numpy as np
from PIL import Image
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.dependencies import get_current_user, get_db, require_role
from app.db.models.annotation import Annotation
from app.db.models.dataset import CTFile
from app.db.models.job import Job
from app.db.models.user import User
from app.schemas.annotation import AnnotationCreate, AnnotationOut, AnnotationReviewUpdate, FormResponseUpdate, SaveLabelRequest
from app.services.file_service import get_next_annotation_version
from app.utils.npz import get_ct_array_name

router = APIRouter()

SLICE_CACHE_DIR = Path("/tmp/slice_cache")


def _invalidate_bundle_cache(annotation_id: int) -> None:
    cache_file = SLICE_CACHE_DIR / f"{annotation_id}_bundle.json"
    cache_file.unlink(missing_ok=True)


def _load_ct_array(ct_file: CTFile) -> np.ndarray:
    data = Path(ct_file.filepath).read_bytes()
    array_name = get_ct_array_name(data)
    buf = io.BytesIO(data)
    npz = np.load(buf, allow_pickle=False)
    arr = npz[array_name].astype(np.float32)
    while arr.ndim > 3 and arr.shape[0] == 1:
        arr = arr[0]
    return arr


def _compute_window(ct: np.ndarray) -> tuple[float, float]:
    """Compute display window from volume percentiles — works for HU and normalized data."""
    win_min = float(np.percentile(ct, 2))
    win_max = float(np.percentile(ct, 98))
    if win_max <= win_min:
        win_max = win_min + 1.0
    return win_min, win_max


def _slice_to_png_b64(arr2d: np.ndarray, win_min: float, win_max: float) -> str:
    clipped = np.clip(arr2d, win_min, win_max)
    normalized = ((clipped - win_min) / (win_max - win_min) * 255).astype(np.uint8)
    rotated = np.rot90(normalized)
    img = Image.fromarray(rotated, mode="L")
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def _get_annotation_or_404(annotation_id: int, db: AsyncSession) -> Annotation:
    result = await db.execute(select(Annotation).where(Annotation.id == annotation_id))
    ann = result.scalar_one_or_none()
    if ann is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Annotation not found")
    return ann


async def _get_ct_file_for_annotation(ann: Annotation, db: AsyncSession) -> CTFile:
    """Get the CT file for this annotation via ct_file_id (stored on annotation or job)."""
    ct_file_id = ann.ct_file_id
    if ct_file_id is None:
        from app.db.models.job import Job
        job_res = await db.execute(select(Job).where(Job.id == ann.job_id))
        job = job_res.scalar_one_or_none()
        ct_file_id = job.ct_file_id if job else None
    if ct_file_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No CT file found for this annotation",
        )
    result = await db.execute(select(CTFile).where(CTFile.id == ct_file_id))
    ct_file = result.scalar_one_or_none()
    if ct_file is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CT file not found",
        )
    return ct_file


@router.post("/", response_model=AnnotationOut, status_code=status.HTTP_201_CREATED)
async def create_annotation(
    body: AnnotationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("admin", "annotator", "project_manager", "reviewer")),
) -> AnnotationOut:
    # Verify job exists
    job_result = await db.execute(select(Job).where(Job.id == body.job_id))
    if job_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    version = await _get_next_version(db, body.job_id)
    ann = Annotation(
        job_id=body.job_id,
        ct_file_id=body.ct_file_id,
        annotator_id=current_user.id,
        version=version,
        review_status="annotated",
    )
    db.add(ann)
    await db.commit()
    await db.refresh(ann)
    return AnnotationOut.model_validate(ann)


async def _get_next_version(db: AsyncSession, job_id: int) -> int:
    from sqlalchemy import func
    result = await db.execute(
        select(func.count(Annotation.id)).where(Annotation.job_id == job_id)
    )
    count = result.scalar_one()
    return count + 1


@router.get("/", response_model=list[AnnotationOut])
async def list_annotations(
    job_id: int | None = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AnnotationOut]:
    query = select(Annotation)
    if job_id is not None:
        query = query.where(Annotation.job_id == job_id)
    result = await db.execute(query)
    annotations = result.scalars().all()
    return [AnnotationOut.model_validate(a) for a in annotations]


@router.get("/{annotation_id}", response_model=AnnotationOut)
async def get_annotation(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AnnotationOut:
    ann = await _get_annotation_or_404(annotation_id, db)
    return AnnotationOut.model_validate(ann)


@router.patch("/{annotation_id}/review-status", response_model=AnnotationOut)
async def update_review_status(
    annotation_id: int,
    body: AnnotationReviewUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "project_manager", "reviewer")),
) -> AnnotationOut:
    valid_statuses = {"annotated", "accepted", "returned"}
    if body.review_status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid review_status. Must be one of: {valid_statuses}",
        )
    ann = await _get_annotation_or_404(annotation_id, db)
    ann.review_status = body.review_status
    await db.commit()
    await db.refresh(ann)
    return AnnotationOut.model_validate(ann)


@router.patch("/{annotation_id}/form-response", response_model=AnnotationOut)
async def save_form_response(
    annotation_id: int,
    body: FormResponseUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin", "annotator")),
) -> AnnotationOut:
    ann = await _get_annotation_or_404(annotation_id, db)
    ann.form_responses = body.responses
    await db.commit()
    await db.refresh(ann)
    return AnnotationOut.model_validate(ann)


@router.get("/{annotation_id}/volume-info")
async def get_volume_info(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    ann = await _get_annotation_or_404(annotation_id, db)
    ct_file = await _get_ct_file_for_annotation(ann, db)
    ct = _load_ct_array(ct_file)
    shape = list(ct.shape)
    # Default spacing — NPZ files don't carry header info
    spacing = [1.0, 1.0, 1.0]
    return {"shape": shape, "spacing": spacing}


@router.get("/{annotation_id}/voxel-value")
async def get_voxel_value(
    annotation_id: int,
    vi0: int,
    vi1: int,
    vi2: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    ann = await _get_annotation_or_404(annotation_id, db)
    ct_file = await _get_ct_file_for_annotation(ann, db)
    ct = _load_ct_array(ct_file)
    if not (0 <= vi0 < ct.shape[0] and 0 <= vi1 < ct.shape[1] and 0 <= vi2 < ct.shape[2]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Voxel index out of bounds",
        )
    raw = float(ct[vi0, vi1, vi2])
    ct_max = float(ct.max())
    ct_min = float(ct.min())
    is_normalized = ct_max <= 1.0 and ct_min >= 0.0
    return {"value": round(raw, 4), "is_normalized": is_normalized}


@router.get("/{annotation_id}/slices-bundle")
async def get_slices_bundle(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    ann = await _get_annotation_or_404(annotation_id, db)
    ct_file = await _get_ct_file_for_annotation(ann, db)

    SLICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = SLICE_CACHE_DIR / f"{annotation_id}_bundle.json"

    if cache_file.exists():
        with open(cache_file) as f:
            return json.load(f)

    ct = _load_ct_array(ct_file)
    shape = list(ct.shape)
    D0, D1, D2 = shape
    win_min, win_max = _compute_window(ct)

    slices: dict[str, list[str]] = {"0": [], "1": [], "2": []}

    for s in range(D0):
        slices["0"].append(_slice_to_png_b64(ct[s, :, :], win_min, win_max))

    for s in range(D1):
        slices["1"].append(_slice_to_png_b64(ct[:, s, :], win_min, win_max))

    for s in range(D2):
        slices["2"].append(_slice_to_png_b64(ct[:, :, s], win_min, win_max))

    bundle = {"slices": slices, "shape": shape, "annotation_id": annotation_id}

    with open(cache_file, "w") as f:
        json.dump(bundle, f)

    return bundle


@router.get("/{annotation_id}/slice.png")
async def get_slice_png(
    annotation_id: int,
    axis: int = 2,
    index: int = 0,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Response:
    ann = await _get_annotation_or_404(annotation_id, db)
    ct_file = await _get_ct_file_for_annotation(ann, db)
    ct = _load_ct_array(ct_file)
    win_min, win_max = _compute_window(ct)

    if axis == 0:
        slice_arr = ct[index, :, :]
    elif axis == 1:
        slice_arr = ct[:, index, :]
    else:
        slice_arr = ct[:, :, index]

    b64 = _slice_to_png_b64(slice_arr, win_min, win_max)
    png_data = base64.b64decode(b64)
    return Response(content=png_data, media_type="image/png")


@router.post("/{annotation_id}/save-label", response_model=AnnotationOut)
async def save_label(
    annotation_id: int,
    body: SaveLabelRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("admin", "annotator")),
) -> AnnotationOut:
    ann = await _get_annotation_or_404(annotation_id, db)

    D0, D1, D2 = body.shape[0], body.shape[1], body.shape[2]
    label_volume = np.zeros((D0, D1, D2), dtype=np.int16)
    meta: dict[str, dict] = {}

    for seg_idx, layer in enumerate(body.layers, start=1):
        meta[str(seg_idx)] = {"id": layer.id, "name": layer.name, "color": layer.color}
        for voxel in layer.voxels:
            vi0, vi1, vi2 = voxel.vi0, voxel.vi1, voxel.vi2
            if 0 <= vi0 < D0 and 0 <= vi1 < D1 and 0 <= vi2 < D2:
                label_volume[vi0, vi1, vi2] = seg_idx

    # Build NIfTI
    nii_img = nib.Nifti1Image(label_volume, affine=np.eye(4))

    job_dir = Path(settings.ANNOTATIONS_PATH) / f"job_{ann.job_id}"
    job_dir.mkdir(parents=True, exist_ok=True)

    nii_path = job_dir / f"annotation_v{ann.version}.nii.gz"
    meta_path = job_dir / f"annotation_v{ann.version}.meta.json"

    nib.save(nii_img, str(nii_path))
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)

    ann.filepath = str(nii_path)
    await db.commit()
    await db.refresh(ann)

    # Transition job to in_progress if assigned
    job_result = await db.execute(select(Job).where(Job.id == ann.job_id))
    job = job_result.scalar_one_or_none()
    if job and job.status == "assigned":
        from app.services.job_service import VALID_TRANSITIONS
        if "in_progress" in VALID_TRANSITIONS.get(job.status, []):
            job.status = "in_progress"
            await db.commit()

    # Invalidate slice cache
    _invalidate_bundle_cache(annotation_id)

    return AnnotationOut.model_validate(ann)


@router.get("/{annotation_id}/label.nii.gz")
async def download_label(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> FileResponse:
    ann = await _get_annotation_or_404(annotation_id, db)
    if not ann.filepath or not Path(ann.filepath).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Label file not found",
        )
    return FileResponse(
        path=ann.filepath,
        media_type="application/gzip",
        filename=f"annotation_{annotation_id}.nii.gz",
    )


@router.get("/{annotation_id}/label-segments")
async def get_label_segments(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    ann = await _get_annotation_or_404(annotation_id, db)

    if not ann.filepath or not Path(ann.filepath).exists():
        return {"shape": None, "segments": {}}

    nii_img = nib.load(ann.filepath)
    label_volume: np.ndarray = np.asarray(nii_img.dataobj, dtype=np.int16)
    shape = list(label_volume.shape)
    D0, D1, D2 = shape

    meta_path = Path(ann.filepath).with_suffix("").with_suffix("").with_suffix(".json")
    # Handle .meta.json naming
    meta_path_alt = Path(str(ann.filepath).replace(".nii.gz", ".meta.json"))
    meta: dict = {}
    for mp in [meta_path, meta_path_alt]:
        if mp.exists():
            with open(mp) as f:
                meta = json.load(f)
            break

    seg_ids = [int(sid) for sid in np.unique(label_volume) if int(sid) != 0]
    segments: dict = {}

    for seg_id in seg_ids:
        mask = label_volume == seg_id
        indices = np.argwhere(mask)
        flat_indices = (indices[:, 0] * D1 * D2 + indices[:, 1] * D2 + indices[:, 2]).astype(np.uint32)
        voxels_b64 = base64.b64encode(flat_indices.tobytes()).decode("ascii")
        seg_meta = meta.get(str(seg_id), {"name": f"Segment {seg_id}", "id": f"seg_{seg_id}", "color": "#ffffff"})
        segments[str(seg_id)] = {
            "name": seg_meta.get("name", f"Segment {seg_id}"),
            "id": seg_meta.get("id", f"seg_{seg_id}"),
            "color": seg_meta.get("color", "#ffffff"),
            "count": int(np.sum(mask)),
            "voxels_b64": voxels_b64,
        }

    return {"shape": shape, "segments": segments}
