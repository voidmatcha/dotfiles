"""Clay and plush look, parts and a resumable pose renderer for headless Blender 5.x.

import clay_kit as k; k.start('clay' | 'plush'); build parts; k.studio(); k.render(pose, n, outdir, ...)
Clay bump and fur settings adapted from https://github.com/HaktanSaglam/blender-game-style-skills
(MIT, Copyright (c) 2026 HaktanSaglam, commit 8cde50e)."""
import bpy, math, os, random, time
from mathutils import Vector

class K: clay = True; S = None; boil = None; lump = None

def rgb(h):
    """sRGB hex to the linear values Blender expects"""
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)
def mix(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def ss(a, b, x): x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x)
def spring(t, t0, f=2.2, d=4.5):
    """1 at t0, then a decaying wobble. Put t0 on a rendered pose or the peak is never seen."""
    u = t - t0; return 0 if u < 0 else math.exp(-d * u) * math.cos(2 * math.pi * f * u)

def start(look='clay'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.clay = look == 'clay'; K.S = bpy.context.scene
    K.boil = empty((0, 0, 0)); K.lump = bpy.data.textures.new('lump', 'CLOUDS'); K.lump.noise_scale = .45

def empty(loc, parent=None):
    o = bpy.data.objects.new('e', None); K.S.collection.objects.link(o); o.location = loc; o.parent = parent; return o

# ---------- materials
def material(name, col=None, fuzzy=False, shiny=False):
    """col=None reads the vertex colours painted by blob(col=...)"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); I = b.inputs
    if col: I['Base Color'].default_value = (*col, 1)
    else:
        a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; nt.links.new(a.outputs[0], I['Base Color'])
        if fuzzy and not K.clay: nt.links.new(a.outputs[0], I['Emission Color']); I['Emission Strength'].default_value = .07
    if shiny: I['Roughness'].default_value = .12; I['Coat Weight'].default_value = .6; return m
    if not K.clay:
        I['Roughness'].default_value = .9; I['Sheen Weight'].default_value = .4
        if not fuzzy:                                       # felt: fine fibre bump
            n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 45; n.inputs['Detail'].default_value = 6
            bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; bp.inputs['Distance'].default_value = .03
            tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
            nt.links.new(n.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], I['Normal'])
        return m
    I['Roughness'].default_value = .58; I['Specular IOR Level'].default_value = .55
    I['Subsurface Weight'].default_value = .12; I['Subsurface Scale'].default_value = .1
    L, new = nt.links.new, nt.nodes.new
    tc = new('ShaderNodeTexCoord'); v = new('ShaderNodeTexVoronoi'); v.feature = 'SMOOTH_F1'
    v.inputs['Scale'].default_value = 2.3; v.inputs['Smoothness'].default_value = 1; L(tc.outputs['Object'], v.inputs['Vector'])
    sub = new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; L(tc.outputs['Object'], sub.inputs[0]); L(v.outputs['Position'], sub.inputs[1])
    w = new('ShaderNodeTexWave'); w.wave_type = 'RINGS'; w.inputs['Scale'].default_value = 11
    w.inputs['Distortion'].default_value = 2.5; L(sub.outputs[0], w.inputs['Vector'])
    k = new('ShaderNodeMapRange'); k.inputs[1].default_value = .3; k.inputs[2].default_value = .05; L(v.outputs['Distance'], k.inputs[0])
    r = new('ShaderNodeMath'); r.operation = 'MULTIPLY'; L(w.outputs['Fac'], r.inputs[0]); L(k.outputs[0], r.inputs[1])
    h = new('ShaderNodeMath'); h.operation = 'MULTIPLY_ADD'; h.inputs[1].default_value = .11; L(r.outputs[0], h.inputs[0]); L(v.outputs['Distance'], h.inputs[2])
    bp = new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .8; bp.inputs['Distance'].default_value = .17
    L(h.outputs[0], bp.inputs['Height']); L(bp.outputs[0], I['Normal'])
    return m

# ---------- parts
def blob(name, loc, r, mat, parent=None, col=None, shape=None, fur=0, seg=72, lumps=None, rot=(0, 0, 0), bare=()):
    """ellipsoid, size baked into the mesh so bumps and hair keep their scale"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = name; me = o.data
    for v in me.vertices:
        p = Vector(v.co); p = shape(p) if shape else p
        v.co = (p.x * r[0], p.y * r[1], p.z * r[2])
    me.shade_smooth(); me.materials.append(mat)
    if col:
        ca = me.vertex_colors.new(name='Col')
        cols = [col(v.co) for v in me.vertices]
        for l in me.loops: ca.data[l.index].color = (*[x ** (1 / 2.2) for x in cols[l.vertex_index]], 1)
    o.location = loc; o.rotation_euler = rot; o.parent = parent
    if K.clay:
        amp = lumps if lumps is not None else min(r) * .1
        if amp:
            d = o.modifiers.new('lumps', 'DISPLACE'); d.texture = K.lump; d.strength = amp; d.mid_level = .5
            d.texture_coords = 'OBJECT'; d.texture_coords_object = K.boil
    elif fur:
        g = o.vertex_groups.new(name='fur')
        for v in me.vertices:
            w = 1.
            for c, rad in bare: w = min(w, ss(rad * .6, rad * 1.5, (v.co - Vector(c)).length))
            g.add([v.index], .12 + .88 * w, 'REPLACE')
        ps = o.modifiers.new('fuzz', 'PARTICLE_SYSTEM').particle_system; s = ps.settings
        area = (r[0] * r[1] + r[1] * r[2] + r[0] * r[2]) / 3
        s.type = 'HAIR'; s.count = int(5200 * area) + 250; s.hair_length = fur
        s.child_type = 'INTERPOLATED'; s.rendered_child_count = 34; s.child_length_threshold = .3
        s.roughness_1 = .012; s.roughness_1_size = .15; s.roughness_endpoint = .012; s.clump_factor = .2
        s.root_radius = 1; s.tip_radius = .2; s.radius_scale = .0042; s.render_step = 3; s.display_step = 2
        s.material_slot = mat.name; ps.vertex_group_length = 'fur'
    return o

def tube(pts, rad, mat, parent):
    cu = bpy.data.curves.new('tube', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = rad; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts): q.co = (*p, 1)
    o = bpy.data.objects.new('tube', cu); K.S.collection.objects.link(o); cu.materials.append(mat); o.parent = parent; return o

# ---------- light, camera, render
def area(loc, tgt, size, e, col=(1, 1, 1), spread=math.pi):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = e; l.size = size; l.color = col; l.spread = spread
    o = bpy.data.objects.new('a', l); K.S.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler()

def studio(key=430, fill=130, rim=130, world=.42):
    wd = bpy.data.worlds.new('w'); K.S.world = wd; wd.use_nodes = True
    b = wd.node_tree.nodes['Background'].inputs; b[0].default_value = (.95, .93, 1, 1); b[1].default_value = world
    area((-4, -5, 6.5), (0, 0, 1.3), 2.6, key, (1, .95, .87)); area((4.5, -4, 3), (0, 0, 1.5), 4, fill, (.88, .93, 1))
    if rim: area((2.9, 1.6, 4.9), (0, 0, 2), 1.2, rim, (1, .93, .85), math.radians(70))

def camera(fstop=.9):
    cd = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', cd); K.S.collection.objects.link(o); K.S.camera = o
    cd.sensor_fit = 'HORIZONTAL'; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    def aim(loc, tgt, lens, focus=None):
        o.location = loc; d = Vector(tgt) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        cd.lens = lens; cd.dof.focus_distance = focus or d.length - .9
    return aim

def render(pose, frames, out, size=(720, 1280), samples=14, engine='CYCLES'):
    """pose(i) sets the whole scene from the index alone. Finished frames are kept, so a stopped run resumes."""
    S = K.S; S.render.engine = 'CYCLES'; P = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try: P.compute_device_type = kind
        except TypeError: continue
        P.get_devices()
        for d in P.devices: d.use = d.type == kind
        if any(d.use for d in P.devices): S.cycles.device = 'GPU'; break
    c = S.cycles; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .03
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
    c.max_bounces = 5 if K.clay else 10; c.diffuse_bounces = 4 if K.clay else 9     # few bounces turn white fur grey
    S.cycles_curves.shape = 'RIBBONS'
    if engine == 'BLENDER_EEVEE':                # quicker drafts; softer shadows and no real fur
        S.render.engine = engine; S.eevee.taa_render_samples = samples * 2; S.eevee.use_raytracing = True
    S.render.resolution_x, S.render.resolution_y = size; S.render.image_settings.file_format = 'PNG'
    S.view_settings.view_transform = 'Standard'; S.view_settings.look = 'None'
    os.makedirs(out, exist_ok=True)
    for i in frames:
        fn = f'{out}/p{i:04d}.png'
        if os.path.exists(fn): continue
        t0 = time.time(); rnd = random.Random(i)
        K.boil.location = tuple(rnd.uniform(-.035, .035) for _ in range(3))        # clay surface shifts a little every pose
        pose(i); bpy.context.view_layer.update()
        S.render.filepath = fn + '.tmp.png'; bpy.ops.render.render(write_still=True); os.rename(fn + '.tmp.png', fn)
        print('POSE', i, round(time.time() - t0, 1), flush=True)
