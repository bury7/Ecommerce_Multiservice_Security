"""Models every product in Blender and renders it as a transparent WebP.

uv run --no-project --python 3.13 --with bpy==5.3.1 tools/render_products.py [name ...]
"""

# ruff: noqa: I001 - bpy has to come before the modules it provides

import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

OUT = Path(__file__).resolve().parent.parent / "src/shop/static/shop/products"
SIZE, SAMPLES = 1000, 40
PI = math.pi


# --- Materials -------------------------------------------------------------


def paint(color, rough=0.45, metal=0.0, coat=0.0, glow=0.0, clear=0.0, grain=0.0, grain_size=400):
    material = bpy.data.materials.new("paint")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    rgba = (*((c / 12.92 if c <= 0.04 else ((c + 0.055) / 1.055) ** 2.4) for c in (r, g, b)), 1)
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Transmission Weight"].default_value = clear
    shader.inputs["Emission Color"].default_value = rgba
    shader.inputs["Emission Strength"].default_value = glow
    if grain:
        noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        noise.inputs["Scale"].default_value = grain_size
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.02
        links.new(noise.outputs[0], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def palette():
    return {
        "black": paint("#1b1c1e", 0.42, grain=0.12, grain_size=60),
        "graphite": paint("#3a3c40", 0.4, grain=0.08, grain_size=60),
        "white": paint("#f2f2f0", 0.35, coat=0.15),
        "grey": paint("#a9adb2", 0.45),
        "steel": paint("#d3d6da", 0.22, metal=1),
        "dark steel": paint("#565a61", 0.32, metal=1),
        "gold": paint("#e8b64c", 0.2, metal=1),
        "hole": paint("#08080a", 0.6),
        "yellow": paint("#f5c21b", 0.4, coat=0.1),
        "orange": paint("#ee5a24", 0.4, coat=0.1),
        "blue": paint("#2456d6", 0.4, coat=0.1),
        "navy": paint("#1f3a6e", 0.35, metal=0.6),
        "red": paint("#cf2b25", 0.42, coat=0.1),
        "green": paint("#1f9d57", 0.4, coat=0.1),
        "board": paint("#0b5a3c", 0.35, coat=0.4),
        "chip": paint("#17181a", 0.5),
        "led": paint("#3dff8b", glow=6),
        "amber": paint("#ffb52e", glow=5),
        "ink": paint("#101113", 0.6),
        "print": paint("#f4f4f2", 0.6),
        "glass": paint("#0a0c12", 0.06, coat=1),
        "lcd": paint("#0c1420", 0.12, coat=1),
        "digits": paint("#9fe8ff", glow=3),
        "clear": paint("#ffffff", 0.05, clear=1),
        "fabric": paint("#4a4f57", 0.85, grain=0.9, grain_size=14),
        "card": paint("#c69a67", 0.85, grain=0.15, grain_size=30),
        "tape": paint("#e7d2ae", 0.35),
    }


# --- Shapes. One unit is one centimetre; z points up -------------------------


def _object(name, mesh, material, at, turn):
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    if material:
        mesh.materials.append(material)
    thing = bpy.data.objects.new(name, mesh)
    thing.location, thing.rotation_euler = at, turn
    bpy.context.collection.objects.link(thing)
    return thing


def _round(thing, width, segments=4):
    if width:
        bevel = thing.modifiers.new("bevel", "BEVEL")
        bevel.width, bevel.segments, bevel.limit_method = width, segments, "ANGLE"
        bevel.angle_limit = math.radians(40)
        bevel.harden_normals = True
    return thing


def outline(points, height, material, at=(0, 0, 0), turn=(0, 0, 0), soft=0.05):
    """Extrudes a flat outline upwards from z = 0."""
    mesh, form = bpy.data.meshes.new("shape"), bmesh.new()
    face = form.faces.new([form.verts.new((x, y, 0)) for x, y in points])
    top = bmesh.ops.extrude_face_region(form, geom=[face])["geom"]
    bmesh.ops.translate(
        form, vec=(0, 0, height), verts=[v for v in top if isinstance(v, bmesh.types.BMVert)]
    )
    bmesh.ops.recalc_face_normals(form, faces=form.faces)
    form.to_mesh(mesh)
    form.free()
    return _round(_object("shape", mesh, material, at, turn), soft)


def slab(w, d, h, material, at=(0, 0, 0), r=0.2, soft=0.05, turn=(0, 0, 0)):
    """A box centred on x and y, with rounded corners seen from above."""
    r, points = min(r, w / 2 - 1e-3, d / 2 - 1e-3), []
    for cx, cy, start in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        for step in range(9):
            a = (start + step / 8) * PI / 2
            points.append((cx * (w / 2 - r) + r * math.cos(a), cy * (d / 2 - r) + r * math.sin(a)))
    return outline(points, h, material, at, turn, soft)


def rod(r, h, material, at=(0, 0, 0), turn=(0, 0, 0), soft=0.03, sides=64, r2=None):
    mesh, form = bpy.data.meshes.new("rod"), bmesh.new()
    top = r if r2 is None else r2
    bmesh.ops.create_cone(form, cap_ends=True, segments=sides, radius1=r, radius2=top, depth=h)
    bmesh.ops.translate(form, vec=(0, 0, h / 2), verts=form.verts)
    form.to_mesh(mesh)
    form.free()
    return _round(_object("rod", mesh, material, at, turn), soft)


def ring(r, thick, material, at=(0, 0, 0), turn=(0, 0, 0)):
    points = [(r * math.cos(a), r * math.sin(a), 0) for a in (i * PI / 32 for i in range(64))]
    return tube(points, thick, material, at, turn, closed=True)


def tube(points, r, material, at=(0, 0, 0), turn=(0, 0, 0), closed=False):
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", r, 8
    curve.use_fill_caps, curve.resolution_u = True, 24
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for knot, point in zip(spline.bezier_points, points, strict=True):
        knot.co, knot.handle_left_type, knot.handle_right_type = point, "AUTO", "AUTO"
    spline.use_cyclic_u = closed
    curve.materials.append(material)
    thing = bpy.data.objects.new("tube", curve)
    thing.location, thing.rotation_euler = at, turn
    bpy.context.collection.objects.link(thing)
    return thing


def text(words, size, material, at, turn=(0, 0, 0), align="CENTER"):
    curve = bpy.data.curves.new("text", "FONT")
    curve.body, curve.size, curve.extrude = words, size, 0.004
    curve.align_x, curve.align_y = align, "CENTER"
    curve.materials.append(material)
    thing = bpy.data.objects.new("text", curve)
    thing.location, thing.rotation_euler = at, turn
    bpy.context.collection.objects.link(thing)
    return thing


def cut(thing, tool):
    """Takes `tool` out of `thing`. The cut comes first so its edges are rounded too."""
    hole = thing.modifiers.new("cut", "BOOLEAN")
    hole.object, hole.operation, hole.solver = tool, "DIFFERENCE", "EXACT"
    thing.modifiers.move(len(thing.modifiers) - 1, 0)
    tool.hide_render = True
    tool.parent = thing  # so the hole moves with the part
    tool.matrix_parent_inverse = thing.matrix_basis.inverted()
    return thing


def pillow(w, d, h, material, at=(0, 0, 0), n=48):
    """A soft, slightly puffed pouch that stays open on its +y side."""
    mesh, form = bpy.data.meshes.new("pillow"), bmesh.new()
    bmesh.ops.create_grid(form, x_segments=n, y_segments=n, size=0.5)
    for v in form.verts:
        x, y = v.co.x * 2, v.co.y * 2
        puff = max(0, (1 - x**6) * (1 - min(0, y) ** 6)) ** 0.6
        wave = 0.05 * math.sin(3.1 * x + 2 * y) + 0.04 * math.sin(5 * y - 2 * x)
        v.co = (x * w / 2, y * d / 2, 0.12 + h * puff * (0.85 + wave))
    form.to_mesh(mesh)
    form.free()
    thing = _object("pillow", mesh, material, at, (0, 0, 0))
    thing.modifiers.new("thick", "SOLIDIFY").thickness = 0.12
    return thing


def keyhole(size, material, at, turn=(0, 0, 0)):
    """The shop's logo: a circle on a wedge, as one flat outline."""
    points = [
        (0.42 * math.cos(a), 0.3 + 0.42 * math.sin(a))
        for a in (math.radians(-60 + i * 300 / 40) for i in range(41))
    ]
    points += [(-0.36, -0.8), (0.36, -0.8)]
    return outline([(x * size, y * size) for x, y in points], 0.012, material, at, turn, 0)


def usb_a(m, at=(0, 0, 0), turn=(0, 0, 0), length=1.2):
    """A male USB-A plug that points along +y."""
    shell = slab(1.2, length, 0.45, m["steel"], r=0.04, soft=0.03)
    cut(shell, slab(1.08, length, 0.33, m["hole"], (0, 0.2, 0.06), 0.02, 0))
    parts = [shell, slab(1.06, length - 0.12, 0.16, m["blue"], (0, 0, 0.07), 0.02, 0.01)]
    parts += [
        slab(0.13, 0.7, 0.02, m["gold"], (x, length / 2 - 0.5, 0.23), 0.01, 0)
        for x in (-0.36, -0.12, 0.12, 0.36)
    ]
    parts += [slab(0.22, 0.22, 0.01, m["hole"], (x, 0, 0.445), 0.02, 0) for x in (-0.3, 0.3)]
    return group(parts, at, turn)


def usb_c(m, at=(0, 0, 0), turn=(0, 0, 0)):
    shell = slab(0.84, 0.26, 0.7, m["steel"], r=0.129, soft=0.02)
    cut(shell, slab(0.72, 0.15, 0.7, m["hole"], (0, 0, 0.12), 0.07, 0))
    tongue = slab(0.62, 0.06, 0.55, m["hole"], r=0.02, soft=0)
    return group([shell, tongue], at, (turn[0] - PI / 2, turn[1], turn[2]))


def ethernet(m, at, light=True):
    """An RJ45 socket that faces -y."""
    parts = [
        slab(1.5, 0.1, 1.3, m["steel"], r=0.03, soft=0.03),
        slab(1.2, 0.12, 0.75, m["hole"], (0, -0.02, 0.2), 0.02, 0),
        slab(0.6, 0.12, 0.2, m["hole"], (0, -0.02, 0.92), 0.02, 0),
    ]
    parts += [
        slab(0.06, 0.02, 0.35, m["gold"], (-0.42 + i * 0.12, -0.085, 0.55), 0.005, 0)
        for i in range(8)
    ]
    if light:
        parts += [slab(0.2, 0.12, 0.1, m["led"], (0.52, -0.02, 1.02), 0.02, 0)]
        parts += [slab(0.2, 0.12, 0.1, m["amber"], (-0.52, -0.02, 1.02), 0.02, 0)]
    return group(parts, at)


def group(parts, at=(0, 0, 0), turn=(0, 0, 0), scale=1.0):
    parent = bpy.data.objects.new("group", None)
    bpy.context.collection.objects.link(parent)
    for part in parts:
        part.parent = parent
    parent.location, parent.rotation_euler, parent.scale = at, turn, (scale,) * 3
    return parent


# --- Products ---------------------------------------------------------------


def security_key(m):
    body = slab(1.9, 4.4, 0.36, m["black"], r=0.6, soft=0.1)
    cut(body, rod(0.32, 2, None, (0, -1.6, -1), soft=0))
    parts = [
        body,
        ring(0.35, 0.045, m["steel"], (0, -1.6, 0.35)),
        ring(0.62, 0.04, m["gold"], (0, 0.35, 0.36)),
        rod(0.55, 0.03, m["gold"], (0, 0.35, 0.35), soft=0.01),
        keyhole(0.3, m["ink"], (0, 0.36, 0.38)),
        usb_c(m, (0, 2.15, 0.18)),
        slab(0.95, 0.2, 0.3, m["dark steel"], (0, 2.22, 0.03), 0.05, 0.03),
    ]
    return group(parts, (0, 0, 0), (0, 0, math.radians(-28)))


def encrypted_drive(m):
    body = slab(2.3, 6.6, 0.95, m["navy"], r=0.35, soft=0.12)
    parts = [body, slab(1.9, 4.7, 0.05, m["black"], (0, -0.6, 0.93), 0.2, 0.02)]
    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
    for i, key in enumerate(keys):
        x, y = (i % 3 - 1) * 0.58, 0.75 - (i // 3) * 0.72
        parts.append(slab(0.48, 0.55, 0.1, m["graphite"], (x, y, 0.95), 0.12, 0.04))
        parts.append(text(key, 0.36, m["print"], (x, y, 1.056)))
    parts += [
        rod(0.07, 0.03, m[c], (x, 1.42, 0.97), soft=0.01)
        for x, c in ((-0.3, "red"), (0, "amber"), (0.3, "led"))
    ]
    parts += [keyhole(0.26, m["print"], (0, 2.45, 0.95)), usb_a(m, (0, 3.75, 0.24))]
    return group(parts, turn=(0, 0, math.radians(-32)))


def data_blocker(m):
    body = slab(2.0, 3.4, 1.0, m["orange"], r=0.35, soft=0.16)
    parts = [body, usb_a(m, (0, 2.2, 0.27))]
    parts += [slab(1.35, 0.1, 0.55, m["steel"], (0, -1.68, 0.22), 0.03, 0.02)]
    parts += [slab(1.18, 0.12, 0.38, m["hole"], (0, -1.69, 0.3), 0.02, 0)]
    parts += [slab(1.0, 0.13, 0.12, m["print"], (0, -1.7, 0.45), 0.02, 0)]
    bolt = [(0.12, 0.6), (-0.34, -0.08), (-0.04, -0.08), (-0.14, -0.6), (0.34, 0.12), (0.04, 0.12)]
    parts += [
        outline([(x * 1.2, y * 1.2) for x, y in bolt], 0.012, m["print"], (0, 0.3, 1.0), soft=0)
    ]
    parts += [text("POWER ONLY", 0.24, m["print"], (0, -0.85, 1.0))]
    return group(parts, turn=(0, 0, math.radians(-32)))


def port_locks(m):
    parts = []
    for i, colour in enumerate(("red", "yellow", "blue", "green")):
        lock = [
            slab(1.7, 1.0, 0.8, m[colour], (0, -0.6, 0), 0.18, 0.1),
            usb_a(m, (0, 0.5, 0.17)),
            slab(0.6, 0.12, 0.3, m["hole"], (0, -1.07, 0.25), 0.04, 0),
        ]
        parts.append(group(lock, (i * 2.4 - 3.6, 1.2, 0), (0, 0, math.radians(8))))
    tool = [
        slab(1.5, 4.6, 0.45, m["black"], (0, 0, 0), 0.5, 0.12),
        slab(0.5, 1.4, 0.18, m["steel"], (0, 2.9, 0.14), 0.05, 0.03),
        keyhole(0.35, m["yellow"], (0, -0.9, 0.45)),
    ]
    parts.append(group(tool, (0.4, -2.4, 0), (0, 0, math.radians(72))))
    return group(parts, turn=(0, 0, math.radians(-14)))


def faraday_pouch(m):
    phone = [
        slab(7.2, 14.6, 0.8, m["dark steel"], r=1.0, soft=0.15),
        slab(6.8, 14.2, 0.03, m["glass"], (0, 0, 0.79), 0.85, 0.01),
    ]
    parts = [
        pillow(10.5, 14.5, 2, m["fabric"]),
        group(phone, (0, 4.6, 0.7)),
        slab(3.2, 2.1, 0.1, m["yellow"], (2.4, -4.4, 1.92), 0.2, 0.03),
        keyhole(0.75, m["ink"], (2.4, -4.4, 2.025)),
    ]
    return group(parts, turn=(0, 0, math.radians(-24)))


def privacy_screen(m):
    tilt = math.radians(72)
    screen = paint("#5aa9ff", 0.3, glow=0.9)
    lid = [
        slab(30, 19.5, 0.5, m["steel"], (0, 9.75, 0), 1.0, 0.15),
        slab(29, 18.4, 0.05, m["hole"], (0, 9.85, 0.48), 0.6, 0.01),
        slab(28, 17.2, 0.03, screen, (0, 9.95, 0.53), 0.3, 0),
        slab(11, 13.4, 0.02, m["print"], (-6.6, 9.6, 0.56), 0.4, 0),
        slab(14.6, 18.2, 0.12, m["glass"], (6.7, 9.95, 0.7), 0.4, 0.03),
        slab(1.4, 2.4, 0.06, m["yellow"], (12.7, 17.6, 0.82), 0.2, 0.02),
    ]
    lid += [
        slab(w, 0.45, 0.02, m["grey"], (w / 2 - 11.2, 14.8 - i * 1.25, 0.58), 0.2, 0)
        for i, w in enumerate((5, 9, 8.4, 9, 7.6, 9, 8.8, 4))
    ]
    parts = [
        slab(30, 20, 0.9, m["steel"], (0, -10, 0), 1.2, 0.25),
        slab(26, 9, 0.03, m["hole"], (0, -6, 0.89), 0.5, 0),
        slab(11, 6, 0.03, m["grey"], (0, -15.2, 0.885), 0.5, 0.01),
        group(lid, (0, 0.2, 0.8), (tilt, 0, 0)),
    ]
    for row in range(5):
        for col in range(13):
            at = (-11.8 + col * 1.97, -2.6 - row * 1.7, 0.92)
            parts.append(slab(1.75, 1.45, 0.12, m["chip"], at, 0.2, 0.04))
    return group(parts, turn=(0, 0, math.radians(-22)))


def security_labels(m):
    parts = [
        rod(4, 3, m["print"], (0, 1.5, 4), (PI / 2, 0, 0), 0.03, 128),
        rod(1.9, 3.06, m["card"], (0, 1.53, 4), (PI / 2, 0, 0), 0.02, 96),
        rod(1.7, 3.1, m["hole"], (0, 1.55, 4), (PI / 2, 0, 0), 0, 96),
    ]
    parts += [ring(r, 0.012, m["grey"], (0, -1.5, 4), (PI / 2, 0, 0)) for r in (2.5, 3, 3.5)]
    parts.append(slab(15, 3, 0.05, m["print"], (7.4, 0, 0), 0.02, 0))
    for i in range(3):
        x = 4.7 + i * 4.4
        parts += [
            slab(4, 2.5, 0.03, m["red"], (x, 0, 0.05), 0.25, 0),
            text("SEALED", 0.72, m["print"], (x, 0.35, 0.085)),
            text("void if opened", 0.36, m["print"], (x, -0.55, 0.085)),
        ]
    return group(parts, turn=(0, 0, math.radians(-30)))


def cable_tester(m):
    def unit(length, lights, words):
        parts = [
            slab(5.4, length, 2.4, m["yellow"], r=0.7, soft=0.3),
            slab(4.7, length - 0.9, 0.12, m["black"], (0, 0, 2.34), 0.4, 0.04),
            text(words, 0.5, m["print"], (0, -length / 2 + 1.1, 2.465)),
        ]
        for i in range(8):
            y = length / 2 - 1.6 - i * (length - 4.2) / 7
            lit = m["led"] if i < lights else m["graphite"]
            parts.append(rod(0.2, 0.12, lit, (-0.6, y, 2.44), soft=0.05))
            parts.append(text(str(i + 1), 0.48, m["print"], (0.5, y, 2.465)))
        socket = ethernet(m, (0, 0, 0), light=False)
        socket.location, socket.rotation_euler = (0, length / 2 + 0.02, 0.5), (0, 0, PI)
        return [*parts, socket]

    main = group(unit(11.5, 5, "MASTER"), (-3.4, 0, 0), (0, 0, math.radians(6)))
    remote = group(unit(8, 5, "REMOTE"), (3.9, -1.6, 0), (0, 0, math.radians(-10)))
    return group([main, remote], turn=(0, 0, math.radians(-18)))


def crimping_kit(m):
    parts = []
    for side in (-1, 1):
        steel = [(side * 0.5, 1, 1), (side * 0.9, -2, 1), (side * 1.9, -4.5, 1)]
        grip = [(side * 1.9, -4.5, 1), (side * 2.9, -8, 1), (side * 2.5, -13, 1)]
        parts += [tube(steel, 0.55, m["dark steel"]), tube(grip, 0.95, m["blue"])]
        parts.append(rod(0.97, 0.5, m["black"], (side * 2.5, -13, 1), (PI / 2, 0, 0), 0.15))
    head = [(-2.4, 0), (2.4, 0), (2.9, 2.5), (2.2, 5.6), (-2.2, 5.6), (-2.9, 2.5)]
    plate = outline(head, 0.5, m["dark steel"], (0, 0, 1.3), soft=0.1)
    cut(plate, slab(1.7, 1.5, 3, None, (0, 3.6, -1), 0.05, 0))
    parts += [
        plate,
        outline(head, 0.5, m["dark steel"], (0, 0, 0.2), soft=0.1),
        slab(1.5, 0.3, 0.5, m["steel"], (0, 4.2, 0.9), 0.02, 0.02),
        rod(0.6, 0.3, m["steel"], (0, 1.2, 1.75), soft=0.08),
        slab(0.8, 0.12, 0.08, m["hole"], (0, 1.2, 2.02), 0.02, 0),
    ]
    for x, y, a in ((5.4, 2.2, 20), (6.6, -1, -35), (5, -4.4, 70)):
        plug = [
            slab(1.15, 2.1, 0.8, m["clear"], r=0.06, soft=0.04),
            slab(0.6, 1.3, 0.08, m["clear"], (0, -0.2, 0.95), 0.05, 0.02),
        ]
        plug += [
            slab(0.06, 0.6, 0.3, m["gold"], (-0.42 + i * 0.12, 0.7, 0.45), 0.01, 0)
            for i in range(8)
        ]
        parts.append(group(plug, (x, y, 0), (0, 0, math.radians(a))))
    return group(parts, turn=(0, 0, math.radians(-38)))


def travel_router(m):
    parts = [
        slab(10, 10, 2.6, m["white"], r=2.2, soft=0.45),
        ring(1.5, 0.05, m["led"], (0, 0.4, 2.6)),
        keyhole(0.95, m["graphite"], (0, 0.4, 2.6)),
        ethernet(m, (-1.9, -4.96, 0.6)),
        ethernet(m, (0, -4.96, 0.6)),
        slab(0.95, 0.1, 0.36, m["steel"], (2, -4.97, 1.0), 0.17, 0.01),
        slab(0.8, 0.12, 0.22, m["hole"], (2, -4.98, 1.07), 0.1, 0),
    ]
    return group(parts, turn=(0, 0, math.radians(-28)))


def managed_switch(m):
    parts = [
        slab(24, 11, 3.2, m["graphite"], (0, 0, 0.3), 0.35, 0.15),
        slab(23.2, 0.08, 2.5, m["black"], (0, -5.5, 0.65), 0.1, 0.02),
        text("KEYHOLE  8 PORT", 0.5, m["print"], (-9.1, -5.56, 1.3), (PI / 2, 0, 0)),
        keyhole(0.5, m["yellow"], (-9.2, -5.55, 2.35), (PI / 2, 0, 0)),
    ]
    parts += [ethernet(m, (-5.4 + i * 1.85, -5.56, 1.2)) for i in range(8)]
    parts += [slab(8, 0.35, 0.02, m["hole"], (4, 3.6 - i * 0.9, 3.49), 0.17, 0) for i in range(5)]
    parts += [rod(0.6, 0.3, m["hole"], (x, y, 0)) for x in (-10, 10) for y in (-4, 4)]
    return group(parts, turn=(0, 0, math.radians(-24)))


def firewall(m):
    parts = [
        slab(17, 12, 3.6, m["dark steel"], (0, 0, 0.3), 0.6, 0.18),
        slab(16.2, 0.08, 2.9, m["black"], (0, -6, 0.65), 0.3, 0.02),
        rod(0.42, 0.08, m["steel"], (-7, -6.03, 2.1), (PI / 2, 0, 0), 0.02),
        rod(0.12, 0.1, m["led"], (-7, -6.06, 2.1), (PI / 2, 0, 0), 0),
        text("WAN", 0.45, m["yellow"], (-3.9, -6.06, 2.95), (PI / 2, 0, 0)),
    ]
    parts += [ethernet(m, (x, -6.06, 1.1)) for x in (-3.9, -0.6, 1.3, 3.2, 5.1)]
    parts += [
        text(f"LAN {i + 1}", 0.36, m["print"], (-0.6 + i * 1.9, -6.06, 2.9), (PI / 2, 0, 0))
        for i in range(4)
    ]
    for i in range(15):
        parts.append(slab(0.45, 9.6, 0.9, m["dark steel"], (-7 + i, 0.2, 3.7), 0.2, 0.08))
    parts += [rod(0.6, 0.3, m["hole"], (x, y, 0)) for x in (-7, 7) for y in (-4.5, 4.5)]
    return group(parts, turn=(0, 0, math.radians(-26)))


def board_computer(m):
    parts = [slab(8.6, 5.6, 0.16, m["board"], (0, 0, 0.5), 0.3, 0.02)]
    parts += [ring(0.2, 0.06, m["gold"], (x, y, 0.66)) for x in (-3.9, 1.9) for y in (-2.4, 2.4)]
    parts += [rod(0.16, 0.5, m["steel"], (x, y, 0)) for x in (-3.9, 1.9) for y in (-2.4, 2.4)]
    parts += [
        slab(1.6, 1.6, 0.2, m["steel"], (-1.1, 0.2, 0.66), 0.1, 0.04),
        slab(1.3, 1.0, 0.13, m["chip"], (0.8, 0.2, 0.66), 0.04, 0.02),
        slab(0.8, 0.8, 0.1, m["chip"], (0.9, -1.4, 0.66), 0.04, 0.02),
        slab(1.4, 1.1, 0.14, m["steel"], (-3, 1.1, 0.66), 0.06, 0.02),
        slab(5.2, 0.52, 0.26, m["chip"], (-1, 2.42, 0.66), 0.03, 0.02),
    ]
    for i in range(20):
        for row in (-0.13, 0.13):
            at = (-3.42 + i * 0.255, 2.42 + row, 0.7)
            parts.append(slab(0.07, 0.07, 0.8, m["gold"], at, 0.01, 0))
    for y in (1.75, 0):
        parts += [slab(1.75, 1.4, 1.55, m["steel"], (3.7, y, 0.62), 0.05, 0.04)]
        for z in (0.78, 1.5):
            parts += [slab(0.04, 1.15, 0.5, m["hole"], (4.57, y, z), 0.01, 0)]
            parts += [slab(0.06, 0.95, 0.14, m["blue"], (4.58, y, z + 0.2), 0.01, 0)]
    socket = group(
        [slab(1.6, 2.0, 1.3, m["steel"], (0, 1.05, 0), 0.05, 0.04), ethernet(m, (0, 0, 0))],
        (4.65, -1.8, 0.64),
        (0, 0, PI / 2),
    )
    parts.append(socket)
    for x in (-3, -1.4, 0):
        parts += [slab(0.9, 0.75, 0.33, m["steel"], (x, -2.55, 0.66), 0.08, 0.02)]
        parts += [slab(0.72, 0.04, 0.2, m["hole"], (x, -2.92, 0.72), 0.02, 0)]
    for i in range(26):
        x, y = -3.5 + (i * 1.37) % 5.6, -1.75 + (i * 0.61) % 3.3
        parts.append(slab(0.2, 0.11, 0.09, m["card"], (x, y, 0.65), 0.01, 0.01))
    return group(parts, turn=(0, 0, math.radians(-30)))


def power_meter(m):
    parts = [
        slab(2.8, 5.2, 1.0, m["white"], r=0.45, soft=0.14),
        slab(2.35, 3.5, 0.04, m["lcd"], (0, 0.35, 0.98), 0.2, 0.01),
        text("20.1 V", 0.62, m["digits"], (0, 1.45, 1.025)),
        text("3.02 A", 0.62, m["digits"], (0, 0.55, 1.025)),
        text("60.7 W", 0.62, m["amber"], (0, -0.35, 1.025)),
        slab(0.95, 0.5, 0.1, m["graphite"], (0, -2.0, 0.97), 0.24, 0.04),
        usb_c(m, (0, 2.55, 0.5)),
    ]
    cable = [(0, -2.6, 0.5), (0, -4.2, 0.45), (-1, -5.6, 0.3), (-2.8, -5.4, 0.3), (-3.4, -2, 0.45)]
    parts += [slab(1.1, 1.5, 0.62, m["graphite"], (0, -3.25, 0.19), 0.25, 0.1)]
    parts += [tube(cable, 0.21, m["graphite"])]
    parts += [slab(1.1, 1.7, 0.62, m["graphite"], (-3.4, -1.2, 0.19), 0.25, 0.1)]
    parts += [usb_c(m, (-3.4, -0.4, 0.5))]
    return group(parts, turn=(0, 0, math.radians(-30)))


def repair_kit(m):
    tray = slab(15, 9, 1.5, m["black"], r=0.7, soft=0.15)
    cut(tray, slab(13.8, 2.3, 2, None, (0, -2.7, 0.55), 0.6, 0))
    parts = [tray]
    for row in range(3):
        for col in range(12):
            x, y = -6.1 + col * 1.11, 0.1 + row * 1.45
            colour = ("steel", "gold", "steel")[row]
            parts.append(rod(0.36, 0.06, m["hole"], (x, y, 1.48), soft=0))
            parts.append(rod(0.24, 1.6, m[colour], (x, y, 0.7), soft=0.03, sides=6))
            parts.append(rod(0.13, 0.7, m[colour], (x, y, 2.28), r2=0.06, soft=0.01))
    side = (0, PI / 2, 0)
    driver = [
        rod(0.72, 6.4, m["yellow"], (0, 0, 0), side, 0.15, 12),
        rod(0.75, 1.0, m["steel"], (-1.1, 0, 0), side, 0.15),
        rod(0.42, 1.2, m["steel"], (6.3, 0, 0), side, 0.08),
        rod(0.24, 3.2, m["steel"], (7.4, 0, 0), side, 0.02, 6),
    ]
    parts.append(group(driver, (-4.6, -2.7, 1.35)))
    return group(parts, turn=(0, 0, math.radians(-26)))


def box(m):
    parts = [
        slab(12, 9, 7, m["card"], r=0.08, soft=0.06),
        slab(2, 9.04, 0.03, m["tape"], (0, 0, 6.99), 0.01, 0),
        slab(2, 0.03, 2.2, m["tape"], (0, -4.51, 4.8), 0.01, 0),
        keyhole(1.1, m["ink"], (-3.6, -4.52, 3.2), (PI / 2, 0, 0)),
    ]
    return group(parts, turn=(0, 0, math.radians(-28)))


def _family(m, *members):
    """Several products in one picture: (model, place, size)."""
    parts = []
    for model, at, scale in members:
        thing = model(m)
        thing.location, thing.scale = at, (scale,) * 3
        parts.append(thing)
    return group(parts)


def security(m):
    return _family(
        m,
        (encrypted_drive, (-3.4, 1.2, 0), 1),
        (security_key, (0.9, -0.6, 0), 1.15),
        (data_blocker, (4.3, -2.2, 0), 1),
    )


def network(m):
    return _family(
        m,
        (firewall, (0, 6, 0), 1),
        (travel_router, (-7.5, -8, 0), 1),
        (cable_tester, (7.5, -9, 0), 0.8),
    )


def workshop(m):
    return _family(
        m,
        (repair_kit, (0, 5, 0), 1),
        (board_computer, (-5, -5.5, 0), 1),
        (power_meter, (6, -4.4, 0), 1),
    )


MODELS = {  # name: (model, camera height in degrees)
    "key": (security_key, 48),
    "drive": (encrypted_drive, 46),
    "blocker": (data_blocker, 38),
    "port-lock": (port_locks, 46),
    "pouch": (faraday_pouch, 48),
    "screen": (privacy_screen, 22),
    "labels": (security_labels, 28),
    "tester": (cable_tester, 48),
    "crimper": (crimping_kit, 55),
    "router": (travel_router, 34),
    "switch": (managed_switch, 24),
    "firewall": (firewall, 26),
    "board": (board_computer, 38),
    "meter": (power_meter, 46),
    "tools": (repair_kit, 38),
    "box": (box, 24),
    "security": (security, 42),
    "network": (network, 36),
    "workshop": (workshop, 40),
}


# --- Studio -----------------------------------------------------------------


def light(at, power, size, colour=(1, 1, 1)):
    data = bpy.data.lights.new("softbox", "AREA")
    data.shape, data.size, data.size_y, data.energy, data.color = (
        "RECTANGLE", *size, power, colour,
    )  # fmt: skip
    lamp = bpy.data.objects.new("softbox", data)
    lamp.location = at
    lamp.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(lamp)


def corners(root):
    """Every visible point of the product, in the scene's coordinates."""
    bpy.context.view_layer.update()
    depsgraph, points = bpy.context.evaluated_depsgraph_get(), []
    for child in root.children_recursive:
        if child.type != "EMPTY" and not child.hide_render:
            shape = child.evaluated_get(depsgraph)
            points += [child.matrix_world @ v.co for v in shape.to_mesh().vertices]
            shape.to_mesh_clear()
    return points


def fade_edges(path):
    """Lets the shadow run out before the edge of the picture, then saves it as WebP."""
    image = bpy.data.images.load(str(path))
    pixels = np.empty(SIZE * SIZE * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(SIZE, SIZE, 4)
    inside = np.minimum(np.arange(SIZE), np.arange(SIZE)[::-1]) / (SIZE * 0.07)
    edge = np.minimum(1, inside)
    shadow = np.clip((pixels[..., 3] - 0.03) / 0.97, 0, 1)
    pixels[..., 3] = shadow * np.minimum.outer(edge, edge)
    image.pixels.foreach_set(pixels.ravel())
    image.file_format = "WEBP"
    image.save(filepath=str(path.with_suffix(".webp")), quality=86)
    path.unlink()


def render(name):
    model, height = MODELS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    root = model(palette())
    # Every product is scaled to the same size, so one set of lamps fits all.
    points = corners(root)
    low = Vector(min(p[i] for p in points) for i in range(3))
    high = Vector(max(p[i] for p in points) for i in range(3))
    middle = (low + high) / 2
    stage = bpy.data.objects.new("stage", None)
    scene.collection.objects.link(stage)
    root.parent = stage
    factor = 10 / (high - low).length
    stage.scale = (factor,) * 3
    stage.location = (-middle.x * factor, -middle.y * factor, -low.z * factor)

    floor = slab(200, 200, 0.01, paint("#ffffff", 0.9), (0, 0, -0.012), soft=0)
    floor.is_shadow_catcher = True
    light((-6, 3, 12), 900, (10, 8))
    light((10, -4, 7), 260, (4, 9))
    light((-9, -9, 5), 160, (6, 6))
    light((2, 13, 5), 420, (12, 3))
    scene.world = bpy.data.worlds.new("world")
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.93, 1, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera, camera.data.lens = camera, 90
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    points = corners(stage)
    turn = Euler((math.radians(90 - height), 0, 0))
    camera.rotation_euler = turn
    back = turn.to_matrix() @ Vector((0, 0, 1))
    target = Vector((0, 0, sum(p.z for p in points) / len(points)))
    distance = 40.0
    for _ in range(12):  # Move until the product fills 84% of the frame.
        camera.matrix_world = (
            Matrix.Translation(target + back * distance) @ turn.to_matrix().to_4x4()
        )
        bpy.context.view_layer.update()
        seen = [world_to_camera_view(scene, camera, p) for p in points]
        left, right = min(p.x for p in seen), max(p.x for p in seen)
        bottom, top = min(p.y for p in seen), max(p.y for p in seen)
        width = 2 * distance * math.tan(camera.data.angle / 2)
        target += turn.to_matrix() @ Vector(
            (((left + right) / 2 - 0.5) * width, ((bottom + top) / 2 - 0.5) * width, 0)
        )
        distance *= max(right - left, top - bottom) / 0.84

    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = SAMPLES, True
    scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 8, 8
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    picture = OUT / f"{name}.png"
    scene.render.filepath = str(picture)
    bpy.ops.render.render(write_still=True)
    fade_edges(picture)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or MODELS:
        render(name)
