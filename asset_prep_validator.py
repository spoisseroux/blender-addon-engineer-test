"""
Asset Prep Validator — Blender 4.x Add-on
Validates selected mesh objects for pipeline readiness and provides
safe auto-fixes and a gated glTF export button.
"""

bl_info = {
    "name": "Asset Prep Validator",
    "author": "Pipeline Tools",
    "version": (1, 0, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Pipeline",
    "description": "Validates mesh objects for naming, transforms, materials, and UVs before export.",
    "category": "Pipeline",
}

import bpy
from bpy.props import StringProperty, BoolProperty


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCALE_TOLERANCE = 1e-4
DEFAULT_MATERIAL_NAME = "M_DefaultMaterial"
EXPORT_FILEPATH = "//asset_export.glb"


# ---------------------------------------------------------------------------
# Validation logic (pure functions, no context dependency)
# ---------------------------------------------------------------------------

def validate_object(obj):
    """
    Run all pipeline checks against a single mesh object.

    Returns a list of (severity, message) tuples where severity is
    'ERROR' or 'WARNING'. An empty list means the object passed.
    """
    issues = []

    if " " in obj.name:
        issues.append(("ERROR", "Name contains spaces"))

    scale = obj.scale
    if any(abs(s - 1.0) > SCALE_TOLERANCE for s in (scale.x, scale.y, scale.z)):
        issues.append((
            "ERROR",
            f"Unapplied scale ({scale.x:.4f}, {scale.y:.4f}, {scale.z:.4f})",
        ))

    has_material = any(slot.material is not None for slot in obj.material_slots)
    if not obj.material_slots or not has_material:
        issues.append(("ERROR", "No material assigned"))

    if obj.type == "MESH" and len(obj.data.uv_layers) == 0:
        issues.append(("ERROR", "No UV map"))

    return issues


def run_validation(objects):
    """
    Validate a list of objects and return a structured results dict.

    Returns:
        {
            "checked": int,
            "passed": int,
            "failed": int,
            "has_errors": bool,
            "results": [(obj_name, issues_list), ...]   # only failing objects
        }
    """
    checked = 0
    passed = 0
    failed = 0
    results = []

    for obj in objects:
        if obj.type != "MESH":
            continue
        checked += 1
        issues = validate_object(obj)
        if issues:
            failed += 1
            results.append((obj.name, issues))
        else:
            passed += 1

    has_errors = any(
        severity == "ERROR"
        for _, issues in results
        for severity, _ in issues
    )

    return {
        "checked": checked,
        "passed": passed,
        "failed": failed,
        "has_errors": has_errors,
        "results": results,
    }


def build_report_string(validation_data):
    """
    Serialise validation results into a compact string for scene storage.
    Format:  SUMMARY|checked:N|passed:N|failed:N||ObjName:ERROR:message;ERROR:message||...
    The UI panel reads and parses this string for display.
    """
    lines = [
        f"SUMMARY|checked:{validation_data['checked']}"
        f"|passed:{validation_data['passed']}"
        f"|failed:{validation_data['failed']}"
    ]
    for obj_name, issues in validation_data["results"]:
        issue_parts = ";".join(f"{sev}:{msg}" for sev, msg in issues)
        lines.append(f"OBJECT|{obj_name}|{issue_parts}")
    return "||".join(lines)


def parse_report_string(report_str):
    """
    Deserialise the compact report string back into a structured dict.
    Returns None if the string is empty or malformed.
    """
    if not report_str:
        return None

    parts = report_str.split("||")
    if not parts:
        return None

    summary_raw = parts[0]
    summary_tokens = summary_raw.split("|")
    if len(summary_tokens) < 4 or summary_tokens[0] != "SUMMARY":
        return None

    def _int(token):
        try:
            return int(token.split(":")[1])
        except (IndexError, ValueError):
            return 0

    checked = _int(summary_tokens[1])
    passed = _int(summary_tokens[2])
    failed = _int(summary_tokens[3])

    object_results = []
    for part in parts[1:]:
        if not part.startswith("OBJECT|"):
            continue
        tokens = part.split("|", 2)
        if len(tokens) < 3:
            continue
        obj_name = tokens[1]
        issues = []
        for issue_str in tokens[2].split(";"):
            if ":" in issue_str:
                sev, msg = issue_str.split(":", 1)
                issues.append((sev, msg))
        object_results.append((obj_name, issues))

    return {
        "checked": checked,
        "passed": passed,
        "failed": failed,
        "results": object_results,
    }


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class APV_OT_validate_selected(bpy.types.Operator):
    """
    Validate all selected mesh objects against pipeline standards.

    Checks naming, scale, material assignment, and UV maps.
    Results are stored in scene properties and printed to the system console.
    """

    bl_idname = "apv.validate_selected"
    bl_label = "Validate Selected"
    bl_description = "Check selected mesh objects for pipeline issues"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected_meshes = [obj for obj in context.selected_objects if obj.type == "MESH"]

        if not selected_meshes:
            self.report({"WARNING"}, "No mesh objects selected.")
            return {"CANCELLED"}

        validation_data = run_validation(selected_meshes)

        # Store results on the scene
        context.scene.apv_report = build_report_string(validation_data)
        context.scene.apv_has_errors = validation_data["has_errors"]

        # Print full report to system console
        print("\n[APV] ===== Asset Prep Validation Report =====")
        print(
            f"[APV] Checked: {validation_data['checked']}  "
            f"Passed: {validation_data['passed']}  "
            f"Failed: {validation_data['failed']}"
        )
        for obj_name, issues in validation_data["results"]:
            print(f"[APV]   FAIL  {obj_name}")
            for severity, message in issues:
                print(f"[APV]         [{severity}] {message}")
        if not validation_data["results"]:
            print("[APV] All objects passed.")
        print("[APV] =============================================\n")

        if validation_data["has_errors"]:
            self.report(
                {"WARNING"},
                f"Validation complete: {validation_data['failed']} object(s) failed. "
                "See N-panel or system console for details.",
            )
        else:
            self.report(
                {"INFO"},
                f"Validation passed: {validation_data['checked']} object(s) checked.",
            )

        return {"FINISHED"}


class APV_OT_fix_safe_issues(bpy.types.Operator):
    """
    Apply safe automatic fixes to selected mesh objects.

    Safe fixes:
      - Replace spaces in object names with underscores.
      - Assign a default material (M_DefaultMaterial) to objects with no material.

    NOT performed (requires artist decision):
      - Applying scale transforms.
      - Adding UV maps.
    """

    bl_idname = "apv.fix_safe_issues"
    bl_label = "Fix Safe Issues"
    bl_description = (
        "Fix spaces in names and assign a default material where missing. "
        "Does not apply scale or add UV maps."
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected_meshes = [obj for obj in context.selected_objects if obj.type == "MESH"]

        if not selected_meshes:
            self.report({"WARNING"}, "No mesh objects selected.")
            return {"CANCELLED"}

        fixed_names = []
        fixed_materials = []

        for obj in selected_meshes:
            # Fix 1: Replace spaces with underscores in object name
            if " " in obj.name:
                old_name = obj.name
                obj.name = obj.name.replace(" ", "_")
                fixed_names.append(f"'{old_name}' -> '{obj.name}'")
                print(f"[APV] Renamed: {old_name!r} -> {obj.name!r}")

            # Fix 2: Assign default material if none is present
            has_material = any(slot.material is not None for slot in obj.material_slots)
            if not obj.material_slots or not has_material:
                mat = bpy.data.materials.get(DEFAULT_MATERIAL_NAME)
                if mat is None:
                    mat = bpy.data.materials.new(name=DEFAULT_MATERIAL_NAME)
                    print(f"[APV] Created material: {DEFAULT_MATERIAL_NAME!r}")

                if not obj.material_slots:
                    obj.data.materials.append(mat)
                else:
                    # Fill first empty slot
                    for slot in obj.material_slots:
                        if slot.material is None:
                            slot.material = mat
                            break

                fixed_materials.append(obj.name)
                print(f"[APV] Assigned {DEFAULT_MATERIAL_NAME!r} to {obj.name!r}")

        summary_parts = []
        if fixed_names:
            summary_parts.append(f"{len(fixed_names)} name(s) fixed")
        if fixed_materials:
            summary_parts.append(f"{len(fixed_materials)} material(s) assigned")

        if summary_parts:
            self.report({"INFO"}, "Fixed: " + ", ".join(summary_parts) + ".")
        else:
            self.report({"INFO"}, "No safe fixes were needed.")

        # Clear stale validation results so the user re-validates after fixes
        context.scene.apv_report = ""
        context.scene.apv_has_errors = False

        return {"FINISHED"}


class APV_OT_export_gltf(bpy.types.Operator):
    """
    Export the current selection as a glTF (.glb) file.

    This operator is blocked if the last validation run found any errors.
    The output path is relative to the current .blend file: //asset_export.glb.
    """

    bl_idname = "apv.export_gltf"
    bl_label = "Export Selected glTF"
    bl_description = "Export selected objects as glTF. Requires passing validation first."
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        if not bpy.data.filepath:
            cls.poll_message_set(
                "Save the .blend file first so the export path can be resolved."
            )
            return False
        if context.scene.apv_has_errors:
            cls.poll_message_set(
                "Validation errors must be resolved before exporting. "
                "Run 'Validate Selected' and fix all errors."
            )
            return False
        if not context.scene.apv_report:
            cls.poll_message_set(
                "Run 'Validate Selected' before exporting."
            )
            return False
        return True

    def execute(self, context):
        filepath = bpy.path.abspath(EXPORT_FILEPATH)

        print(f"[APV] Exporting glTF to: {filepath}")

        bpy.ops.export_scene.gltf(
            filepath=filepath,
            use_selection=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
        )

        self.report({"INFO"}, f"Exported to: {filepath}")
        print(f"[APV] Export complete: {filepath}")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# UI Panel
# ---------------------------------------------------------------------------

class APV_PT_main_panel(bpy.types.Panel):
    """Main Asset Prep Validator panel in the 3D View sidebar."""

    bl_label = "Asset Prep Validator"
    bl_idname = "APV_PT_main_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Pipeline"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        # --- Action buttons ---
        col = layout.column(align=True)
        col.scale_y = 1.3
        col.operator("apv.validate_selected", icon="CHECKMARK")
        col.operator("apv.fix_safe_issues", icon="BRUSH_DATA")

        layout.separator()

        col_export = layout.column()
        col_export.scale_y = 1.3
        col_export.operator("apv.export_gltf", icon="EXPORT")

        layout.separator()

        # --- Validation report ---
        report_str = scene.apv_report
        if not report_str:
            layout.label(text="No validation run yet.", icon="INFO")
            return

        parsed = parse_report_string(report_str)
        if parsed is None:
            layout.label(text="Report data unreadable.", icon="ERROR")
            return

        # Summary row
        box = layout.box()
        row = box.row()
        row.label(text=f"Checked: {parsed['checked']}", icon="OBJECT_DATA")
        row.label(text=f"Pass: {parsed['passed']}", icon="CHECKMARK")
        row.label(text=f"Fail: {parsed['failed']}", icon="X")

        if not parsed["results"]:
            box.label(text="All objects passed.", icon="CHECKMARK")
            return

        # Per-object failure details
        for obj_name, issues in parsed["results"]:
            obj_box = layout.box()
            obj_box.label(text=obj_name, icon="ERROR")
            for severity, message in issues:
                icon = "ERROR" if severity == "ERROR" else "ERROR"
                row = obj_box.row()
                row.label(text=f"  {message}", icon=icon)


# ---------------------------------------------------------------------------
# Scene properties
# ---------------------------------------------------------------------------

def register_properties():
    bpy.types.Scene.apv_report = StringProperty(
        name="APV Report",
        description="Serialised validation report string (internal use)",
        default="",
    )
    bpy.types.Scene.apv_has_errors = BoolProperty(
        name="APV Has Errors",
        description="True when the last validation found one or more errors",
        default=False,
    )


def unregister_properties():
    del bpy.types.Scene.apv_report
    del bpy.types.Scene.apv_has_errors


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

_CLASSES = (
    APV_OT_validate_selected,
    APV_OT_fix_safe_issues,
    APV_OT_export_gltf,
    APV_PT_main_panel,
)


def register():
    register_properties()
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    print("[APV] Asset Prep Validator registered.")


def unregister():
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
    unregister_properties()
    print("[APV] Asset Prep Validator unregistered.")


if __name__ == "__main__":
    register()
