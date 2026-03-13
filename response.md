On sonnet 4.6

---

## Deliverables

Both files are in `/Users/keehar/Documents/Development/blender-add-engineer-test/`.

---

## Architecture

```
asset_prep_validator.py
├── bl_info                        # Blender metadata
├── Pure validation logic           # No bpy.context dependency
│   ├── validate_object(obj)        # Returns [(severity, msg), ...]
│   ├── run_validation(objects)     # Aggregates results dict
│   ├── build_report_string(data)   # Serialises to scene property
│   └── parse_report_string(str)    # Deserialises for UI display
├── Operators
│   ├── APV_OT_validate_selected    # Runs checks, stores report on scene
│   ├── APV_OT_fix_safe_issues      # Rename + assign default material
│   └── APV_OT_export_gltf          # Gated by poll() on apv_has_errors
├── APV_PT_main_panel               # View3D > UI > Pipeline tab
├── Scene properties
│   ├── apv_report (StringProperty) # Serialised validation data
│   └── apv_has_errors (BoolProperty) # Export gate flag
└── register() / unregister()
```

**Key decisions:**
- Validation logic is pure Python functions — no `bpy.context` — making them easy to test and reason about independently of Blender's UI state.
- Report is stored as a compact delimited string on the scene rather than a `CollectionProperty` array, keeping registration simple and the data human-readable in a pinch.
- `poll_message_set()` provides the export block reason as a hover tooltip (Blender 4.x API) rather than a separate label cluttering the panel.
- `Fix Safe Issues` deliberately clears `apv_report` after running — the state is now stale and the artist must re-validate before exporting.

---

## Manual Test Plan

### Setup
Open Blender 4.x, install the add-on, open the N-panel Pipeline tab.

| # | Setup | Action | Expected result |
|---|---|---|---|
| 1 | No selection | Click **Validate Selected** | Status bar: "No mesh objects selected." — panel unchanged |
| 2 | Select a clean cube (no spaces, scale 1,1,1, has material, has UV) | Click **Validate Selected** | Report: Checked 1 / Pass 1 / Fail 0. Console prints "All objects passed." |
| 3 | Rename cube to `"My Mesh"` (with space) | Click **Validate Selected** | Fail 1. Panel shows `My Mesh → Name contains spaces`. Export button greyed out with tooltip. |
| 4 | Same object from test 3 | Click **Fix Safe Issues** | Object renamed to `My_Mesh`. Report cleared. Status: "1 name(s) fixed." |
| 5 | Re-validate after fix | Click **Validate Selected** | Name issue gone. If no other issues: Pass 1. |
| 6 | Select object with scale (2,1,1) | Click **Validate Selected** | Fail 1. `Unapplied scale (2.0000, 1.0000, 1.0000)`. |
| 7 | Same scaled object | Click **Fix Safe Issues** | No rename, no material fix needed → "No safe fixes were needed." Scale error persists until artist manually applies transforms. |
| 8 | Select object with no material | Click **Validate Selected** | Fail 1. `No material assigned`. |
| 9 | Same object | Click **Fix Safe Issues** | `M_DefaultMaterial` created + assigned. Report cleared. |
| 10 | Select object with no UV map | Click **Validate Selected** | Fail 1. `No UV map`. Export blocked. |
| 11 | All errors resolved, validation passes | Click **Export Selected glTF** | File `asset_export.glb` written next to the .blend. Console prints export path. |
| 12 | Click export without running validate first | — | Button greyed out, tooltip: "Run 'Validate Selected' before exporting." |