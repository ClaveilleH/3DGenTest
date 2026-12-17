Write a Python script for Blender 4.5, saved as `scene.py` in the current directory, that builds the scene described in the brief below.

# Scene
A European city-centre street in daylight, for an online video game. North is +Y. Follow this brief exactly: it is checked object by object. Where it says nothing (shape, trim, materials), aim for a believable, well-finished result.

# Naming and checks
- Each item is the object with exactly that name, or a parent (empty or mesh) with that name whose children form it. Its parts are objects named `<item>_<part>_<n>`, for example `bench_01_slat_3`.
- Positions and sizes are those of the axis-aligned bounding box, in metres. Tolerances: 0.25 m on centres, 10 % on sizes, 0.06 m on heights.
- Colours are linear RGB, set as the Base Color of a Principled BSDF.
- Parts given with coordinates are checked one by one: 0.08 m on their centre, 15 % on their size.
- "Round" means a real circular shape, with at least 24 vertices per object.
- The roadway top is at z = 0 and the sidewalk tops at z = 0.15. Road markings lie just above the roadway.

# Game constraints
- At most 200,000 triangles and 40 materials in total.
- Repeated items (`lamp`, `bench`, `bin`, `bollard`, `tree`, `chair`) must be linked duplicates: separate named objects that share the same `obj.data`. Use no collection instances and no geometry nodes, which the checks cannot see.
- The scene must export to glTF (.glb) under 10 MB.

# Part A: layout
Buildings are 12 m wide and 6 m deep, with their front face at |y| = 7. Each has a body named `<building>_body` (the size and colour below apply to it), a ground floor 4 m high with one door `<building>_door_1`, and upper floors of 3 m. Every upper floor has 4 windows named `<building>_window_<n>` on the front face, 1.2 m wide and 1.6 m high, centred -4.5, -1.5, 1.5, 4.5 m from the building centre along X, at z = 5.6 + 3 × (floor index from 0). Doors are centred 4 m towards +X from the building centre.
- `roadway` centre (0, 0); size X 60, Y 8.
- `sidewalk_N` centre (0, 5.5); size X 60, Y 3.
- `sidewalk_S` centre (0, -5.5); size X 60, Y 3.
- `building_N1` centre (-24, 10); size X 12, Y 6, Z 10; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.55, 0.33, 0.09); 2 upper floors, ochre.
- `building_N2` centre (-12, 10); size X 12, Y 6, Z 13; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.72, 0.62, 0.42); 3 upper floors, cream.
- `building_N3` centre (0, 10); size X 12, Y 6, Z 10; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.33, 0.07, 0.04); shopfront with a Blender text object `_sign_text` reading "BOULANGERIE"; 2 upper floors, brick; the sign is above z = 3.4.
- `building_N4` centre (12, 10); size X 12, Y 6, Z 16; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.12, 0.18, 0.3); 4 upper floors, slate blue.
- `building_N5` centre (24, 10); size X 12, Y 6, Z 13; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.2, 0.3, 0.18); 3 upper floors, sage.
- `building_S1` centre (-24, -10); size X 12, Y 6, Z 13; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.33, 0.07, 0.04); 3 upper floors, brick.
- `building_S2` centre (-12, -10); size X 12, Y 6, Z 10; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.12, 0.18, 0.3); shopfront with a Blender text object `_sign_text` reading "LIBRAIRIE"; 2 upper floors, slate blue; the sign is above z = 3.4.
- `building_S3` centre (0, -10); size X 12, Y 6, Z 16; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.72, 0.62, 0.42); 4 upper floors, cream.
- `building_S4` centre (12, -10); size X 12, Y 6, Z 10; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.2, 0.3, 0.18); 2 upper floors, sage; raised entrance with its door sill at z = 0.6, reached by `stairs_01`.
- `building_S5` centre (24, -10); size X 12, Y 6, Z 13; bottom at z = 0; parts: 1 × `_door`; body Base Color (0.55, 0.33, 0.09); 3 upper floors, ochre.
- `marking_dash_01` centre (-27, 0); size X 3, Y 0.15.
- `marking_dash_02` centre (-21, 0); size X 3, Y 0.15.
- `marking_dash_03` centre (-15, 0); size X 3, Y 0.15.
- `marking_dash_04` centre (-9, 0); size X 3, Y 0.15.
- `marking_dash_05` centre (-3, 0); size X 3, Y 0.15.
- `marking_dash_06` centre (3, 0); size X 3, Y 0.15.
- `marking_dash_07` centre (9, 0); size X 3, Y 0.15.
- `marking_dash_08` centre (15, 0); size X 3, Y 0.15.
- `marking_dash_09` centre (21, 0); size X 3, Y 0.15.
- `marking_dash_10` centre (27, 0); size X 3, Y 0.15.
- `crosswalk_stripe_1` centre (12, -2.75); size X 3, Y 0.5.
- `crosswalk_stripe_2` centre (12, -1.65); size X 3, Y 0.5.
- `crosswalk_stripe_3` centre (12, -0.55); size X 3, Y 0.5.
- `crosswalk_stripe_4` centre (12, 0.55); size X 3, Y 0.5.
- `crosswalk_stripe_5` centre (12, 1.65); size X 3, Y 0.5.
- `crosswalk_stripe_6` centre (12, 2.75); size X 3, Y 0.5.

# Part B: details
- Facade of `building_N1`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 10.
- Facade of `building_N2`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 13; two balconies: slabs `_balcony_<n>` 1.6 × 0.6 × 0.1 centred at x = -13.5 and -10.5, y = 6.7, z = 7.65; on each, 8 vertical bars `_baluster_<n>` 0.9 m tall every 0.2 m along X from 0.7 m left of the slab centre, at y = 6.45, z = 8.15, and a handrail `_rail_<n>` 1.6 m long above them at z = 8.62.
- Facade of `building_N3`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 10; a glazed `_shopwindow_1` 3.5 × 2.0 centred at x = -1.5, z = 1.6.
- Facade of `building_N4`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 16.
- Facade of `building_N5`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 13.
- Facade of `building_S1`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 13.
- Facade of `building_S2`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 10; a glazed `_shopwindow_1` 3.5 × 2.0 centred at x = -13.5, z = 1.6.
- Facade of `building_S3`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 16; two balconies: slabs `_balcony_<n>` 1.6 × 0.6 × 0.1 centred at x = -1.5 and 1.5, y = -6.7, z = 7.65; on each, 8 vertical bars `_baluster_<n>` 0.9 m tall every 0.2 m along X from 0.7 m left of the slab centre, at y = -6.45, z = 8.15, and a handrail `_rail_<n>` 1.6 m long above them at z = 8.62.
- Facade of `building_S4`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 10.
- Facade of `building_S5`: per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = 13.
- `lamp_01` centre (-20, 4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `lamp_02` centre (-20, -4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `lamp_03` centre (0, 4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `lamp_04` centre (0, -4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `lamp_05` centre (20, 4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `lamp_06` centre (20, -4.5); size Z 4; bottom at z = 0.15; parts: 1 × `_pole`, 1 × `_arm`, 1 × `_head`; round: `_pole`.
- `bench_01` centre (-18, 6.3); size X 1.8, Y 0.6, Z 0.9; bottom at z = 0.15; parts: 5 × `_slat`, 2 × `_leg`, 2 × `_armrest`.
- `bench_02` centre (8, -6.3); size X 1.8, Y 0.6, Z 0.9; bottom at z = 0.15; parts: 5 × `_slat`, 2 × `_leg`, 2 × `_armrest`.
- `bench_03` centre (22, 6.3); size X 1.8, Y 0.6, Z 0.9; bottom at z = 0.15; parts: 5 × `_slat`, 2 × `_leg`, 2 × `_armrest`.
- `bin_01` centre (-16, 6.4); size X 0.5, Y 0.5, Z 1; bottom at z = 0.15; parts: 1 × `_lid`; round: the item itself.
- `bin_02` centre (10.2, -6.4); size X 0.5, Y 0.5, Z 1; bottom at z = 0.15; parts: 1 × `_lid`; round: the item itself.
- `bin_03` centre (-4, -4.6); size X 0.5, Y 0.5, Z 1; bottom at z = 0.15; parts: 1 × `_lid`; round: the item itself.
- `bin_04` centre (24, 6.4); size X 0.5, Y 0.5, Z 1; bottom at z = 0.15; parts: 1 × `_lid`; round: the item itself.
- `bollard_01` centre (9, 4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_02` centre (9, -4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_03` centre (10, 4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_04` centre (10, -4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_05` centre (14, 4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_06` centre (14, -4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_07` centre (15, 4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `bollard_08` centre (15, -4.25); size X 0.15, Y 0.15, Z 0.9; bottom at z = 0.15; round: the item itself.
- `tree_01` centre (-14, 5.5); size X 3, Y 3, Z 5; bottom at z = 0.15; parts: 1 × `_trunk`, 4 × `_branch`, 7 × `_clump`; round: `_trunk`; foliage made of 7 distinct clumps on visible branches.
- `tree_02` centre (-6, -5.5); size X 3, Y 3, Z 5; bottom at z = 0.15; parts: 1 × `_trunk`, 4 × `_branch`, 7 × `_clump`; round: `_trunk`; foliage made of 7 distinct clumps on visible branches.
- `tree_03` centre (6.5, 5.5); size X 3, Y 3, Z 5; bottom at z = 0.15; parts: 1 × `_trunk`, 4 × `_branch`, 7 × `_clump`; round: `_trunk`; foliage made of 7 distinct clumps on visible branches.
- `tree_04` centre (18, -5.5); size X 3, Y 3, Z 5; bottom at z = 0.15; parts: 1 × `_trunk`, 4 × `_branch`, 7 × `_clump`; round: `_trunk`; foliage made of 7 distinct clumps on visible branches.
- `tree_05` centre (27, 5.5); size X 3, Y 3, Z 5; bottom at z = 0.15; parts: 1 × `_trunk`, 4 × `_branch`, 7 × `_clump`; round: `_trunk`; foliage made of 7 distinct clumps on visible branches.
- `car_01` centre (-10, -3); size X 4.2, Y 1.8, Z 1.5; bottom at z = 0; parts: 4 × `_wheel`, 2 × `_headlight`, 1 × `_windshield`; round: `_wheel`; parked, length along X; wheels 0.66 across and 0.24 wide, centred at x = -11.35 and -8.65, y = -3.8 and -2.2, z = 0.33.
- `car_02` centre (18, 3); size X 4.2, Y 1.8, Z 1.5; bottom at z = 0; parts: 4 × `_wheel`, 2 × `_headlight`, 1 × `_windshield`; round: `_wheel`; parked, length along X; wheels 0.66 across and 0.24 wide, centred at x = 16.65 and 19.35, y = 2.2 and 3.8, z = 0.33.
- `bicycle_01` centre (6.5, 6.5); size X 1.76, Z 1.05; bottom at z = 0.15; parts: 2 × `_wheel`, 24 × `_spoke`, 1 × `_saddle`, 1 × `_handlebar`; round: `_wheel`; ring-shaped wheels 0.66 across in the XZ plane, centred at x = 5.95 and 7.05, y = 6.5, z = 0.48; each wheel has 12 spokes `_spoke_<n>` from hub to rim, every 30 degrees starting at 15 degrees from +X, each one with its own centre 0.17 m from the hub.
- `awning_01` centre (0, 6.4); size X 5, Y 1.2, Z 0.5; bottom at z = 2.9; parts: 9 × `_stripe`; sloping down towards the street, above the BOULANGERIE shopfront, two alternating colours.
- `stairs_01` centre (16, -6.55); size X 1.6, Y 0.9; bottom at z = 0.15; parts: 3 × `_step`, 2 × `_handrail`; 3 solid steps `_step_<n>` 1.6 wide and 0.3 deep, from the sidewalk, centred at y = -6.25, -6.55 and -6.85 with tops at z = 0.3, 0.45 and 0.6, up to the door sill of building_S4.
- `table_01` centre (-3, 5.6); size X 0.7, Y 0.7, Z 0.75; bottom at z = 0.15; parts: 1 × `_top`, 1 × `_leg`; round: `_top`.
- `chair_01` centre (-3.65, 5.6); size X 0.45, Y 0.45, Z 0.9; bottom at z = 0.15; parts: 1 × `_seat`, 1 × `_back`, 4 × `_leg`.
- `chair_02` centre (-2.35, 5.6); size X 0.45, Y 0.45, Z 0.9; bottom at z = 0.15; parts: 1 × `_seat`, 1 × `_back`, 4 × `_leg`.
- `table_02` centre (2, 5.6); size X 0.7, Y 0.7, Z 0.75; bottom at z = 0.15; parts: 1 × `_top`, 1 × `_leg`; round: `_top`.
- `chair_03` centre (1.35, 5.6); size X 0.45, Y 0.45, Z 0.9; bottom at z = 0.15; parts: 1 × `_seat`, 1 × `_back`, 4 × `_leg`.
- `chair_04` centre (2.65, 5.6); size X 0.45, Y 0.45, Z 0.9; bottom at z = 0.15; parts: 1 × `_seat`, 1 × `_back`, 4 × `_leg`.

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

Do not search the web, use a browser, generate images or delegate to sub-agents. You have at most 45 minutes. Work on your own: nobody will answer questions. When you are done, `scene.py` must be in its final state.
