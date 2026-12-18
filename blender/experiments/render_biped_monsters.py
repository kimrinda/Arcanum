"""Render review shots of the four biped monster GLBs.

Run headless:
  blender -b --factory-startup --python render_biped_monsters.py
  blender -b --factory-startup --python render_biped_monsters.py -- --out <dir>

Each monster gets a front view, a three quarter view and an attack pose.
Renders are real Cycles renders of the exported GLB files, imported fresh.
Compose them with compose_biped_contact.py.
"""
import bpy
import os
import sys
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = "/tmp/arcanum-biped-renders"
ONLY = None
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])
    if a == "--only" and i + 1 < len(argv):
        ONLY = set(argv[i + 1].split(","))
os.makedirs(OUT, exist_ok=True)

# key, display height for framing, attack hit frame
MONSTERS = [
    ("goblin", 1.28, 8),
    ("skeleton-enemy", 1.80, 10),
    ("dark-mage", 2.02, 11),
    ("orc", 1.95, 11),
]


def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions,
                  bpy.data.materials, bpy.data.images, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            block.remove(item)


def add_ground():
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=3.4,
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


def setup_studio(scene):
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
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.render.resolution_x = 520
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    return cam


def place_camera(cam, loc, target):
    cam.location = loc
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_monster(key, height, attack_frame):
    clean_scene()
    path = os.path.join(PROJECT_DIR, "assets", "models", key + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    # Remove the importer bone display helper so it cannot render.
    helper = bpy.data.objects.get("Icosphere")
    if helper:
        bpy.data.objects.remove(helper, do_unlink=True)
    armature = [o for o in bpy.context.scene.objects
                if o.type == "ARMATURE"][0]
    armature.data.pose_position = "POSE"
    scene = bpy.context.scene
    cam = setup_studio(scene)
    d = height * 2.55
    shots = [
        ("front", "Idle", 10, (0, -d, height * 0.58),
         (0, 0, height * 0.50)),
        ("three_quarter", "Idle", 10,
         (-d * 0.60, -d * 0.80, height * 0.72), (0, 0, height * 0.50)),
        ("attack", "Attack", attack_frame,
         (-d * 0.64, -d * 0.78, height * 0.64), (0, -0.12, height * 0.48)),
    ]
    for name, action, frame, loc, target in shots:
        armature.animation_data.action = bpy.data.actions[action]
        scene.frame_set(frame)
        place_camera(cam, loc, target)
        scene.render.filepath = os.path.join(
            OUT, "%s_%s.png" % (key, name))
        bpy.ops.render.render(write_still=True)
        print("RENDERED", key, name, action, frame)


for key, height, attack_frame in MONSTERS:
    if ONLY is None or key in ONLY:
        render_monster(key, height, attack_frame)
print("RENDER_DONE " + OUT)
