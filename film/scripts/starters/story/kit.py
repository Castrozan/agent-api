import math
import random

import bpy
from mathutils import Vector

NAVY = (0.012, 0.028, 0.06)
MINT = (0.15, 0.75, 0.53)
GOLD = (0.83, 0.47, 0.11)
CREAM = (0.72, 0.66, 0.54)
BRASS = (0.72, 0.43, 0.14)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("night")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (0.0015, 0.0025, 0.007, 1)
    return scene


def material(name, color, roughness=0.5, metallic=0.0, bump=0.0, bump_scale=40.0, variation=0.0, **inputs):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    for key, value in inputs.items():
        shader.inputs[key.replace("_", " ")].default_value = value
    if bump or variation:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 8
        coordinates = nodes.new("ShaderNodeTexCoord")
        links.new(coordinates.outputs["Object"], noise.inputs["Vector"])
        if bump:
            relief = nodes.new("ShaderNodeBump")
            relief.inputs["Strength"].default_value = bump
            relief.inputs["Distance"].default_value = 0.002
            links.new(noise.outputs["Fac"], relief.inputs["Height"])
            links.new(relief.outputs["Normal"], shader.inputs["Normal"])
        if variation:
            spread = nodes.new("ShaderNodeMapRange")
            spread.inputs["To Min"].default_value = max(0.02, roughness - variation)
            spread.inputs["To Max"].default_value = min(1.0, roughness + variation)
            links.new(noise.outputs["Fac"], spread.inputs["Value"])
            links.new(spread.outputs["Result"], shader.inputs["Roughness"])
    return made


def wood(name, dark, light, scale=3.0, roughness=0.32):
    made = material(name, dark, roughness)
    nodes, links = made.node_tree.nodes, made.node_tree.links
    shader = nodes["Principled BSDF"]
    coordinates = nodes.new("ShaderNodeTexCoord")
    stretch = nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (0.6, 9.0, 9.0)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 12
    noise.inputs["Distortion"].default_value = 1.2
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (*light, 1)
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = 0.25
    relief.inputs["Distance"].default_value = 0.001
    links.new(coordinates.outputs["Object"], stretch.inputs["Vector"])
    links.new(stretch.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(noise.outputs["Fac"], relief.inputs["Height"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(relief.outputs["Normal"], shader.inputs["Normal"])
    return made


def glow(name, color, strength):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    shader = made.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = strength
    return made


def printed(name, image_path, roughness=0.75):
    made = material(name, (1, 1, 1), roughness)
    nodes, links = made.node_tree.nodes, made.node_tree.links
    picture = nodes.new("ShaderNodeTexImage")
    picture.image = bpy.data.images.load(str(image_path), check_existing=True)
    links.new(picture.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return made


def finish(thing, name, surface, bevel=0.0, smooth=True, parent=None):
    thing.name = name
    if surface:
        thing.data.materials.clear()
        thing.data.materials.append(surface)
    if bevel:
        rounding = thing.modifiers.new("round", "BEVEL")
        rounding.width = bevel
        rounding.segments = 4
        rounding.limit_method = "ANGLE"
        rounding.harden_normals = True
    if smooth:
        for face in thing.data.polygons:
            face.use_smooth = True
    if parent:
        thing.parent = parent
    return thing


def box(name, size, at, surface, bevel=0.004, turn=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=turn)
    thing = bpy.context.object
    thing.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(thing, name, surface, bevel, parent=parent)


def cylinder(name, radius, depth, at, surface, bevel=0.002, turn=(0, 0, 0), sides=64, top=None, parent=None):
    bpy.ops.mesh.primitive_cone_add(
        radius1=radius, radius2=radius if top is None else top, depth=depth, location=at, rotation=turn, vertices=sides
    )
    return finish(bpy.context.object, name, surface, bevel, parent=parent)


def ball(name, radius, at, surface, squash=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=at, segments=64, ring_count=32)
    thing = bpy.context.object
    thing.scale = squash
    return finish(thing, name, surface, parent=parent)


def pivot(name, at=(0, 0, 0), parent=None):
    thing = bpy.data.objects.new(name, None)
    thing.location = at
    thing.parent = parent
    bpy.context.collection.objects.link(thing)
    return thing


def tube(name, points, radius, surface, parent=None):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 6
    curve.resolution_u = 24
    path = curve.splines.new("BEZIER")
    path.bezier_points.add(len(points) - 1)
    for knot, point in zip(path.bezier_points, points):
        knot.co = point
        knot.handle_left_type = knot.handle_right_type = "AUTO"
    thing = bpy.data.objects.new(name, curve)
    thing.data.materials.append(surface)
    thing.parent = parent
    bpy.context.collection.objects.link(thing)
    return thing


def lettering(name, text, size, at, surface, font, turn=(math.pi / 2, 0, 0), depth=0.004, parent=None, align="CENTER"):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = text
    curve.font = bpy.data.fonts.load(str(font), check_existing=True)
    curve.size = size
    curve.extrude = depth
    curve.bevel_depth = depth * 0.2
    curve.align_x = align
    curve.align_y = "CENTER"
    thing = bpy.data.objects.new(name, curve)
    thing.location = at
    thing.rotation_euler = turn
    thing.data.materials.append(surface)
    thing.parent = parent
    bpy.context.collection.objects.link(thing)
    return thing


def area_light(name, at, target, watts, size, color=(1, 1, 1), size_y=None):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy = watts
    lamp.color = color
    lamp.size = size
    if size_y:
        lamp.shape = "RECTANGLE"
        lamp.size_y = size_y
    thing = bpy.data.objects.new(name, lamp)
    thing.location = at
    thing.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(thing)
    return thing


def spot_light(name, at, target, watts, degrees, color=(1, 1, 1), radius=0.02, blend=0.5):
    lamp = bpy.data.lights.new(name, "SPOT")
    lamp.energy = watts
    lamp.color = color
    lamp.spot_size = math.radians(degrees)
    lamp.spot_blend = blend
    lamp.shadow_soft_size = radius
    thing = bpy.data.objects.new(name, lamp)
    thing.location = at
    thing.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(thing)
    return thing


def camera(at, target, lens, focus=None, stop=2.0):
    lens_data = bpy.data.cameras.new("camera")
    lens_data.lens = lens
    lens_data.clip_start = 0.005
    thing = bpy.data.objects.new("camera", lens_data)
    thing.location = at
    bpy.context.collection.objects.link(thing)
    aim = pivot("aim", target)
    follow = thing.constraints.new("TRACK_TO")
    follow.target = aim
    follow.track_axis = "TRACK_NEGATIVE_Z"
    follow.up_axis = "UP_Y"
    sharp = pivot("focus", focus or target)
    lens_data.dof.use_dof = True
    lens_data.dof.focus_object = sharp
    lens_data.dof.aperture_fstop = stop
    lens_data.dof.aperture_blades = 7
    bpy.context.scene.camera = thing
    return thing, aim, sharp


def dot(at=(0, 0, 0), size=0.05):
    gold = material(
        "dot gold",
        (0.93, 0.47, 0.05),
        0.36,
        Coat_Weight=0.45,
        Coat_Roughness=0.12,
        Subsurface_Weight=0.25,
        Subsurface_Radius=(0.02, 0.008, 0.002),
    )
    black = material("dot eye", (0.004, 0.004, 0.005), 0.06)
    root = pivot("dot", at)
    body = pivot("dot body", (0, 0, size * 1.28), root)
    ball("dot shell", size, (0, 0, 0), gold, parent=body)
    eyes = []
    for side in (-1, 1):
        lid = pivot(f"eye {side}", (side * size * 0.31, -size * 0.93, size * 0.16), body)
        ball(f"eyeball {side}", size * 0.145, (0, 0, 0), black, (0.8, 0.5, 1.25), lid)
        eyes.append(lid)
    ball("mouth", size * 0.07, (0, -size * 0.985, -size * 0.1), black, (1.9, 0.4, 0.34), body)
    legs = []
    for side in (-1, 1):
        hip = pivot(f"hip {side}", (side * size * 0.36, 0, -size * 0.86), body)
        cylinder(f"leg {side}", size * 0.12, size * 0.34, (0, 0, -size * 0.14), gold, 0.0, parent=hip)
        ball(f"foot {side}", size * 0.21, (0, -size * 0.09, -size * 0.32), gold, (1, 1.45, 0.62), hip)
        legs.append(hip)
    return {"root": root, "body": body, "eyes": eyes, "legs": legs, "size": size}


def ribbon(name, path, width, page, surface, thickness=0.0):
    distances = [0.0]
    for before, after in zip(path, path[1:]):
        distances.append(distances[-1] + (Vector(after) - Vector(before)).length)
    vertices, faces = [], []
    for point in path:
        vertices += [(point[0] - width / 2, point[1], point[2]), (point[0] + width / 2, point[1], point[2])]
    for step in range(len(path) - 1):
        faces.append((2 * step, 2 * step + 1, 2 * step + 3, 2 * step + 2))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    layout = mesh.uv_layers.new()
    for step, face in enumerate(mesh.polygons):
        low, high = distances[step] / page, distances[step + 1] / page
        for loop, uv in zip(face.loop_indices, ((0, low), (1, low), (1, high), (0, high))):
            layout.data[loop].uv = uv
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(thing)
    return finish(thing, name, surface)


def city(seed=4, count=420, distance=(26, 60), width=46, height=20):
    chance = random.Random(seed)
    tints = [(1.0, 0.55, 0.22), (1.0, 0.72, 0.42), (0.45, 0.7, 1.0), (1.0, 0.25, 0.16), (0.35, 0.95, 0.75)]
    lamps = []
    for index, tint in enumerate(tints):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.09, subdivisions=2, location=(0, 0, -50))
        lamps.append(finish(bpy.context.object, f"lamp {index}", glow(f"window {index}", tint, 5.5)).data)
    for index in range(count):
        light = bpy.data.objects.new(f"window light {index}", chance.choice(lamps))
        light.location = (
            chance.uniform(-width / 2, width / 2),
            chance.uniform(*distance),
            -6 + (height + 6) * chance.random() ** 1.6,
        )
        bpy.context.collection.objects.link(light)


def scroll(surface, frames, pages):
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    picture = next(node for node in nodes if node.type == "TEX_IMAGE")
    coordinates = nodes.new("ShaderNodeTexCoord")
    travel = nodes.new("ShaderNodeMapping")
    links.new(coordinates.outputs["UV"], travel.inputs["Vector"])
    links.new(travel.outputs["Vector"], picture.inputs["Vector"])
    place = travel.inputs["Location"]
    for frame, page in zip(frames, pages):
        place.default_value = (0, -page, 0)
        place.keyframe_insert("default_value", frame=frame)


def move(thing, path, *keys):
    for frame, value in keys:
        setattr(thing, path, value)
        thing.keyframe_insert(path, frame=frame)


def blink(eyes, *frames):
    for eye in eyes:
        for frame in frames:
            move(eye, "scale", (frame - 2, (1, 1, 1)), (frame, (1.15, 1, 0.08)), (frame + 3, (1, 1, 1)))


def appear(thing, frame):
    for at, hidden in ((0, True), (frame, False)):
        thing.hide_render = hidden
        thing.keyframe_insert("hide_render", frame=at)


def walk(hero, start, stop, origin, goal, pace=7, cheat=0.6):
    size = hero["size"]
    heading = math.atan2(goal[0] - origin[0], -(goal[1] - origin[1])) - cheat
    move(hero["root"], "rotation_euler", (start - 5, tuple(hero["root"].rotation_euler)), (start, (0, 0, heading)))
    for frame in range(start, stop + 1):
        part = (frame - start) / (stop - start)
        stride = math.pi * (frame - start) / pace
        place = tuple(origin[axis] + (goal[axis] - origin[axis]) * part for axis in range(3))
        move(hero["root"], "location", (frame, place))
        hop = abs(math.sin(stride)) * size * 0.22
        move(hero["body"], "location", (frame, (0, 0, size * 1.28 + hop)))
        move(hero["body"], "rotation_euler", (frame, (0, 0.13 * math.sin(stride), 0)))
        for side, leg in zip((-1, 1), hero["legs"]):
            move(leg, "rotation_euler", (frame, (side * 0.75 * math.sin(stride), 0, 0)))
    for thing, path, rest in (
        (hero["body"], "location", (0, 0, size * 1.28)),
        (hero["body"], "rotation_euler", (0, 0, 0)),
        (hero["legs"][0], "rotation_euler", (0, 0, 0)),
        (hero["legs"][1], "rotation_euler", (0, 0, 0)),
    ):
        move(thing, path, (stop + 4, rest))


def squash(hero, frame, amount=0.2):
    move(
        hero["body"],
        "scale",
        (frame - 1, (1, 1, 1)),
        (frame + 2, (1 + amount * 0.7, 1 + amount * 0.7, 1 - amount)),
        (frame + 7, (1 - amount * 0.3, 1 - amount * 0.3, 1 + amount * 0.5)),
        (frame + 13, (1, 1, 1)),
    )


def cut(frame, view):
    marker = bpy.context.scene.timeline_markers.new(f"cut {frame}", frame=frame)
    marker.camera = view
