using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 거점·보급품·도구·탄약·잔해·바위·광석 모델을 놓을 수 있는 프리팹으로 만들고, 전부 늘어놓은 진열 장면을 짓는다.
    /// 여러 물건이 한 FBX에 든 세트는 물건마다 프리팹 하나로 나눈다(원점 = 땅에 닿는 가운데). 결과: 세트 폴더/prefabs/이름.prefab
    /// 명령줄: -executeMethod RPG.EditorTools.GearCatalog.BuildFromCommandLine (사진 폴더: 환경 변수 RPG_SHOTS)
    /// </summary>
    public static class GearCatalog
    {
        private const string ScenePath = "Assets/Scenes/GearCatalog.unity";
        private static readonly string[] Sets = { "field/wreckage", "field/rocks", "field/ores", "base/outpost_kit", "supply/supplies", "arms/ammo" };
        private static readonly string[] Groups = { "base", "supply", "field" };

        /// <summary>세트 안의 물건 하나. 아직 없으면 그 세트를 만든다. 예: Piece("field/wreckage", "Wreck_Pod")</summary>
        public static GameObject Piece(string set, string name)
        {
            string path = $"{WeaponAssembler.Gear}/{set}/prefabs/{name}.prefab"; var p = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (p != null) return p;
            BuildSet(set); return AssetDatabase.LoadAssetAtPath<GameObject>(path) ?? throw new FileNotFoundException("물건이 없다: " + path);
        }

        [MenuItem("RPG/물건 프리팹 만들기")]
        public static List<GameObject> Build()
        {
            var all = new List<GameObject>(); AssetDatabase.Refresh();
            var singles = Groups.SelectMany(g => Directory.GetDirectories($"{WeaponAssembler.Gear}/{g}").Select(d => $"{g}/{Path.GetFileName(d)}")).Where(d => !Sets.Contains(d));
            foreach (string set in Sets.Concat(singles))
                try { all.AddRange(BuildSet(set)); } catch (Exception e) { Debug.LogError($"[Gear] {set} 실패: {e.Message}\n{e.StackTrace}"); }
            AssetDatabase.SaveAssets(); Debug.Log($"[Gear] 프리팹 {all.Count}개"); return all;
        }

        private static List<GameObject> BuildSet(string set)
        {
            string dir = $"{WeaponAssembler.Gear}/{set}", id = Path.GetFileName(set), outDir = $"{dir}/prefabs"; Directory.CreateDirectory(outDir); GameObject inst = WeaponAssembler.Spawn($"{dir}/{id}.fbx"); var made = new List<GameObject>();
            try
            {
                WeaponAssembler.Paint(inst, dir, id);
                bool split = Sets.Contains(set); var tops = split ? inst.transform.Cast<Transform>().Where(t => t.GetComponentInChildren<MeshFilter>() != null).ToList() : new List<Transform> { inst.transform };
                foreach (Transform t in tops)
                {
                    var root = new GameObject(split ? t.name : id);
                    try
                    {
                        Quaternion turn = t.rotation; t.SetPositionAndRotation(Vector3.zero, turn); t.SetParent(root.transform, true);
                        Bounds b = WeaponAssembler.BoundsOf(root.transform, null); Collide(root, b); Fade(root, b); GameObjectUtility.SetStaticEditorFlags(root, 0);
                        made.Add(PrefabUtility.SaveAsPrefabAsset(root, $"{outDir}/{root.name}.prefab"));
                        Debug.Log($"[Gear] {set}/{root.name}: 크기 {b.size:F2}m, 바닥 {b.min.y:F2}m");
                    }
                    finally { Object.DestroyImmediate(root); }
                }
            }
            finally { if (inst != null) Object.DestroyImmediate(inst); }
            return made;
        }

        /// <summary>손에 드는 물건은 상자 하나, 큰 것은 모양 그대로 부딪힌다. 움직이는 부품에도 따로 붙어 함께 돈다.</summary>
        private static void Collide(GameObject root, Bounds b)
        {
            if (b.size.magnitude < .9f) { var c = root.AddComponent<BoxCollider>(); c.center = b.center; c.size = b.size; return; }
            foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>()) f.gameObject.AddComponent<MeshCollider>().sharedMesh = f.sharedMesh;
        }

        /// <summary>화면에서 아주 작아지면 그리지 않는다.</summary>
        private static void Fade(GameObject root, Bounds b)
        {
            var g = root.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(b.size.magnitude > 3f ? .006f : .012f, root.GetComponentsInChildren<Renderer>()) }); g.RecalculateBounds();
        }

        // ---------- 진열 장면 ----------
        public static void Scene(List<GameObject> items)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Ground"; floor.transform.localScale = new Vector3(60, 1, 60); floor.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Ground", new Color32(104, 96, 84, 255), .1f); var groups = items.GroupBy(p => AssetDatabase.GetAssetPath(p).Split('/')[4]).ToList(); float z = 0; var shots = new List<(string name, Bounds b)>();
            foreach (var group in groups)
            {
                float x = 0, deep = 0; Bounds row = default; bool first = true; int part = 0; float limit = group.Key == "supply" || group.Key == "arms" ? 5f : 42f;
                void Close() { if (!first) shots.Add(($"gear_{group.Key}_{part++}", row)); z += deep + (limit < 10 ? .5f : 3f); x = deep = 0; first = true; }
                foreach (GameObject p in group.OrderByDescending(p => WeaponAssembler.BoundsOf(p.transform, null).size.y))
                {
                    Bounds b = WeaponAssembler.BoundsOf(p.transform, null); if (x > 0 && x + b.size.x > limit) Close();
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(p); bool lift = b.min.y < -.02f && AssetDatabase.GetAssetPath(p).Contains("/field/") == false; go.transform.position = new Vector3(x - b.min.x, lift ? -b.min.y : 0, z - b.min.z);
                    b = WeaponAssembler.BoundsOf(go.transform, null); if (first) { row = b; first = false; } else row.Encapsulate(b); x += b.size.x + (limit < 10 ? .12f : 1.2f); deep = Mathf.Max(deep, b.size.z);
                }
                Close(); z += 8f;
            }
            EditorSceneManager.SaveScene(scene, ScenePath); string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) return;
            var cam = new GameObject("ShotCam").AddComponent<Camera>(); cam.nearClipPlane = .03f; cam.fieldOfView = 32f; var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; const int W = 1920, H = 640;
            var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var image = new Texture2D(W, H, TextureFormat.RGB24, false); DynamicGI.UpdateEnvironment();
            foreach (var (name, b) in shots)
            {
                float far = Mathf.Max(b.size.x / 3f, b.size.y) / 2f / Mathf.Tan(16f * Mathf.Deg2Rad) * 1.12f + b.extents.z; cam.transform.position = b.center + new Vector3(0, .35f, -1f).normalized * far; cam.transform.LookAt(b.center); cam.targetTexture = hdr; for (int i = 0; i < 2; i++) cam.Render();
                Graphics.Blit(hdr, rt); RenderTexture.active = rt; image.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{name}.png", image.EncodeToPNG());
            }
            Debug.Log($"[Gear] 사진 {shots.Count}장"); EditorSceneManager.OpenScene(ScenePath);
        }

        /// <summary>몇 묶음만 다시 만들고(물건, 기계 프리팹) 손 자리를 다시 굽는다. 환경 변수 GEAR_SETS = supply/tool_miner,supply/tool_flashlight. 진열 장면은 건드리지 않는다.</summary>
        public static void RebuildFromCommandLine()
        {
            try { AssetDatabase.Refresh(); foreach (string set in (Environment.GetEnvironmentVariable("GEAR_SETS") ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)) { if (Groups.Contains(set.Split('/')[0])) BuildSet(set); MachineCatalog.BuildSet($"{WeaponAssembler.Gear}/{set}"); } AssetDatabase.SaveAssets(); HandGripBaker.Bake(); AssetDatabase.SaveAssets(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        public static void BuildFromCommandLine()
        {
            try { Scene(Build()); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }
    }
}
