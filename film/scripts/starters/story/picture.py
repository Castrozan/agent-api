import argparse
import sys

import bpy


def choose_device(scene):
    preferences = bpy.context.preferences.addons["cycles"].preferences
    offered = [name for name, *_ in preferences.get_device_types(bpy.context)]
    for kind in ("OPTIX", "METAL", "CUDA"):
        if kind not in offered:
            continue
        preferences.compute_device_type = kind
        preferences.get_devices()
        cards = [device for device in preferences.devices if device.type == kind]
        for device in preferences.devices:
            device.use = device in cards
        if cards:
            scene.cycles.device = "GPU"
            print(f"drawing on {cards[0].name}", flush=True)
            return
    sys.exit("No graphics card is visible to Blender; a path-traced film needs one")


def deliver(scene):
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--out", required=True)
    arguments.add_argument("--start", type=int, required=True)
    arguments.add_argument("--end", type=int, required=True)
    arguments.add_argument("--rate", type=int, required=True)
    arguments.add_argument("--samples", type=int, required=True)
    arguments.add_argument("--percent", type=int, required=True)
    arguments.add_argument("--resume", action="store_true")
    wanted = arguments.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    scene.render.engine = "CYCLES"
    choose_device(scene)
    cycles, render = scene.cycles, scene.render
    cycles.samples = wanted.samples
    cycles.adaptive_threshold = 0.03
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_use_gpu = True
    cycles.max_bounces = 4
    cycles.diffuse_bounces = 3
    cycles.glossy_bounces = 4
    cycles.sample_clamp_indirect = 4
    cycles.caustics_reflective = False
    cycles.caustics_refractive = False
    render.use_persistent_data = True
    render.use_motion_blur = True
    render.motion_blur_shutter = 0.5
    render.fps = wanted.rate
    render.resolution_x, render.resolution_y = 1920, 1080
    render.resolution_percentage = wanted.percent
    render.image_settings.file_format = "PNG"
    render.use_overwrite = not wanted.resume
    render.filepath = wanted.out
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.45
    scene.frame_start, scene.frame_end = wanted.start, wanted.end
    bpy.ops.render.render(animation=True)
