import math

from kit import move


def aged(surface, amount=0.5, scale=6.0, crevice=0.02):
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    shader = nodes["Principled BSDF"]
    place = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    stains, smudges = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeTexNoise")
    for noise, size in ((stains, scale), (smudges, scale * 5)):
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = size, 8
        links.new(place, noise.inputs["Vector"])
    corners = nodes.new("ShaderNodeAmbientOcclusion")
    corners.inputs["Distance"].default_value, corners.samples = crevice, 4
    dirt = nodes.new("ShaderNodeMath")
    dirt.operation = "MULTIPLY"
    spread = nodes.new("ShaderNodeMapRange")
    for socket, value in (("From Min", 0.3), ("From Max", 0.6), ("To Min", 1 - amount), ("To Max", 1.0)):
        spread.inputs[socket].default_value = value
    links.new(stains.outputs["Fac"], spread.inputs["Value"])
    links.new(spread.outputs["Result"], dirt.inputs[0])
    links.new(corners.outputs["AO"], dirt.inputs[1])
    tint = nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    clean, dirty = tint.inputs[7], tint.inputs[6]
    colour = shader.inputs["Base Color"]
    clean.default_value = colour.default_value
    dirty.default_value = [channel * 0.35 * share for channel, share in zip(colour.default_value, (1, 0.8, 0.6))] + [1]
    for before in colour.links:
        links.new(before.from_socket, clean)
    links.new(dirt.outputs[0], tint.inputs[0])
    links.new(tint.outputs[2], colour)
    gloss = nodes.new("ShaderNodeMapRange")
    rough = shader.inputs["Roughness"].default_value
    for socket, value in (("From Min", 0.35), ("From Max", 0.7), ("To Min", rough), ("To Max", min(1, rough + 0.3 * amount))):
        gloss.inputs[socket].default_value = value
    links.new(smudges.outputs["Fac"], gloss.inputs["Value"])
    links.new(gloss.outputs["Result"], shader.inputs["Roughness"])
    return surface


def handheld(things, frames, rate, amount=0.004):
    for order, thing in enumerate(things):
        for frame in range(frames[0] - 1, frames[1] + 2, 2):
            beat = frame / rate + order * 3.7
            sway = [
                amount * (math.sin(beat * 1.9 + axis * 2.1) + 0.5 * math.sin(beat * 4.3 + axis) + 0.2 * math.sin(beat * 11 + axis * 4))
                for axis in range(3)
            ]
            move(thing, "delta_location", (frame, sway))
