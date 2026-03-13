# Asset Prep Validator

A Blender 4.x add-on that validates selected mesh objects against a set of pipeline standards before export. It checks object naming, unapplied scale transforms, missing materials, and missing UV maps, then displays a readable report directly in the 3D View sidebar. A gated glTF export button prevents sending broken assets downstream.

---

## Install

1. Open Blender 4.0 or later.
2. Go to **Edit > Preferences > Add-ons**.
3. Click **Install from Disk** (top-right of the Add-ons panel).
4. Navigate to `asset_prep_validator.py` and select it.
5. Enable the add-on by ticking the checkbox next to **Pipeline: Asset Prep Validator**.

The panel appears in the **3D Viewport sidebar** (press **N** to open it) under the **Pipeline** tab.

---

## Usage Walkthrough

### 1. Select objects

Select one or more mesh objects in the 3D Viewport that you intend to export.

### 2. Run Validate Selected

Click **Validate Selected** in the Pipeline sidebar panel.

The add-on inspects every selected mesh object and checks:

| Check | Severity |
|---|---|
| Object name contains spaces | ERROR |
| Unapplied scale on any axis (tolerance 1e-4) | ERROR |
| No material assigned to any slot | ERROR |
| No UV map on the mesh | ERROR |

The panel updates immediately with a summary (objects checked / passed / failed) and lists each failing object with its specific issues. Full details are also printed to the **system console** (Window > Toggle System Console on Windows; launch Blender from a terminal on macOS/Linux to see output).

### 3. Review results

- Objects with no issues show a green "All objects passed" summary.
- Failing objects are listed by name with each error described beneath them.

### 4. Fix Safe Issues (optional)

Click **Fix Safe Issues** to apply the two automatic corrections the add-on considers safe to perform without artist review:

- **Spaces in names** — replaced with underscores (e.g. `My Mesh` becomes `My_Mesh`).
- **Missing material** — a new material named `M_DefaultMaterial` is created (if it does not already exist) and assigned to any object that has no material.

After fixing, the report is cleared. Re-run **Validate Selected** to confirm the remaining state of your objects.

### 5. Export Selected glTF

Click **Export Selected glTF** to export the current selection as a `.glb` file.

The export button is **blocked** if:
- Validation has not been run yet.
- The last validation run found any errors.

When the button is available and clicked, the add-on calls `bpy.ops.export_scene.gltf` with the following settings:

| Setting | Value |
|---|---|
| Output path | `//asset_export.glb` (relative to the current `.blend` file) |
| Selection only | Yes |
| Apply modifiers | Yes (`export_apply=True`) |
| Export UVs | Yes |
| Export normals | Yes |
| Export materials | Yes |

The resolved absolute export path is printed to the system console.

---

## What "Fix Safe Issues" Does and Does Not Do

### Does

- Replaces spaces in object names with underscores. This is deterministic and does not affect mesh data, animation data, or relationships.
- Creates and assigns `M_DefaultMaterial` to objects with no material. The material is a plain default Principled BSDF with no textures. Artists are expected to replace it with the correct material before final export.

### Does Not

- **Apply scale transforms.** Applying scale is not always safe — it can affect armature bindings, physics simulations, and linked geometry. That decision is left to the artist.
- **Add UV maps.** Creating a UV map requires unwrapping, which is an artist-driven choice. The validator will flag the missing UV as an error so it is not silently exported without UVs.
- **Rename mesh data-blocks.** Only the object name is fixed, not the underlying mesh name.

---

## glTF Export Notes

- The output path `//asset_export.glb` is relative to the saved `.blend` file. **Save your `.blend` file before exporting** or Blender will resolve the path against a temporary directory.
- `export_apply=True` means modifier results are baked into the exported geometry. The source scene is not modified.
- The export uses Blender's built-in glTF exporter. If that exporter is not enabled, the export operator will fail with an error from Blender itself. Enable it under **Edit > Preferences > Add-ons > Import-Export: glTF 2.0**.
- The export button remains blocked until all validation errors are resolved. Warnings do not block export (currently all checks produce errors, not warnings, so all checks must pass).
- Re-run validation after using **Fix Safe Issues** to confirm the scene is clean before triggering export.
