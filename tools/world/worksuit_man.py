"""강화복 안의 사람 얼굴: 실제 사람 비율(MakeHuman CC0)에 crew_look의 피부·눈. worksuit_render.py가 부른다. 앞 +X, 눈높이 = 원점. 결과는 {폴더}/face.blend."""
import bpy, math, os, sys
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T_ = {"caucasian-male-young": .7, "asian-male-young": .3, "universal-male-young-maxmuscle-averageweight": .5, "universal-male-young-averagemuscle-averageweight": .5, "male-young-maxmuscle-averageweight-idealproportions": .5, "male-young-averagemuscle-averageweight-idealproportions": .5}
H = 1.82
def face(out, log=print):
    """헬멧 안의 얼굴(crew_look의 피부·눈)."""
    import sculpt_loop as sl, crew_look as L; bpy.ops.wm.read_factory_settings(use_empty=True); S = sl.Sculpt(out); L.base(S, T_, H, "caucasian"); S.load()
    S.scale((0, 0, -9), (9, 9, 4.2), (1.04, 1.02, 1)); S.grab((5.4, -.5, -8.2), (2.8, 3.6, 2.4), (.35, .1, -.25)); S.grab((8, -5, -2), (1.6, 4, 4.5), (-.5, -.25, 0)); S.store(); L.skin(S, (206, 158, 132), (168, 100, 90), stubble=.5, gloss=.44); L.eyes(S, (74, 56, 42), (24, 18, 16)); L.lashes(S, up=.5, low=.2, n=(70, 36), line=.02); L.brows(S, [(1.2, 1.65), (2.6, 1.85), (4.0, 1.95), (5.1, 1.5)], w=(.6, .66, .45, .12), n=520, ln=.72, color=(40, 30, 24))
    import bmesh; b = S.body; bm = bmesh.new(); bm.from_mesh(b.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 1.50 or abs(v.co.x) > .115 or v.co.y > .10], context="VERTS"); bm.to_mesh(b.data); bm.free()
    M = Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, 0, -float(S.o[2])))
    for o in list(bpy.data.objects):
        if o.type == "MESH": o.name = "F_" + o.name; o.matrix_world = M @ o.matrix_world
        else: bpy.data.objects.remove(o)
    bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=f"{out}/face.blend"); log("얼굴 끝")
