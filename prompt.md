Activate blender-addon-engineer mode.
Build a small Blender add-on as a single installable `.py` file.
Project:
Create an add-on named `Asset Prep Validator`.
Goal:
Help a solo artist validate selected mesh objects before exporting to a game engine.
Required features:
1. Add a sidebar panel in `View3D > N-panel > Pipeline`.
2. Add a `Validate Selected` button.
3. Validation rules for selected mesh objects:
   - object name contains spaces
   - unapplied scale
   - no material assigned
   - no UV map
4. Show a readable validation report in the UI and also print details to the system console.
5. Add a `Fix Safe Issues` button that only:
   - replaces spaces in names with underscores
   - creates a default material if none exists
   Do not auto-apply transforms.
6. Add an `Export Selected glTF` button.
7. Export should be blocked if validation still has errors after safe fixes.
8. Keep the add-on as one Python file for easy testing.
9. Include clear register/unregister functions and Blender add-on metadata.
10. Also generate a short `README.md` with install and usage instructions.
Constraints:
- Prefer `bpy.data` / direct API access over fragile context-heavy operators where possible.
- Use clear error messages.
- Keep code simple and maintainable.
- Target Blender 4.x.
- No extra dependencies.
Deliverables:
- one complete add-on file
- one short README
- a brief explanation of the architecture
- a manual test plan with expected results