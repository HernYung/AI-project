using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 배의 감압실 둘과 탈의실(SYS-0013). ShipAssembler.BuildPrefab 끝에서 부른다. 모양은 tools/world/airlock_build.py, 치수도 그것과 같다.
    /// - 옆 에어록(위층 오른쪽): 앞쪽 방은 우주복 걸이 다섯 칸의 탈의실, 바깥문 앞의 좁은 칸이 사람용 감압실.
    /// - 격납고: 가로지르는 겹 격벽(Blender y 3.1)이 내려오면 옆문이 있는 뒤쪽 절반이 차량용 감압실이 된다. 평소에는 올라가 있다.
    /// </summary>
    public static class LockSetup
    {
        private const string Dir = "Assets/World/Props/airlock";
        private const float FL = ShipAssembler.LowerFloor, FU = ShipAssembler.UpperFloor, Wall = 3.1f, Leaf = 1.40f, CLeaf = .98f;
        [Serializable] private class Sheet { public Info[] meshes; } [Serializable] private class Info { public string name; public string[] mats; }
        private static Dictionary<string, Mesh> meshes; private static Dictionary<string, Material[]> slots;
        /// <summary>번호마다의 이름표. 사람 이름은 아직 정해지지 않아 맡은 일로 적는다.</summary>
        private static readonly string[] Labels = { "내 우주복", "기술자의 우주복", "의무관의 우주복", "승무원의 우주복", "조종사의 우주복" };

        public static bool Newer(DateTime made) => File.GetLastWriteTimeUtc($"{Dir}/airlock.fbx") > made;

        /// <summary>배 프리팹만 다시 만든다. 뒤에 지역 장면도 다시 지어야 한다.</summary>
        public static void BuildFromCommandLine() { try { ShipAssembler.BuildPrefab(); ShipDetail.Open = Array.Empty<string>(); ShipDetail.Apply(); RunMany.Exit(0); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }

        private static Texture2D Tex(string kind)
        {
            string path = $"{Dir}/kit_lock_{kind}"; var ti = (TextureImporter)AssetImporter.GetAtPath(path); bool normal = kind.StartsWith("normal"), mask = kind.StartsWith("mask"); var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.maxTextureSize != 4096 || ti.sRGBTexture != !(normal || mask) || ti.textureCompression != TextureImporterCompression.CompressedHQ) { ti.textureType = type; ti.maxTextureSize = 4096; ti.sRGBTexture = !(normal || mask); ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        private static Material Mat(string name)
        {
            if (name != "kit_lock") return ShipAssembler.Mat(name); string path = $"{Dir}/M_kit_lock.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true }; AssetDatabase.CreateAsset(m, path); }
            m.SetTexture("_BaseMap", Tex("color.jpg")); m.SetTexture("_BumpMap", Tex("normal.jpg")); m.EnableKeyword("_NORMALMAP"); var mask = Tex("mask.png"); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f); m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP"); EditorUtility.SetDirty(m); return m;
        }
        private static void Load()
        {
            string path = $"{Dir}/airlock.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(path); if (mi.materialImportMode != ModelImporterMaterialImportMode.None) { mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.SaveAndReimport(); }
            meshes = AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<MeshFilter>(true).ToDictionary(f => f.name.Substring(2), f => f.sharedMesh); slots = JsonUtility.FromJson<Sheet>(File.ReadAllText($"{Dir}/airlock.json")).meshes.ToDictionary(m => m.name, m => m.mats.Select(Mat).ToArray());
        }

        private static Quaternion Face(float dx, float dy) => Quaternion.LookRotation(UseSetup.Way(dx, dy));
        private static Transform Node(string name, Transform parent, Vector3 at, Quaternion turn) { Transform t = new GameObject(name).transform; t.SetParent(parent, false); t.localPosition = at; t.localRotation = turn; return t; }
        private static Transform Part(string mesh, Transform parent, Vector3 at, Quaternion turn, bool shadow = false)
        {
            Transform t = Node(mesh, parent, at, turn); t.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[mesh]; var r = t.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterials = slots[mesh]; r.forceMeshLod = 0; r.shadowCastingMode = shadow ? ShadowCastingMode.On : ShadowCastingMode.Off;
            if (meshes[mesh].subMeshCount != slots[mesh].Length) throw new InvalidOperationException($"재질 수가 다르다: {mesh}"); return t;
        }
        /// <summary>충돌 상자. 크기와 자리는 Blender 축(부모 기준).</summary>
        private static void Solid(Transform t, float x0, float x1, float y0, float y1, float z0, float z1) { var c = t.gameObject.AddComponent<BoxCollider>(); c.center = new Vector3(-(x0 + x1) / 2f, (z0 + z1) / 2f, -(y0 + y1) / 2f); c.size = new Vector3(x1 - x0, z1 - z0, y1 - y0); }

        public static void Attach(Transform root, ShipController ship, ShipSideHatch side)
        {
            Load(); Transform inside = root.Find("Interior"), locks = Node("Locks", root, Vector3.zero, Quaternion.identity), kit = Node("Airlocks", inside, Vector3.zero, Quaternion.identity);
            foreach (Transform t in inside.Cast<Transform>().Where(t => t.name.StartsWith("suit.") || t.name.StartsWith("cylinders.")).ToArray()) if (Near(t, 5f, 17.2f, 2.2f, FU)) Object.DestroyImmediate(t.gameObject);
            Person(locks, kit, inside, ship, side); ArmorSetup.Attach(kit, inside); Cargo(locks, kit, inside, ship); Debug.Log($"[Lock] 감압실 둘, 우주복 걸이 {kit.GetComponentsInChildren<SuitBay>(true).Length}칸");
        }
        private static bool Near(Transform t, float x, float y, float far, float floor) { Vector3 d = t.localPosition - ShipAssembler.Local(x, y, floor); return new Vector2(d.x, d.z).magnitude < far && d.y > -.5f && d.y < 3.4f; }
        private static ShipDoor Door(Transform inside, string name) => inside.Find(name).GetComponent<ShipDoor>();
        /// <summary>자리가 겹치는 세부 장식을 끈다(Blender 상자).</summary>
        private static void Clear(Transform inside, Vector3 lo, Vector3 hi, params string[] names)
        {
            var b = new Bounds(); b.SetMinMax(Vector3.Min(ShipAssembler.Local(lo.x, lo.y, lo.z), ShipAssembler.Local(hi.x, hi.y, hi.z)), Vector3.Max(ShipAssembler.Local(lo.x, lo.y, lo.z), ShipAssembler.Local(hi.x, hi.y, hi.z)));
            foreach (Transform t in inside.GetComponentsInChildren<Transform>(true)) if (t.TryGetComponent(out MeshRenderer _) && names.Any(n => t.name.StartsWith(n)) && b.Contains(inside.InverseTransformPoint(t.position))) t.gameObject.SetActive(false);
        }

        /// <summary>세부 장식을 붙인 뒤에 부른다: 걸이와 격벽에 파묻히는 등과 조작반을 끈다.</summary>
        public static void Trim(Transform root)
        {
            Transform inside = root.Find("Interior"); Clear(inside, new Vector3(3.7f, 15.6f, FU), new Vector3(6.62f, 18.8f, FU + 2.6f), "lockpanel.3", "pull.4", "foot.5", "foot.6", "cage.7", "valve.0", "tiering.8"); Clear(inside, new Vector3(-5.6f, 2.7f, FL), new Vector3(5.6f, 3.5f, FL + 7.7f), "cage.", "foot.");
        }

        private static void Panel(Transform kit, ShipAirlock a, float x, float y, float z, float dx, float dy)
        {
            Transform p = Part("panel", kit, ShipAssembler.Local(x, y, z), Face(dx, dy)), needle = Part("needle", p, new Vector3(0f, .13f, .115f), Quaternion.Euler(0f, 0f, 135f)), lamp = Part("lamp", p, new Vector3(0f, -.09f, .1f), Quaternion.identity);
            Solid(p, -.24f, .24f, -.16f, 0f, -.37f, .37f); var c = p.gameObject.AddComponent<AirlockPanel>(); c.airlock = a; c.needle = needle; c.lamp = lamp.GetComponent<Renderer>(); c.colors = new[] { Mat("EmitGreen"), Mat("EmitAmber"), Mat("EmitRed") };
        }
        private static Transform Beacon(Transform kit, Vector3 at, Quaternion turn)
        {
            Transform b = Part("beacon", kit, at, turn), core = Part("beacon_core", b, Vector3.zero, Quaternion.identity); var l = Node("Beam", core, new Vector3(0f, .13f, .06f), Quaternion.identity).gameObject.AddComponent<Light>(); l.type = LightType.Spot; l.spotAngle = 95f; l.innerSpotAngle = 30f; l.range = 9f; l.intensity = 5f; l.color = new Color(1f, .55f, .16f); l.shadows = LightShadows.None; core.gameObject.SetActive(false); return core;
        }
        private static ParticleSystem Mist(Transform vent, float size)
        {
            var ps = Node("Mist", vent, new Vector3(0f, .66f, .3f), Quaternion.Euler(-12f, 0f, 0f)).gameObject.AddComponent<ParticleSystem>(); ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear); var m = ps.main; m.playOnAwake = false; m.loop = true; m.maxParticles = 90; m.startLifetime = new ParticleSystem.MinMaxCurve(.8f, 1.6f); m.startSpeed = new ParticleSystem.MinMaxCurve(1.6f * size, 3.2f * size); m.startSize = new ParticleSystem.MinMaxCurve(.12f * size, .3f * size); m.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f); m.startColor = new Color(.86f, .9f, .94f, .16f); m.simulationSpace = ParticleSystemSimulationSpace.World;
            var e = ps.emission; e.rateOverTime = 42f; var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(.55f, .03f, .03f); var lim = ps.limitVelocityOverLifetime; lim.enabled = true; lim.dampen = .12f; lim.limit = .5f; var g = ps.sizeOverLifetime; g.enabled = true; g.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, .5f, 1f, 4f));
            var col = ps.colorOverLifetime; col.enabled = true; var gr = new Gradient(); gr.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, .1f), new GradientAlphaKey(0f, 1f) }); col.color = gr; var r = ps.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = RegionBuilder.SmokeMat(); r.shadowCastingMode = ShadowCastingMode.Off; return ps;
        }
        private static ShipAirlock Lock(Transform locks, string name, string title, ShipController ship) { var a = Node(name, locks, Vector3.zero, Quaternion.identity).gameObject.AddComponent<ShipAirlock>(); a.title = title; a.ship = ship; return a; }

        // ---------- 사람 ----------
        private static void Person(Transform locks, Transform kit, Transform inside, ShipController ship, ShipSideHatch side)
        {
            ShipAirlock a = Lock(locks, "Side Airlock", "에어록", ship); a.hatch = side; side.chamber = a; a.inner = new[] { Door(inside, "Door8") }; a.center = ShipAssembler.Local(7.32f, 17.1f, FU + 1.05f); a.size = new Vector3(1.26f, 2.3f, 1.86f); a.pumpSeconds = 4f;
            Panel(kit, a, 6.49f, 18.28f, FU + 1.38f, -1f, 0f); Panel(kit, a, 7.02f, 16.23f, FU + 1.38f, 0f, 1f);
            Transform vent = Part("vent", kit, ShipAssembler.Local(7.15f, 17.97f, FU + .03f), Face(0f, -1f)); vent.localScale = new Vector3(.82f, .82f, .7f); a.vents = new[] { vent }; a.mist = new[] { Mist(vent, .55f) };
            a.beacons = new[] { Beacon(kit, ShipAssembler.Local(6.47f, 17.2f, FU + 2.42f), Quaternion.LookRotation(Vector3.up, UseSetup.Way(-1f, 0f))), Beacon(kit, ShipAssembler.Local(7.1f, 17.1f, FU + 1.94f), Quaternion.Euler(180f, 0f, 0f)) };
            // 걸이: 앞벽 셋, 뒷벽 둘. 기술자는 헬멧 곁의 확대경 팔이 옆으로 나와 있어 기둥 쪽 끝 칸이다
            (float x, float y, float dy)[] at = { (5.64f, 18.5f, -1f), (4.16f, 18.5f, -1f), (4.90f, 18.5f, -1f), (4.52f, 15.92f, 1f), (5.26f, 15.92f, 1f) };
            for (int k = 0; k < at.Length; k++)
            {
                Transform b = Part("bay", kit, ShipAssembler.Local(at[k].x, at[k].y, FU + .03f), Face(0f, at[k].dy)); b.name = "Suit Bay " + k; Solid(b, -.36f, .36f, -.05f, 0f, 0f, 2.3f); Solid(b, -.36f, .36f, -.6f, 0f, 0f, .1f); Solid(b, -.36f, .36f, -.6f, 0f, 2.2f, 2.3f); foreach (int s in new[] { -1, 1 }) Solid(b, s * .345f - .02f, s * .345f + .02f, -.58f, 0f, 0f, 2.3f);
                Solid(b, -.3f, .3f, -.5f, -.05f, .12f, 2.05f); var bay = b.gameObject.AddComponent<SuitBay>(); bay.owner = k; bay.label = Labels[k]; GameObject from = UseSetup.Standing(CoopSetup.IdOf(k)); if (from == null) continue;
                GameObject suit = Object.Instantiate(from, b, false); suit.name = "Suit"; suit.transform.localPosition = new Vector3(0f, .125f, .30f); suit.transform.localRotation = Quaternion.identity; suit.transform.localScale = Vector3.one * Mathf.Min(1f, 1.95f / Tall(suit)); foreach (Collider c in suit.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c); Hang(suit.transform); bay.suit = suit;
            }
        }
        private static float Tall(GameObject g) { float top = 0f; foreach (Renderer r in g.GetComponentsInChildren<Renderer>()) top = Mathf.Max(top, r.bounds.max.y - g.transform.position.y); return top; }
        /// <summary>걸어 둔 옷: 팔을 몸에 붙여 늘어뜨린다. 칸 너비 0.72m 안에 들어야 한다.</summary>
        private static void Hang(Transform suit)
        {
            var bones = suit.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            foreach (string s in new[] { "L", "R" })
            {
                if (!bones.TryGetValue("UpperArm_" + s, out Transform up) || !bones.TryGetValue("LowerArm_" + s, out Transform low) || !bones.TryGetValue("Hand_" + s, out Transform hand)) continue;
                float side = Mathf.Sign(suit.InverseTransformPoint(up.position).x); Aim(up, low, suit.TransformDirection(new Vector3(side * .06f, -1f, .02f))); Aim(low, hand, suit.TransformDirection(new Vector3(side * .02f, -1f, .16f)));
            }
            void Aim(Transform bone, Transform next, Vector3 to) => bone.rotation = Quaternion.FromToRotation(next.position - bone.position, to) * bone.rotation;
        }

        // ---------- 차량 ----------
        private static void Cargo(Transform locks, Transform kit, Transform inside, ShipController ship)
        {
            ShipAirlock a = Lock(locks, "Cargo Airlock", "격납고 감압실", ship); ship.cargo = a; a.inner = new[] { Door(inside, "Door5") }; a.center = ShipAssembler.Local(0f, -3.75f, FL + 3.75f); a.size = new Vector3(11f, 7.7f, 13.4f); a.gateCenter = ShipAssembler.Local(0f, Wall, FL + 2.95f); a.gateSize = new Vector3(10.4f, 5.6f, .7f); a.gateSeconds = 4.5f; a.pumpSeconds = 5.5f;
            foreach (var (name, x, y) in new[] { ("hosereel.", 0f, -.95f), ("cart.", 0f, -1.75f) }) foreach (Transform t in inside.Cast<Transform>().Where(t => t.name.StartsWith(name) && Near(t, 0f, Wall, 6f, FL) && Mathf.Abs(t.localPosition.z + Wall) < .8f)) t.localPosition += ShipAssembler.Local(x, y, 0f);
            Transform f = Part("frame", kit, ShipAssembler.Local(0f, Wall, FL), Quaternion.identity); foreach (int s in new[] { -1, 1 }) { void Box(float x0, float x1, float w, float z0, float z1) => Solid(f, Mathf.Min(s * x0, s * x1), Mathf.Max(s * x0, s * x1), -w, w, z0, z1); Box(3.7f, 3.98f, .33f, 0f, 5.75f); Box(3.98f, 5.52f, .24f, 0f, 3.62f); Box(5.2f, 5.52f, .25f, 3.62f, 5.75f); } Solid(f, -5.52f, 5.52f, -.3f, .3f, 5.75f, 7.6f);
            var leaves = new List<ShipAirlock.Leaf>();
            for (int k = 0; k < 4; k++) { Transform t = Part("leaf" + k, kit, ShipAssembler.Local(0f, Wall - .165f + .11f * k, FL + Leaf * k), Quaternion.identity); Solid(t, -3.8f, 3.8f, -.05f, .05f, 0f, 1.55f); leaves.Add(new ShipAirlock.Leaf { part = t, shut = FL + Leaf * k, open = FL + 5.92f }); }
            foreach (int s in new[] { -1, 1 }) for (int k = 0; k < 2; k++) { Transform t = Part("cleaf" + k, kit, ShipAssembler.Local(s * 4.59f, Wall - .05f + .1f * k, FL + 3.62f + CLeaf * k), Quaternion.identity); Solid(t, -.66f, .66f, -.05f, .05f, 0f, 1.12f); leaves.Add(new ShipAirlock.Leaf { part = t, shut = FL + 3.62f + CLeaf * k, open = FL + 5.95f }); }
            a.leaves = leaves.ToArray(); foreach (var l in leaves) { Vector3 p = l.part.localPosition; p.y = l.open; l.part.localPosition = p; }
            Panel(kit, a, -4.72f, Wall + .24f, FL + 1.42f, 0f, 1f); Panel(kit, a, -4.72f, Wall - .24f, FL + 1.42f, 0f, -1f);
            var vents = new List<Transform>(); var used = new List<Vector2>(); foreach (int s in new[] { 1, -1, 1, -1 }) for (float y = 1.6f; y > -9.8f; y -= .2f) if (used.All(u => (u - new Vector2(s * 5.2f, y)).magnitude > 3.4f) && Empty(inside, s * 5f, y)) { float x = s * 5.2f, dx = -s; used.Add(new Vector2(x, y)); vents.Add(Part("vent", kit, ShipAssembler.Local(x, y, FL + .03f), Face(dx, 0f))); break; } a.vents = vents.ToArray(); a.mist = vents.Select(v => Mist(v, 1.5f)).ToArray(); foreach (Transform v in vents) Solid(v, -.45f, .45f, -.2f, 0f, 0f, .66f);
            Debug.Log($"[Lock] 격납고 공기 구멍 {vents.Count}곳 {string.Join(" ", used)} / 막은 것 {string.Join(", ", blocked.OrderByDescending(b => b.Value).Take(12).Select(b => $"{b.Key} {b.Value}"))}"); a.beacons = new[] { (-3.1f, 1f), (3.1f, 1f), (-3.1f, -1f), (3.1f, -1f) }.Select(b => Beacon(kit, ShipAssembler.Local(b.Item1, Wall + b.Item2 * .33f, FL + 6.5f), Quaternion.LookRotation(Vector3.up, UseSetup.Way(0f, b.Item2)))).ToArray();
        }
        /// <summary>벽 앞의 그 자리에 충돌하는 물건이 없는가(조립 중이라 물리 대신 상자로 견준다).</summary>
        private static readonly Dictionary<string, int> blocked = new Dictionary<string, int>();
        private static bool Empty(Transform inside, float x, float y)
        {
            var b = new Bounds(ShipAssembler.Local(x, y, FL + .4f), new Vector3(.4f, .6f, .95f)); foreach (Transform t in inside.GetComponentsInChildren<Transform>(true)) { if (!t.TryGetComponent(out BoxCollider c)) continue; Vector3 at = inside.InverseTransformPoint(t.TransformPoint(c.center)), s = Vector3.Scale(t.lossyScale, c.size); if (Quaternion.Angle(t.rotation, inside.rotation) % 180f > 45f) s = new Vector3(s.z, s.y, s.x); if (b.Intersects(new Bounds(at, new Vector3(Mathf.Abs(s.x), Mathf.Abs(s.y), Mathf.Abs(s.z)) * .9f)) && s.y > .1f) { blocked[t.name] = blocked.TryGetValue(t.name, out int n) ? n + 1 : 1; return false; } } return true;
        }
    }
}
