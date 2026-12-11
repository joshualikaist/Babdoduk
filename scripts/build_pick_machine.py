"""Build Babdoduk's original tabletop capsule dispenser in Blender 4.5.

blender --background --factory-startup --threads 8 --python scripts/build_pick_machine.py
Run from the repository root. The editable scene goes under .local/ and the web assets go under images/pick/.
"""
from math import cos, sin, tau, radians
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path.cwd()
OUT = ROOT / 'images/pick'
LOCAL = ROOT / '.local'
OUT.mkdir(parents=True, exist_ok=True)
LOCAL.mkdir(parents=True, exist_ok=True)


def linear(channel):
    return channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4


def material(name, hex_color, roughness=.31, metal=0, alpha=1):
    color = tuple(linear(int(hex_color[i:i + 2], 16) / 255) for i in (0, 2, 4))
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, alpha)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Alpha'].default_value = alpha
    if alpha < 1:
        mat.surface_render_method = 'BLENDED'
    return mat


def finish(name, surface):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(surface)
    return obj


def bevel(obj, radius, segments=4):
    modifier = obj.modifiers.new('Molded edge', 'BEVEL')
    modifier.width = radius
    modifier.segments = segments
    modifier.harden_normals = True
    normal = obj.modifiers.new('Surface normals', 'WEIGHTED_NORMAL')
    normal.keep_sharp = True
    return obj


def box(name, location, size, surface, radius=.03):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = finish(name, surface)
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return bevel(obj, radius)


def cylinder(name, location, radius, depth, surface, *, forward=False, edge=.025):
    rotation = (tau / 4, 0, 0) if forward else (0, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=location, rotation=rotation)
    return bevel(finish(name, surface), edge)


def parent(obj, anchor):
    obj.parent = anchor
    obj.location -= anchor.location


def pivot(name, location):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    return obj


def topper(name, text, location, size, surface):
    bpy.ops.object.text_add(location=location, rotation=(tau / 4, 0, 0))
    obj = finish(name, surface)
    obj.data.body = text
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.size = size
    obj.data.space_character = 1.16
    obj.data.extrude = .001
    bpy.ops.object.convert(target='MESH')
    return bpy.context.object


def capsule(index, location, radius, color, tilts):
    anchor = pivot(f'Capsule_{index:02d}', location)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=radius, location=location)
    ball = finish(f'Capsule shell {index}', color)
    ball.data.materials.append(eggshell)
    for face in ball.data.polygons:
        face.use_smooth = True
        face.material_index = int(face.center.z < 0)
    parent(ball, anchor)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=32, minor_segments=6,
        major_radius=radius, minor_radius=.008, location=location,
    )
    seam = finish(f'Capsule seam {index}', color)
    for face in seam.data.polygons:
        face.use_smooth = True
    parent(seam, anchor)
    anchor.rotation_euler = tuple(radians(degree) for degree in tilts)
    rest = anchor.rotation_euler.copy()
    for frame, amp in [(1, 0), (5, 1), (9, -.8), (13, .9), (17, -.6), (22, .7), (28, 0), (53, 0)]:
        phase = index * 1.8 + frame * .75
        anchor.location = Vector(location) + Vector((cos(phase) * .026 * amp, sin(phase) * .016 * amp, abs(sin(phase)) * .060 * abs(amp)))
        anchor.rotation_euler = (rest.x + sin(phase) * .18 * amp, rest.y, rest.z + cos(phase) * .15 * amp)
        anchor.keyframe_insert('location', frame=frame)
        anchor.keyframe_insert('rotation_euler', frame=frame)


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def area(name, location, energy, size, target):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    light = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(light)
    light.location = location
    aim(light, target)


bpy.ops.wm.read_factory_settings(use_empty=True)
ivory = material('Porcelain ivory', 'F7E5C7', .25)
eggshell = material('Capsule eggshell', 'FFF3D9', .27)
main = material('Lavender enamel', 'A48DEC', .25)
ink = material('Aubergine trim', '41335F', .31)
tray = material('Dispenser interior', '241D36', .39)
pad = material('Plum rubber', '655484', .48)
peach = material('Persimmon control', 'F68162', .27)
lilac = material('Grape capsule', 'A481EE', .25)
mint = material('Pistachio capsule', 'AEC790', .25)
coral = material('Guava capsule', 'F18A8B', .25)
gold = material('Custard capsule', 'F6BE76', .25)
blue = material('Blueberry capsule', '8EB4DE', .25)
glass = material('Clear lavender plastic', 'D5C5F3', .22, alpha=.17)
reflection = material('Molded window highlights', 'FFF9EF', .34, alpha=.29)

box('Rounded base', (0, 0, .18), (1.91, 1.40, .32), ink, .12)
for x in (-.58, .58):
    box('Soft foot', (x, 0, .055), (.33, 1.08, .11), pad, .04)
box('Enamel cabinet', (0, 0, .65), (1.83, 1.30, 1.00), main, .15)
box('Inset control plate', (0, -.652, .68), (1.59, .095, .74), ivory, .10)
box('Capsule chamber floor', (0, 0, 1.16), (1.77, 1.30, .20), ivory, .08)
box('Chamber back', (0, .531, 1.80), (1.56, .15, 1.28), pad, .07)
for x in (-.83, .83):
    box('Window frame column', (x, -.02, 1.79), (.154, 1.20, 1.27), main, .054)
box('Window', (0, -.550, 1.81), (1.54, .035, 1.26), glass, .011)
for x, height in [(-.66, .68), (-.58, .53)]:
    stripe = box('Window reflection', (x, -.572, 1.9), (.022, .006, height), reflection, .008)
    stripe.rotation_euler.y = radians(-9)
box('Lower lid band', (0, 0, 2.42), (1.88, 1.36, .17), ink, .07)
box('Soft molded crown', (0, 0, 2.56), (1.93, 1.41, .25), main, .115)
box('Brand plaque', (0, -.691, 2.555), (1.38, .049, .192), ivory, .066)
topper('Embossed Babdoduk brand', 'BABDODUK', (0, -.721, 2.555), .114, ink)

for i, (pos, color, tilts) in enumerate([
    ((-.53, -.233, 1.40), coral, (24, -24, 11)),
    ((-.14, -.326, 1.41), gold, (4, 17, 6)),
    ((.30, -.285, 1.40), mint, (-11, -21, 22)),
    ((.60, .055, 1.39), lilac, (-12, 25, 38)),
    ((-.329, .108, 1.65), blue, (33, -12, 27)),
    ((.105, .126, 1.66), coral, (14, -42, 10)),
    ((.473, -.075, 1.727), lilac, (-30, 28, 18)),
    ((-.52, .163, 1.94), mint, (-14, -30, 15)),
    ((-.01, .200, 1.98), gold, (33, 14, 51)),
], 1):
    capsule(i, pos, .194 if i != 9 else .189, color, tilts)

box('Recessed outlet rim', (-.305, -.714, .613), (.66, .079, .382), ink, .116)
box('Deep outlet', (-.305, -.759, .610), (.53, .024, .269), tray, .084)
outlet = pivot('Outlet_Flap', (-.305, -.776, .727))
parent(box('Urethane outlet flap', (-.305, -.779, .650), (.48, .023, .158), pad, .056), outlet)
for frame, angle in [(1, 0), (22, 0), (28, -67), (43, -67), (53, 0)]:
    outlet.rotation_euler.x = radians(angle)
    outlet.keyframe_insert('rotation_euler', frame=frame)
box('Outlet lip', (-.305, -.761, .473), (.55, .135, .062), main, .025)

dial_at = (.45, -.746, .696)
cylinder('Fixed dial recess', dial_at, .273, .054, ink, forward=True)
crank = pivot('Crank', dial_at)
parent(cylinder('Turntable crank', (.45, -.787, .696), .22, .075, peach, forward=True), crank)
parent(box('Crank grip', (.50, -.847, .696), (.240, .093, .073), ivory, .033), crank)
parent(cylinder('Crank knob', (.59, -.887, .696), .055, .057, gold, forward=True, edge=.016), crank)
for frame, angle in [(1, 0), (8, -tau), (15, -2 * tau), (23, -3 * tau), (53, -3 * tau)]:
    crank.rotation_euler.y = angle
    crank.keyframe_insert('rotation_euler', frame=frame)

scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 53
scene.frame_set(1)
camera_data = bpy.data.cameras.new('Picker camera')
camera = bpy.data.objects.new('Picker camera', camera_data)
scene.collection.objects.link(camera)
camera.location = (3.2, -9, 4.15)
aim(camera, (0, -.04, 1.32))
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 3.5
scene.camera = camera
area('Large softbox', (-3, -4, 6), 550, 4, (0, 0, 1.25))
area('Cool fill', (3, -2, 3), 230, 3, (0, 0, 1.4))
area('Rim light', (1, 3, 5), 450, 3, (0, 0, 1.6))
scene.world = bpy.data.worlds.new('Soft daylight')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .35
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = 640
scene.render.resolution_y = 640
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'WEBP'
scene.render.image_settings.quality = 88
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'AgX'
scene.render.filepath = str(OUT / 'machine.webp')

bpy.ops.wm.save_as_mainfile(filepath=str(LOCAL / 'pick-machine.blend'), compress=True)
bpy.ops.export_scene.gltf(filepath=str(OUT / 'machine.glb'), export_format='GLB',
                          export_apply=True, export_animation_mode='SCENE',
                          export_cameras=False, export_lights=False)
mouth = world_to_camera_view(scene, camera, Vector((-.305, -.80, .60)))
print(f'Outlet projection: {mouth.x:.4f}, {1 - mouth.y:.4f}', flush=True)
bpy.ops.render.render(write_still=True)
