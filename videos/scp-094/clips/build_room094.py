"""SCP-094 containment room: builds the set from code, saves room094.blend, renders the CCTV clips.

Run headless (Blender 5.2):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 -P videos/scp-094/clips/build_room094.py -- [clip ...] [--stills DIR]
No clip names = all (hook room top door sphere). --stills DIR renders first/middle/last frame PNGs instead of mp4s.

Facts (references/sources.md): 20 m x 20 m room, 3 m steel-framed plexiglass cube with one door in the centre,
black sphere 1.63 m across ~3 m above the floor, wall-anchored tethers. The sphere would not fit inside a 3 m cube
standing on the floor, so the cube sits on a 1 m platform: sphere centre 3 m above the room floor, 2 m above the cube floor.
"""
import math, os, shutil, subprocess, sys, tempfile
import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
ROOM, WALL_H, PLAT_H, CUBE = 20.0, 8.0, 1.0, 3.0
SPHERE_Z, SPHERE_R = 3.0, 0.815

# --- materials -------------------------------------------------------------------------------------------------
def mat(name, rgb, alpha=1.0):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Specular IOR Level"].default_value = 0.0  # flat look; keeps the sphere a pure black disc
    b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*rgb, alpha)
    if alpha < 1.0:
        try:
            m.surface_render_method = "BLENDED"  # smooth transparency instead of dither noise
        except (AttributeError, TypeError):
            pass
    return m

M = {}
def make_materials():
    for k, rgb, *rest in [("floor", (0.32, 0.32, 0.31)), ("wall", (0.62, 0.62, 0.60)), ("plat", (0.16, 0.16, 0.16)),
                          ("steel", (0.12, 0.12, 0.13)), ("glass", (0.5, 0.6, 0.62), 0.04),
                          ("black", (0.0, 0.0, 0.0)), ("red", (0.65, 0.02, 0.02)), ("yellow", (0.85, 0.62, 0.02)),
                          ("navy", (0.025, 0.04, 0.12)), ("skin", (0.55, 0.50, 0.46)), ("dark", (0.02, 0.02, 0.025)),
                          ("door", (0.07, 0.07, 0.08))]:
        M[k] = mat(k, rgb, *rest)
    M["glass"].use_backface_culling = True  # one pane between camera and sphere, not two

# --- primitives ------------------------------------------------------------------------------------------------
def put(o, coll, name, m=None):
    o.name = name
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o)
    if m is not None:
        o.data.materials.append(m)
    return o

def box(coll, name, size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = put(bpy.context.object, coll, name, m)
    o.scale = size
    return o

def cyl(coll, name, r, depth, loc, m, rot=(0, 0, 0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    return put(bpy.context.object, coll, name, m)

def sph(coll, name, r, loc, m, smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=loc)
    o = put(bpy.context.object, coll, name, m)
    if smooth:
        o.data.shade_smooth()
    return o

def bar(coll, name, a, b, r, m):
    a, b = Vector(a), Vector(b)
    o = cyl(coll, name, r, (b - a).length, (a + b) / 2, m, verts=8)
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return o

def empty(coll, name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    coll.objects.link(o)
    o.parent, o.location = parent, loc
    return o

def child(o, parent):
    o.parent = parent
    return o

# --- set -------------------------------------------------------------------------------------------------------
ANCHORS = [(-ROOM / 2 + 0.12, y, 1.25) for y in (-6.0, -4.5, 0.0, 4.5, 7.0)] + \
          [(x, ROOM / 2 - 0.12, 1.25) for x in (-6.0, 0.0, 6.0)] + \
          [(ROOM / 2 - 0.12, y, 1.25) for y in (-6.0, 0.0, 6.0)] + \
          [(x, -ROOM / 2 + 0.12, 1.25) for x in (-3.0, 3.0)]

def build_set(coll):
    h = ROOM / 2
    box(coll, "floor", (ROOM, ROOM, 0.1), (0, 0, -0.05), M["floor"])
    for n, s, l in [("wall_w", (0.2, ROOM, WALL_H), (-h - 0.1, 0, WALL_H / 2)), ("wall_e", (0.2, ROOM, WALL_H), (h + 0.1, 0, WALL_H / 2)),
                    ("wall_n", (ROOM, 0.2, WALL_H), (0, h + 0.1, WALL_H / 2)), ("wall_s", (ROOM, 0.2, WALL_H), (0, -h - 0.1, WALL_H / 2))]:
        box(coll, n, s, l, M["wall"])
    box(coll, "ceiling", (ROOM + 0.4, ROOM + 0.4, 0.1), (0, 0, WALL_H + 0.05), M["wall"]).visible_shadow = False
    box(coll, "room_door", (2.0, 0.05, 2.6), (0, h - 0.02, 1.3), M["door"])
    for i, y in enumerate((-h + 0.15, h - 0.15)):  # dark skirting stripes give the walls a floor line
        box(coll, f"skirt_{i}", (ROOM, 0.04, 0.25), (0, y, 0.125), M["plat"])
    for i, x in enumerate((-h + 0.15, h - 0.15)):
        box(coll, f"skirt_{i + 2}", (0.04, ROOM, 0.25), (x, 0, 0.125), M["plat"])
    # red safety line, 1 m in from the walls: nobody crosses it untethered
    e = h - 1.0
    for i, (s, l) in enumerate([((2 * e + 0.12, 0.12, 0.01), (0, e, 0.005)), ((2 * e + 0.12, 0.12, 0.01), (0, -e, 0.005)),
                                ((0.12, 2 * e, 0.01), (e, 0, 0.005)), ((0.12, 2 * e, 0.01), (-e, 0, 0.005))]):
        box(coll, f"redline_{i}", s, l, M["red"])
    # platform + step in front of the cube door (door faces -Y)
    box(coll, "platform", (6.0, 6.0, PLAT_H), (0, 0, PLAT_H / 2), M["plat"])
    box(coll, "step", (1.8, 0.7, PLAT_H / 2), (0, -3.35, PLAT_H / 4), M["plat"])
    # cube: glass box + steel edge frame
    c, z0 = CUBE / 2, PLAT_H
    box(coll, "glass", (CUBE - 0.02, CUBE - 0.02, CUBE - 0.02), (0, 0, z0 + c), M["glass"])
    corners = [(x, y) for x in (-c, c) for y in (-c, c)]
    for i, (x, y) in enumerate(corners):
        bar(coll, f"post_{i}", (x, y, z0), (x, y, z0 + CUBE), 0.06, M["steel"])
    for z in (z0, z0 + CUBE, z0 + 1.5):
        for i, (a, b) in enumerate([((-c, -c), (c, -c)), ((c, -c), (c, c)), ((c, c), (-c, c)), ((-c, c), (-c, -c))]):
            bar(coll, f"rail_{z:.1f}_{i}", (*a, z), (*b, z), 0.05 if z != z0 + 1.5 else 0.03, M["steel"])
    # door: thick frame, darker panel, lock box
    y = -c - 0.03
    for x in (-0.55, 0.55):
        bar(coll, f"door_jamb_{x:+.1f}", (x, y, z0), (x, y, z0 + 2.2), 0.06, M["steel"])
    bar(coll, "door_head", (-0.55, y, z0 + 2.2), (0.55, y, z0 + 2.2), 0.06, M["steel"])
    box(coll, "door_panel", (1.04, 0.03, 2.14), (0, y - 0.02, z0 + 1.08), mat("doorglass", (0.3, 0.36, 0.38), 0.22))
    box(coll, "door_lock", (0.14, 0.1, 0.3), (0.38, y - 0.07, z0 + 1.15), M["dark"])
    # the sphere: hangs with no support
    sph(coll, "scp094", SPHERE_R, (0, 0, SPHERE_Z), M["black"])
    # wall anchors: steel plate + yellow ring; idle tethers hang to the floor and lie along the wall
    for i, a in enumerate(ANCHORS):
        a = Vector(a)
        n = Vector((-a.x, -a.y, 0)).normalized() if abs(a.x) > 9 or abs(a.y) > 9 else Vector((1, 0, 0))
        n = Vector((round(n.x), round(n.y), 0))
        box(coll, f"anchor_plate_{i}", (0.3 if n.x == 0 else 0.04, 0.3 if n.y == 0 else 0.04, 0.3), a, M["steel"])
        bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.018, location=a + n * 0.06,
                                         rotation=(math.pi / 2, 0, 0) if n.x == 0 else (0, math.pi / 2, 0))
        put(bpy.context.object, coll, f"anchor_ring_{i}", M["yellow"])
        if i not in (2, 6):  # these anchors hold the mannequins' tethers
            side = Vector((n.y, -n.x, 0))
            pts = [a + n * 0.08, a + n * 0.25 + Vector((0, 0, -1.0)), a + n * 0.35 + Vector((0, 0, -a.z + 0.02)),
                   a + n * 0.6 + side * 0.6 + Vector((0, 0, -a.z + 0.02))]
            tether_curve(coll, f"idle_tether_{i}", pts)
    # light: soft ambient + one high sun so shapes keep a shadow side
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    coll.objects.link(sun)
    sun.data.energy, sun.data.angle = 2.6, math.radians(15)
    sun.rotation_euler = (math.radians(28), math.radians(12), math.radians(35))
    for i, (x, y) in enumerate([(-5, -5), (5, -5), (-5, 5), (5, 5)]):
        lt = bpy.data.objects.new(f"ceiling_light_{i}", bpy.data.lights.new(f"ceiling_light_{i}", "AREA"))
        coll.objects.link(lt)
        lt.data.energy, lt.data.size = 400, 4.0
        lt.location = (x, y, WALL_H - 0.1)

def tether_curve(coll, name, pts):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.022, 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts):
        p.co = (*v, 1.0)
    o = bpy.data.objects.new(name, cu)
    coll.objects.link(o)
    cu.materials.append(M["yellow"])
    return o

# --- mannequins ------------------------------------------------------------------------------------------------
HARNESS = Vector((0, -0.16, 1.3))  # back D-ring, local to the feet; mannequins face local +Y

def mannequin(coll, name, suit, guard=False):
    root = empty(coll, name)
    torso = cyl(coll, f"{name}_torso", 0.19, 0.62, (0, 0, 1.22), M[suit])
    torso.scale.y = 0.65
    child(torso, root)
    child(sph(coll, f"{name}_head", 0.12, (0, 0, 1.68), M["skin"] if not guard else M["dark"]), root)
    child(cyl(coll, f"{name}_neck", 0.05, 0.1, (0, 0, 1.56), M["skin"]), root)
    j = {"root": root, "guard": guard}
    for side, sx in (("L", -1), ("R", 1)):
        hip = j[f"hip{side}"] = empty(coll, f"{name}_hip{side}", (0.105 * sx, 0, 0.92), root)
        child(cyl(coll, f"{name}_leg{side}", 0.08, 0.86, (0, 0, -0.43), M[suit]), hip)
        child(box(coll, f"{name}_boot{side}", (0.13, 0.26, 0.09), (0, 0.05, -0.875), M["dark"]), hip)
        sh = j[f"sh{side}"] = empty(coll, f"{name}_shoulder{side}", (0.25 * sx, 0, 1.47), root)
        child(cyl(coll, f"{name}_arm{side}", 0.055, 0.62, (0, 0, -0.31), M[suit]), sh)
    if guard:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.14, location=(0, 0, 1.71))
        child(put(bpy.context.object, coll, f"{name}_helmet", M["dark"]), root).scale.z = 0.75
        j["shL"].rotation_euler.x, j["shR"].rotation_euler.x = math.radians(62), math.radians(40)
        j["shL"].rotation_euler.y, j["shR"].rotation_euler.y = math.radians(-25), math.radians(20)
        rifle = box(coll, f"{name}_rifle", (0.06, 0.95, 0.11), (0.02, 0.38, 1.18), M["dark"], rot=(math.radians(-14), 0, math.radians(18)))
        child(rifle, root)
        child(box(coll, f"{name}_mag", (0.05, 0.07, 0.18), (0.0, 0.08, -0.1), M["dark"]), rifle)
    else:
        for z in (1.36, 1.02):  # yellow harness bands
            bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.025, location=(0, 0, z))
            child(put(bpy.context.object, coll, f"{name}_harness_{z}", M["yellow"]), root).scale.y = 0.68
        bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.025, location=(0, 0, 1.18), rotation=(0, math.pi / 2, 0))
        child(put(bpy.context.object, coll, f"{name}_strap", M["yellow"]), root).scale = (0.68, 1, 1.3)
    return j

def key(o, path, f):
    o.keyframe_insert(path, frame=f)

def pose(j, f, loc, yaw, swing=0.0, lean=0.0, sway=0.0):
    r = j["root"]
    r.location, r.rotation_euler = loc, (lean, sway, yaw)
    key(r, "location", f); key(r, "rotation_euler", f)
    for n, s in (("hipL", 1), ("hipR", -1)) + ((("shL", -0.7), ("shR", 0.7)) if not j["guard"] else ()):
        j[n].rotation_euler.x = swing * s
        key(j[n], "rotation_euler", f)

def harness_world(j):
    r = j["root"]
    return Vector(r.location) + Euler(tuple(r.rotation_euler), "XYZ").to_matrix() @ HARNESS

def tether_points(a, h, length, n=14):
    """Anchor -> harness; parabola sag from the spare length, resting on the floor where it would go below."""
    d = (h - a).length
    sag = math.sqrt(max(3 * d * (length - d) / 8, 0.0))
    return [Vector((a.x + (h.x - a.x) * u, a.y + (h.y - a.y) * u, max(a.z + (h.z - a.z) * u - 4 * sag * u * (1 - u), 0.02)))
            for u in (i / (n - 1) for i in range(n))]

def key_tether(cu_obj, f, pts):
    for p, v in zip(cu_obj.data.splines[0].points, pts):
        p.co = (*v, 1.0)
        p.keyframe_insert("co", frame=f)

def tether_from(coll, name, j, anchor):
    return tether_curve(coll, name, tether_points(Vector(anchor) + Vector((0.08, 0, 0)), harness_world(j), 99.0))

def face(frm, to):
    """Yaw that turns local +Y toward `to`."""
    return math.atan2(-(to[0] - frm[0]), to[1] - frm[1])

def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

# --- clips -----------------------------------------------------------------------------------------------------
def look(cam, target):
    cam.rotation_euler = (Vector(target) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()

def camera(coll, name, loc, target, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    coll.objects.link(cam)
    cam.location, cam.data.lens, cam.data.clip_end = loc, lens, 100
    look(cam, target)
    return cam

def anim_hook(coll, n):
    """Mannequin walks from the west wall toward the cube; tether goes taut, short of the cube; then holds."""
    j = mannequin(coll, "worker", "navy")
    anchor = Vector(ANCHORS[2]) + Vector((0.08, 0, 0))
    yaw = -math.pi / 2  # face +X
    x0, x1, y = -9.3, -5.0, ANCHORS[2][1]
    f0, f1 = 18, 168  # 5 s walk
    pose(j, 0, (x1, y, 0), yaw)
    length = (harness_world(j) - anchor).length  # taut exactly at the stop
    t = tether_from(coll, "tether", j, ANCHORS[2])
    for f in range(1, n + 1):
        u = smooth((f - f0) / (f1 - f0))
        x = x0 + (x1 - x0) * u
        dist = (x - x0)
        speed = (smooth((f + 1 - f0) / (f1 - f0)) - smooth((f - 1 - f0) / (f1 - f0))) * (x1 - x0) / 2
        swing = math.radians(28) * min(speed / 0.035, 1.0) * math.sin(dist / 0.72 * math.pi)
        jerk = math.exp(-max(f - f1, 0) / 6.0) * math.sin(max(f - f1, 0) / 2.5) if f > f1 else 0.0
        lean = -math.radians(7) * smooth((f - f1 + 4) / 8) - math.radians(4) * jerk  # leans into the taut line
        sway = math.radians(1.5) * math.sin(f / 23.0) if f > f1 else 0.0
        pose(j, f, (x, y, 0), yaw, swing, lean, sway)
        key_tether(t, f, tether_points(anchor, harness_world(j), length))

def anim_room(coll, n, cam):
    """CAM 01: wide from the NE corner, slow push in and back (loops); one tethered worker, one guard."""
    w = mannequin(coll, "worker", "navy")
    g = mannequin(coll, "guard", "dark", guard=True)
    t = tether_from(coll, "tether", w, ANCHORS[6])
    anchor = Vector(ANCHORS[6]) + Vector((0, -0.08, 0))
    base, tgt = Vector(cam.location), Vector((-1.0, -1.0, -0.8))
    for f in range(1, n + 1):
        ph = 2 * math.pi * (f - 1) / n
        pose(w, f, (-4.2, 6.2, 0), face((-4.2, 6.2), (0, 0)), sway=math.radians(1.2) * math.sin(ph), lean=math.radians(2) * math.sin(ph * 2))
        pose(g, f, (3.6, -3.9, 0), face((0, 0), (3.6, -3.9)), sway=math.radians(0.8) * math.sin(ph + 1))
        key_tether(t, f, tether_points(anchor, harness_world(w), 7.5))
        cam.location = base + (tgt - base).normalized() * 1.6 * (1 - math.cos(ph)) / 2
        key(cam, "location", f)

def anim_top(coll, n):
    """CAM 02: top-down on the cube; a tethered worker walks along the west side of the platform, turns, walks back (loops)."""
    w = mannequin(coll, "worker", "navy")
    t = tether_from(coll, "tether", w, ANCHORS[2])
    anchor = Vector(ANCHORS[2]) + Vector((0.08, 0, 0))
    x, ya, yb = -4.2, 1.8, -1.4
    half, turn = n // 2, n // 10  # each half: walk, then turn on the spot
    prev = ya
    for f in range(1, n + 1):
        k, back = (f - 1) % half, f - 1 >= half
        u = smooth(k / (half - turn))
        y = yb + (ya - yb) * u if back else ya + (yb - ya) * u
        yaw = (0.0 if back else math.pi) + math.pi * smooth((k - (half - turn)) / turn)
        speed, prev = abs(y - prev), y
        swing = math.radians(26) * min(speed / 0.035, 1.0) * math.sin(abs(y - ya) / 0.72 * math.pi)
        pose(w, f, (x, y, 0), yaw, swing)
        key_tether(t, f, tether_points(anchor, harness_world(w), 16.0))

def anim_door(coll, n):
    """CAM 04: the cube door, a guard standing beside it on the platform; breathing sway only (loops)."""
    g = mannequin(coll, "guard", "dark", guard=True)
    for f in range(1, n + 1):
        ph = 2 * math.pi * (f - 1) / n
        pose(g, f, (-1.15, -2.2, PLAT_H), math.radians(195), sway=math.radians(0.8) * math.sin(ph), lean=math.radians(0.8) * math.sin(2 * ph))

def anim_sphere(coll, n, cam):
    """CAM 03: close on the sphere through the glass; very slow zoom in and back (loops)."""
    for f in range(1, n + 1):
        cam.data.lens = 52 + 5 * (1 - math.cos(2 * math.pi * (f - 1) / n)) / 2
        cam.data.keyframe_insert("lens", frame=f)

CLIPS = {  # name: (w, h, seconds, camera loc, target, lens); room/top keep subjects above the CAM FEED text band
    "hook": (1280, 720, 15, (-9.6, -9.6, 6.4), (-3.6, 0.2, 1.0), 21),
    "room": (1280, 720, 8, (9.6, 9.6, 6.4), (-1.0, -1.0, -0.8), 18),
    "top": (1280, 720, 8, (0.0, -0.4, 7.9), (0.0, -0.4, 0.0), 12),
    "door": (640, 480, 5, (2.6, -7.2, 2.7), (-0.3, -1.6, 1.9), 30),
    "sphere": (640, 480, 5, (3.4, -4.6, 3.3), (0.0, 0.0, 2.95), 52),
}

def setup_scene(sc, w, h, n):
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError as e:
        print("engine:", e)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, n
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.eevee.taa_render_samples = 24
    try:
        sc.view_settings.view_transform = "Standard"
    except TypeError as e:
        print("view transform:", e)
    sc.world = bpy.data.worlds.get("room") or bpy.data.worlds.new("room")
    sc.world.color = (0.25, 0.25, 0.25)
    if sc.world.node_tree is None:
        sc.world.use_nodes = True
    bg = next(nd for nd in sc.world.node_tree.nodes if nd.type == "BACKGROUND")
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.5, 0.5, 0.5, 1), 0.6

def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    make_materials()
    first = bpy.context.scene
    set_coll = bpy.data.collections.new("Set")
    first.collection.children.link(set_coll)
    build_set(set_coll)
    for i, (name, (w, h, sec, loc, tgt, lens)) in enumerate(CLIPS.items()):
        sc = first if i == 0 else bpy.data.scenes.new(name)
        sc.name = name
        if i:
            sc.collection.children.link(set_coll)
        coll = bpy.data.collections.new(f"{name}_shot")
        sc.collection.children.link(coll)
        n = sec * FPS
        setup_scene(sc, w, h, n)
        cam = camera(coll, f"cam_{name}", loc, tgt, lens)
        sc.camera = cam
        {"hook": lambda: anim_hook(coll, n), "room": lambda: anim_room(coll, n, cam), "top": lambda: anim_top(coll, n),
         "door": lambda: anim_door(coll, n), "sphere": lambda: anim_sphere(coll, n, cam)}[name]()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "room094.blend"))

def render(name, stills=None):
    sc = bpy.data.scenes[name]
    if stills:
        os.makedirs(stills, exist_ok=True)
        n = sc.frame_end
        for f in (1, n // 2, n):  # one-frame animation renders: a still render skips animation in non-window scenes
            sc.frame_start = sc.frame_end = f
            sc.render.filepath = os.path.join(stills, f"{name}_###")
            bpy.ops.render.render(animation=True, scene=name)
        sc.frame_start, sc.frame_end = 1, n
        return
    tmp = tempfile.mkdtemp(prefix=f"scp094_{name}_")
    try:
        sc.render.filepath = os.path.join(tmp, "f_####")
        bpy.ops.render.render(animation=True, scene=name)
        out = os.path.join(HERE, f"{name}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "1",
                        "-i", os.path.join(tmp, "f_%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                        "-movflags", "+faststart", out], check=True)
        print("wrote", out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    stills = argv[argv.index("--stills") + 1] if "--stills" in argv else None
    names = [a for a in argv if a in CLIPS] or list(CLIPS)
    build()
    for nm in names:
        render(nm, stills)
