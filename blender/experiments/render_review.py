"""Render review shots of the skeleton asset from fixed cameras.

Run headless:
  blender -b skeleton-blender-v1.blend --python render_review.py -- --out <dir>

Fixed front, side, back and three quarter views plus posed frames for walk,
strafe, cast and death. Renders are real Cycles renders of the model.
"""
import bpy
import math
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
armature = bpy.data.objects["SkeletonRig"]
armature.data.pose_position = "POSE"

# Studio: ground disc, backdrop, three point lighting.
def add_ground():
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=3.2,
                                      fill_type="NGON", location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "ReviewGround"
    mat = bpy.data.materials.new("ReviewGroundMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.10, 0.10, 0.13, 1)
    bsdf.inputs["Roughness"].default_value = 0.92
    ground.data.materials.append(mat)

def add_light(name, loc, energy, color, size=2.0):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    direction = Vector((0, 0, 0.95)) - Vector(loc)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj

add_ground()
add_light("Key", (-2.6, -3.4, 3.4), 900, (1.0, 0.88, 0.74), 2.4)
add_light("Fill", (3.0, -2.2, 1.6), 260, (0.72, 0.82, 1.0), 2.6)
add_light("Rim", (1.4, 3.2, 2.8), 700, (0.75, 0.55, 1.0), 2.0)

world = bpy.data.worlds.new("ReviewWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.035, 0.035, 0.055, 1)
bg.inputs[1].default_value = 0.55

cam_data = bpy.data.cameras.new("ReviewCam")
cam_data.lens = 52
cam = bpy.data.objects.new("ReviewCam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam

def place_camera(loc, target=(0, 0, 0.92)):
    cam.location = loc
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 28
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 560
scene.render.resolution_y = 700
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

SHOTS = [
    # name, action, frame, camera location, target
    ("front", "Idle", 18, (0, -4.35, 1.08), (0, 0, 0.92)),
    ("side", "Idle", 18, (4.35, 0, 1.08), (0, 0, 0.92)),
    ("back", "Idle", 18, (0, 4.35, 1.08), (0, 0, 0.92)),
    ("hero", "Idle", 18, (-2.45, -3.35, 1.45), (0, 0, 0.95)),
    ("walk", "Walk", 7, (-2.7, -3.1, 1.25), (0, 0, 0.88)),
    ("strafe", "StrafeLeft", 7, (0, -4.35, 1.08), (0, 0, 0.88)),
    ("cast", "Cast", 17, (-2.7, -3.2, 1.35), (0, -0.1, 0.95)),
    ("death", "Death", 50, (-2.9, -2.9, 1.9), (0, 0.1, 0.35)),
    ("ward", "Ward", 10, (-2.6, -3.3, 1.3), (0, 0, 0.92)),
]

only = None
for i, a in enumerate(argv):
    if a == "--shots" and i + 1 < len(argv):
        only = set(argv[i + 1].split(","))
for name, action, frame, loc, target in SHOTS:
    if only and name not in only:
        continue
    armature.animation_data.action = bpy.data.actions[action]
    scene.frame_set(frame)
    place_camera(loc, target)
    scene.render.filepath = os.path.join(OUT, "review_" + name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name, action, frame)
