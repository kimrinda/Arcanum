"""Render one review shot of the lantern post prop.

Run headless:
  blender -b lantern-post-v1.blend --python render_lantern.py -- --out <dir>
"""
import bpy
import os
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.expanduser("~/workspace/your_files/arcanum-blender-experiment")
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])
os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene

bpy.ops.mesh.primitive_circle_add(vertices=48, radius=3.0, fill_type="NGON",
                                  location=(0, 0, 0))
ground = bpy.context.active_object
mat = bpy.data.materials.new("ReviewGroundMat")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.10, 0.10, 0.13, 1)
bsdf.inputs["Roughness"].default_value = 0.92
ground.data.materials.append(mat)

def add_light(name, loc, energy, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.size = 2.4
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    direction = Vector((0, -0.2, 1.4)) - Vector(loc)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

add_light("Key", (-2.6, -3.4, 3.6), 900, (1.0, 0.88, 0.74))
add_light("Fill", (3.0, -2.2, 1.8), 260, (0.72, 0.82, 1.0))
add_light("Rim", (1.4, 3.2, 3.0), 650, (0.75, 0.55, 1.0))

world = bpy.data.worlds.new("ReviewWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.035, 0.035, 0.055, 1)
bg.inputs[1].default_value = 0.55

cam_data = bpy.data.cameras.new("ReviewCam")
cam_data.lens = 50
cam = bpy.data.objects.new("ReviewCam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam
cam.location = (-2.7, -3.9, 2.0)
direction = Vector((0, -0.25, 1.35)) - cam.location
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 28
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 640
scene.render.resolution_y = 800
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.filepath = os.path.join(OUT, "review_lantern.png")
bpy.ops.render.render(write_still=True)
print("RENDERED lantern")
