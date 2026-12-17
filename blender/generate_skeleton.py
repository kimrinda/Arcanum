"""Generate a starter skeleton mage model in Blender.

Run inside Blender, then export the result as glTF 2.0 (.glb) with +Y up
to assets/models/skeleton.glb. The game loads that file automatically
when it exists and otherwise uses the built-in procedural skeleton.
"""

import math

import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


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
    return obj


def build_skeleton():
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
        add_mesh("sphere", "Glowing Eye", (side * 0.15, 0.4, 3.04), (0.055, 0.055, 0.055), soul)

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


clear_scene()
build_skeleton()
print("Skeleton mage starter model created. Export it as assets/models/skeleton.glb.")
