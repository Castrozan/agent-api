import math
import random

import bpy
from kit import material, move
from mathutils import Vector


def passes_lens(top, heading, lens, clearance):
    return any((Vector(point) - top).cross(heading).length < clearance * heading.length for point in lens)


def drop_mesh(name, low, high, count, length, radius, heading, chance, lens=(), clearance=0.0):
    vertices, faces = [], []
    for _ in range(count):
        top = Vector([chance.uniform(low[axis], high[axis]) for axis in range(3)])
        streak, wide = heading * length * chance.uniform(0.3, 1.8), radius * chance.choice((0.45, 0.6, 0.8, 1.1, 1.7))
        if passes_lens(top, heading, lens, clearance):
            continue
        first = len(vertices)
        ring = [Vector((math.cos(turn * math.pi / 2) * wide, math.sin(turn * math.pi / 2) * wide, 0)) for turn in range(4)]
        vertices += [top + side for side in ring] + [top + streak + side for side in ring]
        faces += [(first + side, first + (side + 1) % 4, first + 4 + (side + 1) % 4, first + 4 + side) for side in range(4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    return mesh


def straight(thing):
    for layer in thing.animation_data.action.layers:
        for curve in (curve for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


def rain(name, low, high, frames, count=900, speed=7.5, length=0.03, radius=0.0014, slant=(0.0, 0.0), seed=3, lens=(), clearance=0.35):
    water = material(f"{name} water", (0.9, 0.95, 1.0), 0.02, Transmission_Weight=1.0, IOR=1.33, Emission_Color=(0.6, 0.75, 1, 1), Emission_Strength=0.35)
    heading = Vector((slant[0], slant[1], -1))
    mesh = drop_mesh(name, low, high, count, length, radius, heading, random.Random(seed), lens, clearance)
    mesh.materials.append(water)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    tall = high[2] - low[2]
    fallen = (frames[1] - frames[0]) / bpy.context.scene.render.fps * speed
    for layer in range(math.ceil(fallen / tall) + 1):
        sheet = bpy.data.objects.new(f"{name} {layer}", mesh)
        sheet.parent = root
        sheet.location = -heading * tall * layer
        sheet.visible_shadow = False
        bpy.context.collection.objects.link(sheet)
    move(root, "location", (frames[0], (0, 0, 0)), (frames[1], heading * fallen))
    straight(root)
    return root


def ripples(surface, frames, scale=9.0, strength=0.25, life=6):
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    shader = nodes["Principled BSDF"]
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.voronoi_dimensions = "4D"
    cells.inputs["Scale"].default_value = scale
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], cells.inputs["Vector"])
    wave, ring = nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath")
    wave.operation, ring.operation = "MULTIPLY_ADD", "SINE"
    wave.inputs[1].default_value = 55
    for frame in range(frames[0], frames[1] + 1):
        move(cells.inputs["W"], "default_value", (frame, frame // life * 7.31))
        move(wave.inputs[2], "default_value", (frame, -(frame % life) * 2.4))
    links.new(cells.outputs["Distance"], wave.inputs[0])
    links.new(wave.outputs[0], ring.inputs[0])
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = strength
    relief.inputs["Distance"].default_value = 0.003
    links.new(ring.outputs[0], relief.inputs["Height"])
    for before in shader.inputs["Normal"].links:
        links.new(before.from_socket, relief.inputs["Normal"])
    links.new(relief.outputs["Normal"], shader.inputs["Normal"])
    return surface


def splash_mesh(name, low, high, count, radius, chance):
    vertices, faces = [], []
    for _ in range(count):
        foot = Vector((chance.uniform(low[0], high[0]), chance.uniform(low[1], high[1]), low[2]))
        age = chance.random()
        for _ in range(6):
            turn, away = chance.uniform(0, math.tau), chance.uniform(0.3, 1) * age * 0.05
            at = foot + Vector((math.cos(turn) * away, math.sin(turn) * away, 0.16 * age * (1 - age) * chance.uniform(0.4, 1.2)))
            first, wide = len(vertices), radius * chance.uniform(0.5, 1.3)
            vertices += [at + Vector(way) * wide for way in ((1, 0, 0), (-0.5, 0.87, 0), (-0.5, -0.87, 0), (0, 0, 1.6))]
            faces += [(first + a, first + b, first + c) for a, b, c in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    return mesh


def splashes(name, low, high, frames, count=260, radius=0.0022, seed=5, variants=9):
    chance = random.Random(seed)
    water = material(f"{name} water", (0.9, 0.95, 1.0), 0.02, Transmission_Weight=1.0, IOR=1.33, Emission_Color=(0.6, 0.75, 1, 1), Emission_Strength=0.35)
    for variant in range(variants):
        mesh = splash_mesh(name, low, high, count, radius, chance)
        mesh.materials.append(water)
        burst = bpy.data.objects.new(f"{name} {variant}", mesh)
        burst.visible_shadow = False
        bpy.context.collection.objects.link(burst)
        for frame in range(frames[0] - 1, frames[1] + 2):
            move(burst, "hide_render", (frame, frame % variants != variant))
