"""바위의 먼 거리용 모델. 사용: blender -b --python rock_lod.py -- rocks.blend 출력.fbx  (면을 1/5로 줄인다. 텍스처는 그대로 쓴다)"""
import bpy, sys
src, out = sys.argv[sys.argv.index("--") + 1:][:2]; bpy.ops.wm.open_mainfile(filepath=src); keep = []
for o in list(bpy.data.objects):
    if o.type != "MESH" or not o.name.startswith(("Rock_Mid", "Rock_Large")): continue
    n = len(o.data.polygons); m = o.modifiers.new("d", "DECIMATE"); m.ratio = .2; bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); keep.append(o); print("G", o.name, n, "→", len(o.data.polygons), o.dimensions[:])
bpy.ops.object.select_all(action="DESELECT")
for o in keep: o.select_set(True)
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
