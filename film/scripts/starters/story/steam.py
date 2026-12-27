import bpy
from kit import move


class Formula:
    def __init__(self, nodes, links):
        self.nodes, self.links = nodes, links

    def feed(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def __call__(self, operation, *values):
        node = self.nodes.new("ShaderNodeMath")
        node.operation = operation
        for socket, value in zip(node.inputs, values):
            self.feed(socket, value)
        return node.outputs[0]

    def noise(self, vector, moment, scale):
        node = self.nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = "4D"
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = 4
        node.inputs["Distortion"].default_value = 1.4
        self.links.new(vector, node.inputs["Vector"])
        self.links.new(moment, node.inputs["W"])
        return node.outputs["Fac"]


def seconds(nodes, frames):
    clock = nodes.new("ShaderNodeValue").outputs[0]
    rate = bpy.context.scene.render.fps
    for frame in range(frames[0] - 1, frames[1] + 2):
        move(clock, "default_value", (frame, frame / rate))
    return clock


def vapour_density(formula, place, clock, size, speed, lean, seed):
    width, height = size
    apart = formula.nodes.new("ShaderNodeSeparateXYZ")
    formula.links.new(place, apart.inputs[0])
    tall = formula("ADD", apart.outputs["Z"], 0.5)
    rising = formula.nodes.new("ShaderNodeCombineXYZ")
    formula.feed(rising.inputs[0], formula("MULTIPLY", apart.outputs["X"], width))
    formula.feed(rising.inputs[1], formula("MULTIPLY", apart.outputs["Y"], width))
    travelled = formula("MULTIPLY", clock, speed)
    formula.feed(rising.inputs[2], formula("SUBTRACT", formula("MULTIPLY", tall, height), travelled))

    def curl(scale, shift):
        moment = formula("MULTIPLY_ADD", clock, 0.22, shift + seed)
        return formula.noise(rising.outputs[0], moment, scale)

    def offset(axis, shift, tilt):
        sway = formula("MULTIPLY", formula("SUBTRACT", curl(5.0, shift), 0.5), formula("MULTIPLY", tall, 1.1))
        return formula("SUBTRACT", formula("SUBTRACT", apart.outputs[axis], sway), formula("MULTIPLY", tall, tilt))

    across, along = offset("X", 3.0, lean[0]), offset("Y", 9.0, lean[1])
    spread = formula("SQRT", formula("ADD", formula("MULTIPLY", across, across), formula("MULTIPLY", along, along)))
    column = formula("SUBTRACT", 1.0, formula("DIVIDE", spread, formula("MULTIPLY_ADD", tall, 0.16, 0.2)))
    wisps = formula("MULTIPLY", formula("SUBTRACT", curl(14.0, 0.0), 0.47), 5.0)
    top = formula("POWER", formula("SUBTRACT", 1.0, tall), 1.4)
    foot = formula("MINIMUM", formula("MULTIPLY", tall, 12.0), 1.0)
    amount = formula("MULTIPLY", formula("MAXIMUM", column, 0.0), formula("MAXIMUM", wisps, 0.0))
    return formula("MULTIPLY", amount, formula("MULTIPLY", top, foot))


def steam(name, at, width, height, frames, density=40.0, speed=0.3, lean=(0.0, 0.0), seed=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(at[0], at[1], at[2] + height / 2))
    thing = bpy.context.object
    thing.name = name
    thing.scale = (width, width, height)
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    nodes.clear()
    formula = Formula(nodes, links)
    vapour = nodes.new("ShaderNodeVolumePrincipled")
    vapour.inputs["Color"].default_value = (0.95, 0.96, 1, 1)
    vapour.inputs["Anisotropy"].default_value = 0.45
    place = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    thickness = vapour_density(formula, place, seconds(nodes, frames), (width, height), speed, lean, seed)
    links.new(formula("MULTIPLY", thickness, density), vapour.inputs["Density"])
    links.new(vapour.outputs["Volume"], nodes.new("ShaderNodeOutputMaterial").inputs["Volume"])
    thing.data.materials.append(made)
    thing.visible_shadow = False
    return thing
