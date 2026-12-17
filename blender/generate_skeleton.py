"""Generate a starter rigged skeleton mage in Blender.

Run inside Blender, then export the result as glTF 2.0 (.glb) with +Y up
to assets/models/skeleton.glb. The game loads that file automatically
when it exists and otherwise uses the built-in procedural skeleton.

The starter includes a named armature, mesh parts parented to bones,
and simple Idle, Walk, and Cast actions. It is a base for hand polish,
not a finished production model.
"""

import math

import bpy


PARTS = {}


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    PARTS.clear()


def material(name, color, roughness=0.55, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def add_mesh(kind, name, location, scale, mat, rotation=(0, 0, 0)):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(location=location)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(location=location)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(location=location)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(location=location)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    if mat:
        obj.data.materials.append(mat)
    PARTS[name] = obj
    return obj


def build_skeleton_meshes():
    bone = material("Bone", (0.94, 0.90, 0.80), 0.55)
    pants = material("Cropped Pants", (0.16, 0.20, 0.32), 0.92)
    wood = material("Wooden Staff", (0.36, 0.23, 0.13), 0.95)
    soul = material("Eye Glow", (0.35, 0.85, 1.0), 0.25)

    add_mesh("cylinder", "Spine", (0, -0.05, 1.92), (0.1, 0.1, 0.54), bone)
    for index, z in enumerate((2.34, 2.17, 2.0, 1.83, 1.66)):
        add_mesh(
            "torus",
            f"Rib {index + 1}",
            (0, 0, z),
            (0.52 - index * 0.035, 0.42 - index * 0.03, 0.04),
            bone,
            (math.radians(90), 0, 0),
        )
    add_mesh("sphere", "Pelvis", (0, 0, 1.38), (0.44, 0.3, 0.24), bone)
    add_mesh("cylinder", "Pants Waist", (0, 0, 1.34), (0.45, 0.38, 0.22), pants)

    for side in (-1, 1):
        label = "Left" if side < 0 else "Right"
        add_mesh("cylinder", f"{label} Pant Leg", (side * 0.27, 0, 0.98), (0.19, 0.19, 0.38), pants)
        add_mesh("cylinder", f"{label} Shin Bone", (side * 0.27, 0, 0.34), (0.075, 0.075, 0.3), bone)
        add_mesh("cube", f"{label} Foot", (side * 0.27, 0.12, 0.05), (0.12, 0.24, 0.05), bone)
        add_mesh("sphere", f"{label} Shoulder", (side * 0.62, 0, 2.44), (0.15, 0.15, 0.15), bone)
        add_mesh("cylinder", f"{label} Upper Arm", (side * 0.68, 0, 2.06), (0.085, 0.085, 0.37), bone)
        add_mesh("cylinder", f"{label} Forearm", (side * 0.74, 0.04, 1.38), (0.07, 0.07, 0.34), bone)
        add_mesh("sphere", f"{label} Hand", (side * 0.78, 0.06, 1.02), (0.13, 0.13, 0.16), bone)

    add_mesh("sphere", "Skull", (0, 0, 2.98), (0.4, 0.42, 0.47), bone)
    add_mesh("cube", "Jaw", (0, 0.07, 2.58), (0.25, 0.21, 0.11), bone)
    for side in (-1, 1):
        label = "Left" if side < 0 else "Right"
        add_mesh("sphere", f"{label} Glowing Eye", (side * 0.15, 0.4, 3.04), (0.055, 0.055, 0.055), soul)

    add_mesh("cylinder", "Wooden Staff", (0.82, 0.28, 2.2), (0.055, 0.055, 1.55), wood)
    add_mesh(
        "torus",
        "Staff Crook",
        (0.98, 0.28, 3.78),
        (0.34, 0.34, 0.055),
        wood,
        (0, math.radians(90), math.radians(25)),
    )
    add_mesh("sphere", "Staff Crystal", (1.14, 0.3, 3.92), (0.13, 0.13, 0.2), soul)


BONES = {
    "Hips": ((0, 0, 1.32), (0, 0, 1.58), None),
    "Spine": ((0, 0, 1.58), (0, 0, 2.28), "Hips"),
    "Chest": ((0, 0, 2.28), (0, 0, 2.56), "Spine"),
    "Head": ((0, 0, 2.56), (0, 0, 3.34), "Chest"),
    "Jaw": ((0, 0.05, 2.62), (0, 0.34, 2.48), "Head"),
    "UpperArm.L": ((-0.62, 0, 2.44), (-0.68, 0, 1.74), "Chest"),
    "Forearm.L": ((-0.68, 0, 1.74), (-0.76, 0.05, 1.08), "UpperArm.L"),
    "Hand.L": ((-0.76, 0.05, 1.08), (-0.8, 0.08, 0.82), "Forearm.L"),
    "UpperArm.R": ((0.62, 0, 2.44), (0.68, 0, 1.74), "Chest"),
    "Forearm.R": ((0.68, 0, 1.74), (0.78, 0.08, 1.08), "UpperArm.R"),
    "Hand.R": ((0.78, 0.08, 1.08), (0.82, 0.12, 0.82), "Forearm.R"),
    "Thigh.L": ((-0.27, 0, 1.32), (-0.27, 0, 0.62), "Hips"),
    "Shin.L": ((-0.27, 0, 0.62), (-0.27, 0, 0.08), "Thigh.L"),
    "Foot.L": ((-0.27, 0, 0.08), (-0.27, 0.42, 0.04), "Shin.L"),
    "Thigh.R": ((0.27, 0, 1.32), (0.27, 0, 0.62), "Hips"),
    "Shin.R": ((0.27, 0, 0.62), (0.27, 0, 0.08), "Thigh.R"),
    "Foot.R": ((0.27, 0, 0.08), (0.27, 0.42, 0.04), "Shin.R"),
    "Staff": ((0.82, 0.28, 1.02), (1.05, 0.3, 3.82), "Hand.R"),
}

PART_BONES = {
    "Pelvis": "Hips",
    "Pants Waist": "Hips",
    "Spine": "Spine",
    "Rib 1": "Chest",
    "Rib 2": "Chest",
    "Rib 3": "Spine",
    "Rib 4": "Spine",
    "Rib 5": "Spine",
    "Skull": "Head",
    "Jaw": "Jaw",
    "Left Glowing Eye": "Head",
    "Right Glowing Eye": "Head",
    "Left Pant Leg": "Thigh.L",
    "Left Shin Bone": "Shin.L",
    "Left Foot": "Foot.L",
    "Right Pant Leg": "Thigh.R",
    "Right Shin Bone": "Shin.R",
    "Right Foot": "Foot.R",
    "Left Shoulder": "UpperArm.L",
    "Left Upper Arm": "UpperArm.L",
    "Left Forearm": "Forearm.L",
    "Left Hand": "Hand.L",
    "Right Shoulder": "UpperArm.R",
    "Right Upper Arm": "UpperArm.R",
    "Right Forearm": "Forearm.R",
    "Right Hand": "Hand.R",
    "Wooden Staff": "Staff",
    "Staff Crook": "Staff",
    "Staff Crystal": "Staff",
}


def build_armature():
    armature_data = bpy.data.armatures.new("SkeletonRig")
    armature = bpy.data.objects.new("SkeletonRig", armature_data)
    bpy.context.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = {}
    for name, (head, tail, parent) in BONES.items():
        bone = armature_data.edit_bones.new(name)
        bone.head = head
        bone.tail = tail
        bone.use_deform = True
        edit_bones[name] = bone
    for name, (_head, _tail, parent) in BONES.items():
        if parent:
            edit_bones[name].parent = edit_bones[parent]
            edit_bones[name].use_connect = False

    bpy.ops.object.mode_set(mode="OBJECT")
    for part_name, bone_name in PART_BONES.items():
        part = PARTS.get(part_name)
        if not part:
            continue
        world_matrix = part.matrix_world.copy()
        part.parent = armature
        part.parent_type = "BONE"
        part.parent_bone = bone_name
        part.matrix_world = world_matrix
    return armature


def key_pose(armature, frame, rotations):
    for bone_name, rotation in rotations.items():
        pose_bone = armature.pose.bones[bone_name]
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = rotation
        pose_bone.keyframe_insert(data_path="rotation_euler", frame=frame)


def reset_pose(armature):
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = (0, 0, 0)
        pose_bone.location = (0, 0, 0)


def make_action(armature, name, keys):
    reset_pose(armature)
    action = bpy.data.actions.new(name=name)
    armature.animation_data.action = action
    for frame, rotations in keys:
        reset_pose(armature)
        key_pose(armature, frame, rotations)
    track = armature.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 1, action)
    strip.frame_end = max(frame for frame, _rotations in keys)
    return action


def build_actions(armature):
    if not armature.animation_data:
        armature.animation_data_create()

    idle = [
        (1, {"Chest": (0.02, 0, 0), "Head": (0, 0.04, 0)}),
        (24, {"Chest": (-0.03, 0.05, 0), "Head": (0, -0.05, 0),
              "UpperArm.L": (0.06, 0, 0), "UpperArm.R": (-0.06, 0, 0)}),
        (48, {"Chest": (0.02, 0, 0), "Head": (0, 0.04, 0)}),
    ]
    walk = [
        (1, {"Thigh.L": (0.62, 0, 0), "Thigh.R": (-0.62, 0, 0),
             "Shin.L": (-0.18, 0, 0), "Shin.R": (-0.72, 0, 0),
             "UpperArm.L": (-0.48, 0, 0), "UpperArm.R": (0.38, 0, 0),
             "Hips": (0, 0.08, 0), "Chest": (0.08, -0.08, 0)}),
        (12, {"Thigh.L": (0, 0, 0), "Thigh.R": (0, 0, 0),
              "Shin.L": (-0.42, 0, 0), "Shin.R": (-0.12, 0, 0),
              "Hips": (0, 0, 0), "Chest": (0.1, 0, 0)}),
        (24, {"Thigh.L": (-0.62, 0, 0), "Thigh.R": (0.62, 0, 0),
              "Shin.L": (-0.72, 0, 0), "Shin.R": (-0.18, 0, 0),
              "UpperArm.L": (0.48, 0, 0), "UpperArm.R": (-0.38, 0, 0),
              "Hips": (0, -0.08, 0), "Chest": (0.08, 0.08, 0)}),
        (36, {"Thigh.L": (0, 0, 0), "Thigh.R": (0, 0, 0),
              "Shin.L": (-0.12, 0, 0), "Shin.R": (-0.42, 0, 0),
              "Hips": (0, 0, 0), "Chest": (0.1, 0, 0)}),
        (48, {"Thigh.L": (0.62, 0, 0), "Thigh.R": (-0.62, 0, 0),
              "Shin.L": (-0.18, 0, 0), "Shin.R": (-0.72, 0, 0),
              "UpperArm.L": (-0.48, 0, 0), "UpperArm.R": (0.38, 0, 0),
              "Hips": (0, 0.08, 0), "Chest": (0.08, -0.08, 0)}),
    ]
    cast = [
        (1, {"Chest": (0, 0, 0), "UpperArm.R": (0, 0, 0), "Forearm.R": (0, 0, 0)}),
        (10, {"Chest": (-0.12, -0.38, 0), "UpperArm.R": (-2.25, 0, -0.25),
              "Forearm.R": (-0.72, 0, 0), "UpperArm.L": (-0.72, 0, 0.42),
              "Head": (-0.12, 0.12, 0), "Jaw": (0.22, 0, 0)}),
        (18, {"Chest": (0.18, 0.34, 0), "UpperArm.R": (-1.28, 0, 0.05),
              "Forearm.R": (-0.08, 0, 0), "UpperArm.L": (0.28, 0, 0.18),
              "Head": (0.04, -0.08, 0), "Jaw": (0.34, 0, 0)}),
        (30, {"Chest": (0.04, 0.08, 0), "UpperArm.R": (-0.58, 0, 0),
              "Forearm.R": (-0.32, 0, 0), "Jaw": (0.06, 0, 0)}),
        (42, {"Chest": (0, 0, 0), "UpperArm.R": (0, 0, 0), "Forearm.R": (0, 0, 0)}),
    ]

    make_action(armature, "Idle", idle)
    make_action(armature, "Walk", walk)
    make_action(armature, "Cast", cast)
    reset_pose(armature)
    armature.animation_data.action = bpy.data.actions["Idle"]


clear_scene()
build_skeleton_meshes()
rig = build_armature()
build_actions(rig)
print("Rigged skeleton mage starter created with Idle, Walk, and Cast actions.")
print("Export it as assets/models/skeleton.glb.")
