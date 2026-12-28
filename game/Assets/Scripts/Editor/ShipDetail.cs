using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.EditorTools
{
    /// <summary>
    /// 조립된 Ship 프리팹의 실내(Interior)에 실제 크기의 세부(전선, 배관, 등, 조작반)를 자식으로 붙인다.
    /// tools/world/ship_detail.py export가 만든 ship_detail.fbx·json을 따른다. ShipAssembler.BuildPrefab 뒤에 부른다.
    /// 옛 물체의 이름, 충돌체, 단추는 건드리지 않는다. 바꿔 끼우는 것(helm)은 그리는 부분만 끈다.
    /// </summary>
    public static class ShipDetail
    {
        private const string Root = "Detail";
        private static string Json => $"{ShipAssembler.Dir}/Source~/ship_detail.json";

        [Serializable] private class Model { public Room[] rooms; public MeshInfo[] meshes; }
        [Serializable] private class Room { public string name, parent; public string[] hide; public Node[] nodes, pieces; public Lamp[] lights; }
        [Serializable] private class Node { public string name, mesh, group, when; public Vector3 pos, scale; public Quaternion rot; }
        [Serializable] private class MeshInfo { public string name; public string[] mats; public int tris; }
        [Serializable] private class Lamp { public string group; public Vector3 pos; public Color color; public float range, intensity; }

        /// <summary>
        /// 비워 둘 격납고 옆벽 칸. 새 문이 들어갈 자리를 적는다(예: "E3", "E4", "E4U").
        /// W·E = 서·동, 1(뒤)~7(앞) = 3m 칸(가운데 y -9, -6, … +9), U = 위 통로. 옆 칸에서 잘린 전선 받침과 관은 마감 상자로 벽에 넣는다.
        /// </summary>
        public static string[] Open = Array.Empty<string>();
        private static bool Shown(string group, string when) => !Open.Contains(group ?? "") && (string.IsNullOrEmpty(when) || Open.Contains(when));

        /// <summary>프리팹을 열어 세부를 새로 붙이고 저장한다. 여러 번 불러도 결과가 같다.</summary>
        [MenuItem("RPG/World/Ship Detail")]
        public static void Apply()
        {
            string path = $"{ShipAssembler.Dir}/Ship.prefab"; GameObject ship = PrefabUtility.LoadPrefabContents(path);
            try { Attach(ship.transform); LockSetup.Trim(ship.transform); OpenSetup.Settle(ship); PrefabUtility.SaveAsPrefabAsset(ship, path); }
            finally { PrefabUtility.UnloadPrefabContents(ship); }
        }

        /// <summary>배 하나에 붙인다.</summary>
        public static void Attach(Transform ship)
        {
            var model = JsonUtility.FromJson<Model>(File.ReadAllText(Json)); var meshes = Meshes(); var slots = model.meshes.ToDictionary(m => m.name, m => m.mats.Select(Mat).ToArray());
            Transform inside = ship.Find("Interior"); if (inside == null) throw new InvalidOperationException("Ship 프리팹에 Interior가 없다");
            foreach (Transform old in ship.GetComponentsInChildren<Transform>(true).Where(t => t.name == Root).ToArray()) UnityEngine.Object.DestroyImmediate(old.gameObject);
            var roots = new Dictionary<string, Transform>(); int count = 0;
            foreach (Room room in model.rooms)
            {
                foreach (string h in room.hide) // 번호는 조립할 때마다 달라질 수 있어 앞 이름으로 찾는다
                {
                    var hit = inside.Cast<Transform>().Where(t => t.name == h || t.name.StartsWith(h + ".")).ToArray(); if (hit.Length == 0) throw new InvalidOperationException($"바꿔 끼울 조각이 없다: {h}");
                    foreach (Transform t in hit) if (t.TryGetComponent(out MeshRenderer r)) r.enabled = false;
                }
                if (!roots.TryGetValue(room.parent, out Transform root)) // 거주 모듈은 배에서 떨어지므로 제 부모에 단다
                {
                    Transform owner = room.parent == "Interior" ? inside : ship.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == room.parent); if (owner == null) throw new InvalidOperationException($"세부를 달 부모가 없다: {room.parent}");
                    roots[room.parent] = root = Child(Root, owner);
                }
                Transform at = Child(room.name, root);
                var bays = new Dictionary<string, Transform>(); // 떼어 낼 수 있는 묶음은 Bay.이름 아래에 모은다
                Transform Under(string group) { if (string.IsNullOrEmpty(group)) return at; if (!bays.TryGetValue(group, out Transform b)) bays[group] = b = Child("Bay." + group, at); return b; }
                Renderer[] Make(Node[] list) => list.Where(n => Shown(n.group, n.when)).Select(n => (Renderer)Draw(n, Under(n.group), meshes, slots)).ToArray();
                Renderer[] small = Make(room.pieces), big = Make(room.nodes); count += big.Length + small.Length;
                foreach (var g in big.GroupBy(r => r.transform.parent).ToArray()) Cull(Child("Runs", g.Key), g.ToArray(), .06f);
                foreach (Renderer r in small.Concat(big)) r.forceMeshLod = 0; foreach (Renderer r in small) Cull(r.transform, new[] { r }, .012f); // 화면 높이의 1.2%보다 작으면 끈다
                foreach (Lamp l in room.lights.Where(l => Shown(l.group, null))) { var g = Child("Fill", Under(l.group)).gameObject.AddComponent<Light>(); g.transform.localPosition = l.pos; g.type = LightType.Point; g.color = l.color; g.range = l.range; g.intensity = l.intensity; g.shadows = LightShadows.None; }
            }
            Debug.Log($"[Region] 함선 세부: 방 {model.rooms.Length}, 물체 {count}");
        }

        private static Transform Child(string name, Transform parent) { Transform t = new GameObject(name).transform; t.SetParent(parent, false); return t; }

        private static MeshRenderer Draw(Node n, Transform parent, Dictionary<string, Mesh> meshes, Dictionary<string, Material[]> slots)
        {
            Transform t = Child(n.name, parent); t.localPosition = n.pos; t.localRotation = n.rot; t.localScale = n.scale;
            Mesh mesh = meshes[n.mesh]; Material[] mats = slots[n.mesh]; if (mesh.subMeshCount != mats.Length) throw new InvalidOperationException($"재질 수가 다르다: {n.mesh} {mesh.subMeshCount} / {mats.Length}");
            t.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh; var r = t.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterials = mats; r.shadowCastingMode = ShadowCastingMode.Off; return r; // 실내는 외피가 해를 가린다
        }

        /// <summary>가까울 때의 단순화는 메시 LOD가 맡고, 여기서는 멀면 끈다.</summary>
        private static void Cull(Transform t, Renderer[] all, float height) { var g = t.gameObject.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(height, all) }); g.RecalculateBounds(); }

        private static Material Mat(string name)
        {
            Material m = ShipAssembler.Mat(name); if (name != "kit_detail") return m;
            string path = $"{ShipAssembler.Dir}/kit_detail_emission.png"; if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) throw new FileNotFoundException(path);
            if (ti.maxTextureSize != 4096 || ti.textureCompression != TextureImporterCompression.CompressedHQ) { ti.maxTextureSize = 4096; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.anisoLevel = 8; ti.SaveAndReimport(); }
            m.SetTexture("_EmissionMap", AssetDatabase.LoadAssetAtPath<Texture2D>(path)); m.SetColor("_EmissionColor", Color.white * 3f); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); EditorUtility.SetDirty(m); return m;
        }

        private static Dictionary<string, Mesh> Meshes()
        {
            string path = $"{ShipAssembler.Dir}/ship_detail.fbx"; if (!(AssetImporter.GetAtPath(path) is ModelImporter mi)) throw new FileNotFoundException(path);
            if (mi.materialImportMode != ModelImporterMaterialImportMode.None || mi.generateMeshLods)
            { mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.generateMeshLods = false; mi.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<MeshFilter>(true).ToDictionary(f => f.name.Substring(2), f => f.sharedMesh);
        }
    }
}
