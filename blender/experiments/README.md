# Blender asset experiments

Original Blender assets for Arcanum, built headless with Blender 5.3.1.
The workflow adapts ideas from MIT licensed Blender agent skills: gated
hero asset phases with measured review renders, specialist rigging and
animation passes, game triangle budgets, spec first prop modeling with
fixed review views, and GLB export verified by clean reimport. All model,
rig, animation and texture work here is original. No third party assets.

## Scripts

- `build_skeleton.py` builds the skeleton mage: anatomical skull with deep
  sockets, nasal cavity, cheekbones, separate mandible and teeth, curved
  ribcage, clavicles, pelvis, separate limb bones, hands and feet with
  fingers and toes, cropped dark pants with folds, seams, belt, pouch and
  torn cuffs, and a crooked wooden staff with leather wraps and a crystal.
  It rigs 43 bones and bakes ten clips from joint target poses with two
  bone IK: Idle, Walk, StrafeLeft, StrafeRight, Backpedal, Dash, Cast,
  Ward, Hurt, Death. Strafe clips step sideways with feet yawed toward
  travel, so the feet match the movement direction.
- `render_review.py` renders fixed front, side, back and three quarter
  views plus walk, strafe, cast, ward and death poses from the saved
  blend file.
- `qa_glb.py` reimports a GLB into a fresh scene and reports objects,
  meshes, triangles, bones, clips, materials, images, bounding box,
  unweighted vertices and missing textures.
- `build_lantern.py` builds an original kingdom lantern post prop with a
  stone base, timber post, iron bracket and emissive lantern glass.

## Run

```sh
blender -b --factory-startup --python build_skeleton.py -- --out <dir>
blender -b <dir>/skeleton-blender-v1.blend --python render_review.py -- --out <dir>
blender -b --factory-startup --python qa_glb.py -- <dir>/skeleton-blender-v1.glb
blender -b --factory-startup --python build_lantern.py -- --out <dir>
```

The approved skeleton export ships at `assets/models/skeleton.glb` with a
licence manifest entry. Blend files and unlisted binaries stay out of the
repository tree. The game blends the GLB locomotion clips from local
movement and keeps the procedural skeleton as fallback if loading fails.
The shipped skeleton is 19,992 triangles with 43 bones and ten clips.

## Conventions

Meters, Z up in Blender, character faces -Y, left side is +X, glTF export
with +Y up. Painted textures are generated in the build script from value
noise. Materials are Principled BSDF: bone, cloth, leather, wood, metal
and emissive crystal.
