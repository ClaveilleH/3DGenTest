Write a Python script for Blender 4.5, saved as `scene.py` in the current directory, that builds the scene described in the brief below.

{brief}

# Technical rules
- Units are metres. Z is up.
- The street runs along the X axis from x = -30 to x = 30, centred on y = 0.
- Nothing may block the view from (-31, -1.5, 1.7) or (31, 1.5, 1.7) along the street.
- Everything must be created by the script: no downloaded files, no imported assets, no external textures. Only `scene.py` is kept, and it is run in an empty directory without network access.
- The script starts from an empty Blender file and must run headless: `blender -b --factory-startup`.
- Do not set up cameras or lights: every camera, light and world is removed and replaced by fixed ones, so that all scenes are compared under the same conditions. For lamps and lit windows, use emissive materials.
- Rendering uses EEVEE.

# Checking your work
Run the command `preview` to render your current `scene.py` from the fixed cameras. It writes images to `previews/` that you can open and look at. Use it as often as you want.

Your work is judged on the checks of the brief and on how good the renders look.

Do not search the web, use a browser, generate images or delegate to sub-agents. You have at most {minutes} minutes. Work on your own: nobody will answer questions. When you are done, `scene.py` must be in its final state.
