"""Build the toy-clay Korean dishes of the monthly challenge page in Blender (5.x).

~/Apps/blender-5.2.3-linux-x64/blender --background --factory-startup --threads 8 \
    --python scripts/build_monthly_feast.py -- [samples] [only-dish ...]
Run from the repository root. The editable scene goes under .local/ and the web assets under images/monthly/.
Every dish is modelled here from primitives (original work, no third-party assets).
"""
import sys
from math import cos, sin, tau, radians, pi
from pathlib import Path
from random import Random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = Path.cwd()
OUT = ROOT / 'images/monthly'
LOCAL = ROOT / '.local'
OUT.mkdir(parents=True, exist_ok=True)
LOCAL.mkdir(parents=True, exist_ok=True)
extra = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SAMPLES = int(extra[0]) if extra and extra[0].isdigit() else 96
ONLY = [name for name in extra if not name.isdigit()]


def linear(channel):
    return channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4


def material(name, hex_color, roughness=.42, sss=0.0, coat=0.0, spec=.5):
    color = tuple(linear(int(hex_color[i:i + 2], 16) / 255) for i in (0, 2, 4))
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    for key, value in (('Subsurface Weight', sss), ('Coat Weight', coat), ('Specular IOR Level', spec)):
        if key in shader.inputs:
            shader.inputs[key].default_value = value
    if sss and 'Subsurface Radius' in shader.inputs:
        shader.inputs['Subsurface Radius'].default_value = (.5, .25, .15)
    return mat


def crisp(mat, scale=38.0, strength=.55):
    """A fine noise bump so a surface reads as crunchy."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 6
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes['Principled BSDF'].inputs['Normal'])
    return mat


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, bm, surface, smooth=True, subsurf=2):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = link(bpy.data.objects.new(name, me))
    obj.data.materials.append(surface)
    for poly in me.polygons:
        poly.use_smooth = smooth
    if subsurf:
        mod = obj.modifiers.new('Soft', 'SUBSURF')
        mod.levels = subsurf
        mod.render_levels = subsurf
    return obj


def lathe(name, profile, surface, steps=72, subsurf=2, location=(0, 0, 0), scale=1.0):
    """A solid of revolution: profile is a closed outline of (radius, height) pairs."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[(i + 1) % len(verts)])) for i in range(len(verts))]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=tau, steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mesh_object(name, bm, surface, subsurf=subsurf)
    obj.location = location
    obj.scale = (scale, scale, scale)
    return obj


def blob(name, radii, surface, location, rotation=(0, 0, 0), segments=32, rings=18, subsurf=1):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    obj = mesh_object(name, bm, surface, subsurf=subsurf)
    obj.location = location
    obj.rotation_euler = Euler(rotation)
    return obj


def capsule(name, radius, length, surface, location, rotation=(0, 0, 0), subsurf=1):
    """A rounded rod along local Z, centred on its location."""
    half = length / 2 - radius
    profile = [(0, -half - radius)]
    for k in range(1, 7):
        a = k / 6 * pi / 2
        profile.append((radius * sin(a), -half - radius * cos(a)))
    for k in range(1, 7):
        a = k / 6 * pi / 2
        profile.append((radius * cos(a), half + radius * sin(a)))
    profile.append((0, half + radius))
    obj = lathe(name, profile, surface, steps=28, subsurf=subsurf)
    obj.location = location
    obj.rotation_euler = Euler(rotation)
    return obj


def disc(name, radius, depth, surface, location, rotation=(0, 0, 0), steps=40, bevel=.012):
    profile = [(0, -depth / 2), (radius - bevel, -depth / 2), (radius, -depth / 2 + bevel), (radius, depth / 2 - bevel),
               (radius - bevel, depth / 2), (0, depth / 2)]
    obj = lathe(name, profile, surface, steps=steps, subsurf=1)
    obj.location = location
    obj.rotation_euler = Euler(rotation)
    return obj


def tube(name, points, radius, surface, resolution=6):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = resolution
    curve.resolution_u = 12
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for point, co in zip(spline.points, points):
        point.co = (*co, 1)
    obj = link(bpy.data.objects.new(name, curve))
    obj.data.materials.append(surface)
    return obj


def bumpy(obj, strength=.02, size=.12, seed=3):
    texture = bpy.data.textures.new(f'{obj.name} bumps', 'CLOUDS')
    texture.noise_scale = size
    texture.noise_depth = 2
    mod = obj.modifiers.new('Crisp', 'DISPLACE')
    mod.texture = texture
    mod.strength = strength
    mod.mid_level = .5
    return obj


def sprinkle(name, surface, points, radii, seed=1, segments=8, rings=6):
    """Many tiny ellipsoids (grains, seeds) merged into one object."""
    rng = Random(seed)
    bm = bmesh.new()
    for point in points:
        rot = Euler((rng.uniform(0, tau), rng.uniform(0, tau), rng.uniform(0, tau))).to_matrix().to_4x4()
        sc = Matrix.Diagonal((radii[0] * rng.uniform(.85, 1.15), radii[1], radii[2], 1))
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1,
                                  matrix=Matrix.Translation(point) @ rot @ sc)
    return mesh_object(name, bm, surface, subsurf=0)


def clear():
    for obj in [o for o in bpy.data.objects if o.name.startswith('dish_') or o.type in {'MESH', 'CURVE'}]:
        bpy.data.objects.remove(obj, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.curves):
        for item in [i for i in block if i.users == 0]:
            block.remove(item)


# ---------------------------------------------------------------- materials
M = {}


def materials():
    M.update(
        ivory=material('Glaze ivory', 'FFF4E0', .3, coat=.3),
        cobalt=material('Glaze cobalt', '3F63E0', .28, coat=.5),
        cobalt_dot=material('Glaze cobalt light', 'DCE6FF', .3),
        tomato=material('Glaze tomato', 'E9573F', .3, coat=.5),
        mustard=material('Glaze mustard', 'F5B63C', .3, coat=.4),
        mint=material('Glaze mint', '8FD3B6', .3, coat=.4),
        rice=material('Rice', 'FFFDF6', .38, sss=.35),
        broth=material('Ramen broth', 'D9702A', .12, coat=.4),
        noodle=material('Noodle', 'FFE08A', .4, sss=.3),
        eggwhite=material('Egg white', 'FFFFFB', .3, sss=.25),
        yolk=material('Yolk', 'FFA81D', .22, sss=.3, coat=.4),
        scallion=material('Scallion', '4FBF63', .35, sss=.3),
        chicken=crisp(material('Fried crust', 'B85A14', .55, sss=.15, coat=.25)),
        chicken_light=crisp(material('Fried crust light', 'DE9232', .55, sss=.15, coat=.25)),
        bone=material('Bone', 'FFF7EA', .35),
        nori=material('Nori', '1F3A2C', .45),
        egg=material('Egg strip', 'FFD23F', .4),
        carrot=material('Carrot', 'FF8A2A', .4),
        spinach=material('Spinach', '3F9F4F', .4),
        ham=material('Ham', 'F28AA0', .4),
        burdock=material('Burdock', '7A4B2E', .45),
        sauce=material('Gochujang sauce', 'D0301C', .1, sss=.15, coat=.8),
        tteok=material('Rice cake', 'FAD2B2', .28, sss=.4, coat=.3),
        fishcake=material('Fish cake', 'E8B27A', .4, sss=.2),
        sesame=material('Sesame', 'FFF8E6', .4),
        plate=material('Plate', 'FFFFFF', .28, coat=.3),
        plate_rim=material('Plate rim', 'FFC2D7', .3, coat=.3),
        cloth=material('Cloth', 'FFB3CE', .6),
    )


# ---------------------------------------------------------------- dishes
BOWL = [(0, 0), (.30, 0), (.34, .03), (.60, .30), (.66, .50), (.66, .56), (.60, .58), (.56, .55), (.50, .50),
        (.34, .16), (0, .10)]
PLATE = [(0, 0), (.80, 0), (.90, .06), (.98, .15), (.98, .19), (.92, .19), (.80, .10), (.5, .07), (0, .07)]


def rice_bowl():
    lathe('dish_bowl', BOWL, M['cobalt'])
    ring = [(0, 0)]
    lathe('dish_bowl_band', [(.6, .43), (.668, .43), (.668, .47), (.6, .47)], M['cobalt_dot'], subsurf=1, steps=72)
    rng = Random(7)
    cap = blob('dish_rice_core', (.55, .55, .38), M['rice'], (0, 0, .52), subsurf=2)
    pts = []
    for _ in range(950):
        rho = (rng.random() ** .6) * .56
        phi = rng.uniform(0, tau)
        top = .52 + .38 * (1 - (rho / .57) ** 2) ** .5
        pts.append((rho * cos(phi), rho * sin(phi), top - rng.uniform(0, .015)))
    sprinkle('dish_rice_grains', M['rice'], pts, (.052, .024, .024), seed=2)
    return dict(scale=1.7, look=(0, 0, .36))


def ramen():
    lathe('dish_bowl', [(0, 0), (.32, 0), (.36, .03), (.66, .34), (.74, .66), (.74, .72), (.68, .74), (.64, .70),
                        (.58, .62), (.36, .16), (0, .10)], M['tomato'])
    lathe('dish_bowl_band', [(.69, .56), (.752, .56), (.752, .62), (.69, .62)], M['ivory'], subsurf=1)
    disc('dish_broth', .67, .04, M['broth'], (0, 0, .60), steps=64, bevel=.005)
    rng = Random(11)
    for k in range(11):  # noodle swirls
        a0 = rng.uniform(0, tau)
        pts = []
        for step in range(46):
            t = step / 45
            ang = a0 + t * rng.uniform(5, 8)
            rad = .10 + .42 * (.5 + .5 * sin(t * pi * 2 + k))
            pts.append((rad * cos(ang), rad * sin(ang), .64 + .055 * sin(t * pi * 6 + k) + .035 * (k % 4)))
        tube(f'dish_noodle_{k}', pts, .03, M['noodle'])
    for k, (x, y, a) in enumerate([(-.30, .14, 20), (-.10, -.30, -35)]):
        blob(f'dish_egg_white_{k}', (.22, .16, .09), M['eggwhite'], (x, y, .70), (0, 0, radians(a)))
        blob(f'dish_egg_yolk_{k}', (.10, .10, .075), M['yolk'], (x, y, .76), (0, 0, 0))
    for k, (x, y) in enumerate([(.30, -.10), (.36, .08), (.22, .24), (-.02, .30), (.12, -.30), (-.30, -.04), (.08, -.08), (.38, -.26)]):
        disc(f'dish_scallion_{k}', .05, .02, M['scallion'], (x, y, .74), (0, 0, 0), steps=16, bevel=.005)
    disc('dish_naruto', .13, .03, M['eggwhite'], (.18, -.2, .76), (0, 0, 0), steps=40)
    disc('dish_naruto_swirl', .065, .034, M['ham'], (.18, -.2, .762), (0, 0, 0), steps=24, bevel=.004)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((.34, .02, .30, 1)))
    nori = mesh_object('dish_nori_sheet', bm, M['nori'], subsurf=0)
    nori.location = (.30, .42, .88)
    nori.rotation_euler = Euler((radians(-8), 0, radians(-28)))
    return dict(scale=1.75, look=(0, 0, .42), steam=True)


def drumstick(index, base, yaw_deg, tilt_deg=14, size=1.0):
    """Crispy meat with a bone: the bone end rests at `base`, the meat points along the yaw."""
    yaw, tilt = radians(yaw_deg), radians(tilt_deg)
    direction = Vector((cos(yaw) * cos(tilt), sin(yaw) * cos(tilt), sin(tilt)))
    turn = Vector((0, 0, 1)).rotation_difference(direction).to_euler()
    # a drumstick: a plump teardrop of crust narrowing to a bone, drawn along local +Z from the bone end
    profile = [(0, 0), (.05, 0), (.07, .06), (.10, .17), (.17, .28), (.24, .42), (.27, .56), (.25, .70), (.17, .80), (.07, .85), (0, .86)]
    meat = lathe(f'dish_drum_{index}', profile, M['chicken'] if index % 2 == 0 else M['chicken_light'], steps=48, subsurf=2,
                 location=base, scale=size)
    meat.rotation_euler = turn
    bumpy(meat, .016, .05)
    bone = capsule(f'dish_bone_{index}', .045 * size, .30 * size, M['bone'], base - direction * .08 * size)
    bone.rotation_euler = turn
    side = direction.cross(Vector((0, 0, 1))).normalized()
    for sgn in (-1, 1):
        blob(f'dish_knob_{index}_{sgn}', (.062 * size,) * 3, M['bone'], base - direction * .22 * size + side * sgn * .048 * size)


def chicken():
    lathe('dish_plate', PLATE, M['plate'])
    lathe('dish_plate_rim', [(.80, .105), (.93, .17), (.93, .19), (.80, .14)], M['plate_rim'], subsurf=1)
    drumstick(0, Vector((-.55, -.30, .23)), 22, 12, .92)
    drumstick(1, Vector((-.50, .22, .23)), -12, 12, .92)
    drumstick(2, Vector((-.05, .02, .23)), 8, 14, .98)
    return dict(scale=2.1, look=(0, 0, .2))


def kimbap():
    lathe('dish_plate', PLATE, M['plate'])
    lathe('dish_plate_rim', [(.80, .105), (.93, .17), (.93, .19), (.80, .14)], M['mint'], subsurf=1)
    rng = Random(9)
    fills = ['egg', 'carrot', 'spinach', 'ham', 'burdock']
    spots = [(-.52, -.12, -8), (-.26, .12, 6), (0.0, -.16, -4), (.26, .10, 8), (.52, -.12, -10)]
    for k, (x, y, tilt) in enumerate(spots):
        euler = (radians(62), 0, radians(tilt))
        rot = Euler(euler).to_matrix()
        c = Vector((x, y, .30))
        nori = disc(f'dish_nori_{k}', .21, .15, M['nori'], c, euler, steps=48, bevel=.02)
        rice = disc(f'dish_krice_{k}', .175, .158, M['rice'], c, euler, steps=48, bevel=.02)
        face = c + rot @ Vector((0, 0, .08))
        for j, name in enumerate(fills):
            ang = j / 5 * tau + k
            off = rot @ Vector((cos(ang) * .085, sin(ang) * .085, .0))
            disc(f'dish_fill_{k}_{j}', .042, .02, M[name], face + off + rot @ Vector((0, 0, .002)), euler, steps=16, bevel=.006)
        disc(f'dish_fill_{k}_c', .05, .02, M['egg'], face + rot @ Vector((0, 0, .003)), euler, steps=16, bevel=.006)
    pts = [(rng.uniform(-.7, .7), rng.uniform(-.55, .45), .22) for _ in range(0)]
    return dict(scale=2.1, look=(0, 0, .22))


def tteokbokki():
    lathe('dish_bowl', [(0, 0), (.30, 0), (.34, .03), (.62, .24), (.70, .44), (.70, .50), (.64, .52), (.60, .49),
                        (.54, .43), (.34, .14), (0, .09)], M['mustard'])
    lathe('dish_bowl_band', [(.64, .38), (.712, .38), (.712, .42), (.64, .42)], M['ivory'], subsurf=1)
    disc('dish_sauce', .62, .05, M['sauce'], (0, 0, .46), steps=64, bevel=.005)
    rng = Random(13)
    placed = []
    for k in range(15):
        for _ in range(40):
            x, y = rng.uniform(-.48, .48), rng.uniform(-.48, .48)
            if x * x + y * y < .48 ** 2 and all((x - a) ** 2 + (y - b) ** 2 > .035 for a, b in placed):
                break
        placed.append((x, y))
        capsule(f'dish_tteok_{k}', .062, .27, M['tteok'], (x, y, .49 + (k % 3) * .012),
                (radians(90 + rng.uniform(-10, 10)), radians(rng.uniform(-8, 8)), rng.uniform(0, tau)))
    for k, (x, y, a) in enumerate([(-.20, .18, 20), (.22, -.10, 100), (.04, .36, 200)]):
        tri = disc(f'dish_fishcake_{k}', .15, .035, M['fishcake'], (x, y, .53), (0, 0, radians(a)), steps=3, bevel=.006)
    for k in range(9):
        a = rng.uniform(0, tau); r = rng.uniform(.0, .45)
        disc(f'dish_onion_{k}', .035, .016, M['scallion'], (r * cos(a), r * sin(a), .56), (0, 0, 0), steps=14, bevel=.004)
    pts = [(rng.uniform(-.4, .4), rng.uniform(-.4, .4), .575) for _ in range(40)]
    sprinkle('dish_sesame', M['sesame'], pts, (.018, .009, .008), seed=4, segments=6, rings=4)
    return dict(scale=1.75, look=(0, 0, .32), steam=True)


DISHES = dict(rice=rice_bowl, ramen=ramen, chicken=chicken, kimbap=kimbap, tteok=tteokbokki)


# ---------------------------------------------------------------- scene
def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def area(name, location, energy, size, target, color=(1, 1, 1), shadow=True):
    data = bpy.data.lights.new(name, 'AREA')
    data.use_shadow = shadow
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    data.color = color
    light = link(bpy.data.objects.new(name, data))
    light.location = location
    aim(light, target)


bpy.ops.wm.read_factory_settings(use_empty=True)
materials()
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
try:  # the GPU, when this computer has one Cycles can use
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == 'CUDA']
    for d in prefs.devices:
        d.use = d.type == 'CUDA'
    if gpus:
        scene.cycles.device = 'GPU'
except Exception as error:
    print('CPU render:', error)
scene.render.film_transparent = True
scene.render.resolution_x = 560
scene.render.resolution_y = 560
scene.render.image_settings.file_format = 'WEBP'
scene.render.image_settings.quality = 90
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Khronos PBR Neutral'
scene.world = bpy.data.worlds.new('Soft daylight')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.3
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.9, .94, 1, 1)

camera = link(bpy.data.objects.new('Dish camera', bpy.data.cameras.new('Dish camera')))
camera.data.type = 'ORTHO'
scene.camera = camera
area('Softbox', (-1.6, -2.4, 7.5), 700, 5.5, (0, 0, .3), (1, .96, .9))
area('Cool fill', (4, -3, 3), 260, 4, (0, 0, .3), (.85, .92, 1), shadow=False)
area('Rim', (1.5, 4, 5), 620, 3, (0, 0, .4), (1, .9, .95), shadow=False)
for name, build in DISHES.items():
    if ONLY and name not in ONLY:
        continue
    clear()
    spec = build()
    elevation = radians(34)
    camera.location = Vector((0, -cos(elevation), sin(elevation))) * 12 + Vector(spec['look'])
    aim(camera, spec['look'])
    camera.data.ortho_scale = spec['scale']
    scene.render.filepath = str(OUT / f'dish-{name}.webp')
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)

if not ONLY:
    bpy.ops.wm.save_as_mainfile(filepath=str(LOCAL / 'monthly-feast.blend'), compress=True)
