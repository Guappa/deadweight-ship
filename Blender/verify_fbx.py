import sys

import bpy

for path in sys.argv[sys.argv.index("--") + 1:]:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    bpy.ops.import_scene.fbx(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    takes = sorted(f"{a.name} [{int(a.frame_range[0])}-{int(a.frame_range[1])}]" for a in bpy.data.actions)
    size = meshes[0].dimensions if meshes else None
    print(f"VERIFY {path.split(chr(92))[-1]}: meshes={len(meshes)} bones={len(rigs[0].data.bones) if rigs else 0} "
          f"uv={[uv.name for uv in meshes[0].data.uv_layers] if meshes else []} size={tuple(round(v, 2) for v in size)} takes={takes}")
