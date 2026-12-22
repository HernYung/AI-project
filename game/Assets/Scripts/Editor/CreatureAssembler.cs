using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 생물 모델(tools/world/creature_to_unity.py가 넣은 World/Creatures/이름/)로 재질, 프리팹, 데이터 에셋을 만든다. 모델이 없는 종은 건너뛴다(대역을 켜면 상자 몸으로 만든다).
    /// 축을 가정하지 않는다: 위는 발(P_Foot_*)에서 가슴 쪽, 앞은 머리·입·총구가 몸에서 뻗은 쪽으로 잰다.
    /// 수치 에셋(data/C_이름)은 없을 때만 CreatureCatalog의 기본값으로 만들고, 모델에서 잰 값과 프리팹만 새로 쓴다.
    /// 명령줄: -executeMethod RPG.EditorTools.CreatureAssembler.BuildFromCommandLine
    /// </summary>
    public static class CreatureAssembler
    {
        public const string Root = "Assets/World/Creatures", DataDir = Root + "/data", FxDir = Root + "/fx";

        // creature_kit.py와 같은 표: sRGB 색과 세기
        private static readonly Dictionary<string, (Color color, float power)> Emit = new Dictionary<string, (Color, float)>
        { ["EmitTeal"] = (new Color32(110, 235, 215, 255), 4f), ["EmitViolet"] = (new Color32(170, 110, 255, 255), 4f), ["EmitEye"] = (new Color32(255, 190, 90, 255), 1.6f) };

        /// <summary>모델 json. 시간은 초, 옛 파일이 프레임으로 적었으면 초로 바꿔 읽는다.</summary>
        [Serializable] private class Spec
        {
            [Serializable] public class Clip { public float length, hit = -1f, low; }
            [Serializable] public class ClipSet { public Clip Attack1, Attack2, Death; }
            public ClipSet clips; public float deathGround, deathFall, walkSpeed, runSpeed, height, radius, length; public string origin;
            public static float Hit(Clip c, float fallback) { if (c == null || c.hit <= 0f) return fallback; bool frames = c.length > 10f || c.length > 0f && c.hit > c.length; return frames ? c.hit / 30f : c.hit; }
        }

        public static CreatureData Load(string id) => AssetDatabase.LoadAssetAtPath<CreatureData>($"{DataDir}/C_{id}.asset");
        /// <summary>만들어진 종 전부(도감 순서).</summary>
        public static CreatureData[] AllCreatures() => CreatureCatalog.All.Select(e => Load(e.id)).Where(d => d != null && d.prefab != null).ToArray();

        [MenuItem("RPG/생물 만들기(있는 모델만)")] public static void Build() => Build(false);
        [MenuItem("RPG/생물 만들기(없는 모델은 대역)")] public static void BuildWithStandIns() => Build(true);

        /// <summary>만들지 못한 종의 이름을 돌려준다.</summary>
        public static List<string> Build(bool standIns)
        {
            Directory.CreateDirectory(DataDir); Directory.CreateDirectory(FxDir); if (standIns) Directory.CreateDirectory(CreatureStandIn.Dir); AssetDatabase.Refresh(); var missing = new List<string>(); var failed = new List<string>(); int real = 0, fake = 0;
            foreach (CreatureCatalog.Entry e in CreatureCatalog.All)
            {
                bool model = File.Exists($"{Root}/{e.id}/{e.id}.fbx"); if (!model) missing.Add(e.id); if (!model && !standIns) continue;
                try { BuildOne(e, model); if (model) real++; else fake++; } catch (Exception x) { failed.Add(e.id); Debug.LogError($"[Creature] {e.id} 실패: {x.Message}\n{x.StackTrace}"); }
            }
            foreach (CreatureCatalog.Entry e in CreatureCatalog.All.Where(e => e.brood.Length > 0)) LinkBrood(e);
            foreach (string id in CreatureCatalog.Pieces) try { if (File.Exists($"{Root}/{id}/{id}.fbx")) BuildPieces(id); } catch (Exception x) { failed.Add(id); Debug.LogError($"[Creature] {id} 실패: {x.Message}"); }
            AssetDatabase.SaveAssets(); Debug.Log($"[Creature] 모델 {real}, 대역 {fake}, 모델이 없는 것 {missing.Count}({string.Join(", ", missing)}), 실패 {failed.Count}({string.Join(", ", failed)})"); return failed;
        }

        public static void BuildFromCommandLine()
        {
            try { if (Build(false).Count > 0) RunMany.Exit(2); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        // ---------- 한 종 ----------
        private static void BuildOne(CreatureCatalog.Entry e, bool model)
        {
            string dir = $"{Root}/{e.id}"; GameObject inst = model ? Import($"{dir}/{e.id}.fbx") : CreatureStandIn.Make(e); var root = new GameObject(e.id);
            try
            {
                var by = new Dictionary<string, Transform>(); foreach (Transform t in inst.GetComponentsInChildren<Transform>(true)) if (!by.ContainsKey(t.name)) by[t.name] = t;
                Transform Find(params string[] names) { foreach (string n in names) if (by.TryGetValue(n, out Transform t)) return t; return null; }
                Transform head = Find("P_Head", "Head"), chest = Find("P_Chest", "Spine_02", "Spine_01", "Hips"), mouth = Find("P_Mouth", "Jaw"), fire = Find("P_Fire"); if (!e.structure && (head == null || chest == null)) throw new InvalidOperationException($"P_Head나 P_Chest가 없다. 있는 이름: {string.Join(", ", by.Keys.OrderBy(k => k, StringComparer.Ordinal))}");
                Quaternion turn = Quaternion.Inverse(Axes(e, by, head, chest, mouth, fire)); inst.transform.SetPositionAndRotation(turn * inst.transform.position, turn * inst.transform.rotation); inst.transform.SetParent(root.transform, true); if (model) Paint(inst, dir, e.id);

                Spec spec = model && File.Exists($"{dir}/{e.id}.json") ? JsonUtility.FromJson<Spec>(File.ReadAllText($"{dir}/{e.id}.json")) : new Spec(); if (model && spec.height <= 0f) Debug.LogWarning($"[Creature] {e.id}: json이 없거나 크기가 비어 도감 값을 쓴다");
                CreatureData d = LoadOrMake<CreatureData>($"{DataDir}/C_{e.id}.asset", x => { x.id = e.id; x.displayName = e.name; e.set(x); }); if (d.ecology < CreatureCatalog.EcologyVersion) { CreatureCatalog.Ecology(d); d.ecology = CreatureCatalog.EcologyVersion; } if (e.zone != null) { GrenadeData zone = Zone(e.zone); foreach (CreatureAttack a in d.attacks) if ((a.kind == AttackKind.Burst || a.kind == AttackKind.Spit && a.radius > 2f) && a.zone == null) a.zone = zone; }
                float Or(float a, float b) => a > 0f ? a : b; d.height = Or(spec.height, e.height); d.length = Or(spec.length, e.length); d.radius = Or(spec.radius, e.radius); d.centered = spec.origin == null || spec.origin == "" ? e.centered : spec.origin == "center"; d.deathLie = d.centered ? Mathf.Max(0f, -(spec.deathGround != 0f ? spec.deathGround : spec.clips?.Death?.low ?? 0f)) : 0f; d.deathFall = spec.deathFall; d.clipWalk = Or(spec.walkSpeed, d.walkSpeed); d.clipRun = Or(spec.runSpeed, d.runSpeed); d.hit1 = Spec.Hit(spec.clips?.Attack1, .4f * Mathf.Clamp(Mathf.Sqrt(d.height), .7f, 1.8f)); d.hit2 = Spec.Hit(spec.clips?.Attack2, .5f * Mathf.Clamp(Mathf.Sqrt(d.height), .7f, 1.8f));
                if (d.Rooted || d.stealth == Stealth.Burrow) d.length = Mathf.Min(d.length, d.radius * 2f); // 서 있는 몸은 앞뒤로 길지 않다
                Bounds b = BoundsOf(root.transform); float tall = Mathf.Max(b.size.x, b.size.y, b.size.z), want = Mathf.Max(d.height, Or(spec.length, e.length)); if (tall < want * .35f || tall > want * 3f) throw new InvalidOperationException($"크기가 {b.size:F2}m인데 규격은 높이 {d.height:F2}m다. 가져온 크기를 확인한다");
                if (!d.centered && Mathf.Abs(b.min.y) > d.height * .25f) Debug.LogWarning($"[Creature] {e.id}: 발바닥이 원점에서 {b.min.y:F2}m 떨어져 있다");

                var body = root.AddComponent<CreatureBody>(); body.anim = inst.GetComponentInChildren<Animation>(); body.head = head; body.chest = chest; body.mouth = mouth; body.fire = fire; body.skins = inst.GetComponentsInChildren<Renderer>(true); if (body.anim != null) body.anim.playAutomatically = false; else if (!e.structure) Debug.LogWarning($"[Creature] {e.id}: 동작이 없다");
                Transform[] Chain(string prefix) => by.Where(p => p.Key.StartsWith(prefix)).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value).ToArray();
                body.spine = Chain("Spine_"); body.neck = Chain("Neck_").Concat(new[] { Find("Head") }.Where(t => t != null)).ToArray(); if (e.structure) body.spine = body.neck = Array.Empty<Transform>(); if (e.id == "hive_turret") { body.yawLimit = 180f; body.spine = Array.Empty<Transform>(); }
                foreach (Renderer r in body.skins) if (r is SkinnedMeshRenderer s) { s.updateWhenOffscreen = false; Bounds local = s.localBounds; local.Expand(local.size.magnitude * .35f); s.localBounds = local; } // 뛰거나 팔을 뻗어도 화면에서 갑자기 사라지지 않게
                body.parts = e.structure ? Shell(inst) : Capsules(inst, Mathf.Max(d.height, d.length), Find("Head"), head, body);
                foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = e.structure ? 0 : CreatureWorld.Layer; // 구조물은 시선과 발을 막는다
                var rb = root.AddComponent<Rigidbody>(); rb.isKinematic = true; rb.useGravity = false; var c = root.AddComponent<Creature>(); c.data = d; c.body = body;
                if (e.structure) { var s = root.AddComponent<HiveStructure>(); s.work = e.work; s.most = e.most; s.every = e.every; s.reach = e.reach; }

                d.prefab = PrefabUtility.SaveAsPrefabAsset(root, model ? $"{dir}/{e.id}.prefab" : $"{CreatureStandIn.Dir}/{e.id}.prefab"); EditorUtility.SetDirty(d);
                Debug.Log($"[Creature] {e.id}{(model ? "" : "(대역)")}: 크기 {b.size:F2}m, 뼈 {by.Keys.Count(k => !k.StartsWith("P_"))}, 콜라이더 {body.parts.Length}, 급소 {body.headRadius:F2}m, 맞는 순간 {d.hit1:F2}/{d.hit2:F2}초, 동작 {string.Join("·", Clips(root).Select(s => s.name.Split('|').Last()))}");
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        internal static AnimationClip[] Clips(GameObject go) { var a = go.GetComponentInChildren<Animation>(true); return a == null ? Array.Empty<AnimationClip>() : AnimationUtility.GetAnimationClips(a.gameObject).Where(c => c != null).ToArray(); }

        private static void LinkBrood(CreatureCatalog.Entry e)
        {
            CreatureData d = Load(e.id); if (d == null || d.prefab == null) return; string path = AssetDatabase.GetAssetPath(d.prefab); GameObject go = PrefabUtility.LoadPrefabContents(path);
            go.GetComponent<HiveStructure>().brood = e.brood.Select(Load).Where(x => x != null && x.prefab != null).ToArray(); PrefabUtility.SaveAsPrefabAsset(go, path); PrefabUtility.UnloadPrefabContents(go);
        }

        // ---------- 축 ----------
        /// <summary>모델의 앞과 위. 가장 가까운 월드 축으로 맞춘다.</summary>
        private static Quaternion Axes(CreatureCatalog.Entry e, Dictionary<string, Transform> by, Transform head, Transform chest, Transform mouth, Transform fire)
        {
            Vector3 up = Vector3.up; Vector3[] feet = by.Where(p => p.Key.StartsWith("P_Foot")).Select(p => p.Value.position).ToArray();
            if (feet.Length > 1 && chest != null) up = Snap(chest.position - feet.Aggregate(Vector3.zero, (a, p) => a + p) / feet.Length, Vector3.zero); // 발 → 가슴
            else if (!e.centered && head != null && head.position.magnitude > e.height * .4f) up = Snap(head.position, Vector3.zero); // 붙박이: 땅(원점) → 머리
            Vector3 ahead = Vector3.zero; Transform hips = by.TryGetValue("Hips", out Transform h) ? h : chest;
            void Add(Transform from, Transform to, float weight) { if (from != null && to != null) ahead += Vector3.ProjectOnPlane(to.position - from.position, up) * weight; }
            Add(hips, head, 1f); Add(chest, head, .5f); Add(head, mouth, 2f); Add(chest, fire, .5f);
            if (ahead.magnitude < .02f * e.height) { if (e.structure) return Quaternion.LookRotation(Snap(Vector3.forward, up), up); throw new InvalidOperationException("머리·입·몸이 위아래로 겹쳐 있어 앞을 알 수 없다. P_Mouth를 앞으로 낸다"); }
            Vector3 forward = Snap(ahead, up); if (Vector3.Angle(ahead, forward) > 25f && !e.structure) Debug.LogWarning($"[Creature] {e.id}: 머리 방향이 축에서 {Vector3.Angle(ahead, forward):F0}도 비껴 있다"); return Quaternion.LookRotation(forward, up);
        }

        private static Vector3 Snap(Vector3 v, Vector3 not)
        {
            Vector3 best = Vector3.up; float dot = float.NegativeInfinity;
            foreach (Vector3 a in new[] { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back }) if (Mathf.Abs(Vector3.Dot(a, not)) < .5f && Vector3.Dot(a, v) > dot) { dot = Vector3.Dot(a, v); best = a; }
            return best;
        }

        // ---------- 콜라이더 ----------
        /// <summary>뼈마다 그 뼈를 가장 많이 따르는 점들을 모은다(뼈 좌표). 뼈대 없는 조각은 그 조각의 점.</summary>
        private static Dictionary<Transform, List<Vector3>> Points(GameObject inst)
        {
            var all = new Dictionary<Transform, List<Vector3>>(); List<Vector3> At(Transform t) { if (!all.TryGetValue(t, out var l)) all[t] = l = new List<Vector3>(); return l; }
            foreach (SkinnedMeshRenderer s in inst.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (s.sharedMesh == null) continue; Vector3[] v = s.sharedMesh.vertices; BoneWeight[] w = s.sharedMesh.boneWeights; Matrix4x4[] bind = s.sharedMesh.bindposes; Transform[] bones = s.bones;
                for (int i = 0; i < w.Length; i++) if (w[i].weight0 >= .4f && bones[w[i].boneIndex0] != null) At(bones[w[i].boneIndex0]).Add(bind[w[i].boneIndex0].MultiplyPoint3x4(v[i]));
            }
            foreach (MeshFilter f in inst.GetComponentsInChildren<MeshFilter>(true))
            {
                if (f.sharedMesh == null) continue; Transform bone = f.name == "Skin" ? f.transform.parent : f.transform; Matrix4x4 m = bone.worldToLocalMatrix * f.transform.localToWorldMatrix; At(bone).AddRange(f.sharedMesh.vertices.Select(p => m.MultiplyPoint3x4(p)));
            }
            return all;
        }

        /// <summary>뼈마다 캡슐 하나(날개막처럼 납작하면 상자). 작은 뼈는 빼고 큰 것부터 26개까지. 머리는 꼭 넣고 급소 반경을 잰다.</summary>
        private static Collider[] Capsules(GameObject inst, float size, Transform headBone, Transform headPoint, CreatureBody body)
        {
            var fits = new List<(Transform bone, Vector3 center, Vector3 size, float world, bool head)>(); var skull = new List<float>();
            foreach (var pair in Points(inst))
            {
                if (pair.Value.Count < 6) continue; Vector3 lo = Vector3.zero, hi = Vector3.zero;
                for (int k = 0; k < 3; k++) { float[] line = pair.Value.Select(p => p[k]).OrderBy(x => x).ToArray(); lo[k] = line[(int)(line.Length * .03f)]; hi[k] = line[Mathf.Min(line.Length - 1, (int)(line.Length * .97f))]; } // 튀어나온 가시는 뺀다
                float scale = Mathf.Abs(pair.Key.lossyScale.x); bool isHead = headBone != null && pair.Key.IsChildOf(headBone); if (isHead) skull.AddRange(pair.Value.Select(p => Vector3.Distance(pair.Key.TransformPoint(p), headPoint.position))); fits.Add((pair.Key, (lo + hi) / 2f, hi - lo, (hi - lo).magnitude * scale, pair.Key == headBone));
            }
            if (fits.Count == 0) throw new InvalidOperationException("뼈를 따르는 메시가 없다"); skull.Sort(); body.headRadius = Mathf.Clamp(skull.Count > 0 ? skull[(int)(skull.Count * .85f)] * 1.1f : size * .1f, .07f, size * .22f);
            var made = new List<Collider>();
            foreach (var f in fits.Where(f => f.head || f.world > size * .07f).OrderByDescending(f => f.head).ThenByDescending(f => f.world).Take(26))
            {
                int along = f.size.x >= f.size.y && f.size.x >= f.size.z ? 0 : f.size.y >= f.size.z ? 1 : 2; float a = f.size[(along + 1) % 3], b = f.size[(along + 2) % 3];
                if (Mathf.Min(a, b) < Mathf.Max(a, b) * .35f) { var box = f.bone.gameObject.AddComponent<BoxCollider>(); box.center = f.center; box.size = Vector3.Max(f.size, Vector3.one * (.02f / Mathf.Max(1e-4f, Mathf.Abs(f.bone.lossyScale.x)))); made.Add(box); continue; }
                var c = f.bone.gameObject.AddComponent<CapsuleCollider>(); c.direction = along; c.center = f.center; c.radius = (a + b) * .25f; c.height = Mathf.Max(f.size[along], c.radius * 2f); made.Add(c);
            }
            return made.ToArray();
        }

        /// <summary>구조물은 모양 그대로 부딪힌다.</summary>
        private static Collider[] Shell(GameObject inst)
        {
            var made = new List<Collider>(); foreach (MeshFilter f in inst.GetComponentsInChildren<MeshFilter>(true)) if (f.sharedMesh != null) { var c = f.gameObject.AddComponent<MeshCollider>(); c.sharedMesh = f.sharedMesh; made.Add(c); }
            foreach (SkinnedMeshRenderer s in inst.GetComponentsInChildren<SkinnedMeshRenderer>(true)) if (s.sharedMesh != null) { var c = s.gameObject.AddComponent<MeshCollider>(); c.sharedMesh = s.sharedMesh; made.Add(c); }
            return made.ToArray();
        }

        /// <summary>처음 자세의 크기(월드).</summary>
        public static Bounds BoundsOf(Transform root)
        {
            Bounds b = default; bool first = true; void Add(Vector3 p) { if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p); }
            foreach (var pair in Points(root.gameObject)) foreach (Vector3 p in pair.Value) Add(pair.Key.TransformPoint(p));
            if (first) throw new InvalidOperationException($"{root.name}에 메시가 없다"); return b;
        }

        // ---------- 가져오기와 재질 ----------
        private static GameObject Import(string fbx)
        {
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
            if (mi.animationType != ModelImporterAnimationType.Legacy || !mi.isReadable || !mi.importAnimation || !mi.preserveHierarchy)
            {
                mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; mi.preserveHierarchy = true; mi.importAnimation = true; mi.animationType = ModelImporterAnimationType.Legacy; mi.animationCompression = ModelImporterAnimationCompression.KeyframeReduction; mi.importCameras = mi.importLights = false;
                mi.isReadable = true; mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.Import; mi.SaveAndReimport(); // 점을 읽어 콜라이더를 맞춘다. 재질은 이름만 읽어 Paint가 바꿔 끼운다
            }
            var inst = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(fbx)); inst.name = "Model"; inst.transform.position = Vector3.zero;
            if (inst.GetComponentInChildren<Animation>() == null) { AnimationClip[] clips = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")).ToArray(); if (clips.Length > 0) AnimationUtility.SetAnimationClips(inst.AddComponent<Animation>(), clips); }
            return inst;
        }

        /// <summary>FBX의 재질 이름을 보고 바꾼다: Emit*은 함께 쓰고, membrane은 양면, 나머지는 이 생물의 구운 재질.</summary>
        private static void Paint(GameObject inst, string dir, string id)
        {
            Material baked = Baked(dir, id, false);
            foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = r.sharedMaterials.Select(m => { string n = m == null ? "" : m.name.Split('.', ' ')[0]; return Emit.ContainsKey(n) ? Glow(n) : n.StartsWith("membrane", StringComparison.OrdinalIgnoreCase) ? Baked(dir, id, true) : baked; }).ToArray();
        }

        private static Material Glow(string name)
        {
            Material m = Asset($"{FxDir}/M_{name}.mat"); var (color, power) = Emit[name]; m.SetColor("_BaseColor", color); m.SetFloat("_Smoothness", .6f); m.SetColor("_EmissionColor", color.linear * power); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); EditorUtility.SetDirty(m); return m;
        }

        private static Material Baked(string dir, string id, bool thin)
        {
            Material m = Asset($"{dir}/M_{id}{(thin ? "_membrane" : "")}.mat"); m.SetTexture("_BaseMap", Tex(dir, id, "color") ?? throw new FileNotFoundException($"색 텍스처가 없다: {dir}/{id}_color")); m.SetColor("_BaseColor", Color.white); if (thin) { m.SetFloat("_Cull", 0f); m.doubleSidedGI = true; }
            Texture2D normal = Tex(dir, id, "normal"), mask = Tex(dir, id, "mask"); if (normal != null) { m.SetTexture("_BumpMap", normal); m.EnableKeyword("_NORMALMAP"); }
            if (mask != null) { m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f); m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP"); m.SetFloat("_OcclusionStrength", 1f); } else { m.SetFloat("_Smoothness", .3f); Debug.LogWarning($"[Creature] {id}: _mask 텍스처(R 금속, G 가림, A 매끈함)가 없다"); }
            EditorUtility.SetDirty(m); return m;
        }

        private static Texture2D Tex(string dir, string id, string kind)
        {
            string path = new[] { "jpg", "png" }.Select(x => $"{dir}/{id}_{kind}.{x}").FirstOrDefault(File.Exists); if (path == null) return null; var ti = (TextureImporter)AssetImporter.GetAtPath(path); bool color = kind == "color"; int size = kind == "mask" ? 2048 : 4096; var type = kind == "normal" ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.sRGBTexture != color || ti.maxTextureSize != size || ti.textureCompression != TextureImporterCompression.CompressedHQ) { ti.textureType = type; ti.sRGBTexture = color; ti.maxTextureSize = size; ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static Material Asset(string path)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m != null) return m; m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); return m;
        }

        private static T LoadOrMake<T>(string path, Action<T> defaults) where T : ScriptableObject
        {
            var d = AssetDatabase.LoadAssetAtPath<T>(path); if (d != null) return d; d = ScriptableObject.CreateInstance<T>(); defaults(d); AssetDatabase.CreateAsset(d, path); return d;
        }

        /// <summary>몸이 터지거나 뱉은 자리에 남는 독 구역(AreaZones가 수류탄 가스와 같이 다룬다).</summary>
        private static GrenadeData Zone(string id) => LoadOrMake<GrenadeData>($"{DataDir}/Z_{id}.asset", z =>
        {
            z.id = id; z.displayName = id == "acid" ? "산성 웅덩이" : "포자 구름"; z.payload = Payload.Gas; z.damageType = DamageType.Poison; z.status = StatusKind.Poisoned; z.carry = 0; z.damage = 0f;
            z.zoneRadius = id == "acid" ? 1.8f : 3.5f; z.zoneSeconds = id == "acid" ? 5f : 9f; z.zonePerSecond = id == "acid" ? 8f : 7f; z.statusSeconds = 2f; z.statusPerSecond = 3f;
        });

        /// <summary>땅을 덮는 조각들: 물체마다 프리팹 하나. 부딪히지 않는다.</summary>
        private static void BuildPieces(string id)
        {
            string dir = $"{Root}/{id}"; GameObject inst = Import($"{dir}/{id}.fbx"); Directory.CreateDirectory($"{dir}/prefabs");
            try
            {
                Paint(inst, dir, id); foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true).ToArray()) { var root = new GameObject(r.name); r.transform.SetPositionAndRotation(Vector3.zero, r.transform.rotation); r.transform.SetParent(root.transform, true); PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/prefabs/{r.name}.prefab"); Object.DestroyImmediate(root); }
            }
            finally { Object.DestroyImmediate(inst); }
        }
    }
}
