"""GLB를 Unity용 FBX로 바꾼다(텍스처 포함). 사용: run.py glb_to_fbx.py <입력.glb> <출력.fbx>"""
import sys
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[1])
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
# 내장 텍스처 이름에 확장자를 붙인다(없으면 Unity가 텍스처로 못 읽는다)
for im in bpy.data.images:
    if im.packed_file and not im.name.lower().endswith((".png", ".jpg", ".jpeg")):
        ext = ".jpg" if im.file_format == "JPEG" else ".png"
        im.name = im.name + ext
        im.filepath = "//" + im.name
# 동작을 모두 굽는다(glTF 동작마다 테이크 하나)
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if arm is not None and bpy.data.actions:
    if arm.animation_data is None: arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = bpy.data.actions[0]
bpy.ops.export_scene.fbx(filepath=sys.argv[2], add_leaf_bones=False, path_mode="COPY", embed_textures=True,
                         axis_forward="-Z", axis_up="Y", bake_anim=bool(bpy.data.actions),
                         bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
print("FBX", sys.argv[2], "actions", [a.name for a in bpy.data.actions], "images", [i.name for i in bpy.data.images])
