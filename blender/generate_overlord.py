"""Generate a starter Skeleton Overlord model in Blender.

Run inside Blender, then export the result as glTF 2.0 (.glb) with +Y up
to assets/models/overlord.glb. The game loads that file automatically
when it exists and otherwise uses the built-in procedural overlord.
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


def build_overlord():
    bone = material("Bone", (0.94, 0.90, 0.80), 0.5)
    dark = material("Dark Armor", (0.05, 0.03, 0.12), 0.55, 0.3)
    purple = material("Royal Purple", (0.16, 0.07, 0.34), 0.75)
    gold = material("Gold Trim", (0.91, 0.77, 0.46), 0.28, 0.85)
    soul = material("Soul Fire", (0.45, 0.25, 1.0), 0.25)

    add_mesh("cylinder", "Armored Skirt", (0, 0, 0.85), (0.72, 0.72, 0.62), purple)
    add_mesh("cylinder", "Spine", (0, -0.08, 1.95), (0.11, 0.11, 0.58), bone)
    for index, z in enumerate((2.32, 2.14, 1.96, 1.78)):
        add_mesh(
            "torus",
            f"Rib {index + 1}",
            (0, 0, z),
            (0.52 - index * 0.04, 0.42 - index * 0.03, 0.05),
            bone,
            (math.radians(90), 0, 0),
        )
    add_mesh("sphere", "Soul Core", (0, 0.28, 2.08), (0.2, 0.2, 0.2), soul)

    for side in (-1, 1):
        label = "Left" if side < 0 else "Right"
        add_mesh("sphere", f"{label} Pauldron", (side * 0.68, 0, 2.48), (0.46, 0.42, 0.32), dark)
        add_mesh("cylinder", f"{label} Upper Arm", (side * 0.84, 0, 2.0), (0.1, 0.1, 0.46), bone)
        add_mesh("cylinder", f"{label} Forearm", (side * 0.98, 0.08, 1.28), (0.085, 0.085, 0.44), bone)
        add_mesh("sphere", f"{label} Hand", (side * 1.04, 0.14, 0.82), (0.15, 0.15, 0.2), bone)
        add_mesh("cylinder", f"{label} Thigh", (side * 0.28, 0, 0.78), (0.11, 0.11, 0.4), bone)
        add_mesh("cylinder", f"{label} Shin", (side * 0.34, 0, 0.3), (0.09, 0.09, 0.36), bone)

    add_mesh("sphere", "Skull", (0, 0, 3.02), (0.42, 0.44, 0.5), bone)
    add_mesh("cube", "Jaw", (0, 0.08, 2.62), (0.26, 0.21, 0.12), bone)
    for side in (-1, 1):
        add_mesh("sphere", "Burning Eye", (side * 0.16, 0.42, 3.08), (0.065, 0.065, 0.065), soul)

    add_mesh("cylinder", "Crown", (0, 0, 3.48), (0.5, 0.5, 0.13), dark)
    for index in range(7):
        angle = index / 7 * math.pi * 2
        add_mesh(
            "cone",
            f"Crown Spike {index + 1}",
            (math.sin(angle) * 0.46, math.cos(angle) * 0.46, 3.82),
            (0.1, 0.1, 0.34),
            gold if index % 2 else dark,
        )

    add_mesh("cylinder", "Soul Scythe Staff", (1.04, 0.22, 2.05), (0.06, 0.06, 1.58), dark)
    add_mesh(
        "torus",
        "Soul Scythe Blade",
        (1.48, 0.22, 3.55),
        (0.82, 0.82, 0.075),
        gold,
        (0, math.radians(90), math.radians(35)),
    )


clear_scene()
build_overlord()
print("Skeleton Overlord starter model created. Export it as assets/models/overlord.glb.")
