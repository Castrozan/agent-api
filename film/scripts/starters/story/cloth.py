import math

import bpy
from kit import finish


def woven_sheet(name, width, height, cells):
    longest = max(width, height)
    columns, rows = max(8, round(cells * width / longest)), max(8, round(cells * height / longest))
    step = columns + 1
    vertices = [
        ((column / columns - 0.5) * width, 0.002 * math.sin(column * 0.23 + row * 0.13), -row / rows * height)
        for row in range(rows + 1)
        for column in range(step)
    ]
    faces = [
        (first, first + 1, first + step + 1, first + step)
        for row in range(rows)
        for first in range(row * step, row * step + columns)
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    layout = mesh.uv_layers.new()
    for loop in mesh.loops:
        x, _, z = vertices[loop.vertex_index]
        layout.data[loop.index].uv = (x / width + 0.5, z / height + 1)
    return mesh, columns


def cloth(name, width, height, at, surface, frames, pins=5, cells=48, stiffness=0.4, mass=0.18):
    if frames[0] < 1:
        raise ValueError(f"{name}: Blender freezes cloth baked before frame 1; start at 1 or later")
    mesh, columns = woven_sheet(name, width, height, cells)
    thing = bpy.data.objects.new(name, mesh)
    thing.location = at
    bpy.context.collection.objects.link(thing)
    held = thing.vertex_groups.new(name="held")
    held.add([round(index * columns / (pins - 1)) for index in range(pins)], 1.0, "REPLACE")
    simulated = thing.modifiers.new("cloth", "CLOTH")
    settings = simulated.settings
    settings.vertex_group_mass = "held"
    settings.quality = 6
    settings.mass = mass
    settings.air_damping = 1.2
    settings.tension_stiffness = settings.compression_stiffness = 12
    settings.shear_stiffness = 6
    settings.bending_stiffness = stiffness
    simulated.point_cache.frame_start, simulated.point_cache.frame_end = frames
    finish(thing, name, surface)
    thing.modifiers.new("thickness", "SOLIDIFY").thickness = 0.0015
    rounding = thing.modifiers.new("smooth", "SUBSURF")
    rounding.levels = rounding.render_levels = 1
    return thing


def wind(keys, heading=0.0, gusts=2.5, seed=1):
    bpy.ops.object.effector_add(type="WIND", rotation=(-math.pi / 2, 0, heading))
    source = bpy.context.object
    source.field.noise = gusts
    source.field.seed = seed
    for frame, strength in keys:
        source.field.strength = strength
        source.field.keyframe_insert("strength", frame=frame)
    return source


def settle():
    bpy.ops.ptcache.bake_all(bake=True)
