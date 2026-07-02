import os
from pathlib import Path

from app.core.config import settings


def _safe_filename(filename: str) -> str:
    """Strip path components from filename."""
    return os.path.basename(filename)


def save_uploaded_ct_file(filename: str, data: bytes) -> str:
    """Save uploaded CT file to CT_DATA_PATH, collision-safe.

    Returns the absolute path where the file was saved.
    """
    base_dir = Path(settings.CT_DATA_PATH)
    base_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _safe_filename(filename)
    stem = Path(safe_name).stem
    suffix = Path(safe_name).suffix

    target = base_dir / safe_name
    counter = 1
    while target.exists():
        target = base_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    target.write_bytes(data)
    return str(target)


def get_next_annotation_version(job_id: int) -> int:
    """Count existing NIfTI files in the job annotation directory and return next version."""
    job_dir = Path(settings.ANNOTATIONS_PATH) / f"job_{job_id}"
    if not job_dir.exists():
        return 1
    nii_files = list(job_dir.glob("annotation_v*.nii.gz"))
    return len(nii_files) + 1


def copy_annotation_to_storage(label_path: str, job_id: int, version: int) -> str:
    """Copy a NIfTI label file to the canonical annotation storage location.

    Returns the destination path.
    """
    import shutil

    job_dir = Path(settings.ANNOTATIONS_PATH) / f"job_{job_id}"
    job_dir.mkdir(parents=True, exist_ok=True)

    dest = job_dir / f"annotation_v{version}.nii.gz"
    shutil.copy2(label_path, str(dest))
    return str(dest)
