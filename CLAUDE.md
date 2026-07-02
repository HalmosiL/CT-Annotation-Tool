# CLAUDE.md — CT Annotation Platform (v2)

This document is the authoritative reference for the redesigned platform.
It covers every component, design decision, data model, API, and service
in enough detail to reproduce or extend the system from scratch.

Ejected from v1: Three.js / DVR 3D viewer, MONAI Label / 3D Slicer workflow,
SAM-Med3D, SegResNet lung-inference microservice, bronchial tree segmentation,
WebXR / VR / AR support.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Repository Layout](#2-repository-layout)
3. [Environment Variables](#3-environment-variables)
4. [Docker Compose — Services & Volumes](#4-docker-compose--services--volumes)
5. [Database — Models & Migrations](#5-database--models--migrations)
6. [Backend — FastAPI](#6-backend--fastapi)
7. [Frontend — NiceGUI](#7-frontend--nicegui)
8. [2D CT Viewer — viewer.py (deep dive)](#8-2d-ct-viewer--viewerpy-deep-dive)
9. [Annotation System](#9-annotation-system)
10. [Review Workflow](#10-review-workflow)
11. [Role & Permission Reference](#11-role--permission-reference)
12. [Job State Machine](#12-job-state-machine)
13. [Code Conventions](#13-code-conventions)
14. [Testing Strategy](#14-testing-strategy)
15. [Dev Commands (without Docker)](#15-dev-commands-without-docker)
16. [Deployment — Quick Start](#16-deployment--quick-start)

---

## 1. Project Overview

A web platform for annotating CT scans stored in NPZ format.
Annotators work entirely inside the built-in browser viewer (`/viewer/{annotation_id}`),
painting slice-by-slice across three orthogonal planes with a brush tool.
Labels are saved as NIfTI (`.nii.gz`) files with a `.meta.json` sidecar.

**Technology stack:**
- Backend: Python 3.11 / FastAPI / SQLAlchemy async / PostgreSQL 15 / Alembic
- Frontend: Python 3.11 / NiceGUI / JavaScript injected via `ui.add_body_html()`
- Container: Docker Compose v2

---

## 2. Repository Layout

```
ct-annotation/
├── .env                          # Active secrets (gitignored)
├── .env.example                  # Template — copy to .env
├── docker-compose.yml
│
├── backend/
│   ├── main.py                   # FastAPI app factory + lifespan
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── seed_admin.py             # CLI: create first admin user
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   └── app/
│       ├── api/
│       │   ├── auth.py
│       │   ├── users.py
│       │   ├── datasets.py
│       │   ├── jobs.py
│       │   └── annotations.py
│       ├── core/
│       │   ├── config.py         # pydantic-settings, reads .env
│       │   ├── security.py       # JWT + bcrypt
│       │   └── dependencies.py   # get_db, get_current_user, require_role
│       ├── db/
│       │   ├── base.py           # SQLAlchemy Base — import ALL models here
│       │   ├── session.py        # async_engine + async_sessionmaker
│       │   └── models/
│       │       ├── user.py
│       │       ├── dataset.py    # Dataset + CTFile
│       │       ├── job.py        # Job + JobCTFile
│       │       └── annotation.py
│       ├── schemas/
│       │   ├── user.py
│       │   ├── dataset.py
│       │   ├── job.py
│       │   └── annotation.py
│       ├── services/
│       │   ├── job_service.py
│       │   └── file_service.py
│       └── utils/
│           └── npz.py
│
└── frontend/
    ├── main.py                   # NiceGUI entrypoint, port 3000
    ├── requirements.txt
    ├── Dockerfile
    ├── api_client.py             # All HTTP calls to backend
    ├── pages/
    │   ├── login.py
    │   ├── dashboard.py
    │   ├── datasets.py
    │   ├── jobs.py
    │   ├── job_detail.py
    │   ├── annotations.py
    │   ├── admin.py
    │   └── viewer.py             # 2D CT viewer (the complex one)
    └── components/
        ├── navbar.py
        └── job_card.py
```

---

## 3. Environment Variables

Copy `.env.example` to `.env` before first run. Variables marked ⚠️ MUST be changed.

```env
# ── Database ───────────────────────────────────────────────────────────────
DATABASE_URL=postgresql+asyncpg://ctuser:ctpassword@postgres:5432/ctplatform
POSTGRES_USER=ctuser
POSTGRES_PASSWORD=ctpassword          # ⚠️ change in production
POSTGRES_DB=ctplatform

# ── JWT ────────────────────────────────────────────────────────────────────
JWT_SECRET_KEY=change-this-to-32+-random-chars   # ⚠️ MUST change
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=480   # 8 hours

# ── File storage ───────────────────────────────────────────────────────────
CT_DATA_PATH=/data/ct_files
ANNOTATIONS_PATH=/data/annotations

# ── Server ─────────────────────────────────────────────────────────────────
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8080
FRONTEND_PORT=3000
BACKEND_URL=http://backend:8080          # used by frontend container
PUBLIC_BACKEND_URL=http://localhost:8081 # used by browser JS in viewer
STORAGE_SECRET=change-this-secret        # ⚠️ NiceGUI session storage key
```

---

## 4. Docker Compose — Services & Volumes

### Services

| Service    | Build        | Internal Port | Host Port | Role              |
|------------|--------------|---------------|-----------|-------------------|
| `postgres`  | postgres:15  | 5432          | 5433      | Database          |
| `backend`   | ./backend    | 8080          | 8081      | FastAPI REST API  |
| `frontend`  | ./frontend   | 3000          | 3000      | NiceGUI web UI    |

**Dependency chain:** `postgres` → `backend` → `frontend`

**Postgres healthcheck:** `pg_isready -U ${POSTGRES_USER}` — backend waits for healthy.

### Volumes

| Volume            | Mounted in        | Path                      | Purpose                  |
|-------------------|-------------------|---------------------------|--------------------------|
| `postgres_data`   | postgres          | /var/lib/postgresql/data  | Database files           |
| `ct_data`         | backend           | /data/ct_files            | Uploaded NPZ originals   |
| `annotations_data`| backend           | /data/annotations         | Saved NIfTI labels       |

`./backend:/app` and `./frontend:/app` are bind-mounted for hot reload.

### Useful commands

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose logs -f backend
docker compose down -v   # DESTRUCTIVE — deletes volumes
```

---

## 5. Database — Models & Migrations

All models inherit from `app.db.base.Base`. Every model **must** be imported in
`app/db/base.py` for Alembic autogenerate to work.

---

**User** (`app/db/models/user.py`)

```
id              Integer PK
username        String(64) unique not-null
email           String(256) unique not-null
hashed_password String not-null
role            String(32) not-null  — "admin"|"project_manager"|"annotator"|"reviewer"
is_active       Boolean default=True
created_at      DateTime default=now()
```

---

**Dataset** (`app/db/models/dataset.py`)

```
id          Integer PK
name        String(256) not-null
description Text nullable
created_at  DateTime default=now()

relationships:
  files → CTFile (cascade="all, delete-orphan")
```

**CTFile** (same file)

```
id                Integer PK
dataset_id        Integer FK → Dataset.id (cascade delete)
original_filename String(512) not-null
filepath          String(512) unique not-null   — absolute path on disk
file_size_bytes   Integer nullable
uploaded_at       DateTime default=now()
```

---

**Job** (`app/db/models/job.py`)

```
id             Integer PK
name           String(256) not-null
description    Text nullable
status         String(32) default="open"
               valid: open, assigned, in_progress, completed,
                      under_review, approved, returned
assignee_id    Integer FK → User.id nullable
created_by_id  Integer FK → User.id not-null
created_at     DateTime default=now()
updated_at     DateTime onupdate=now()

relationships:
  job_ct_files_assoc → JobCTFile (cascade="all, delete-orphan")
  annotations        → Annotation
```

**JobCTFile** (association, same file)

```
job_id     Integer FK → Job.id (PK component)
ct_file_id Integer FK → CTFile.id (PK component)
```

---

**Annotation** (`app/db/models/annotation.py`)

```
id             Integer PK
job_id         Integer FK → Job.id not-null
annotator_id   Integer FK → User.id not-null
filepath       String(512) nullable     — path to saved .nii.gz
version        Integer default=1
review_status  String(32) default="annotated"
               valid: annotated, accepted, returned
created_at     DateTime default=now()
```

### Alembic

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

---

## 6. Backend — FastAPI

### App Factory (`backend/main.py`)

Lifespan creates data directories and runs `Base.metadata.create_all`.
Routers registered under `/api`:

```
/api/auth        → auth.router
/api/users       → users.router
/api/datasets    → datasets.router
/api/jobs        → jobs.router
/api/annotations → annotations.router
```

CORS: restrict `allow_origins` to known frontend origin in production.

### Authentication & Authorization

JWT Bearer token. `require_role(*roles)` dependency raises 403 for wrong roles.
Never check roles inside a route body — always via `Depends(require_role(...))`.

Token expiry: 480 minutes. No refresh token.

### API Endpoints

#### Auth (`/api/auth`)

| Method | Path     | Auth | Description              |
|--------|----------|------|--------------------------|
| POST   | `/login` | none | username+password → JWT  |
| GET    | `/me`    | any  | current user profile     |

#### Users (`/api/users`) — admin only

| Method | Path          | Description                                     |
|--------|---------------|-------------------------------------------------|
| GET    | `/`           | list all users                                  |
| POST   | `/`           | create user                                     |
| GET    | `/{id}`       | get user                                        |
| PATCH  | `/{id}`       | update (role, email, password, is_active)       |
| DELETE | `/{id}`       | delete (cannot self-delete)                     |

#### Datasets (`/api/datasets`)

| Method | Path                      | Auth     | Description                     |
|--------|---------------------------|----------|---------------------------------|
| GET    | `/`                       | any      | list datasets                   |
| POST   | `/`                       | admin/PM | create dataset                  |
| GET    | `/{id}`                   | any      | get dataset + files             |
| PATCH  | `/{id}`                   | admin/PM | update name/description         |
| DELETE | `/{id}`                   | admin    | delete dataset + files on disk  |
| POST   | `/{id}/files`             | admin/PM | upload NPZ (multipart)          |
| GET    | `/{id}/files`             | any      | list CT files                   |
| DELETE | `/{id}/files/{file_id}`   | admin    | delete CT file                  |

File upload saves to `CT_DATA_PATH/{safe_filename}`. Validates NPZ before saving.
Appends `_1`, `_2` etc. on filename collisions.

#### Jobs (`/api/jobs`)

| Method | Path               | Auth       | Description                              |
|--------|--------------------|------------|------------------------------------------|
| GET    | `/`                | any        | list jobs (annotators: own only)         |
| POST   | `/`                | admin/PM   | create job with `{name, ct_file_ids}`    |
| GET    | `/{id}`            | any        | get job + ct_files + annotations         |
| POST   | `/{id}/assign`     | admin/PM   | assign to annotator                      |
| PATCH  | `/{id}/status`     | role-based | advance status (see state machine)       |
| DELETE | `/{id}`            | admin      | delete job + annotations                 |

#### Annotations (`/api/annotations`)

| Method | Path                      | Auth        | Description                          |
|--------|---------------------------|-------------|--------------------------------------|
| POST   | `/`                       | annotator+  | create blank annotation (zero NIfTI) |
| GET    | `/`                       | any         | list, optional `?job_id=` filter     |
| GET    | `/{id}`                   | any         | get annotation metadata              |
| PATCH  | `/{id}/review-status`     | reviewer+   | set review_status                    |
| GET    | `/{id}/label-segments`    | any         | per-segment voxel indices (base64)   |
| POST   | `/{id}/save-label`        | annotator+  | save browser canvas → NIfTI          |
| GET    | `/{id}/label.nii.gz`      | any         | download label file                  |
| GET    | `/{id}/slices-bundle`     | any         | all axial slices as base64 PNG bundle|
| GET    | `/{id}/slice.png`         | any         | single slice PNG, optional overlay   |
| GET    | `/{id}/volume-info`       | any         | `{shape: [D,H,W], spacing: [...]}`   |
| GET    | `/{id}/voxel-value`       | any         | HU value at `?vi0=&vi1=&vi2=`        |

**`/slices-bundle`** returns:
```json
{
  "slices": {"0": [...base64 PNGs], "1": [...], "2": [...]},
  "shape": [D0, D1, D2],
  "annotation_id": 123
}
```
Disk-cached at `/tmp/slice_cache/{annotation_id}_bundle.json`.
Invalidated on every label save.

**`/save-label`** body:
```json
{
  "shape": [D0, D1, D2],
  "layers": [
    {"id": "nodule", "name": "Nodule", "color": "#ff4444",
     "voxels": [{"vi0": 10, "vi1": 20, "vi2": 30, "r": 2}, ...]}
  ]
}
```
Backend builds a NIfTI from `voxels`, saves to
`ANNOTATIONS_PATH/job_{job_id}/annotation_v{n}.nii.gz` plus a `.meta.json`
sidecar mapping segment integer → layer `{id, name, color}`.

### Services

#### `job_service.py`

All job business logic — routes never write `job.status` directly.

- `create_job(db, data, creator)` — creates Job + JobCTFile rows
- `assign_job(db, job_id, assignee_id)` — sets assignee, `open → assigned`
- `transition_status(db, job_id, new_status)` — validates state machine, raises 400
- `get_annotation_version(db, job_id)` — count existing annotations + 1

#### `file_service.py`

- `save_uploaded_ct_file(filename, data)` — saves to `CT_DATA_PATH`, collision-safe
- `copy_annotation_to_storage(label_path, job_id, version)` — saves NIfTI to
  `ANNOTATIONS_PATH/job_{job_id}/annotation_v{version}.nii.gz`
- `get_next_annotation_version(job_id)` — counts files in annotation directory

#### `npz.py` utilities

- `validate_npz(data: bytes) → dict` — loads NPZ, returns `{arrays, shapes, dtypes}`
- `is_valid_npz(data: bytes) → bool`
- `get_ct_array_name(data: bytes) → str` — looks for keys `image`, `ct`, `data`,
  `volume` in order; falls back to first key

---

## 7. Frontend — NiceGUI

### Entry Point (`frontend/main.py`)

Imports all page modules to register `@ui.page` routes. Runs on port 3000.
`app.storage.user` holds per-session state (token, role, user_id).

### API Client (`frontend/api_client.py`)

All HTTP calls go through a single `ApiClient` instance constructed with the JWT token.
Never use `httpx` directly in page files.

```python
await api.login(username, password)
await api.get_me()
await api.list_datasets()
await api.get_dataset(id)
await api.create_dataset(payload)
await api.upload_ct_file(dataset_id, filename, content)
await api.list_ct_files(dataset_id)
await api.delete_ct_file(dataset_id, file_id)
await api.delete_dataset(dataset_id)
await api.list_jobs()
await api.get_job(id)
await api.create_job(payload)
await api.assign_job(job_id, assignee_id)
await api.update_job_status(job_id, status)
await api.delete_job(id)
await api.list_annotations(job_id=None)
await api.get_annotation(id)
await api.create_annotation(job_id, ct_file_id)
await api.save_annotation_label(annotation_id, shape, layers)
await api.update_annotation_review_status(annotation_id, review_status)
```

### Page Conventions

Every page:
1. Checks `app.storage.user.get('token')` — redirects to `/login` if missing
2. Calls the API only through `api_client`
3. Uses `@ui.refreshable` on data-loading functions

---

## 8. 2D CT Viewer — `viewer.py` (deep dive)

`frontend/pages/viewer.py` injects HTML, CSS, and JavaScript via `ui.add_body_html()`.
Python supplies JSON-serialised constants; all rendering and annotation logic is
client-side JavaScript.

**Why `ui.add_body_html`:** NiceGUI resets its DOM on WebSocket reconnect.
The slice blob-URL cache and annotation voxel data must survive reconnects.
`add_body_html` writes once into `<body>` and is never touched again by NiceGUI.

**Initialization guard:**
```javascript
(function() {
  if (window.__viewerInitialized) return;
  window.__viewerInitialized = true;
  // all viewer code
})();
```

**Injected JS constants:**
```javascript
const BACKEND = "http://localhost:8081";  // PUBLIC_BACKEND_URL
const ANN_ID  = 123;                      // annotation primary key
const TOKEN   = "eyJ...";                 // JWT (no Bearer prefix)
const ROLE    = "annotator";
const JOB_ID  = 42;                       // null if no job
const AUTH    = { Authorization: 'Bearer ' + TOKEN };
```

---

### Layout

```
┌─ viewer-root (flex row, height: calc(100vh - 53px)) ─────────────────────┐
│                                                                            │
│  ┌─ panels-row (flex:1) ──────────────────────────────────────────────┐  │
│  │  panel-col-2   panel-col-1   panel-col-0                           │  │
│  │  Axial         Coronal       Sagittal                              │  │
│  │  (axis 2)      (axis 1)      (axis 0)                             │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│  viewer-hint bar (mode-sensitive text)                                     │
│                                                                            │
│  ┌─ tools-panel (width:256px) ────────────────────────────────────────┐  │
│  │  Tabs: [View] [Annotate]                                            │  │
│  │  View panel: brightness/contrast sliders + Reset                    │  │
│  │  Annotate panel: layer list, paint/erase, brush size, opacity, undo │  │
│  │  Review section (reviewer/admin/pm only)                            │  │
│  └────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────┘
```

**Element ID reference:**

| ID              | Description                                      |
|-----------------|--------------------------------------------------|
| `panel-col-0`   | Sagittal panel column                            |
| `panel-col-1`   | Coronal panel column                             |
| `panel-col-2`   | Axial panel column                               |
| `wrap-{axis}`   | CSS overflow wrapper for each slice panel        |
| `img-{axis}`    | `<img>` displaying the current slice blob URL    |
| `draw-{axis}`   | Transparent `<canvas>` overlay for annotation    |
| `slider-{axis}` | Range input for slice index (0 … shape[axis]−1)  |
| `idx-{axis}`    | Text label showing current slice index           |
| `tools-panel`   | Right sidebar                                    |
| `tab-view`      | View tab button                                  |
| `tab-annotate`  | Annotate tab button                              |
| `panel-view`    | View tab content div                             |
| `panel-annotate`| Annotate tab content div                         |
| `brush-size`    | Brush radius slider (canvas pixels at 1:1 zoom)  |
| `brush-opacity` | Annotation opacity slider (0–100)                |
| `layer-list`    | Div populated by `renderLayerList()`             |
| `review-section`| Hidden by default; shown for reviewer/admin/PM   |
| `return-dialog` | Modal overlay for return-annotation confirmation |
| `cache-overlay` | Full-screen loading spinner (hidden after init)  |
| `error-banner`  | Shown on bundle-fetch failure                    |
| `hu-tooltip`    | HU value tooltip (shown on Ctrl+mousemove)       |

---

### Slice Bundle — Loading Pipeline

`init()` runs once on page load:

1. Shows `cache-overlay` with a progress bar
2. `GET /api/annotations/{ANN_ID}/slices-bundle` with JWT header
3. Response: `{ shape: [D0,D1,D2], slices: { "0": [...b64], "1": [...], "2": [...] } }`
   - Each `slices[axis]` is an array of base64 PNG strings, one per slice
4. For every slice: `atob(b64)` → `Uint8Array` → `Blob('image/png')` → `URL.createObjectURL`
   stored in `cache` as `Map<"axis_idx", blobURL>`
5. Progress bar advances per slice; every 20 slices yields to event loop
6. After all slices: sets slider `.max`, positions at midpoint, calls `showSlice(axis, mid)`
7. Hides `cache-overlay`, shows `viewer-root`
8. Calls `initZoomPan(axis)` + `syncCanvasSize(axis)` for all 3 axes
9. Calls `initImageControls()`, `initAnnotation()`, `initReviewPanel()`
10. Calls `loadLabelSegments()` (async, background)

`showSlice(axis, idx)` sets `img-{axis}.src = cache.get("axis_idx")` and calls
`rerenderCanvas(axis)` to redraw the annotation overlay.

---

### Coordinate System

The server encodes every slice with `np.rot90` (counter-clockwise 90°) before PNG encoding.
For a raw slice of shape `(M, N)`, `rot90` produces `(N, M)` where
`result[i, j] = raw[j, N-1-i]`.

Full axis mapping:

| Axis | Slice plane  | Raw shape   | nx maps to              | ny maps to                          |
|------|--------------|-------------|-------------------------|-------------------------------------|
| 0    | `ct[S,:,:]`  | (D1, D2)    | vi1 = round(nx·(D1−1))  | vi2 = D2−1−round(ny·(D2−1))        |
| 1    | `ct[:,S,:]`  | (D0, D2)    | vi0 = round(nx·(D0−1))  | vi2 = D2−1−round(ny·(D2−1))        |
| 2    | `ct[:,:,S]`  | (D0, D1)    | vi0 = round(nx·(D0−1))  | vi1 = D1−1−round(ny·(D1−1))        |

```javascript
function normToVoxel(nx, ny, axis, sliceIdx) {
  const D0=shape[0], D1=shape[1], D2=shape[2];
  if (axis===0) return [sliceIdx, round(nx*(D1-1)), (D2-1)-round(ny*(D2-1))];
  if (axis===1) return [round(nx*(D0-1)), sliceIdx, (D2-1)-round(ny*(D2-1))];
  /*axis 2*/    return [round(nx*(D0-1)), (D1-1)-round(ny*(D1-1)), sliceIdx];
}

function voxelToNorm(vi0, vi1, vi2, axis) {
  if (axis===0) return {s:vi0, nx:vi1/(D1-1), ny:(D2-1-vi2)/(D2-1)};
  if (axis===1) return {s:vi1, nx:vi0/(D0-1), ny:(D2-1-vi2)/(D2-1)};
  /*axis 2*/    return {s:vi2, nx:vi0/(D0-1), ny:(D1-1-vi1)/(D1-1)};
}
```

`dCol(axis)` returns the width-axis voxel count for brush radius conversion:
`axis===0 ? D1 : D0`.

---

### HU Tooltip

Attached to each panel wrapper via `mousemove`. Active only when `Ctrl` is held.

1. Mouse position → `normToVoxel` → `[vi0, vi1, vi2]`
2. Debounced 50 ms fetch: `GET /api/annotations/{ANN_ID}/voxel-value?vi0=&vi1=&vi2=`
3. Response `{hu: -412}` shown in `#hu-tooltip` at cursor + (14px, 8px) offset
4. Tooltip hidden on `mouseleave` and `keyup[Control]`

---

## 9. Annotation System

### Storage

```javascript
const annVoxels = new Map();   // Map<layerId, Map<"vi0,vi1,vi2", r_vox>>
const undoStack = [];          // [{ops: [{layerId, key, prev}]}]
```

- Key is `"vi0,vi1,vi2"` for fast set membership
- `r_vox` (brush radius in voxels) is stored for per-slice circle rendering
- `undoStack` entries are stroke-level; `prev === undefined` means voxel was new

### Layer Definitions

```javascript
DEFAULT_LAYERS = [
  { id:'nodule', name:'Nodule',  color:'#ff4444' },
  { id:'lung',   name:'Lung',    color:'#4499ff' },
  { id:'vessel', name:'Vessel',  color:'#44dd88' },
  { id:'airway', name:'Airway',  color:'#ffcc44' },
  { id:'pleura', name:'Pleura',  color:'#ff88cc' },
  { id:'other',  name:'Other',   color:'#bb88ff' },
];
```

Custom layers get IDs like `"custom_<timestamp>"`.
Label segments loaded from a saved NIfTI get IDs like `"seg_0"`, `"seg_1"` with
`layer.isLabel = true`.

### `annState` — mutable UI state

```javascript
const annState = {
  mode:        'view',     // 'view' | 'annotate'
  tool:        'paint',    // 'paint' | 'erase'
  brushSize:   12,         // canvas pixels at 1:1 zoom
  opacity:     0.70,
  activeLayer: 'nodule',
  layers:      [...],
};
```

### Canvas Rendering — `rerenderCanvas(axis)`

Called after every slice change, paint, erase, layer toggle, or opacity change.

1. Clear `draw-{axis}` canvas
2. Get current `sliceIdx` from `slider-{axis}`
3. For each visible layer:
   a. Iterate `annVoxels.get(layerId)`, project each voxel with `voxelToNorm`,
      skip if `proj.s !== sliceIdx`
   b. Convert radius: `r = max(1, r_vox / dCol(axis) * imgRect.width)`
   c. Draw circles onto an `OffscreenCanvas` at full opacity
   d. Composite onto main canvas at `globalAlpha = annState.opacity`

Circle positions account for the pan/zoom transform:
`cx = offX + proj.nx * imgRect.width` where `offX = imgRect.left − wrapRect.left`.

### Brush Painting — `paintVoxelCircle`

```
paintVoxelCircle(cv0, cv1, cv2, r_vox, erase, layerId)
```

- Iterates `da, db` grid of ±`ceil(r_vox)` around centre; rejects `da²+db² > r_vox²`
- Applies offsets to the two in-plane voxel dimensions based on axis
- Bounds-checks against `[D0, D1, D2]`
- Paint: `voxels.set(key, r_vox)` + records undo op
- Erase: `voxels.delete(key)` + records undo op with `prev`

### Region Fill (Magic Wand)

`floodFill(axis, sliceIdx, startNx, startNy, layerId)`:

1. Convert start screen position → `[vi0, vi1, vi2]`
2. BFS on the 2D slice plane, staying within the canvas bounds
3. Seed pixel brightness read from the PNG blob (via hidden canvas draw)
4. Tolerance threshold: configurable (default ±15 out of 255)
5. Each accepted voxel: `paintVoxelCircle` with `r_vox=1`
6. Calls `rerenderCanvas` for all 3 axes when done

### Label Segment Loading — `loadLabelSegments()`

After `init()` completes, fetches existing NIfTI segments from the saved label file:

1. `GET /api/annotations/{ANN_ID}/label-segments`
   → `{ shape, segments: { "0": {name, count, voxels_b64}, ... } }`
2. `voxels_b64` is base64-encoded raw bytes of a `Uint32Array` of flat voxel indices
   (C-order: `vi0*D1*D2 + vi1*D2 + vi2`)
3. Decode → expand flat indices → populate `annVoxels` with `r_vox=1` per voxel
4. Add layer to `annState.layers` with `isLabel:true`
5. Yield to event loop between segments
6. Re-render layer list and all 3 canvases

### Zoom + Pan — `initZoomPan(axis)`

Per-axis state: `{ scale, px, py }`.

- **Scroll wheel:** zoom centred on cursor; `scale` clamped to [1, 15]
- **Left drag** (only when `scale > 1` and in view mode): pans
- **Double-click** (view mode): resets to `scale=1, px=0, py=0`
- Transform: `img.style.transform = 'translate(px,py) scale(scale)'`
- After every transform: calls `rerenderCanvas(axis)` to realign annotation overlay

In `annotate` mode `draw-{axis}` has `pointerEvents:'auto'` so mouse events reach
the draw canvas. In `view` mode it has `pointerEvents:'none'` so scroll passes through.

### Image Adjustments — `initImageControls()`

CSS filter applied to all three `img-{axis}` simultaneously:
```javascript
img.style.filter = `brightness(${b}%) contrast(${c}%)`;
```
- `ctrl-brightness` slider (0–300, default 100)
- `ctrl-contrast` slider (0–300, default 100)
- `ctrl-reset-btn` resets both to 100

Display-only: not stored in annotation data.

---

## 10. Review Workflow

### Annotation Review

Shown only when `ROLE` is `reviewer`, `admin`, or `project_manager`.

- Badge shows `review_status` with colour: annotated=#90caf9, accepted=#4db6ac, returned=#ef5350
- **Accept** → `PATCH /api/annotations/{ANN_ID}/review-status { review_status: 'accepted' }`
- **Return** → opens `return-dialog` modal → confirm →
  `PATCH /api/annotations/{ANN_ID}/review-status { review_status: 'returned' }`
- Feedback shown for 3 seconds in `ann-review-feedback` div

### Job Status Review

- `loadJobStatus()` fetches `GET /api/jobs/{JOB_ID}` on init
- Allowed viewer-side transitions:
  - `completed` → `under_review`
  - `under_review` → `approved` or `returned`
- Buttons call `PATCH /api/jobs/{JOB_ID}/status { status: '...' }`

---

## 11. Role & Permission Reference

| Action                    | admin | project_manager | annotator | reviewer |
|---------------------------|-------|-----------------|-----------|----------|
| Create/delete datasets    | ✅    | ✅              | ❌        | ❌       |
| Upload CT files           | ✅    | ✅              | ❌        | ❌       |
| Create jobs               | ✅    | ✅              | ❌        | ❌       |
| Assign jobs               | ✅    | ✅              | ❌        | ❌       |
| View all jobs             | ✅    | ✅              | own only  | ✅       |
| Annotate (view + save)    | ✅    | ❌              | ✅        | ❌       |
| Submit for review         | ✅    | ❌              | ✅        | ❌       |
| Review (accept/return)    | ✅    | ✅              | ❌        | ✅       |
| Manage users              | ✅    | ❌              | ❌        | ❌       |

---

## 12. Job State Machine

```
open → assigned → in_progress → completed → under_review → approved
                                           ↘              ↘
                                           returned → in_progress
```

| From          | To            | Triggered by                         |
|---------------|---------------|--------------------------------------|
| `open`        | `assigned`    | assign endpoint (admin/PM)           |
| `assigned`    | `in_progress` | annotator saves first annotation     |
| `in_progress` | `completed`   | annotator via PATCH /status          |
| `completed`   | `under_review`| annotator via PATCH /status          |
| `under_review`| `approved`    | reviewer/admin/PM                    |
| `under_review`| `returned`    | reviewer/admin/PM                    |
| `returned`    | `in_progress` | annotator starts working again       |

**All transitions through `job_service.transition_status()` only.**
Never set `job.status` directly from a route handler.

---

## 13. Code Conventions

### Python

- Python 3.11+, type annotations on all functions
- Max line length: 100 characters
- Formatter: `black` + `isort`; Linter: `ruff`

### FastAPI

- Route handlers are thin: parse request → call service. Logic lives in `services/`.
- Every endpoint has Pydantic schemas for request and response bodies.
- Never return ORM objects from endpoints — always convert via schema.
- Async everywhere: `async def`, `await`, `asyncpg`.
- Authorization only via `Depends(require_role(...))`.

### NiceGUI

- Each page in its own file under `pages/`.
- All backend calls through `api_client.py` — never raw `httpx` in page files.
- Session state via `app.storage.user` only.
- Authentication check at the top of every page function.
- Use `@ui.refreshable` for data-loading functions.

### JavaScript (viewer.py)

- All JS inside Python f-strings — use `{{` and `}}` to escape braces.
- Never put logic in HTML `oninput` attributes beyond one function call.
- Canvas annotation state in `annVoxels` and `undoStack` only — no scattered globals.

---

## 14. Testing Strategy

### Backend (pytest + pytest-asyncio)

```bash
cd backend
pytest tests/ -v
pytest tests/ --cov=app --cov-report=html
```

Every endpoint must have tests for:
- Happy path (correct role, valid data) → expected status + body
- No auth header → 401
- Wrong role → 403
- Non-existent resource → 404
- Invalid input → 422

**Required fixtures:**
- `client` — `AsyncClient` with SQLite test database
- `admin_token`, `annotator_token`, `reviewer_token`, `pm_token`
- `sample_dataset`, `sample_job` — pre-seeded DB rows

### Frontend (Playwright)

```bash
cd frontend
pytest tests/frontend/ -v
```

---

## 15. Dev Commands (without Docker)

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Requires a running PostgreSQL. Set DATABASE_URL in .env.
uvicorn main:app --reload --host 0.0.0.0 --port 8080

alembic upgrade head
alembic revision --autogenerate -m "my change"

# Docs: http://localhost:8080/docs
```

### Frontend

```bash
cd frontend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Set BACKEND_URL=http://localhost:8080 in .env
python main.py
# http://localhost:3000
```

---

## 16. Deployment — Quick Start

### Prerequisites

- Docker + Docker Compose v2+

### Steps

```bash
# 1. Clone
git clone <repo> && cd ct-annotation

# 2. Configure
cp .env.example .env
# Edit .env:
#   JWT_SECRET_KEY — python -c "import secrets; print(secrets.token_hex(32))"
#   POSTGRES_PASSWORD
#   PUBLIC_BACKEND_URL — set to server's LAN IP for remote access
#   STORAGE_SECRET

# 3. Build and start
docker compose up -d --build

# 4. Run migrations
docker compose exec backend alembic upgrade head

# 5. Create first admin user
docker compose exec backend python seed_admin.py \
  --username admin \
  --email admin@example.com \
  --password <strong-password>

# 6. Access
# Frontend:  http://localhost:3000
# API docs:  http://localhost:8081/docs
```

### File Path Reference

| Path in container      | Purpose                                                  |
|------------------------|----------------------------------------------------------|
| `/data/ct_files`       | Uploaded NPZ originals                                   |
| `/data/annotations`    | NIfTI labels: `job_{id}/annotation_v{n}.nii.gz` + `.meta.json` |
| `/tmp/slice_cache`     | Slice bundle JSON disk cache                             |
