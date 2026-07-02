import io
from typing import Any

import numpy as np


def validate_npz(data: bytes) -> dict[str, Any]:
    """Load NPZ bytes and return dict with arrays, shapes, dtypes."""
    buf = io.BytesIO(data)
    npz = np.load(buf, allow_pickle=False)
    result: dict[str, Any] = {"arrays": {}, "shapes": {}, "dtypes": {}}
    for key in npz.files:
        arr = npz[key]
        result["arrays"][key] = arr
        result["shapes"][key] = arr.shape
        result["dtypes"][key] = str(arr.dtype)
    return result


def is_valid_npz(data: bytes) -> bool:
    """Return True if data is a valid NPZ file."""
    try:
        validate_npz(data)
        return True
    except Exception:
        return False


def get_ct_array_name(data: bytes) -> str:
    """Return the key for the CT volume array in the NPZ.

    Looks for keys 'image', 'ct', 'data', 'volume' in order;
    falls back to the first key if none found.
    """
    buf = io.BytesIO(data)
    npz = np.load(buf, allow_pickle=False)
    preferred = ["image", "ct", "data", "volume"]
    for key in preferred:
        if key in npz.files:
            return key
    if npz.files:
        return npz.files[0]
    raise ValueError("NPZ file contains no arrays")
