# CT Annotation Platform — Feature Lista

> Utoljára frissítve: 2026-07-02

## Jelmagyarázat

| Jelzés | Jelentés |
|--------|----------|
| ✅ | Elkészült, működik |
| ⚠️ | Részben kész / alapszintű |
| ❌ | Nincs implementálva |

---

## 1. Infrastruktúra & Backend

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| Docker Compose stack (postgres + backend + frontend) | ✅ | Hot-reload bind mount-tal |
| FastAPI async backend (SQLAlchemy + asyncpg) | ✅ | Python 3.11 |
| JWT autentikáció (login, /me, 8h token) | ✅ | HS256, bcrypt |
| Alembic migrációk | ✅ | `alembic upgrade head` |
| NPZ fájl validáció és feltöltés | ✅ | Ütközésmentes névadás |
| NIfTI (.nii.gz) + .meta.json mentés | ✅ | Per-job könyvtárban |
| Slice bundle disk cache | ✅ | `/tmp/slice_cache`, invalidálódik mentéskor |
| Study / Series hierarchia | ✅ | Adatmodell és API |
| CORS konfiguráció | ✅ | |
| Backend tesztek (pytest) | ❌ | Nincs test könyvtár |
| Refresh token / session megújítás | ❌ | Token lejárat után újra kell bejelentkezni |
| DICOM import | ❌ | Csak NPZ formátum |

---

## 2. Felhasználókezelés & Jogosultságok

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| 4 szerepkör: admin, project_manager, annotator, reviewer | ✅ | `require_role()` dependency |
| Admin felhasználókezelő oldal | ✅ | Létrehozás, szerkesztés, törlés |
| Seed admin CLI script | ✅ | `python seed_admin.py` |
| Saját jelszó megváltoztatása | ❌ | |
| Emailes meghívó / regisztráció | ❌ | |

---

## 3. Job & Dataset kezelés

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| Dataset + CT fájl feltöltés | ✅ | Multipart upload |
| Job létrehozás, hozzárendelés | ✅ | Admin / PM jogkör |
| Job állapotgép | ✅ | open → assigned → in_progress → completed → under_review → approved/returned |
| Job config: layer preset per job | ✅ | JSON mező, testreszabható layerek |
| Job config: annotációs form per job | ✅ | Dinamikus kérdőív |
| Több CT fájl egy jobhoz | ✅ | Many-to-many (JobCTFile) |
| Job törlés | ✅ | Admin jogkör |
| Job lista szűrés / keresés | ❌ | |

---

## 4. 2D CT Viewer

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| Axial / Coronal / Sagittal 3 sík egyszerre | ✅ | |
| Slice bundle előtöltés | ✅ | Progress bar, blob URL cache |
| Zoom & pan minden síkon | ✅ | Egér kerék + húzás |
| Double-click: zoom reset | ✅ | |
| Brightness / contrast csúszkák | ✅ | CSS filter |
| HU érték tooltip | ✅ | Ctrl + hover, 50ms debounce |
| Slice slider + billentyűs navigáció | ✅ | ↑↓ / ←→ nyilak |

---

## 5. Annotáció

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| Ecset festés (brush paint) | ✅ | |
| Törlés (erase) | ✅ | |
| Pixel szintű festés | ✅ | Brush size = 0 → pontosan 1 voxel |
| Brush size 0–40 vox között | ✅ | Közvetlen voxel rádiusz |
| Undo stroke-onként | ✅ | Ctrl+Z |
| Layer lista, láthatóság toggle | ✅ | Szem ikon |
| Egyéni layer hozzáadás | ✅ | Prompt ablak, véletlen szín |
| Instance annotáció | ✅ | Nodule 1, 2, 3… külön layerként |
| Instance számozás a képen | ✅ | Centroidra rajzolt szám, layer színével |
| + Nodule gyorsgomb | ✅ | Gomb + `N` billentyű |
| Nodule navigáció előre/hátra | ✅ | Gomb + `[` `]` billentyű, centroidra ugrik |
| Flood fill (magic wand) | ✅ | BFS, ±15 brightness tolerance |
| Flood fill előnézet hover-re | ✅ | 80ms időlimit |
| Layer törlése (Clear Layer) | ✅ | Undo-ba kerül |
| Mentés NIfTI-be | ✅ | Ctrl+S vagy Save gomb |
| Meglévő annotáció betöltése | ✅ | label-segments API, base64 voxel index |
| Annotációs form (kérdőív) | ✅ | Per-job, szabad szöveg / választós mezők |
| Redo (Ctrl+Y) | ❌ | |
| Ecset kurzor előnézet a képen | ❌ | |
| Szomszédos szeletek közti interpoláció | ❌ | |
| 3D volumen előnézet | ❌ | |

---

## 6. Review Workflow

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| Annotáció elfogadás / visszaküldés | ✅ | review_status: accepted / returned |
| Job státusz reviewer oldal | ✅ | under_review → approved / returned |
| Review visszajelzés (feedback sáv) | ✅ | 3 másodpercig látható |
| Reviewer szöveges komment | ❌ | |

---

## 7. Export & Riport

| Feature | Állapot | Megjegyzés |
|---------|---------|------------|
| NIfTI label letöltés | ✅ | `/api/annotations/{id}/label.nii.gz` |
| Label segment API | ✅ | Base64 flat voxel index, uint32 |
| Dashboard (job státusz összesítő) | ⚠️ | Csak státusz szerinti darabszám |
| CSV / JSON export | ❌ | |
| Annotátor teljesítmény riport | ❌ | |
| Annotációk összehasonlítása (inter-rater) | ❌ | |

---

## Összefoglaló

| Kategória | Kész | Részben | Nincs |
|-----------|------|---------|-------|
| Infrastruktúra | 7 | 0 | 3 |
| Felhasználókezelés | 3 | 0 | 2 |
| Job & Dataset | 7 | 0 | 1 |
| 2D Viewer | 7 | 0 | 0 |
| Annotáció | 15 | 0 | 4 |
| Review | 3 | 0 | 1 |
| Export & Riport | 2 | 1 | 3 |
| **Összesen** | **44** | **1** | **14** |
