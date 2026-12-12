"""Superstructure: the Substructure 3 surface access tunnel and its blast door; builds tunnel.blend, renders the CCTV clips.

Run headless (Blender 5.2):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 -P videos/superstructure/clips/build_tunnel.py -- [clip ...] [--stills DIR]
No clip names = all (hook post sealed tunnel). --stills DIR renders first/middle/last frame PNGs instead of mp4s.

Facts (references/sources.md): Substructure 3 holds the tunnel to the surface; in December 2005 the only surface route was
made off-limits to all personnel. The tunnel's look, the blast door and the people are invented: every clip is tagged
RECONSTRUCTION in scenes.json.
"""
import math, os, sys
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
# Reuse the SCP-094 build script's helpers (materials, primitives, mannequins, camera, scene setup, render).
# shortcut: couples the two topic scripts; copy the helpers here if build_room094.py ever changes them.
sys.path.insert(0, os.path.join(HERE, "..", "..", "scp-094", "clips"))
import build_room094 as R
from build_room094 import FPS, M, box, cyl, mat, mannequin, pose, key, smooth, camera, setup_scene, face

R.HERE = HERE  # render() writes <name>.mp4 next to this script
W, H, Y0, Y1, DOOR_Y = 7.0, 5.5, -24.0, 30.0, 10.0
DOOR_OPEN, DOOR_SHUT = H / 2 + H - 0.4, H / 2  # slab centre z: raised into the ceiling slot / down on the floor

def emissive(name, rgb, strength):
    m = mat(name, rgb)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Emission Color"].default_value = (*rgb, 1.0)
    b.inputs["Emission Strength"].default_value = strength
    return m

def light(coll, name, kind, loc, energy, rgb=(1, 1, 1), size=None):
    o = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
    coll.objects.link(o)
    o.location, o.data.energy, o.data.color = loc, energy, rgb
    if size:
        o.data.shape, o.data.size, o.data.size_y = "RECTANGLE", size[0], size[1]
    return o

def build_set(coll):
    for k, rgb in [("concrete", (0.42, 0.42, 0.40)), ("conc_dark", (0.22, 0.22, 0.21)), ("pipe", (0.18, 0.19, 0.2)),
                   ("hazard_y", (0.8, 0.6, 0.03)), ("slab", (0.28, 0.29, 0.3))]:
        M[k] = mat(k, rgb)
    L, mid = Y1 - Y0, (Y0 + Y1) / 2
    box(coll, "floor", (W, L, 0.2), (0, mid, -0.1), M["concrete"])
    box(coll, "ceiling", (W, L, 0.3), (0, mid, H + 0.15), M["conc_dark"]).visible_shadow = False
    for sx in (-1, 1):
        box(coll, f"wall_{sx}", (0.3, L, H), (sx * (W / 2 + 0.15), mid, H / 2), M["concrete"])
        box(coll, f"kerb_{sx}", (0.5, L, 0.25), (sx * (W / 2 - 0.25), mid, 0.125), M["conc_dark"])
        for i, z in enumerate((4.3, 4.65)):  # pipes along both walls
            cyl(coll, f"pipe_{sx}_{i}", 0.12, L, (sx * (W / 2 - 0.2), mid, z), M["pipe"], rot=(math.pi / 2, 0, 0), verts=12)
    box(coll, "back_wall", (W, 0.3, H), (0, Y0 - 0.15, H / 2), M["concrete"])
    box(coll, "far_wall", (W, 0.3, H), (0, Y1 + 0.15, H / 2), M["conc_dark"])  # the surface side, in the dark
    for i in range(int(L / 2)):  # painted centre dashes
        box(coll, f"dash_{i}", (0.12, 1.0, 0.01), (0, Y0 + 1 + i * 2, 0.005), M["hazard_y"])
    # door frame: pillars and lintel with yellow/black bands, and a dark sign plate
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.45)
        for i in range(10):
            box(coll, f"pillar_{sx}_{i}", (0.9, 0.9, H / 10), (x, DOOR_Y, H / 20 + i * H / 10),
                M["hazard_y"] if i % 2 else M["dark"])
    box(coll, "lintel", (W, 0.9, 0.5), (0, DOOR_Y, H - 0.25), M["dark"])
    box(coll, "sign", (2.4, 0.06, 0.5), (0, DOOR_Y - 0.48, H - 0.25), M["conc_dark"])
    # ceiling fixtures, lit strips every 6 m on this side of the door, two dim ones beyond it
    lamp = emissive("lamp", (1.0, 0.95, 0.85), 6.0)
    for i, y in enumerate(list(range(-21, int(DOOR_Y), 6)) + [16, 24]):
        box(coll, f"fixture_{i}", (1.6, 0.35, 0.08), (0, y, H - 0.05), lamp)
        light(coll, f"lamp_{i}", "AREA", (0, y, H - 0.15), 150 if y < DOOR_Y else 50, (1, 0.95, 0.85), (1.6, 0.35))
    sun = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
    coll.objects.link(sun)
    sun.data.energy, sun.rotation_euler = 0.4, (math.radians(35), 0, math.radians(20))

def door(coll, name):
    """Blast door slab with a hazard band along its bottom edge; returns the slab (children follow it)."""
    slab = box(coll, name, (W - 1.8, 0.6, H), (0, DOOR_Y, DOOR_OPEN), M["slab"])
    for i in range(8):
        b = box(coll, f"{name}_band_{i}", (1 / 8, 1.02, 0.08), ((i + 0.5) / 8 - 0.5, 0, -0.46), M["hazard_y"] if i % 2 else M["dark"])
        b.parent = slab
    for z in (-0.15, 0.15):  # horizontal ribs
        r = box(coll, f"{name}_rib_{z}", (1.0, 1.15, 0.03), (0, 0, z), M["dark"])
        r.parent = slab
    return slab

def beacon(coll, name):
    """Red rotating warning lamp on the right pillar: returns a function f, on -> keys its glow and light."""
    m = emissive(f"{name}_mat", (1.0, 0.08, 0.03), 0.0)
    cyl(coll, name, 0.16, 0.3, (W / 2 - 0.45, DOOR_Y - 0.55, H - 0.9), m)
    lt = light(coll, f"{name}_light", "POINT", (W / 2 - 0.9, DOOR_Y - 1.0, H - 0.9), 0.0, (1.0, 0.1, 0.04))
    lt.data.shadow_soft_size = 0.3
    em = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"]
    def at(f, on):
        v = on * (0.5 + 0.5 * math.cos(2 * math.pi * f / FPS)) ** 2  # one sweep per second
        em.default_value, lt.data.energy = 12 * v, 900 * v
        em.keyframe_insert("default_value", frame=f)
        lt.data.keyframe_insert("energy", frame=f)
    return at

def walk_swing(y, prev):
    return math.radians(26) * min(abs(y - prev) / 0.045, 1.0) * math.sin(y / 0.75 * math.pi)

# --- clips -----------------------------------------------------------------------------------------------------
def anim_hook(coll, n):
    """A worker walks up the tunnel toward the open door; the beacon starts, the door comes down before he gets there;
    he stops short and stands. A guard waits by the door. Then holds."""
    slab, glow = door(coll, "door"), beacon(coll, "beacon")
    w, g = mannequin(coll, "worker", "navy"), mannequin(coll, "guard", "dark", guard=True)
    yaw = face((0, 0), (0, 1))
    y0, y1, f0, f1 = -7.5, 5.0, 30, 340  # walks into shot from behind the camera
    d0, d1 = 120, 330  # door: 7 s down
    prev = y0
    for f in range(1, n + 1):
        u = smooth((f - f0) / (f1 - f0))
        y = y0 + (y1 - y0) * u
        stopped = f > f1
        pose(w, f, (-0.4, y, 0), yaw, 0.0 if stopped else walk_swing(y, prev),
             lean=-math.radians(3) * smooth((f - f1) / 20), sway=math.radians(1.2) * math.sin(f / 21) if stopped else 0.0)
        prev = y
        pose(g, f, (2.0, DOOR_Y - 1.4, 0), face((2.0, DOOR_Y - 1.4), (-0.4, y)), sway=math.radians(0.8) * math.sin(f / 27))
        dz = smooth((f - d0) / (d1 - d0))
        thud = math.exp(-max(f - d1, 0) / 4) * math.sin(max(f - d1, 0) * 1.3) * 0.04 if f > d1 else 0.0
        slab.location.z = DOOR_OPEN + (DOOR_SHUT - DOOR_OPEN) * dz + thud
        key(slab, "location", f)
        glow(f, 1.0 if f >= 90 else 0.0)

def anim_post(coll, n, cam):
    """CAM 02 (2003, passages restricted): door open, a barrier across the tunnel, a guard in front; slow push (loops)."""
    door(coll, "door")
    glow = beacon(coll, "beacon")
    for sx in (-1, 1):
        box(coll, f"barrier_post_{sx}", (0.15, 0.15, 1.1), (sx * 2.6, DOOR_Y - 4.0, 0.55), M["dark"])
    for i in range(10):
        box(coll, f"barrier_{i}", (0.52, 0.1, 0.12), (-2.6 + 0.26 + i * 0.52, DOOR_Y - 4.0, 1.0), M["hazard_y"] if i % 2 else M["red"])
    g = mannequin(coll, "guard", "dark", guard=True)
    base, tgt = Vector(cam.location), Vector((0.3, DOOR_Y, 1.8))
    for f in range(1, n + 1):
        ph = 2 * math.pi * (f - 1) / n
        pose(g, f, (0.6, DOOR_Y - 5.2, 0), face((0.6, DOOR_Y - 5.2), (0.6, -20)), sway=math.radians(0.8) * math.sin(ph))
        glow(f, 0.0)
        cam.location = base + (tgt - base).normalized() * 1.2 * (1 - math.cos(ph)) / 2
        key(cam, "location", f)

def anim_sealed(coll, n):
    """CAM 03 (2005, sealed): door shut, beacon turning, one worker standing in front of it (loops)."""
    slab, glow = door(coll, "door"), beacon(coll, "beacon")
    slab.location.z = DOOR_SHUT
    w = mannequin(coll, "worker", "navy")
    for f in range(1, n + 1):
        ph = 2 * math.pi * (f - 1) / n
        pose(w, f, (-0.6, DOOR_Y - 3.2, 0), face((-0.6, 0), (-0.3, 1)), sway=math.radians(1.0) * math.sin(ph),
             lean=math.radians(1.2) * math.sin(2 * ph))
        glow(f, 1.0)

def anim_tunnel(coll, n, cam):
    """CAM 01 (panel): from above the door, looking back down the empty tunnel; slow zoom in and back (loops)."""
    door(coll, "door")
    for f in range(1, n + 1):
        cam.data.lens = 24 + 4 * (1 - math.cos(2 * math.pi * (f - 1) / n)) / 2
        cam.data.keyframe_insert("lens", frame=f)

CLIPS = {  # name: (w, h, seconds, camera loc, target, lens); feeds keep subjects above the CAM FEED text band
    "hook": (1280, 720, 24, (2.6, -6.0, 4.4), (-0.4, DOOR_Y, 1.6), 24),
    "post": (1280, 720, 8, (-2.6, -3.0, 4.2), (0.3, DOOR_Y, 0.9), 24),
    "sealed": (1280, 720, 8, (2.6, -0.5, 4.4), (-0.5, DOOR_Y - 3.0, -0.2), 22),
    "tunnel": (640, 480, 5, (2.8, DOOR_Y - 1.2, 4.6), (0.0, -20.0, 0.6), 24),
}

def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    R.make_materials()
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
        bg = next(nd for nd in sc.world.node_tree.nodes if nd.type == "BACKGROUND")
        bg.inputs["Strength"].default_value = 0.15  # darker than the SCP room
        cam = camera(coll, f"cam_{name}", loc, tgt, lens)
        sc.camera = cam
        {"hook": lambda: anim_hook(coll, n), "post": lambda: anim_post(coll, n, cam),
         "sealed": lambda: anim_sealed(coll, n), "tunnel": lambda: anim_tunnel(coll, n, cam)}[name]()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "tunnel.blend"))

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    stills = argv[argv.index("--stills") + 1] if "--stills" in argv else None
    names = [a for a in argv if a in CLIPS] or list(CLIPS)
    build()
    for nm in names:
        R.render(nm, stills)
