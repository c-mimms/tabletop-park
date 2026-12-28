"""Render a GLB through the game's camera. blender -b -P orbit_blender.py -- MODEL.glb OUT_DIR FRAMES FIRST LAST [WIDTH HEIGHT ORIGIN_Y PIXEL_SCALE TURN_SECONDS TURNS]

The sizes are in sprite pixels. The model's animation lasts TURN_SECONDS and plays TURNS times during the orbit."""
import math
import sys

import bpy
from mathutils import Vector

path, out, frames, first, last, *more = sys.argv[sys.argv.index('--') + 1:]
frames, first, last = int(frames), int(first), int(last)
width, height, origin_y, pixels, seconds, turns = map(float, more or (90, 150, 135, 6, 0, 0))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=path)
scene = bpy.context.scene
unit = .05 / 32
camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
camera.data.type = 'ORTHO'
camera.data.sensor_fit = 'VERTICAL'
camera.data.ortho_scale = height * unit / 2 ** .5
scene.collection.objects.link(camera)
scene.camera = camera
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.8, .85, .9, 1)
scene.world = world
scene.render.resolution_x, scene.render.resolution_y = int(width * pixels), int(height * pixels)
scene.view_settings.view_transform = 'Standard'
scene.render.image_settings.file_format = 'PNG'
for k in range(first, last):
    now = k / frames * turns % 1 * seconds * scene.render.fps
    scene.frame_set(int(now), subframe=now % 1)
    a = math.radians(45 + 360 * k / frames)
    away = Vector((math.cos(a) * math.cos(math.radians(30)), math.sin(a) * math.cos(math.radians(30)), .5))
    camera.rotation_euler = away.to_track_quat('Z', 'Y').to_euler()
    up = camera.rotation_euler.to_matrix() @ Vector((0, 1, 0))
    camera.location = away + up * (origin_y - height / 2) * unit / 2 ** .5
    scene.render.filepath = f'{out}/{k:03d}.png'
    bpy.ops.render.render(write_still=True)
