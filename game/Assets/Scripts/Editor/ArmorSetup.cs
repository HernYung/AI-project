using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Coop;
using RPG.FirstPerson;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 주인공의 강화복과 격납고의 정비대(SYS-0014). 모형은 C:\코딩\게임개발\_작업중\강화복, 정비대는 tools/world/armor_dock_build.py, 옮기기는 armor_to_unity.py.
    /// 배를 조립할 때 Attach, 주인공 시점을 만들 때 Fill(ViewBank), 함께 하기를 만들 때 Fill(CoopBank)이 불린다.
    /// </summary>
    public static class ArmorSetup
    {
        private const string Dir = "Assets/World/Characters/power_suit", Kit = "Assets/World/Props/armor_dock", ArmsFp = "Assets/World/Props/gear/hands/arms_fp/arms_fp.fbx";
        /// <summary>정비대 자리(Blender 축, 뒷벽 바닥 가운데). 오른쪽 짐 벽, 옆문 맞은편이라 곧장 걸어 나간다.</summary>
        private const float DockX = 5.24f, DockY = -2.35f, FL = ShipAssembler.LowerFloor;
        private static readonly string[] Moves = { "Idle", "Walk", "WalkBack", "StrafeL", "StrafeR", "Run", "Sprint", "TurnL", "TurnR", "CrouchIdle", "CrouchWalk", "JumpStart", "JumpAir", "JumpLand" };
        private static readonly (string name, string from)[] Mate = { ("Idle", "Idle"), ("Walk", "Walk"), ("WalkBack", "WalkBack"), ("StrafeL", "StrafeL"), ("StrafeR", "StrafeR"), ("Run", "Run"), ("Sprint", "Sprint"), ("CrouchIdle", "CrouchIdle"), ("CrouchWalk", "CrouchWalk"), ("JumpAir", "JumpAir"), ("RifleIdle", "RifleIdle"), ("RifleAim", "RifleAim"), ("RifleWalk", "RifleWalk"), ("RifleRun", "RifleRun"), ("RifleReload", "RifleReload"), ("DeathBack", "CrouchIdle") };
        [Serializable] private class Sheet { public Info[] meshes; } [Serializable] private class Info { public string name; public string[] mats; }

        // ---------- 재질 ----------
        private static Texture2D Tex(string path, int size)
        {
            var ti = (TextureImporter)AssetImporter.GetAtPath(path); if (ti == null) throw new FileNotFoundException("강화복 텍스처가 없다: " + path); bool normal = path.Contains("_normal"), mask = path.Contains("_mask"); var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.maxTextureSize != size || ti.sRGBTexture != !(normal || mask) || ti.textureCompression != TextureImporterCompression.CompressedHQ) { ti.textureType = type; ti.maxTextureSize = size; ti.sRGBTexture = !(normal || mask); ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        private static Material Made(string dir, string set, int size, bool emit)
        {
            string path = $"{dir}/M_{set}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            m.SetTexture("_BaseMap", Tex($"{dir}/{set}_color.jpg", size)); m.SetTexture("_BumpMap", Tex($"{dir}/{set}_normal.jpg", size)); m.EnableKeyword("_NORMALMAP"); Texture2D mask = Tex($"{dir}/{set}_mask.png", size / 2); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f); m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP");
            if (emit) Shine(m, Tex($"{dir}/{set}_emit.png", size / 2), 3f); EditorUtility.SetDirty(m); return m;
        }
        private static void Shine(Material m, Texture2D t, float power) { m.EnableKeyword("_EMISSION"); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; m.SetTexture("_EmissionMap", t); m.SetColor("_EmissionColor", Color.white * power); }
        private static Material Mat(string slot)
        {
            string n = slot.Split('.', ' ')[0]; if (n != "Suit_Screen") return Made(Dir, n, n.EndsWith("L1") ? 2048 : n.EndsWith("L2") ? 1024 : 4096, true);
            string path = $"{Dir}/M_Suit_Screen.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); } Texture2D t = Tex($"{Dir}/Suit_Screen.png", 1024); m.SetColor("_BaseColor", Color.black); m.SetFloat("_Smoothness", .85f); Shine(m, t, 1.6f); EditorUtility.SetDirty(m); return m;
        }

        // ---------- 몸 ----------
        private static GameObject Open(string fbx, out Dictionary<string, Transform> bones)
        {
            GameObject inst = Object.Instantiate(ViewSetup.Rig(fbx)); inst.name = "Model"; inst.transform.SetPositionAndRotation(Vector3.zero, inst.transform.rotation); bones = ViewSetup.Bones(inst); foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(m => Mat(m.name)).ToArray();
            Vector3 toe = bones["Toe_L"].position - bones["Foot_L"].position; toe.y = 0f; inst.transform.rotation = Quaternion.Euler(0f, -Mathf.Round(Mathf.Atan2(toe.x, toe.z) * Mathf.Rad2Deg / 90f) * 90f, 0f) * inst.transform.rotation;
            var a = inst.TryGetComponent(out Animator had) ? had : inst.AddComponent<Animator>(); a.avatar = null; a.runtimeAnimatorController = null; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate; return inst;
        }
        private static AnimationClip Clip(string name) { ViewSetup.Rig($"{Dir}/Suit_Anim.fbx"); return AssetDatabase.LoadAllAssetsAtPath($"{Dir}/Suit_Anim.fbx").OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview") && c.name.Split('|').Last() == name) ?? throw new InvalidOperationException("강화복 동작이 없다: " + name); }

        /// <summary>모든 뼈의 자리까지 그대로 옮긴다: 피스톤은 자리로 움직인다. 크기는 뺀다.</summary>
        private static AnimationClip Move(GameObject inst, Dictionary<string, Transform> bones, string name)
        {
            AnimationClip from = Clip(name); string path = $"{Dir}/moves/Suit_{name}.anim"; Directory.CreateDirectory($"{Dir}/moves"); var to = new AnimationClip { name = "Suit_" + name, frameRate = from.frameRate }; int n = 0;
            foreach (EditorCurveBinding b in AnimationUtility.GetCurveBindings(from))
            {
                if (b.type != typeof(Transform) || b.propertyName.StartsWith("m_LocalScale") || !bones.TryGetValue(b.path.Substring(b.path.LastIndexOf('/') + 1), out Transform bone)) continue;
                AnimationUtility.SetEditorCurve(to, new EditorCurveBinding { path = AnimationUtility.CalculateTransformPath(bone, inst.transform), type = typeof(Transform), propertyName = b.propertyName }, AnimationUtility.GetEditorCurve(from, b)); n++;
            }
            if (n < 100) throw new InvalidOperationException($"강화복 {name}: 맞는 뼈가 모자라다({n})"); to.EnsureQuaternionContinuity(); var had = AssetDatabase.LoadAssetAtPath<AnimationClip>(path); if (had == null) { AssetDatabase.CreateAsset(to, path); return to; } EditorUtility.CopySerialized(to, had); Object.DestroyImmediate(to); EditorUtility.SetDirty(had); return had;
        }
        private static float Pace(string name) { var clips = (Dictionary<string, object>)ViewSetup.Read($"{Dir}/Suit.json")["clips"]; var c = (Dictionary<string, object>)clips[name]; string key = name.StartsWith("Turn") ? "turn" : "speed"; return c.TryGetValue(key, out object v) ? Mathf.Abs(Convert.ToSingle(v)) : 0f; }

        private static GameObject Save(GameObject root, string name) => PrefabUtility.SaveAsPrefabAsset(root, $"{Dir}/{name}.prefab");
        private static Renderer One(GameObject g, string name) => g.GetComponentsInChildren<Renderer>(true).First(r => r.name.StartsWith(name));

        /// <summary>밖에서 보는 몸. 세 단계로 가까이와 멀리를 나눈다. pose가 있으면 그 자세로 굳혀 세운다.</summary>
        private static GameObject Whole(string name, AnimationClip pose)
        {
            GameObject inst = Open($"{Dir}/Suit.fbx", out _); var root = new GameObject(name);
            try
            {
                inst.transform.SetParent(root.transform, true); var near = new[] { One(inst, "Suit_Body_LOD0"), One(inst, "Suit_Arms_LOD0"), One(inst, "Suit_Screen") }; Renderer mid = One(inst, "Suit_LOD1"), far = One(inst, "Suit_LOD2"); foreach (var r in inst.GetComponentsInChildren<SkinnedMeshRenderer>(true)) r.updateWhenOffscreen = false;
                var g = root.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(.30f, near), new LOD(.10f, new[] { mid }), new LOD(.012f, new[] { far }) }); g.RecalculateBounds(); if (pose != null) { pose.SampleAnimation(inst, 0f); Object.DestroyImmediate(inst.GetComponent<Animator>()); } return Save(root, name);
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        /// <summary>1인칭 몸: 투구와 팔은 그림자만. 투구 살은 목에 붙인 아주 작은 뼈로 모아 눈앞에서 없앤다.</summary>
        private static GameObject Own()
        {
            GameObject inst = Open($"{Dir}/Suit.fbx", out var bones); var root = new GameObject("Own_power_suit");
            try
            {
                inst.transform.SetParent(root.transform, true); foreach (string n in new[] { "Suit_Arms_LOD0", "Suit_Screen", "Suit_LOD2" }) Object.DestroyImmediate(One(inst, n).gameObject); var body = (SkinnedMeshRenderer)One(inst, "Suit_Body_LOD0"); var shadow = (SkinnedMeshRenderer)One(inst, "Suit_LOD1");
                Transform gone = new GameObject("HeadGone").transform; gone.SetParent(bones["Neck"], false); gone.localScale = Vector3.one * .001f; body.bones = body.bones.Select(b => b == bones["Head"] || b == bones["Visor"] || b == bones["Neck"] ? gone : b).ToArray();
                body.shadowCastingMode = ShadowCastingMode.Off; shadow.shadowCastingMode = ShadowCastingMode.ShadowsOnly; body.updateWhenOffscreen = shadow.updateWhenOffscreen = true; return Save(root, root.name);
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        public static void Fill(ViewBank bank)
        {
            GameObject inst = Open($"{Dir}/Suit.fbx", out var bones); try { bank.armorMotions = Moves.Select(n => new ViewBank.Motion { name = n, clip = Move(inst, bones, n), speed = Pace(n) }).ToArray(); } finally { Object.DestroyImmediate(inst); }
            bank.armorBody = Own(); string fbx = $"{Dir}/Suit_Arms_fp.fbx"; CrewBare.Same(ViewSetup.Rig(fbx), AssetDatabase.LoadAssetAtPath<GameObject>(ArmsFp)); GameObject g = Object.Instantiate(ViewSetup.Rig(fbx));
            try { foreach (var r in g.GetComponentsInChildren<SkinnedMeshRenderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(m => Mat(m.name)).ToArray(); if (g.TryGetComponent(out Animator a)) Object.DestroyImmediate(a); bank.armorArms = Save(g, "Arms_power_suit"); } finally { Object.DestroyImmediate(g); }
            bank.armorTerminalAt = bank.terminalAt; bank.armorTerminalSize = 1.12f; Debug.Log($"[Armor] 1인칭: 동작 {bank.armorMotions.Length}, 걷기 {Pace("Walk")} m/s");
        }

        public static void Fill(CoopBank bank)
        {
            GameObject inst = Open($"{Dir}/Suit.fbx", out var bones);
            try
            {
                bank.armorMotions = Mate.Select(m => new CoopBank.Motion { name = m.name, clip = Move(inst, bones, m.from), speed = Pace(m.from) }).ToArray(); Array.Find(bank.armorMotions, m => m.name == "RifleAim").clip.SampleAnimation(inst, 0f); Transform hand = bones["Hand_R"], gun = bones["Weapon"];
                Vector3 ahead = inst.transform.InverseTransformDirection(Vector3.forward), up = inst.transform.InverseTransformDirection(Vector3.up); Vector3 best = gun.forward; foreach (Vector3 v in new[] { gun.forward, gun.up, gun.right, -gun.forward, -gun.up, -gun.right }) if (v.z > best.z) best = v; Vector3 high = gun.up; foreach (Vector3 v in new[] { gun.forward, gun.up, gun.right, -gun.forward, -gun.up, -gun.right }) if (v.y > high.y) high = v;
                bank.armorGunAt = Vector3.Scale(hand.InverseTransformPoint(gun.position), hand.lossyScale); bank.armorGunAhead = hand.InverseTransformDirection(best); bank.armorGunUp = hand.InverseTransformDirection(high); Debug.Log($"[Armor] 총 자리 {bank.armorGunAt}, 총 앞 {best}, 위 {high}");
            }
            finally { Object.DestroyImmediate(inst); }
            bank.armor = Whole("Armor_power_suit", null);
        }

        // ---------- 정비대 ----------
        public static void Attach(Transform kit, Transform inside)
        {
            // 자리를 비운다: 받침대 하나는 빼고, 상자는 탱크 쪽으로 민다. 충전기와 권양기는 벽에 붙여 강화복이 차 뒤로 지나가게 한다
            int moved = 0; void Shift(string name, float x, float y, float dx, float dy) { foreach (Transform t in inside.Cast<Transform>().Where(t => t.name.StartsWith(name + ".")).ToArray()) { Vector3 d = t.localPosition - ShipAssembler.Local(x, y, FL); if (new Vector2(d.x, d.z).magnitude < .3f && d.y > -.2f && d.y < 1.6f) { if (dx == 0f && dy == 0f) Object.DestroyImmediate(t.gameObject); else t.localPosition += ShipAssembler.Local(dx, dy, 0f); moved++; } } }
            Shift("pallet", 4.55f, -2.9f, 0f, 0f); Shift("crate", 4.78f, -1.35f, 0f, .98f); Shift("charger", 2.2f, 9.7f, 0f, .22f); Shift("winch", -1.75f, 9.75f, 0f, .22f); Debug.Log($"[Armor] 자리를 비우려고 옮긴 것 {moved}");
            string path = $"{Kit}/dock.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(path); if (mi.materialImportMode != ModelImporterMaterialImportMode.None) { mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.SaveAndReimport(); }
            Dictionary<string, Mesh> meshes = AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<MeshFilter>(true).ToDictionary(f => f.name.Substring(2), f => f.sharedMesh); var slots = JsonUtility.FromJson<Sheet>(File.ReadAllText($"{Kit}/dock.json")).meshes.ToDictionary(m => m.name, m => m.mats.Select(n => n == "kit_dock" ? Made(Kit, n, 2048, false) : ShipAssembler.Mat(n)).ToArray());
            Transform root = new GameObject("Armor Dock").transform; root.SetParent(kit, false); root.localPosition = ShipAssembler.Local(DockX, DockY, FL + .03f); root.localRotation = Quaternion.LookRotation(UseSetup.Way(-1f, 0f)); var dock = root.gameObject.AddComponent<ArmorDock>();
            Transform Part(string mesh, float x, float y, float z) { Transform t = new GameObject(mesh).transform; t.SetParent(root, false); t.localPosition = ShipAssembler.Local(x, y, z); t.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[mesh]; var r = t.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterials = slots[mesh]; r.forceMeshLod = 0; if (meshes[mesh].subMeshCount != slots[mesh].Length) throw new InvalidOperationException("재질 수가 다르다: " + mesh); return t; }
            Part("dock", 0f, 0f, 0f); dock.armL = Part("armL", -.90f, -.33f, 1.56f); dock.armR = Part("armR", .90f, -.33f, 1.56f); dock.yoke = Part("yoke", 0f, -.80f, 2.66f); dock.drawer = Part("drawer", .93f, -.62f, .97f); dock.lights = Part("lights", 0f, 0f, 0f).GetComponent<Renderer>();
            BoxCollider Solid(float x0, float x1, float y0, float y1, float z0, float z1) { var c = root.gameObject.AddComponent<BoxCollider>(); c.center = ShipAssembler.Local((x0 + x1) / 2f, (y0 + y1) / 2f, (z0 + z1) / 2f); c.size = new Vector3(x1 - x0, z1 - z0, y1 - y0); return c; }
            Solid(-.98f, .98f, -1.42f, 0f, 0f, .09f); Solid(-.46f, .46f, -.36f, 0f, 0f, 2.7f); Solid(-.98f, .98f, -1.05f, 0f, 2.68f, 2.82f); foreach (int s in new[] { -1, 1 }) Solid(s * .90f - .08f, s * .90f + .08f, -.34f, 0f, 0f, 2.8f); Solid(.76f, 1.10f, -.66f, -.30f, 0f, 1.36f); dock.suitSolid = Solid(-.62f, .62f, -1.18f, -.36f, .09f, 2.25f);
            GameObject shown = Whole("Stand_power_suit", Clip("Idle")); dock.suit = (GameObject)PrefabUtility.InstantiatePrefab(shown, root); dock.suit.name = "Suit"; dock.suit.transform.localPosition = ShipAssembler.Local(0f, -.80f, .105f); dock.suit.transform.localRotation = Quaternion.identity;
            Transform Spot(string n, float y, float z) { Transform t = new GameObject(n).transform; t.SetParent(root, false); t.localPosition = ShipAssembler.Local(0f, y, z); return t; }
            dock.inside = Spot("Inside", -.92f, .14f); dock.outside = Spot("Outside", -2.05f, .02f); dock.outside.localRotation = Quaternion.Euler(0f, 180f, 0f);
            string rock = AssetDatabase.FindAssets("Ore_CrystalChunk t:Prefab").Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(p => Path.GetFileNameWithoutExtension(p) == "Ore_CrystalChunk"); if (rock == null) throw new FileNotFoundException("Ore_CrystalChunk 프리팹이 없다");
            GameObject ore = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(rock), dock.drawer, false); ore.name = "Ore"; foreach (MonoBehaviour m in ore.GetComponentsInChildren<MonoBehaviour>(true)) Object.DestroyImmediate(m); foreach (Rigidbody b in ore.GetComponentsInChildren<Rigidbody>(true)) Object.DestroyImmediate(b); foreach (Collider c in ore.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
            ore.transform.localPosition = ShipAssembler.Local(0f, .15f, -.03f); Bounds size = new Bounds(ore.transform.position, Vector3.zero); foreach (Renderer r in ore.GetComponentsInChildren<Renderer>()) size.Encapsulate(r.bounds); ore.transform.localScale *= .15f / Mathf.Max(.01f, Mathf.Max(size.size.x, size.size.z)); ore.SetActive(false); dock.ore = ore;
            var lamp = new GameObject("Glow").AddComponent<Light>(); lamp.transform.SetParent(root, false); lamp.transform.localPosition = ShipAssembler.Local(.35f, -.55f, 1.7f); lamp.type = LightType.Point; lamp.color = new Color(.62f, .86f, 1f); lamp.intensity = 2.2f; lamp.range = 2.6f; lamp.shadows = LightShadows.None; dock.glow = lamp; Debug.Log("[Armor] 정비대를 세웠다");
        }
    }
}
