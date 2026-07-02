import json
import os

from nicegui import app, ui

from api_client import ApiClient
from components.navbar import render_navbar

PUBLIC_BACKEND_URL = os.environ.get("PUBLIC_BACKEND_URL", "http://localhost:8081")


@ui.page("/viewer/{annotation_id}", response_timeout=15)
async def viewer_page(annotation_id: int) -> None:
    token = app.storage.user.get("token")
    if not token:
        ui.navigate.to("/login")
        return

    role = app.storage.user.get("role", "")
    user_id = app.storage.user.get("user_id")
    api = ApiClient(token=token)

    # Get annotation info + job config
    try:
        ann_info = await api.get_annotation(annotation_id)
        job_id = ann_info.get("job_id")
        form_responses = ann_info.get("form_responses") or {}
    except Exception:
        job_id = None
        form_responses = {}

    layer_preset: list = []
    annotation_form: list = []
    if job_id:
        try:
            job_info = await api.get_job(job_id)
            layer_preset = job_info.get("layer_preset") or []
            annotation_form = job_info.get("annotation_form") or []
        except Exception:
            pass

    render_navbar()

    # Inject constants for JS
    js_constants = f"""
const BACKEND = {json.dumps(PUBLIC_BACKEND_URL)};
const ANN_ID  = {annotation_id};
const TOKEN   = {json.dumps(token)};
const ROLE    = {json.dumps(role)};
const JOB_ID  = {json.dumps(job_id)};
const AUTH    = {{ Authorization: 'Bearer ' + TOKEN }};
const JOB_LAYER_PRESET   = {json.dumps(layer_preset)};
const JOB_ANNOTATION_FORM = {json.dumps(annotation_form)};
const EXISTING_FORM_RESPONSES = {json.dumps(form_responses)};
"""

    viewer_html = """
<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: sans-serif; background: #1a1a2e; }

#viewer-root {
  display: none;
  position: fixed;
  top: 50px;
  left: 0;
  right: 0;
  bottom: 0;
  flex-direction: row;
  z-index: 50;
  background: #1a1a2e;
}

#panels-row {
  display: flex;
  flex-direction: row;
  flex: 1;
  min-width: 0;
  min-height: 0;
  gap: 2px;
  background: #111;
  overflow: hidden;
}

.panel-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: #000;
}

.panel-label {
  flex-shrink: 0;
  color: #aaa;
  font-size: 11px;
  text-align: center;
  padding: 2px 0;
  background: #111;
  letter-spacing: 1px;
  text-transform: uppercase;
}

.wrap {
  position: relative;
  flex: 1;
  min-height: 0;
  overflow: hidden;
  cursor: crosshair;
  background: #000;
}

.slice-img {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  object-fit: contain;
  user-select: none;
  pointer-events: none;
  transform-origin: 0 0;
}

.draw-canvas {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  pointer-events: none;
  z-index: 1;
}

.preview-canvas {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  pointer-events: none;
  z-index: 2;
}

.slider-row {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  background: #1a1a2e;
  border-top: 1px solid #333;
}

.slider-row input[type=range] {
  flex: 1;
  height: 4px;
  accent-color: #4488ff;
  cursor: pointer;
}

.slice-idx-label {
  color: #ccc;
  font-size: 12px;
  min-width: 36px;
  text-align: right;
  font-family: monospace;
}

#tools-panel {
  width: 256px;
  flex-shrink: 0;
  background: #1e1e2e;
  border-left: 1px solid #333;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
  color: #ddd;
  font-size: 13px;
}

.tool-section {
  padding: 10px 12px;
  border-bottom: 1px solid #333;
}

.tool-section-title {
  font-size: 11px;
  font-weight: 600;
  color: #888;
  text-transform: uppercase;
  letter-spacing: 0.8px;
  margin-bottom: 8px;
}

.tab-row {
  display: flex;
  border-bottom: 1px solid #333;
}

.tab-btn {
  flex: 1;
  padding: 8px 0;
  background: none;
  border: none;
  cursor: pointer;
  color: #888;
  font-size: 13px;
  transition: color 0.15s;
}

.tab-btn.active {
  color: #4af;
  border-bottom: 2px solid #4af;
  margin-bottom: -1px;
}

.panel-view, .panel-annotate, .panel-form {
  display: none;
  flex-direction: column;
  overflow-y: auto;
  flex: 1;
}

.panel-view.active, .panel-annotate.active, .panel-form.active {
  display: flex;
}

.form-field-label { font-size:11px; color:#aaa; margin-bottom:3px; }
.form-input {
  width:100%; background:#2a2a4a; color:#eee;
  border:1px solid #444; border-radius:4px;
  padding:5px 8px; font-size:12px; box-sizing:border-box;
}
.form-select {
  width:100%; background:#2a2a4a; color:#eee;
  border:1px solid #444; border-radius:4px;
  padding:5px 8px; font-size:12px;
}
.form-checkbox-row { display:flex; align-items:center; gap:8px; font-size:12px; color:#ccc; }

.ctrl-row {
  margin-bottom: 8px;
}

.ctrl-row label {
  display: flex;
  justify-content: space-between;
  margin-bottom: 3px;
  font-size: 12px;
  color: #bbb;
}

.ctrl-row input[type=range] {
  width: 100%;
  accent-color: #4488ff;
}

.tool-btn {
  padding: 6px 12px;
  border-radius: 4px;
  border: 1px solid #444;
  background: #2a2a3e;
  color: #ddd;
  cursor: pointer;
  font-size: 12px;
  transition: background 0.15s;
}

.tool-btn.active {
  background: #4488ff;
  border-color: #4488ff;
  color: #fff;
}

.tool-btn:hover:not(.active) {
  background: #333;
}

#layer-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.layer-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 6px;
  border-radius: 4px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: border-color 0.15s;
}

.layer-item.active {
  border-color: #4af;
  background: rgba(68,170,255,0.08);
}

.layer-item.instance-layer {
  padding-left: 18px;
  font-style: italic;
}

.layer-color-swatch {
  width: 14px;
  height: 14px;
  border-radius: 2px;
  flex-shrink: 0;
}

.layer-vis-toggle {
  cursor: pointer;
  font-size: 14px;
  color: #888;
  user-select: none;
  padding: 0 2px;
}

.layer-vis-toggle.hidden {
  opacity: 0.3;
}

.layer-add-instance {
  cursor: pointer;
  font-size: 13px;
  color: #666;
  user-select: none;
  padding: 0 2px;
  line-height: 1;
}

.layer-add-instance:hover {
  color: #4af;
}

.layer-remove {
  cursor: pointer;
  font-size: 13px;
  color: #666;
  user-select: none;
  padding: 0 2px;
  line-height: 1;
}

.layer-remove:hover {
  color: #f66;
}

#review-section {
  display: none;
}

.review-badge {
  display: inline-block;
  padding: 3px 8px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 600;
  margin-bottom: 8px;
}

.review-badge.annotated { background: #1565c0; color: #90caf9; }
.review-badge.accepted  { background: #00695c; color: #4db6ac; }
.review-badge.returned  { background: #c62828; color: #ef9a9a; }

#return-dialog {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.6);
  z-index: 1000;
  align-items: center;
  justify-content: center;
}

#return-dialog.open {
  display: flex;
}

.dialog-box {
  background: #1e1e2e;
  border: 1px solid #444;
  border-radius: 8px;
  padding: 24px;
  min-width: 320px;
  max-width: 420px;
}

.dialog-box h3 {
  margin: 0 0 12px;
  font-size: 16px;
  color: #eee;
}

.dialog-box p {
  margin: 0 0 16px;
  font-size: 13px;
  color: #aaa;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.btn-primary {
  padding: 7px 16px;
  background: #4488ff;
  border: none;
  border-radius: 4px;
  color: #fff;
  cursor: pointer;
  font-size: 13px;
}

.btn-danger {
  padding: 7px 16px;
  background: #ef5350;
  border: none;
  border-radius: 4px;
  color: #fff;
  cursor: pointer;
  font-size: 13px;
}

.btn-secondary {
  padding: 7px 16px;
  background: #333;
  border: 1px solid #555;
  border-radius: 4px;
  color: #ddd;
  cursor: pointer;
  font-size: 13px;
}

#cache-overlay {
  position: fixed;
  inset: 0;
  background: #1a1a2e;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 999;
  color: #ddd;
}

.progress-bar-wrap {
  width: 320px;
  background: #333;
  border-radius: 6px;
  margin-top: 16px;
  overflow: hidden;
}

.progress-bar-fill {
  height: 8px;
  background: #4488ff;
  width: 0%;
  transition: width 0.1s linear;
  border-radius: 6px;
}

#error-banner {
  display: none;
  position: fixed;
  top: 60px;
  left: 50%;
  transform: translateX(-50%);
  background: #c62828;
  color: #fff;
  padding: 10px 24px;
  border-radius: 6px;
  z-index: 998;
  font-size: 14px;
}

#viewer-hint {
  position: fixed;
  bottom: 32px;
  left: 0;
  right: 256px;
  background: rgba(0,0,0,0.6);
  color: #888;
  font-size: 11px;
  padding: 3px 12px;
  z-index: 60;
  pointer-events: none;
}

#hu-tooltip {
  display: none;
  position: fixed;
  background: rgba(0,0,0,0.8);
  color: #0f0;
  font-size: 12px;
  font-family: monospace;
  padding: 3px 7px;
  border-radius: 3px;
  pointer-events: none;
  z-index: 999;
}

#ann-review-feedback {
  font-size: 12px;
  color: #4db6ac;
  min-height: 16px;
  margin-top: 4px;
}

.small-btn {
  font-size: 11px;
  padding: 4px 10px;
}
</style>

<div id="cache-overlay">
  <div style="font-size:18px;">Loading CT slices…</div>
  <div class="progress-bar-wrap">
    <div class="progress-bar-fill" id="progress-fill"></div>
  </div>
  <div id="progress-text" style="font-size:12px;color:#888;margin-top:8px;">0%</div>
</div>

<div id="error-banner"></div>
<div id="hu-tooltip"></div>

<div id="viewer-root">
  <div id="panels-row">
    <!-- Axis 0: Sagittal -->
    <div class="panel-col" id="panel-col-0">
      <div class="panel-label">Sagittal (0)</div>
      <div class="wrap" id="wrap-0">
        <img class="slice-img" id="img-0" src="" alt="" />
        <canvas class="draw-canvas" id="draw-0"></canvas>
        <canvas class="preview-canvas" id="preview-0"></canvas>
      </div>
      <div class="slider-row">
        <input type="range" id="slider-0" min="0" max="0" value="0" />
        <span class="slice-idx-label" id="idx-0">0</span>
      </div>
    </div>

    <!-- Axis 1: Coronal -->
    <div class="panel-col" id="panel-col-1">
      <div class="panel-label">Coronal (1)</div>
      <div class="wrap" id="wrap-1">
        <img class="slice-img" id="img-1" src="" alt="" />
        <canvas class="draw-canvas" id="draw-1"></canvas>
        <canvas class="preview-canvas" id="preview-1"></canvas>
      </div>
      <div class="slider-row">
        <input type="range" id="slider-1" min="0" max="0" value="0" />
        <span class="slice-idx-label" id="idx-1">0</span>
      </div>
    </div>

    <!-- Axis 2: Axial -->
    <div class="panel-col" id="panel-col-2">
      <div class="panel-label">Axial (2)</div>
      <div class="wrap" id="wrap-2">
        <img class="slice-img" id="img-2" src="" alt="" />
        <canvas class="draw-canvas" id="draw-2"></canvas>
        <canvas class="preview-canvas" id="preview-2"></canvas>
      </div>
      <div class="slider-row">
        <input type="range" id="slider-2" min="0" max="0" value="0" />
        <span class="slice-idx-label" id="idx-2">0</span>
      </div>
    </div>
  </div>

  <!-- Tools panel -->
  <div id="tools-panel">
    <div class="tab-row">
      <button class="tab-btn active" id="tab-view" onclick="switchTab('view')">View</button>
      <button class="tab-btn" id="tab-annotate" onclick="switchTab('annotate')">Annotate</button>
      <button class="tab-btn" id="tab-form" onclick="switchTab('form')" style="display:none">Form</button>
    </div>

    <!-- View panel -->
    <div class="panel-view active" id="panel-view">
      <div class="tool-section">
        <div class="tool-section-title">Image Adjustments</div>
        <div class="ctrl-row">
          <label>
            Brightness
            <span id="brightness-val">100</span>%
          </label>
          <input type="range" id="ctrl-brightness" min="0" max="300" value="100" />
        </div>
        <div class="ctrl-row">
          <label>
            Contrast
            <span id="contrast-val">100</span>%
          </label>
          <input type="range" id="ctrl-contrast" min="0" max="300" value="100" />
        </div>
        <button class="tool-btn small-btn" id="ctrl-reset-btn" style="margin-top:4px;">Reset</button>
      </div>

      <div class="tool-section">
        <div class="tool-section-title">HU Kalibráció</div>
        <div style="font-size:11px;color:#777;margin-bottom:6px;">
          Ha az adat normalizált [0–1], add meg az eredeti HU tartomány határait.
        </div>
        <label style="font-size:11px;color:#ccc;display:flex;align-items:center;gap:6px;margin-bottom:4px;">
          Min HU (0 =
          <input id="hu-cal-min" type="number" value="-1000"
            style="width:70px;background:#2a2a4a;color:#fff;border:1px solid #444;
                   border-radius:4px;padding:2px 4px;font-size:11px;" />
          )
        </label>
        <label style="font-size:11px;color:#ccc;display:flex;align-items:center;gap:6px;">
          Max HU (1 =
          <input id="hu-cal-max" type="number" value="3000"
            style="width:70px;background:#2a2a4a;color:#fff;border:1px solid #444;
                   border-radius:4px;padding:2px 4px;font-size:11px;" />
          )
        </label>
      </div>

      <div class="tool-section">
        <div class="tool-section-title">Navigation</div>
        <div style="font-size:11px;color:#777;line-height:1.6;">
          Scroll: Zoom<br>
          Drag (zoomed): Pan<br>
          Double-click: Reset zoom<br>
          Ctrl+move: HU érték
        </div>
      </div>
    </div>

    <!-- Annotate panel -->
    <div class="panel-annotate" id="panel-annotate">
      <div class="tool-section">
        <div class="tool-section-title">Tool</div>
        <div style="display:flex;gap:6px;">
          <button class="tool-btn active" id="btn-paint" onclick="setTool('paint')">Paint</button>
          <button class="tool-btn" id="btn-erase" onclick="setTool('erase')">Erase</button>
          <button class="tool-btn" id="btn-fill" onclick="setTool('fill')">Fill</button>
        </div>
      </div>

      <div class="tool-section">
        <div class="ctrl-row">
          <label>
            Brush Size
            <span id="brush-size-val">5</span>vox
          </label>
          <input type="range" id="brush-size" min="0" max="40" step="1" value="5" />
        </div>
        <div class="ctrl-row">
          <label>
            Opacity
            <span id="brush-opacity-val">70</span>%
          </label>
          <input type="range" id="brush-opacity" min="0" max="100" value="70" />
        </div>
      </div>

      <div class="tool-section">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <div class="tool-section-title" style="margin-bottom:0;">Layers</div>
          <div style="display:flex;gap:4px;">
            <button class="tool-btn small-btn" id="btn-new-nodule" onclick="addInstance('nodule')" title="New nodule instance [N]">+ Nodule <kbd style="font-size:9px;opacity:0.6;font-family:monospace;">N</kbd></button>
            <button class="tool-btn small-btn" onclick="addCustomLayer()">+ Layer</button>
          </div>
        </div>
        <div id="layer-list"></div>
        <div id="nodule-nav" style="display:none;margin-top:6px;display:flex;align-items:center;gap:4px;">
          <button class="tool-btn small-btn" id="btn-prev-nodule" onclick="prevNodule()" title="Previous nodule [[]" style="flex:1;">&#8592; <kbd style="font-size:9px;opacity:0.6;font-family:monospace;">[</kbd></button>
          <span id="nodule-nav-label" style="font-size:11px;color:#aaa;white-space:nowrap;flex:0 0 auto;text-align:center;min-width:60px;"></span>
          <button class="tool-btn small-btn" id="btn-next-nodule" onclick="nextNodule()" title="Next nodule []]" style="flex:1;"><kbd style="font-size:9px;opacity:0.6;font-family:monospace;">]</kbd> &#8594;</button>
        </div>
      </div>

      <div class="tool-section">
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button class="tool-btn small-btn" onclick="doUndo()">Undo</button>
          <button class="tool-btn small-btn" onclick="saveAnnotation()">Save</button>
          <button class="tool-btn small-btn" onclick="clearLayer()">Clear Layer</button>
        </div>
      </div>
    </div>

    <!-- Review section -->
    <div class="tool-section" id="review-section">
      <div class="tool-section-title">Review</div>
      <div id="ann-review-status" class="review-badge annotated">annotated</div>
      <div style="display:flex;gap:6px;margin-top:8px;">
        <button class="tool-btn small-btn" id="btn-accept-ann" onclick="acceptAnnotation()">Accept</button>
        <button class="tool-btn small-btn btn-danger" id="btn-return-ann" onclick="openReturnDialog()">Return</button>
      </div>
      <div id="ann-review-feedback"></div>

      <div class="tool-section-title" style="margin-top:12px;">Job Status</div>
      <div id="job-status-badge" style="font-size:12px;color:#aaa;margin-bottom:6px;"></div>
      <div id="job-status-buttons" style="display:flex;gap:6px;flex-wrap:wrap;"></div>
    </div>

    <!-- Form panel (shown only when job has annotation_form) -->
    <div class="panel-form" id="panel-form">
      <div class="tool-section">
        <div class="tool-section-title">Annotation Form</div>
        <div id="form-fields-container" style="display:flex;flex-direction:column;gap:10px;margin-top:6px;"></div>
        <div id="form-save-feedback" style="font-size:11px;color:#66bb6a;margin-top:6px;"></div>
        <button class="tool-btn" id="btn-save-form" onclick="saveFormResponse()" style="margin-top:8px;width:100%">Save Form</button>
      </div>
    </div>
  </div>
</div>

<div id="viewer-hint">View mode · Scroll=Zoom · Drag=Pan (when zoomed) · Ctrl+hover=HU</div>

<!-- Return annotation dialog -->
<div id="return-dialog">
  <div class="dialog-box">
    <h3>Return Annotation</h3>
    <p>Are you sure you want to return this annotation for revision?</p>
    <div class="dialog-actions">
      <button class="btn-secondary" onclick="closeReturnDialog()">Cancel</button>
      <button class="btn-danger" onclick="confirmReturn()">Return</button>
    </div>
  </div>
</div>
"""

    viewer_js = f"""
<script>
(function() {{
  if (window.__viewerInitialized) return;
  window.__viewerInitialized = true;

  {js_constants}

  // ── State ──────────────────────────────────────────────────────────────────

  let shape = [1, 1, 1];
  const cache = new Map();  // "axis_idx" → blob URL

  const annVoxels = new Map();  // Map<layerId, Map<"vi0,vi1,vi2", r_vox>>
  const undoStack = [];         // [{{ops: [{{layerId, key, prev}}]}}]

  const DEFAULT_LAYERS = [
    {{ id:'nodule', name:'Nodule',  color:'#ff4444' }},
    {{ id:'lung',   name:'Lung',    color:'#4499ff' }},
    {{ id:'vessel', name:'Vessel',  color:'#44dd88' }},
    {{ id:'airway', name:'Airway',  color:'#ffcc44' }},
    {{ id:'pleura', name:'Pleura',  color:'#ff88cc' }},
    {{ id:'other',  name:'Other',   color:'#bb88ff' }},
  ];

  const _baseLayers = JOB_LAYER_PRESET.length > 0 ? JOB_LAYER_PRESET : DEFAULT_LAYERS;
  const annState = {{
    mode:        'view',
    tool:        'paint',
    brushSize:   5,
    opacity:     0.70,
    activeLayer: _baseLayers[0]?.id ?? 'nodule',
    layers:      _baseLayers.map(l => ({{ ...l, visible: true, parentId: null, instanceNum: null }})),
  }};

  // Returns how many instances of parentId already exist (for numbering)
  function _countInstances(parentId) {{
    return annState.layers.filter(l => l.parentId === parentId).length;
  }}

  function addInstance(parentId) {{
    const parent = annState.layers.find(l => l.id === parentId);
    if (!parent) return;
    const num = _countInstances(parentId) + 1;
    const id = parentId + '_inst_' + Date.now();
    annState.layers.push({{
      id,
      name: parent.name + ' ' + num,
      color: parent.color,
      visible: true,
      parentId,
      instanceNum: num,
    }});
    annState.activeLayer = id;
    renderLayerList();
  }}

  function removeLayer(layerId) {{
    const idx = annState.layers.findIndex(l => l.id === layerId);
    if (idx === -1) return;
    // Remove voxels for this layer (push to undo)
    const voxMap = annVoxels.get(layerId);
    if (voxMap && voxMap.size > 0) {{
      const ops = [];
      for (const [key, r] of voxMap.entries()) ops.push({{ layerId, key, prev: r }});
      voxMap.clear();
      undoStack.push({{ ops }});
    }}
    annVoxels.delete(layerId);
    annState.layers.splice(idx, 1);
    // Renumber siblings
    const parent = annState.layers.find(l => l.id === annState.layers[idx]?.parentId);
    if (parent) _renumberInstances(parent.id);
    if (annState.activeLayer === layerId) {{
      annState.activeLayer = annState.layers[Math.min(idx, annState.layers.length - 1)]?.id ?? '';
    }}
    rerenderCanvas(0); rerenderCanvas(1); rerenderCanvas(2);
    renderLayerList();
  }}

  function _renumberInstances(parentId) {{
    let n = 1;
    const parent = annState.layers.find(l => l.id === parentId);
    if (!parent) return;
    for (const l of annState.layers) {{
      if (l.parentId === parentId) {{
        l.instanceNum = n;
        l.name = parent.name + ' ' + n;
        n++;
      }}
    }}
  }}

  // Per-axis zoom/pan state
  const zoomState = [
    {{ scale: 1, px: 0, py: 0 }},
    {{ scale: 1, px: 0, py: 0 }},
    {{ scale: 1, px: 0, py: 0 }},
  ];

  // ── Coordinate helpers ────────────────────────────────────────────────────

  function normToVoxel(nx, ny, axis, sliceIdx) {{
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];
    const round = Math.round;
    if (axis === 0) return [sliceIdx, round(nx*(D1-1)), (D2-1)-round(ny*(D2-1))];
    if (axis === 1) return [round(nx*(D0-1)), sliceIdx, (D2-1)-round(ny*(D2-1))];
    /* axis 2 */   return [round(nx*(D0-1)), (D1-1)-round(ny*(D1-1)), sliceIdx];
  }}

  function voxelToNorm(vi0, vi1, vi2, axis) {{
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];
    if (axis === 0) return {{ s: vi0, nx: vi1/(D1-1), ny: (D2-1-vi2)/(D2-1) }};
    if (axis === 1) return {{ s: vi1, nx: vi0/(D0-1), ny: (D2-1-vi2)/(D2-1) }};
    /* axis 2 */   return {{ s: vi2, nx: vi0/(D0-1), ny: (D1-1-vi1)/(D1-1) }};
  }}

  function dCol(axis) {{
    return axis === 0 ? shape[1] : shape[0];
  }}

  // ── Slice rendering ───────────────────────────────────────────────────────

  function showSlice(axis, idx) {{
    const key = axis + '_' + idx;
    const img = document.getElementById('img-' + axis);
    const url = cache.get(key);
    if (url) {{
      img.src = url;
    }}
    document.getElementById('idx-' + axis).textContent = idx;
    clearFillPreview(axis);
    rerenderCanvas(axis);
  }}

  function syncCanvasSize(axis) {{
    const wrap = document.getElementById('wrap-' + axis);
    const canvas = document.getElementById('draw-' + axis);
    const preview = document.getElementById('preview-' + axis);
    canvas.width  = wrap.clientWidth;
    canvas.height = wrap.clientHeight;
    preview.width  = wrap.clientWidth;
    preview.height = wrap.clientHeight;
  }}

  // ── Canvas rendering ──────────────────────────────────────────────────────

  function rerenderCanvas(axis) {{
    const canvas = document.getElementById('draw-' + axis);
    // Ensure canvas has proper dimensions (may be 0 until first layout)
    if (canvas.width === 0 || canvas.height === 0) syncCanvasSize(axis);
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const sliderEl = document.getElementById('slider-' + axis);
    const sliceIdx = parseInt(sliderEl.value);

    const img = document.getElementById('img-' + axis);
    const wrap = document.getElementById('wrap-' + axis);
    const wrapRect = wrap.getBoundingClientRect();
    const imgRect  = img.getBoundingClientRect();

    const offX = imgRect.left - wrapRect.left;
    const offY = imgRect.top  - wrapRect.top;
    const imgW = imgRect.width;
    const imgH = imgRect.height;

    if (imgW <= 0 || imgH <= 0) return;

    // Draw all visible layers onto offscreen canvas then composite
    const offscreen = new OffscreenCanvas(canvas.width, canvas.height);
    const octx = offscreen.getContext('2d');

    for (const layer of annState.layers) {{
      if (!layer.visible) continue;
      const voxMap = annVoxels.get(layer.id);
      if (!voxMap || voxMap.size === 0) continue;

      octx.fillStyle = layer.color;
      const dc = dCol(axis);

      for (const [keyStr, r_vox] of voxMap.entries()) {{
        const parts = keyStr.split(',');
        const vi0 = parseInt(parts[0]);
        const vi1 = parseInt(parts[1]);
        const vi2 = parseInt(parts[2]);

        const proj = voxelToNorm(vi0, vi1, vi2, axis);
        if (proj.s !== sliceIdx) continue;

        const cx = offX + proj.nx * imgW;
        const cy = offY + proj.ny * imgH;
        const r  = Math.max(0.5, (r_vox / dc) * imgW);

        octx.beginPath();
        octx.arc(cx, cy, r, 0, Math.PI * 2);
        octx.fill();
      }}
    }}

    ctx.globalAlpha = annState.opacity;
    ctx.drawImage(offscreen, 0, 0);
    ctx.globalAlpha = 1.0;

    // Draw instance number labels at each instance layer's centroid on this slice
    for (const layer of annState.layers) {{
      if (!layer.visible || layer.instanceNum === null) continue;
      const voxMap = annVoxels.get(layer.id);
      if (!voxMap || voxMap.size === 0) continue;

      let sumX = 0, sumY = 0, count = 0;
      let maxR = 0;
      for (const [keyStr, r_vox] of voxMap.entries()) {{
        const parts = keyStr.split(',');
        const proj = voxelToNorm(parseInt(parts[0]), parseInt(parts[1]), parseInt(parts[2]), axis);
        if (proj.s !== sliceIdx) continue;
        sumX += offX + proj.nx * imgW;
        sumY += offY + proj.ny * imgH;
        if (r_vox > maxR) maxR = r_vox;
        count++;
      }}
      if (count === 0) continue;

      const cx = sumX / count;
      const cy = sumY / count;
      const label = String(layer.instanceNum);
      const fontSize = Math.max(11, Math.min(22, Math.max(1, (maxR / dCol(axis)) * imgW) * 1.4));

      ctx.font = `bold ${{fontSize}}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      // Dark outline for legibility on any background
      ctx.lineWidth = Math.max(2, fontSize * 0.2);
      ctx.strokeStyle = 'rgba(0,0,0,0.85)';
      ctx.strokeText(label, cx, cy);
      ctx.fillStyle = layer.color;
      ctx.fillText(label, cx, cy);
    }}
  }}

  // ── Brush painting ────────────────────────────────────────────────────────

  let currentStrokeOps = null;

  function paintVoxelCircle(cv0, cv1, cv2, r_vox, erase, layerId) {{
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];
    if (!annVoxels.has(layerId)) annVoxels.set(layerId, new Map());
    const voxMap = annVoxels.get(layerId);

    const ceil = Math.ceil;
    for (let da = -ceil(r_vox); da <= ceil(r_vox); da++) {{
      for (let db = -ceil(r_vox); db <= ceil(r_vox); db++) {{
        if (da*da + db*db > r_vox*r_vox) continue;

        let vi0, vi1, vi2;
        // cv0,cv1,cv2 is the center voxel for the active slice axis
        // We need to figure out which dimensions are the "in-plane" ones
        // cv0=vi0_center, cv1=vi1_center, cv2=vi2_center already
        // but the brush offsets da,db apply to the in-plane dims
        // Encoding: we pass the full center voxel, and da/db is in the
        // coordinate ordering based on the current axis context.
        // This function is axis-agnostic: callers compute the correct da/db mapping.
        vi0 = cv0 + da;
        vi1 = cv1 + db;
        vi2 = cv2;

        // This needs to be called with the proper axis-aware offsets
        // The caller sets up da/db correctly — see paintAtPos below
        if (vi0 < 0 || vi0 >= D0 || vi1 < 0 || vi1 >= D1 || vi2 < 0 || vi2 >= D2) continue;

        const key = vi0 + ',' + vi1 + ',' + vi2;
        const prev = voxMap.get(key);

        if (erase) {{
          if (prev !== undefined) {{
            voxMap.delete(key);
            if (currentStrokeOps) currentStrokeOps.push({{ layerId, key, prev }});
          }}
        }} else {{
          voxMap.set(key, r_vox);
          if (currentStrokeOps && prev !== r_vox) {{
            currentStrokeOps.push({{ layerId, key, prev }});
          }}
        }}
      }}
    }}
  }}

  function paintAtPos(nx, ny, axis, sliceIdx, erase, layerId) {{
    const r_vox = annState.brushSize; // direct voxel radius; 0 = single voxel
    const voxel = normToVoxel(nx, ny, axis, sliceIdx);
    const vi0 = voxel[0], vi1 = voxel[1], vi2 = voxel[2];
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];

    if (!annVoxels.has(layerId)) annVoxels.set(layerId, new Map());
    const voxMap = annVoxels.get(layerId);

    const ceil = Math.ceil;
    const ceil_r = ceil(r_vox);

    for (let da = -ceil_r; da <= ceil_r; da++) {{
      for (let db = -ceil_r; db <= ceil_r; db++) {{
        if (da*da + db*db > r_vox*r_vox) continue;

        let nvi0, nvi1, nvi2;
        if (axis === 0) {{
          nvi0 = vi0; nvi1 = vi1 + da; nvi2 = vi2 + db;
        }} else if (axis === 1) {{
          nvi0 = vi0 + da; nvi1 = vi1; nvi2 = vi2 + db;
        }} else {{
          nvi0 = vi0 + da; nvi1 = vi1 + db; nvi2 = vi2;
        }}

        if (nvi0 < 0 || nvi0 >= D0 || nvi1 < 0 || nvi1 >= D1 || nvi2 < 0 || nvi2 >= D2) continue;

        const key = nvi0 + ',' + nvi1 + ',' + nvi2;
        const prev = voxMap.get(key);

        if (erase) {{
          if (prev !== undefined) {{
            voxMap.delete(key);
            if (currentStrokeOps) currentStrokeOps.push({{ layerId, key, prev }});
          }}
        }} else {{
          voxMap.set(key, r_vox);
          if (currentStrokeOps && prev !== r_vox) {{
            currentStrokeOps.push({{ layerId, key, prev }});
          }}
        }}
      }}
    }}
  }}

  // ── Flood fill ────────────────────────────────────────────────────────────

  async function floodFill(axis, sliceIdx, startNx, startNy, layerId) {{
    const startVoxel = normToVoxel(startNx, startNy, axis, sliceIdx);
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];

    // Get the image element to read pixel brightness
    const img = document.getElementById('img-' + axis);
    const tmpCanvas = document.createElement('canvas');
    tmpCanvas.width  = img.naturalWidth  || 256;
    tmpCanvas.height = img.naturalHeight || 256;
    const tctx = tmpCanvas.getContext('2d');
    tctx.drawImage(img, 0, 0, tmpCanvas.width, tmpCanvas.height);
    const imageData = tctx.getImageData(0, 0, tmpCanvas.width, tmpCanvas.height);
    const pixels = imageData.data;

    const imgW = tmpCanvas.width;
    const imgH = tmpCanvas.height;

    function pixelAt(px, py) {{
      if (px < 0 || px >= imgW || py < 0 || py >= imgH) return -1;
      const i = (py * imgW + px) * 4;
      return pixels[i]; // grayscale: R == G == B
    }}

    function voxelToImgPx(vi0, vi1, vi2) {{
      const norm = voxelToNorm(vi0, vi1, vi2, axis);
      return {{
        px: Math.round(norm.nx * (imgW - 1)),
        py: Math.round(norm.ny * (imgH - 1)),
      }};
    }}

    const startPx = voxelToImgPx(startVoxel[0], startVoxel[1], startVoxel[2]);
    const seedBrightness = pixelAt(startPx.px, startPx.py);
    const TOLERANCE = 15;

    if (!annVoxels.has(layerId)) annVoxels.set(layerId, new Map());
    const voxMap = annVoxels.get(layerId);

    currentStrokeOps = [];
    const visited = new Set();
    const queue = [startVoxel];
    const MAX_FILL = 200000;
    const fillDeadline = performance.now() + 500; // max 500ms

    while (queue.length > 0 && visited.size < MAX_FILL && performance.now() < fillDeadline) {{
      const [vi0, vi1, vi2] = queue.shift();
      if (vi0 < 0 || vi0 >= D0 || vi1 < 0 || vi1 >= D1 || vi2 < 0 || vi2 >= D2) continue;
      if (proj_slice(vi0, vi1, vi2, axis) !== sliceIdx) continue;

      const key = vi0 + ',' + vi1 + ',' + vi2;
      if (visited.has(key)) continue;
      visited.add(key);

      const pxPos = voxelToImgPx(vi0, vi1, vi2);
      const bright = pixelAt(pxPos.px, pxPos.py);
      if (bright < 0) continue;
      if (Math.abs(bright - seedBrightness) > TOLERANCE) continue;

      // Add voxel
      const prev = voxMap.get(key);
      voxMap.set(key, 1);
      if (prev !== 1) currentStrokeOps.push({{ layerId, key, prev }});

      // Queue neighbors (4-connected in the 2 in-plane dims)
      const neighbors = getInPlaneNeighbors(vi0, vi1, vi2, axis);
      for (const n of neighbors) {{
        const nkey = n[0] + ',' + n[1] + ',' + n[2];
        if (!visited.has(nkey)) queue.push(n);
      }}
    }}

    if (currentStrokeOps.length > 0) {{
      undoStack.push({{ ops: currentStrokeOps }});
    }}
    currentStrokeOps = null;

    rerenderCanvas(0);
    rerenderCanvas(1);
    rerenderCanvas(2);
  }}

  // ── Fill preview ──────────────────────────────────────────────────────────

  let _fillPreviewTimer = null;

  function clearFillPreview(axis) {{
    const pc = document.getElementById('preview-' + axis);
    if (pc) {{
      const ctx = pc.getContext('2d');
      ctx.clearRect(0, 0, pc.width, pc.height);
    }}
  }}

  function clearAllFillPreviews() {{
    clearFillPreview(0);
    clearFillPreview(1);
    clearFillPreview(2);
  }}

  function computeFillPreviewVoxels(axis, sliceIdx, startNx, startNy) {{
    const D0 = shape[0], D1 = shape[1], D2 = shape[2];
    const startVoxel = normToVoxel(startNx, startNy, axis, sliceIdx);

    const img = document.getElementById('img-' + axis);
    const tmpCanvas = document.createElement('canvas');
    tmpCanvas.width  = img.naturalWidth  || 256;
    tmpCanvas.height = img.naturalHeight || 256;
    const tctx = tmpCanvas.getContext('2d');
    tctx.drawImage(img, 0, 0, tmpCanvas.width, tmpCanvas.height);
    const imageData = tctx.getImageData(0, 0, tmpCanvas.width, tmpCanvas.height);
    const pixels = imageData.data;
    const imgW = tmpCanvas.width;
    const imgH = tmpCanvas.height;

    function pixelAt(px, py) {{
      if (px < 0 || px >= imgW || py < 0 || py >= imgH) return -1;
      return pixels[(py * imgW + px) * 4];
    }}
    function voxelToImgPx(vi0, vi1, vi2) {{
      const norm = voxelToNorm(vi0, vi1, vi2, axis);
      return {{ px: Math.round(norm.nx * (imgW-1)), py: Math.round(norm.ny * (imgH-1)) }};
    }}

    const startPx = voxelToImgPx(startVoxel[0], startVoxel[1], startVoxel[2]);
    const seedBrightness = pixelAt(startPx.px, startPx.py);
    const TOLERANCE = 15;

    const visited = new Set();
    const result  = new Set();
    const queue   = [startVoxel];
    const MAX_VOXELS = 50000;
    const deadline = performance.now() + 80; // max 80ms

    while (queue.length > 0 && result.size < MAX_VOXELS && performance.now() < deadline) {{
      const [vi0, vi1, vi2] = queue.shift();
      if (vi0 < 0 || vi0 >= D0 || vi1 < 0 || vi1 >= D1 || vi2 < 0 || vi2 >= D2) continue;
      if (proj_slice(vi0, vi1, vi2, axis) !== sliceIdx) continue;
      const key = vi0 + ',' + vi1 + ',' + vi2;
      if (visited.has(key)) continue;
      visited.add(key);
      const pxPos = voxelToImgPx(vi0, vi1, vi2);
      const bright = pixelAt(pxPos.px, pxPos.py);
      if (bright < 0 || Math.abs(bright - seedBrightness) > TOLERANCE) continue;
      result.add(key);
      for (const n of getInPlaneNeighbors(vi0, vi1, vi2, axis)) {{
        const nkey = n[0] + ',' + n[1] + ',' + n[2];
        if (!visited.has(nkey)) queue.push(n);
      }}
    }}
    return result;
  }}

  function renderFillPreview(axis, voxelSet) {{
    const pc = document.getElementById('preview-' + axis);
    const ctx = pc.getContext('2d');
    ctx.clearRect(0, 0, pc.width, pc.height);

    if (voxelSet.size === 0) return;

    const layer = annState.layers.find(l => l.id === annState.activeLayer);
    const color = layer ? layer.color : '#ffffff';

    const img  = document.getElementById('img-' + axis);
    const wrap = document.getElementById('wrap-' + axis);
    const wrapRect = wrap.getBoundingClientRect();
    const imgRect  = img.getBoundingClientRect();
    const offX = imgRect.left - wrapRect.left;
    const offY = imgRect.top  - wrapRect.top;
    const imgW = imgRect.width;
    const imgH = imgRect.height;
    if (imgW <= 0 || imgH <= 0) return;

    // Draw preview as a solid translucent fill
    const offscreen = new OffscreenCanvas(pc.width, pc.height);
    const octx = offscreen.getContext('2d');
    octx.fillStyle = color;

    for (const keyStr of voxelSet) {{
      const parts = keyStr.split(',');
      const proj = voxelToNorm(parseInt(parts[0]), parseInt(parts[1]), parseInt(parts[2]), axis);
      const cx = offX + proj.nx * imgW;
      const cy = offY + proj.ny * imgH;
      octx.fillRect(cx - 1, cy - 1, 3, 3);
    }}

    // Composite at 55% opacity with a white flicker rim for visibility
    ctx.globalAlpha = 0.55;
    ctx.drawImage(offscreen, 0, 0);
    ctx.globalAlpha = 1.0;

    // Draw a 1px outline around the region for clarity
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 1;
    ctx.globalAlpha = 0.7;
    for (const keyStr of voxelSet) {{
      const parts = keyStr.split(',');
      const vi0 = parseInt(parts[0]), vi1 = parseInt(parts[1]), vi2 = parseInt(parts[2]);
      const proj = voxelToNorm(vi0, vi1, vi2, axis);
      const cx = offX + proj.nx * imgW;
      const cy = offY + proj.ny * imgH;
      // Only draw outline pixels at the boundary (check if any neighbor is NOT in set)
      let isBoundary = false;
      for (const n of getInPlaneNeighbors(vi0, vi1, vi2, axis)) {{
        if (!voxelSet.has(n[0] + ',' + n[1] + ',' + n[2])) {{ isBoundary = true; break; }}
      }}
      if (isBoundary) {{
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(cx - 0.5, cy - 0.5, 2, 2);
      }}
    }}
    ctx.globalAlpha = 1.0;
  }}

  function scheduleFillPreview(axis, sliceIdx, nx, ny) {{
    if (_fillPreviewTimer) clearTimeout(_fillPreviewTimer);
    _fillPreviewTimer = setTimeout(() => {{
      _fillPreviewTimer = null;
      const voxels = computeFillPreviewVoxels(axis, sliceIdx, nx, ny);
      renderFillPreview(axis, voxels);
    }}, 60);
  }}

  function proj_slice(vi0, vi1, vi2, axis) {{
    if (axis === 0) return vi0;
    if (axis === 1) return vi1;
    return vi2;
  }}

  function getInPlaneNeighbors(vi0, vi1, vi2, axis) {{
    if (axis === 0) return [
      [vi0, vi1+1, vi2], [vi0, vi1-1, vi2],
      [vi0, vi1, vi2+1], [vi0, vi1, vi2-1],
    ];
    if (axis === 1) return [
      [vi0+1, vi1, vi2], [vi0-1, vi1, vi2],
      [vi0, vi1, vi2+1], [vi0, vi1, vi2-1],
    ];
    return [
      [vi0+1, vi1, vi2], [vi0-1, vi1, vi2],
      [vi0, vi1+1, vi2], [vi0, vi1-1, vi2],
    ];
  }}

  // ── Undo ─────────────────────────────────────────────────────────────────

  function doUndo() {{
    const entry = undoStack.pop();
    if (!entry) return;
    for (const op of entry.ops.slice().reverse()) {{
      const voxMap = annVoxels.get(op.layerId);
      if (!voxMap) continue;
      if (op.prev === undefined) {{
        voxMap.delete(op.key);
      }} else {{
        voxMap.set(op.key, op.prev);
      }}
    }}
    rerenderCanvas(0);
    rerenderCanvas(1);
    rerenderCanvas(2);
  }}

  // ── Zoom/pan ──────────────────────────────────────────────────────────────

  function applyTransform(axis) {{
    const zs = zoomState[axis];
    const img = document.getElementById('img-' + axis);
    img.style.transform = `translate(${{zs.px}}px,${{zs.py}}px) scale(${{zs.scale}})`;
    rerenderCanvas(axis);
  }}

  function initZoomPan(axis) {{
    const wrap = document.getElementById('wrap-' + axis);
    let isDragging = false;
    let dragStart = {{ x: 0, y: 0 }};
    let panStart  = {{ x: 0, y: 0 }};

    wrap.addEventListener('wheel', (e) => {{
      e.preventDefault();
      const zs = zoomState[axis];
      const rect = wrap.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;

      const oldScale = zs.scale;
      const delta = e.deltaY > 0 ? -0.15 : 0.15;
      zs.scale = Math.max(1, Math.min(15, zs.scale + delta * zs.scale));

      if (zs.scale === 1) {{
        zs.px = 0; zs.py = 0;
      }} else {{
        const ratio = zs.scale / oldScale;
        zs.px = mx - ratio * (mx - zs.px);
        zs.py = my - ratio * (my - zs.py);
      }}
      applyTransform(axis);
    }}, {{ passive: false }});

    wrap.addEventListener('mousedown', (e) => {{
      if (e.button !== 0) return;
      if (annState.mode === 'view' && zoomState[axis].scale > 1) {{
        isDragging = true;
        dragStart = {{ x: e.clientX, y: e.clientY }};
        panStart  = {{ x: zoomState[axis].px, y: zoomState[axis].py }};
        e.preventDefault();
      }}
    }});

    window.addEventListener('mousemove', (e) => {{
      if (!isDragging) return;
      const zs = zoomState[axis];
      zs.px = panStart.x + (e.clientX - dragStart.x);
      zs.py = panStart.y + (e.clientY - dragStart.y);
      applyTransform(axis);
    }});

    window.addEventListener('mouseup', () => {{
      isDragging = false;
    }});

    wrap.addEventListener('dblclick', (e) => {{
      if (annState.mode !== 'view') return;
      const zs = zoomState[axis];
      zs.scale = 1; zs.px = 0; zs.py = 0;
      applyTransform(axis);
    }});
  }}

  // ── Image controls ────────────────────────────────────────────────────────

  function initImageControls() {{
    const bSlider = document.getElementById('ctrl-brightness');
    const cSlider = document.getElementById('ctrl-contrast');
    const bVal    = document.getElementById('brightness-val');
    const cVal    = document.getElementById('contrast-val');

    function applyFilter() {{
      const b = bSlider.value;
      const c = cSlider.value;
      bVal.textContent = b;
      cVal.textContent = c;
      for (let ax = 0; ax < 3; ax++) {{
        document.getElementById('img-' + ax).style.filter =
          `brightness(${{b}}%) contrast(${{c}}%)`;
      }}
    }}

    bSlider.addEventListener('input', applyFilter);
    cSlider.addEventListener('input', applyFilter);

    document.getElementById('ctrl-reset-btn').addEventListener('click', () => {{
      bSlider.value = 100;
      cSlider.value = 100;
      applyFilter();
    }});
  }}

  // ── Annotation mode setup ─────────────────────────────────────────────────

  function initAnnotation() {{
    for (let axis = 0; axis < 3; axis++) {{
      setupAnnotationEvents(axis);
    }}

    // Brush size
    const bsSlider = document.getElementById('brush-size');
    bsSlider.addEventListener('input', () => {{
      annState.brushSize = parseInt(bsSlider.value);
      document.getElementById('brush-size-val').textContent = bsSlider.value;
    }});

    // Opacity
    const opSlider = document.getElementById('brush-opacity');
    opSlider.addEventListener('input', () => {{
      annState.opacity = parseInt(opSlider.value) / 100;
      document.getElementById('brush-opacity-val').textContent = opSlider.value;
      rerenderCanvas(0);
      rerenderCanvas(1);
      rerenderCanvas(2);
    }});

    renderLayerList();
  }}

  function setupAnnotationEvents(axis) {{
    const wrap = document.getElementById('wrap-' + axis);
    const canvas = document.getElementById('draw-' + axis);
    let isPainting = false;

    canvas.addEventListener('mousedown', (e) => {{
      if (annState.mode !== 'annotate') return;
      if (e.button !== 0) return;

      const sliceIdx = parseInt(document.getElementById('slider-' + axis).value);
      const pos = getCanvasNorm(e, canvas, axis);

      if (annState.tool === 'fill') {{
        clearFillPreview(axis);
        floodFill(axis, sliceIdx, pos.nx, pos.ny, annState.activeLayer);
        return;
      }}

      isPainting = true;
      currentStrokeOps = [];
      const erase = annState.tool === 'erase';
      paintAtPos(pos.nx, pos.ny, axis, sliceIdx, erase, annState.activeLayer);
      rerenderCanvas(axis);
    }});

    canvas.addEventListener('mousemove', (e) => {{
      if (annState.mode !== 'annotate') return;

      const sliceIdx = parseInt(document.getElementById('slider-' + axis).value);
      const pos = getCanvasNorm(e, canvas, axis);

      if (annState.tool === 'fill') {{
        scheduleFillPreview(axis, sliceIdx, pos.nx, pos.ny);
        return;
      }}

      if (!isPainting) return;
      const erase = annState.tool === 'erase';
      paintAtPos(pos.nx, pos.ny, axis, sliceIdx, erase, annState.activeLayer);
      rerenderCanvas(axis);
    }});

    canvas.addEventListener('mouseleave', () => {{
      clearFillPreview(axis);
    }});

    window.addEventListener('mouseup', () => {{
      if (isPainting && currentStrokeOps && currentStrokeOps.length > 0) {{
        undoStack.push({{ ops: currentStrokeOps }});
        currentStrokeOps = null;
      }}
      isPainting = false;
    }});
  }}

  function getCanvasNorm(e, canvas, axis) {{
    const img = document.getElementById('img-' + axis);
    const imgRect = img.getBoundingClientRect();
    const nx = (e.clientX - imgRect.left) / imgRect.width;
    const ny = (e.clientY - imgRect.top)  / imgRect.height;
    return {{ nx: Math.max(0, Math.min(1, nx)), ny: Math.max(0, Math.min(1, ny)) }};
  }}

  // ── Layer list ────────────────────────────────────────────────────────────

  function renderLayerList() {{
    const container = document.getElementById('layer-list');
    container.innerHTML = '';

    for (const layer of annState.layers) {{
      const isInstance = !!layer.parentId;
      const item = document.createElement('div');
      item.className = 'layer-item' +
        (layer.id === annState.activeLayer ? ' active' : '') +
        (isInstance ? ' instance-layer' : '');

      // Build right-side controls
      const visIcon = layer.visible ? '👁' : '○';
      const addBtn  = !isInstance
        ? `<span class="layer-add-instance" title="Add instance">+</span>`
        : '';
      const delBtn  = isInstance
        ? `<span class="layer-remove" title="Remove instance">×</span>`
        : '';

      item.innerHTML = `
        <div class="layer-color-swatch" style="background:${{layer.color}};"></div>
        <span style="flex:1;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"
              title="${{layer.name}}">${{layer.name}}</span>
        ${{addBtn}}
        <span class="layer-vis-toggle ${{layer.visible ? '' : 'hidden'}}" title="Toggle visibility">${{visIcon}}</span>
        ${{delBtn}}
      `;

      item.addEventListener('click', (e) => {{
        if (e.target.classList.contains('layer-vis-toggle')) {{
          layer.visible = !layer.visible;
          renderLayerList();
          rerenderCanvas(0); rerenderCanvas(1); rerenderCanvas(2);
        }} else if (e.target.classList.contains('layer-add-instance')) {{
          addInstance(layer.id);
        }} else if (e.target.classList.contains('layer-remove')) {{
          removeLayer(layer.id);
        }} else {{
          annState.activeLayer = layer.id;
          renderLayerList();
        }}
      }});
      container.appendChild(item);
    }}

    // Show "+ Nodule" quick button only when a nodule base layer exists
    const quickBtn = document.getElementById('btn-new-nodule');
    if (quickBtn) {{
      quickBtn.style.display = annState.layers.some(l => l.id === 'nodule') ? '' : 'none';
    }}
    _updateNoduleNav();
  }}

  // ── Nodule navigation ────────────────────────────────────────────────────

  function _noduleInstances() {{
    return annState.layers.filter(l => l.parentId === 'nodule');
  }}

  function jumpToInstance(layerId) {{
    annState.activeLayer = layerId;
    renderLayerList();

    // Compute centroid from painted voxels
    const voxMap = annVoxels.get(layerId);
    if (!voxMap || voxMap.size === 0) return;

    let s0 = 0, s1 = 0, s2 = 0, n = 0;
    for (const keyStr of voxMap.keys()) {{
      const p = keyStr.split(',');
      s0 += parseInt(p[0]); s1 += parseInt(p[1]); s2 += parseInt(p[2]);
      n++;
    }}
    const vi0 = Math.round(s0 / n);
    const vi1 = Math.round(s1 / n);
    const vi2 = Math.round(s2 / n);

    // Move all three sliders to the centroid slice
    [vi0, vi1, vi2].forEach((idx, ax) => {{
      const slider = document.getElementById('slider-' + ax);
      slider.value = idx;
      showSlice(ax, idx);
    }});
  }}

  function _updateNoduleNav() {{
    const instances = _noduleInstances();
    const nav = document.getElementById('nodule-nav');
    const label = document.getElementById('nodule-nav-label');
    if (!nav || !label) return;
    if (instances.length === 0) {{ nav.style.display = 'none'; return; }}
    nav.style.display = 'flex';
    const idx = instances.findIndex(l => l.id === annState.activeLayer);
    const pos = idx >= 0 ? idx + 1 : '–';
    label.textContent = pos + ' / ' + instances.length;
  }}

  function nextNodule() {{
    const instances = _noduleInstances();
    if (instances.length === 0) return;
    const idx = instances.findIndex(l => l.id === annState.activeLayer);
    const next = instances[(idx + 1) % instances.length];
    jumpToInstance(next.id);
  }}

  function prevNodule() {{
    const instances = _noduleInstances();
    if (instances.length === 0) return;
    const idx = instances.findIndex(l => l.id === annState.activeLayer);
    const prev = instances[(idx - 1 + instances.length) % instances.length];
    jumpToInstance(prev.id);
  }}

  function addCustomLayer() {{
    const id = 'custom_' + Date.now();
    const color = '#' + Math.floor(Math.random()*0xffffff).toString(16).padStart(6,'0');
    const name = prompt('Layer name:', 'Custom') || 'Custom';
    annState.layers.push({{ id, name, color, visible: true, parentId: null, instanceNum: null }});
    annState.activeLayer = id;
    renderLayerList();
  }}

  function clearLayer() {{
    const voxMap = annVoxels.get(annState.activeLayer);
    if (!voxMap) return;
    const ops = [];
    for (const [key, r_vox] of voxMap.entries()) {{
      ops.push({{ layerId: annState.activeLayer, key, prev: r_vox }});
    }}
    voxMap.clear();
    if (ops.length > 0) undoStack.push({{ ops }});
    rerenderCanvas(0);
    rerenderCanvas(1);
    rerenderCanvas(2);
  }}

  // ── Tab switching ─────────────────────────────────────────────────────────

  function switchTab(tab) {{
    const viewBtn  = document.getElementById('tab-view');
    const annBtn   = document.getElementById('tab-annotate');
    const formBtn  = document.getElementById('tab-form');
    const viewPanel = document.getElementById('panel-view');
    const annPanel  = document.getElementById('panel-annotate');
    const formPanel = document.getElementById('panel-form');

    viewBtn.classList.remove('active');
    annBtn.classList.remove('active');
    formBtn.classList.remove('active');
    viewPanel.classList.remove('active');
    annPanel.classList.remove('active');
    formPanel.classList.remove('active');

    if (tab === 'view') {{
      viewBtn.classList.add('active');
      viewPanel.classList.add('active');
      annState.mode = 'view';
    }} else if (tab === 'form') {{
      formBtn.classList.add('active');
      formPanel.classList.add('active');
      annState.mode = 'view';
    }} else {{
      annBtn.classList.add('active');
      annPanel.classList.add('active');
      annState.mode = 'annotate';
    }}
    updateCanvasPointerEvents();
    updateHint();
  }}

  function setTool(tool) {{
    annState.tool = tool;
    document.getElementById('btn-paint').classList.toggle('active', tool === 'paint');
    document.getElementById('btn-erase').classList.toggle('active', tool === 'erase');
    document.getElementById('btn-fill').classList.toggle('active', tool === 'fill');
    if (tool !== 'fill') clearAllFillPreviews();
  }}

  function updateCanvasPointerEvents() {{
    for (let ax = 0; ax < 3; ax++) {{
      const canvas = document.getElementById('draw-' + ax);
      canvas.style.pointerEvents = annState.mode === 'annotate' ? 'auto' : 'none';
    }}
  }}

  function updateHint() {{
    const hint = document.getElementById('viewer-hint');
    if (annState.mode === 'view') {{
      hint.textContent = 'View mode · Scroll=Zoom · Drag=Pan (when zoomed) · Ctrl+hover=HU';
    }} else {{
      hint.textContent = 'Annotate mode · Left-drag=Paint · Right-click=Erase · Ctrl+hover=HU';
    }}
  }}

  // ── HU Tooltip ────────────────────────────────────────────────────────────

  function initHuTooltip() {{
    const tooltip = document.getElementById('hu-tooltip');
    let huDebounceTimer = null;

    for (let axis = 0; axis < 3; axis++) {{
      const wrap = document.getElementById('wrap-' + axis);

      wrap.addEventListener('mousemove', (e) => {{
        if (!e.ctrlKey) {{
          tooltip.style.display = 'none';
          return;
        }}

        clearTimeout(huDebounceTimer);
        huDebounceTimer = setTimeout(async () => {{
          const img = document.getElementById('img-' + axis);
          const imgRect = img.getBoundingClientRect();
          const nx = (e.clientX - imgRect.left) / imgRect.width;
          const ny = (e.clientY - imgRect.top)  / imgRect.height;
          if (nx < 0 || nx > 1 || ny < 0 || ny > 1) return;

          const sliceIdx = parseInt(document.getElementById('slider-' + axis).value);
          const [vi0, vi1, vi2] = normToVoxel(nx, ny, axis, sliceIdx);

          try {{
            const resp = await fetch(
              `${{BACKEND}}/api/annotations/${{ANN_ID}}/voxel-value?vi0=${{vi0}}&vi1=${{vi1}}&vi2=${{vi2}}`,
              {{ headers: AUTH }}
            );
            if (resp.ok) {{
              const data = await resp.json();
              const val = data.value ?? data.hu;
              let dispText;
              if (data.is_normalized) {{
                const huMin = parseFloat(document.getElementById('hu-cal-min')?.value ?? '-1000');
                const huMax = parseFloat(document.getElementById('hu-cal-max')?.value ?? '3000');
                const hu = Math.round(val * (huMax - huMin) + huMin);
                dispText = `HU: ${{hu}}`;
              }} else {{
                dispText = `HU: ${{Math.round(val)}}`;
              }}
              tooltip.textContent = dispText;
              tooltip.style.display = 'block';
              tooltip.style.left = (e.clientX + 14) + 'px';
              tooltip.style.top  = (e.clientY + 8)  + 'px';
            }}
          }} catch (_) {{}}
        }}, 50);
      }});

      wrap.addEventListener('mouseleave', () => {{
        tooltip.style.display = 'none';
      }});
    }}

    document.addEventListener('keyup', (e) => {{
      if (e.key === 'Control') tooltip.style.display = 'none';
    }});
  }}

  // ── Save annotation ───────────────────────────────────────────────────────

  async function saveAnnotation() {{
    const layers = [];
    for (const layer of annState.layers) {{
      const voxMap = annVoxels.get(layer.id);
      if (!voxMap || voxMap.size === 0) continue;

      const voxels = [];
      for (const [key, r_vox] of voxMap.entries()) {{
        const parts = key.split(',');
        voxels.push({{
          vi0: parseInt(parts[0]),
          vi1: parseInt(parts[1]),
          vi2: parseInt(parts[2]),
          r: Math.round(r_vox),
        }});
      }}

      layers.push({{
        id: layer.id,
        name: layer.name,
        color: layer.color,
        voxels,
      }});
    }}

    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}/save-label`,
        {{
          method: 'POST',
          headers: {{ ...AUTH, 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ shape, layers }}),
        }}
      );
      if (resp.ok) {{
        showFeedback('Saved successfully!', '#4db6ac');
      }} else {{
        const err = await resp.json();
        showFeedback('Save failed: ' + (err.detail || resp.statusText), '#ef5350');
      }}
    }} catch (e) {{
      showFeedback('Network error: ' + e.message, '#ef5350');
    }}
  }}

  function showFeedback(msg, color) {{
    const el = document.getElementById('ann-review-feedback');
    el.textContent = msg;
    el.style.color = color;
    setTimeout(() => {{ el.textContent = ''; }}, 3000);
  }}

  // ── Label segment loading ─────────────────────────────────────────────────

  async function loadLabelSegments() {{
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}/label-segments`,
        {{ headers: AUTH }}
      );
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.segments || Object.keys(data.segments).length === 0) return;

      const D0 = shape[0], D1 = shape[1], D2 = shape[2];

      for (const [segId, seg] of Object.entries(data.segments)) {{
        const layerId = seg.id || ('seg_' + segId);
        const existing = annState.layers.find(l => l.id === layerId);
        if (!existing) {{
          annState.layers.push({{
            id: layerId,
            name: seg.name,
            color: seg.color || '#ffffff',
            visible: true,
            isLabel: true,
          }});
        }}

        if (!annVoxels.has(layerId)) annVoxels.set(layerId, new Map());
        const voxMap = annVoxels.get(layerId);

        // Decode voxels_b64 → Uint32Array of flat indices
        const b64 = seg.voxels_b64;
        const bin = atob(b64);
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        const flat = new Uint32Array(bytes.buffer);

        for (let i = 0; i < flat.length; i++) {{
          const fi = flat[i];
          const vi0 = Math.floor(fi / (D1 * D2));
          const vi1 = Math.floor((fi % (D1 * D2)) / D2);
          const vi2 = fi % D2;
          const key = vi0 + ',' + vi1 + ',' + vi2;
          voxMap.set(key, 1);
        }}

        // Yield to event loop occasionally
        if (parseInt(segId) % 3 === 0) {{
          await new Promise(r => setTimeout(r, 0));
        }}
      }}

      renderLayerList();
      rerenderCanvas(0);
      rerenderCanvas(1);
      rerenderCanvas(2);
    }} catch (e) {{
      console.warn('loadLabelSegments error:', e);
    }}
  }}

  // ── Review panel ──────────────────────────────────────────────────────────

  function initReviewPanel() {{
    const reviewSection = document.getElementById('review-section');
    const canReview = ROLE === 'reviewer' || ROLE === 'admin' || ROLE === 'project_manager';
    if (canReview) {{
      reviewSection.style.display = 'block';
    }}

    // Load current review status
    loadAnnotationStatus();
    if (JOB_ID !== null) {{
      loadJobStatus();
    }}
  }}

  // ── Annotation Form ───────────────────────────────────────────────────────

  function initAnnotationForm() {{
    if (!JOB_ANNOTATION_FORM || JOB_ANNOTATION_FORM.length === 0) return;

    // Show the Form tab
    document.getElementById('tab-form').style.display = '';

    const container = document.getElementById('form-fields-container');
    container.innerHTML = '';

    const canEdit = ROLE === 'annotator' || ROLE === 'admin';

    for (const field of JOB_ANNOTATION_FORM) {{
      const wrap = document.createElement('div');
      const lbl = document.createElement('div');
      lbl.className = 'form-field-label';
      lbl.textContent = field.label || field.id;
      wrap.appendChild(lbl);

      const existing = EXISTING_FORM_RESPONSES[field.id];

      if (field.type === 'select') {{
        const sel = document.createElement('select');
        sel.className = 'form-select';
        sel.dataset.fieldId = field.id;
        sel.disabled = !canEdit;
        const blank = document.createElement('option');
        blank.value = '';
        blank.textContent = '— select —';
        sel.appendChild(blank);
        for (const opt of (field.options || [])) {{
          const o = document.createElement('option');
          o.value = opt;
          o.textContent = opt;
          if (existing === opt) o.selected = true;
          sel.appendChild(o);
        }}
        wrap.appendChild(sel);
      }} else if (field.type === 'checkbox') {{
        const row = document.createElement('div');
        row.className = 'form-checkbox-row';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.dataset.fieldId = field.id;
        cb.checked = !!existing;
        cb.disabled = !canEdit;
        const cbLbl = document.createElement('span');
        cbLbl.textContent = field.label || field.id;
        row.appendChild(cb);
        row.appendChild(cbLbl);
        wrap.appendChild(row);
      }} else if (field.type === 'number') {{
        const inp = document.createElement('input');
        inp.type = 'number';
        inp.className = 'form-input';
        inp.dataset.fieldId = field.id;
        inp.value = existing ?? '';
        inp.readOnly = !canEdit;
        wrap.appendChild(inp);
      }} else {{
        const inp = document.createElement('input');
        inp.type = 'text';
        inp.className = 'form-input';
        inp.dataset.fieldId = field.id;
        inp.value = existing ?? '';
        inp.readOnly = !canEdit;
        wrap.appendChild(inp);
      }}
      container.appendChild(wrap);
    }}

    if (!canEdit) {{
      document.getElementById('btn-save-form').style.display = 'none';
    }}
  }}

  function collectFormValues() {{
    const responses = {{}};
    const container = document.getElementById('form-fields-container');
    container.querySelectorAll('[data-field-id]').forEach(el => {{
      const id = el.dataset.fieldId;
      if (el.type === 'checkbox') {{
        responses[id] = el.checked;
      }} else if (el.type === 'number') {{
        responses[id] = el.value !== '' ? parseFloat(el.value) : null;
      }} else {{
        responses[id] = el.value;
      }}
    }});
    return responses;
  }}

  async function saveFormResponse() {{
    const responses = collectFormValues();
    const fb = document.getElementById('form-save-feedback');
    fb.textContent = 'Saving…';
    try {{
      const r = await fetch(`${{BACKEND}}/api/annotations/${{ANN_ID}}/form-response`, {{
        method: 'PATCH',
        headers: {{ ...AUTH, 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ responses }}),
      }});
      if (!r.ok) throw new Error(await r.text());
      fb.textContent = 'Saved!';
      setTimeout(() => {{ fb.textContent = ''; }}, 2500);
    }} catch (err) {{
      fb.textContent = 'Error: ' + err.message;
    }}
  }}

  async function loadAnnotationStatus() {{
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}`,
        {{ headers: AUTH }}
      );
      if (!resp.ok) return;
      const ann = await resp.json();
      const badge = document.getElementById('ann-review-status');
      badge.textContent = ann.review_status;
      badge.className = 'review-badge ' + ann.review_status;
    }} catch (_) {{}}
  }}

  async function acceptAnnotation() {{
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}/review-status`,
        {{
          method: 'PATCH',
          headers: {{ ...AUTH, 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ review_status: 'accepted' }}),
        }}
      );
      if (resp.ok) {{
        showFeedback('Annotation accepted', '#4db6ac');
        loadAnnotationStatus();
      }}
    }} catch (e) {{
      showFeedback('Error: ' + e.message, '#ef5350');
    }}
  }}

  function openReturnDialog() {{
    document.getElementById('return-dialog').classList.add('open');
  }}

  function closeReturnDialog() {{
    document.getElementById('return-dialog').classList.remove('open');
  }}

  async function confirmReturn() {{
    closeReturnDialog();
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}/review-status`,
        {{
          method: 'PATCH',
          headers: {{ ...AUTH, 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ review_status: 'returned' }}),
        }}
      );
      if (resp.ok) {{
        showFeedback('Annotation returned', '#ef5350');
        loadAnnotationStatus();
      }}
    }} catch (e) {{
      showFeedback('Error: ' + e.message, '#ef5350');
    }}
  }}

  async function loadJobStatus() {{
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/jobs/${{JOB_ID}}`,
        {{ headers: AUTH }}
      );
      if (!resp.ok) return;
      const job = await resp.json();

      const badge = document.getElementById('job-status-badge');
      badge.textContent = 'Job: ' + job.status.replace(/_/g, ' ');

      const btns = document.getElementById('job-status-buttons');
      btns.innerHTML = '';

      const canReview = ROLE === 'reviewer' || ROLE === 'admin' || ROLE === 'project_manager';
      const canAnnotate = ROLE === 'annotator' || ROLE === 'admin';

      const makeJobBtn = (label, targetStatus, cls) => {{
        const btn = document.createElement('button');
        btn.className = 'tool-btn small-btn ' + (cls || '');
        btn.textContent = label;
        btn.addEventListener('click', () => patchJobStatus(targetStatus));
        btns.appendChild(btn);
      }};

      if (job.status === 'completed' && canAnnotate) {{
        makeJobBtn('Submit for Review', 'under_review');
      }}
      if (job.status === 'under_review' && canReview) {{
        makeJobBtn('Approve Job', 'approved');
        makeJobBtn('Return Job', 'returned');
      }}
    }} catch (_) {{}}
  }}

  async function patchJobStatus(newStatus) {{
    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/jobs/${{JOB_ID}}/status`,
        {{
          method: 'PATCH',
          headers: {{ ...AUTH, 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ status: newStatus }}),
        }}
      );
      if (resp.ok) {{
        showFeedback('Job status updated to ' + newStatus, '#4db6ac');
        loadJobStatus();
      }} else {{
        const err = await resp.json();
        showFeedback('Error: ' + (err.detail || resp.statusText), '#ef5350');
      }}
    }} catch (e) {{
      showFeedback('Error: ' + e.message, '#ef5350');
    }}
  }}

  // ── Resize handling ───────────────────────────────────────────────────────

  function onResize() {{
    for (let ax = 0; ax < 3; ax++) {{
      syncCanvasSize(ax);
      rerenderCanvas(ax);
    }}
  }}

  window.addEventListener('resize', onResize);

  // ── Keyboard shortcuts ────────────────────────────────────────────────────

  document.addEventListener('keydown', (e) => {{
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
    if (e.ctrlKey && e.key === 'z') {{
      e.preventDefault();
      doUndo();
    }}
    if (e.ctrlKey && e.key === 's') {{
      e.preventDefault();
      saveAnnotation();
    }}
    if (!e.ctrlKey && !e.altKey && !e.metaKey && e.key === 'n') {{
      e.preventDefault();
      if (annState.layers.some(l => l.id === 'nodule')) addInstance('nodule');
    }}
    if (!e.ctrlKey && !e.altKey && !e.metaKey && e.key === '[') {{
      e.preventDefault();
      prevNodule();
    }}
    if (!e.ctrlKey && !e.altKey && !e.metaKey && e.key === ']') {{
      e.preventDefault();
      nextNodule();
    }}
  }});

  // ── Expose functions to global scope (for inline onclick) ─────────────────

  window.switchTab = switchTab;
  window.setTool   = setTool;
  window.doUndo    = doUndo;
  window.saveAnnotation = saveAnnotation;
  window.clearLayer = clearLayer;
  window.addCustomLayer = addCustomLayer;
  window.addInstance = addInstance;
  window.removeLayer = removeLayer;
  window.nextNodule  = nextNodule;
  window.prevNodule  = prevNodule;
  window.acceptAnnotation = acceptAnnotation;
  window.openReturnDialog = openReturnDialog;
  window.closeReturnDialog = closeReturnDialog;
  window.confirmReturn = confirmReturn;
  window.saveFormResponse = saveFormResponse;

  // ── Main init ─────────────────────────────────────────────────────────────

  async function init() {{
    const overlay  = document.getElementById('cache-overlay');
    const progFill = document.getElementById('progress-fill');
    const progText = document.getElementById('progress-text');
    const errBanner = document.getElementById('error-banner');

    try {{
      const resp = await fetch(
        `${{BACKEND}}/api/annotations/${{ANN_ID}}/slices-bundle`,
        {{ headers: AUTH }}
      );
      if (!resp.ok) {{
        throw new Error('HTTP ' + resp.status + ': ' + resp.statusText);
      }}
      const bundle = await resp.json();
      shape = bundle.shape;
      const slicesData = bundle.slices;

      // Count total slices
      let total = 0;
      for (let ax = 0; ax < 3; ax++) total += slicesData[ax].length;
      let done = 0;

      for (let ax = 0; ax < 3; ax++) {{
        const slices = slicesData[String(ax)];
        for (let idx = 0; idx < slices.length; idx++) {{
          const b64 = slices[idx];
          const bin = atob(b64);
          const bytes = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
          const blob = new Blob([bytes], {{ type: 'image/png' }});
          const url  = URL.createObjectURL(blob);
          cache.set(ax + '_' + idx, url);

          done++;
          if (done % 20 === 0 || done === total) {{
            const pct = Math.round(done / total * 100);
            progFill.style.width = pct + '%';
            progText.textContent = pct + '%';
            await new Promise(r => setTimeout(r, 0));
          }}
        }}
      }}

      // Set up sliders + scroll + keyboard navigation
      for (let ax = 0; ax < 3; ax++) {{
        const slider = document.getElementById('slider-' + ax);
        const maxIdx = shape[ax] - 1;
        slider.max   = maxIdx;
        const mid = Math.floor(maxIdx / 2);
        slider.value = mid;
        document.getElementById('idx-' + ax).textContent = mid;

        const capturedAx = ax;

        slider.addEventListener('input', () => {{
          const idx = parseInt(slider.value);
          document.getElementById('idx-' + capturedAx).textContent = idx;
          showSlice(capturedAx, idx);
        }});


        showSlice(ax, mid);
      }}

      // Keyboard: arrow keys navigate the last hovered panel
      let hoveredAxis = 2;
      for (let ax = 0; ax < 3; ax++) {{
        const wrap = document.getElementById('wrap-' + ax);
        wrap.addEventListener('mouseenter', () => {{ hoveredAxis = ax; }});
      }}
      document.addEventListener('keydown', (e) => {{
        if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {{
          e.preventDefault();
          const sl = document.getElementById('slider-' + hoveredAxis);
          const next = Math.max(0, parseInt(sl.value) - 1);
          sl.value = next;
          document.getElementById('idx-' + hoveredAxis).textContent = next;
          showSlice(hoveredAxis, next);
        }} else if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {{
          e.preventDefault();
          const sl = document.getElementById('slider-' + hoveredAxis);
          const next = Math.min(parseInt(sl.max), parseInt(sl.value) + 1);
          sl.value = next;
          document.getElementById('idx-' + hoveredAxis).textContent = next;
          showSlice(hoveredAxis, next);
        }}
      }});

      // Hide overlay, show viewer
      overlay.style.display = 'none';
      document.getElementById('viewer-root').style.display = 'flex';

      // Init subsystems
      for (let ax = 0; ax < 3; ax++) {{
        initZoomPan(ax);
        syncCanvasSize(ax);
      }}

      initImageControls();
      initAnnotation();
      initReviewPanel();
      initAnnotationForm();
      initHuTooltip();

      // Load existing labels in background
      loadLabelSegments();

    }} catch (err) {{
      overlay.style.display = 'none';
      errBanner.textContent = 'Failed to load CT data: ' + err.message;
      errBanner.style.display = 'block';
    }}
  }}

  // Start after DOM is ready
  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', init);
  }} else {{
    init();
  }}

}})();
</script>
"""

    ui.add_body_html(viewer_html + viewer_js)
