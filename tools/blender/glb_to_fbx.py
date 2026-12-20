"""GLB를 Unity용 FBX로 바꾼다(텍스처 포함). 사용: run.py glb_to_fbx.py <입력.glb> <출력.fbx>"""
import sys
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[1])
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
bpy.ops.export_scene.fbx(filepath=sys.argv[2], add_leaf_bones=False, path_mode="COPY", embed_textures=True,
                         axis_forward="-Z", axis_up="Y", bake_anim=False)
print("FBX", sys.argv[2])
