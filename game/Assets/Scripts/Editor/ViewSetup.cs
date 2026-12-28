using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.FirstPerson;
using RPG.Machines;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 주인공 몸과 시점의 프리팹·재질·자료(Resources/View/ViewBank)를 만든다. 다시 돌려도 같은 파일을 고쳐 쓰고, ViewBank에서 손본 수치는 남는다.
    /// 팔 프리팹(WeaponAssembler.Build)이 먼저 있어야 한다. 사람 동작(Characters/Human)이 없으면 Stand 하나로 만들고, 들어온 뒤 다시 돌리면 붙는다.
    /// 명령줄: -executeMethod RPG.EditorTools.ViewSetup.BuildFromCommandLine
    /// </summary>
    public static class ViewSetup
    {
        private const string BankFile = "Assets/Resources/View/ViewBank.asset", People = "Assets/World/Characters", BodyDir = People + "/suit_player_fp";
        private static string Fp => WeaponAssembler.Gear + "/fp";
        private static string Out => Fp + "/view";
        private static readonly string[] Motions = { "Idle", "Walk", "WalkBack", "StrafeL", "StrafeR", "Run", "Sprint", "TurnL", "TurnR", "CrouchIdle", "CrouchWalk", "JumpStart", "JumpAir", "JumpLand" };
        private static readonly (string item, string frame)[] Helmets = { ("supply_helmet", "basic"), ("helmet_scout", "scout"), ("helmet_heavy", "heavy"), ("helmet_engineer", "engineer") };
        private static readonly (string prop, string item)[] Props = { ("Fp_Ration", "ration"), ("Fp_Water", "water"), ("Fp_O2", "oxygen"), ("Fp_Flare", "flares"), ("Fp_Signal", "beacon"), ("Fp_Radio", "radio"), ("Fp_Ore", "ore"), ("Fp_Chip", "data_card"), ("Fp_KeyCard", "key_card") };
        /// <summary>거울 뒤집은 Blender 축(앞 -X, 위 +Z)에서 프리팹 축(앞 +Z, 위 +Y)으로.</summary>
        private static readonly Quaternion Stand = Quaternion.Euler(0, 90, 0) * Quaternion.Euler(-90, 0, 0);

        [MenuItem("RPG/주인공 몸과 시점 만들기")]
        public static void Build()
        {
            foreach (string d in new[] { "Assets/Resources/View", Out, BodyDir + "/view" }) Directory.CreateDirectory(d); AssetDatabase.Refresh();
            var bank = AssetDatabase.LoadAssetAtPath<ViewBank>(BankFile); if (bank == null) { bank = ScriptableObject.CreateInstance<ViewBank>(); AssetDatabase.CreateAsset(bank, BankFile); }
            Body(bank); Visors(bank); Terminal(bank); Hands(bank); Cabins(bank);
            EditorUtility.SetDirty(bank); AssetDatabase.SaveAssets(); Debug.Log($"[View] 끝: 동작 {bank.motions.Length}, 헬멧 {bank.helmets.Length}, 물건 {bank.props.Length}, 조종석 {bank.cabins.Length}");
        }
        public static void BuildFromCommandLine() { try { Build(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }

        // ---------- 몸 ----------
        private static void Body(ViewBank bank)
        {
            GameObject inst = Object.Instantiate(Rig($"{BodyDir}/suit_player_fp.fbx")); inst.name = "Model"; var root = new GameObject("PlayerBody");
            try
            {
                WeaponAssembler.Paint(inst, People + "/suit_player", "suit_player"); inst.transform.SetPositionAndRotation(Vector3.zero, inst.transform.rotation); Dictionary<string, Transform> bones = Bones(inst); foreach (string b in new[] { "Root", "Hips", "Spine", "Chest", "Neck", "Foot_L", "Toe_L" }) if (!bones.ContainsKey(b)) throw new InvalidOperationException($"몸에 뼈 {b}이 없다");
                Vector3 toe = bones["Toe_L"].position - bones["Foot_L"].position; toe.y = 0f; inst.transform.rotation = Quaternion.Euler(0f, -Mathf.Round(Mathf.Atan2(toe.x, toe.z) * Mathf.Rad2Deg / 90f) * 90f, 0f) * inst.transform.rotation; // 발끝이 앞을 보게 90도씩 돌린다
                float neck = bones["Neck"].position.y, high = neck - bones["Foot_L"].position.y; if (high < 1f || high > 1.7f) throw new InvalidOperationException($"몸의 크기가 이상하다: 발에서 목까지 {high:F2}m");
                inst.transform.SetParent(root.transform, true); var animator = inst.TryGetComponent(out Animator had) ? had : inst.AddComponent<Animator>(); animator.avatar = null; animator.runtimeAnimatorController = null; animator.applyRootMotion = false; animator.cullingMode = AnimatorCullingMode.AlwaysAnimate; bool shadow = false;
                foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true)) { bool only = r.name == "Shadow"; shadow |= only; r.shadowCastingMode = only ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.Off; if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = true; } if (!shadow) throw new InvalidOperationException("Shadow 메시가 없다");
                bank.body = PrefabUtility.SaveAsPrefabAsset(root, $"{BodyDir}/view/PlayerBody.prefab"); { Transform top = bones["Hips"]; while (top.parent != inst.transform) top = top.parent; bank.bareBody = CrewBare.Prefab(CrewBare.Who[0], top.name, true, out float tall); bank.bareHips = tall / bones["Hips"].localPosition.magnitude; bank.bareArms = CrewBare.Arms(CrewBare.Who[0]); } var list = new List<ViewBank.Motion> { Motion(inst, bones, $"{BodyDir}/suit_player_fp.fbx", "Stand", 0f) };
                string human = $"{People}/Human/Human.fbx", info = $"{People}/Human/Human.json"; if (File.Exists(human)) { Rig(human); var told = File.Exists(info) ? (Dictionary<string, object>)Read(info)["clips"] : new Dictionary<string, object>(); foreach (string n in Motions) { float speed = told.TryGetValue(n, out object c) ? Number((Dictionary<string, object>)c, n.StartsWith("Turn") ? "turn" : "speed") : 0f; ViewBank.Motion m = Motion(inst, bones, human, n, Mathf.Abs(speed)); if (m != null) list.Add(m); } }
                else Debug.LogWarning("[View] 사람 동작(Characters/Human/Human.fbx)이 없어 몸은 서 있기만 한다");
                ArmorSetup.Fill(bank); bank.motions = list.Where(m => m != null).ToArray(); Debug.Log($"[View] 몸: 목 높이 {neck:F2}m, 동작 {string.Join("·", bank.motions.Select(m => m.name))}");
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        /// <summary>뼈대가 있는 FBX를 Generic으로 들인다.</summary>
        internal static GameObject Rig(string fbx)
        {
            var mi = AssetImporter.GetAtPath(fbx) as ModelImporter; if (mi == null) throw new FileNotFoundException("모델이 없다: " + fbx);
            if (mi.animationType != ModelImporterAnimationType.Generic || !mi.preserveHierarchy || !mi.importAnimation || mi.materialImportMode != ModelImporterMaterialImportMode.ImportViaMaterialDescription)
            {
                mi.animationType = ModelImporterAnimationType.Generic; mi.avatarSetup = ModelImporterAvatarSetup.NoAvatar; mi.optimizeGameObjects = false; mi.preserveHierarchy = true; mi.importAnimation = true; mi.animationCompression = ModelImporterAnimationCompression.KeyframeReduction; mi.importCameras = mi.importLights = false; mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.Import; mi.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
        }

        /// <summary>뼈만(Root 아래). Chest라는 이름은 메시에도 있다.</summary>
        internal static Dictionary<string, Transform> Bones(GameObject inst)
        {
            var d = new Dictionary<string, Transform>(); Transform root = inst.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Root" && t.childCount > 0); if (root == null) throw new InvalidOperationException("뼈 Root가 없다"); foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) if (!d.ContainsKey(t.name)) d[t.name] = t; return d;
        }

        /// <summary>동작을 이 몸의 뼈 길로 옮겨 적는다. 뼈의 회전과 골반의 자리만 가져와 뼈 길이는 몸 것을 지킨다.</summary>
        internal static ViewBank.Motion Motion(GameObject inst, Dictionary<string, Transform> bones, string fbx, string name, float speed, string file = null)
        {
            AnimationClip from = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview") && c.name.Split('|').Last() == name); if (from == null) { Debug.LogWarning($"[View] 동작 {name}이 {Path.GetFileName(fbx)}에 없다"); return null; }
            string path = file ?? $"{BodyDir}/view/Body_{name}.anim"; var to = new AnimationClip { name = "Body_" + name, frameRate = from.frameRate }; int n = 0;
            foreach (EditorCurveBinding b in AnimationUtility.GetCurveBindings(from))
            {
                if (b.type != typeof(Transform) || !bones.TryGetValue(b.path.Substring(b.path.LastIndexOf('/') + 1), out Transform bone)) continue; bool turn = b.propertyName.StartsWith("m_LocalRotation") || b.propertyName.StartsWith("localEuler"), move = b.propertyName.StartsWith("m_LocalPosition") && bone.name == "Hips"; if (!turn && !move) continue;
                AnimationCurve curve = AnimationUtility.GetEditorCurve(from, b); if (move && b.propertyName.EndsWith("y") && bone.localPosition.magnitude > .01f) { float rest = bone.localPosition.magnitude, got = Mathf.Sqrt("xyz".Sum(a => { AnimationCurve k = AnimationUtility.GetEditorCurve(from, new EditorCurveBinding { path = b.path, type = b.type, propertyName = "m_LocalPosition." + a }); return k == null ? 0f : k.Evaluate(0f) * k.Evaluate(0f); })); if (got < rest * .4f || got > rest * 1.6f) throw new InvalidOperationException($"{name}: 골반 자리의 크기가 몸과 다르다({got:F3} / {rest:F3}). FBX 단위를 확인한다"); }
                AnimationUtility.SetEditorCurve(to, new EditorCurveBinding { path = AnimationUtility.CalculateTransformPath(bone, inst.transform), type = typeof(Transform), propertyName = b.propertyName }, curve); n++;
            }
            if (n == 0) throw new InvalidOperationException($"{name}: 몸과 이름이 맞는 뼈가 없다"); to.EnsureQuaternionContinuity(); var had = AssetDatabase.LoadAssetAtPath<AnimationClip>(path); if (had == null) { AssetDatabase.CreateAsset(to, path); had = to; } else { EditorUtility.CopySerialized(to, had); Object.DestroyImmediate(to); EditorUtility.SetDirty(had); } return new ViewBank.Motion { name = name, clip = had, speed = speed };
        }

        // ---------- 부품이 움직이는 물건 ----------
        /// <summary>FBX에서 물건 하나를 꺼내 앞 +Z로 세우고 재질과 동작을 붙인다. only가 있으면 그 맨 위 물체들만, 첫째 것의 자리를 원점으로 삼는다. shift = 원점에서 옮기는 거리(Blender 축).</summary>
        private static GameObject Gear(string set, string name, Dictionary<string, object> json, List<string> only = null, Vector3 shift = default, Func<string, string, Material> swap = null)
        {
            string dir = $"{Fp}/{set}"; GameObject inst = WeaponAssembler.Spawn($"{dir}/{set}.fbx"); var root = new GameObject(name);
            try
            {
                List<Transform> tops = inst.transform.Cast<Transform>().Where(t => only == null || only.Contains(t.name) || t.name == "P_Fx_" + name).ToList(); if (tops.Count == 0) throw new InvalidOperationException($"{set}: {name}의 부품이 없다"); Vector3 origin = only == null ? Vector3.zero : tops.First(t => t.name == only[0]).localPosition;
                var special = new List<(Renderer r, int slot, Material m)>(); if (swap != null) foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true)) for (int i = 0; i < r.sharedMaterials.Length; i++) { Material m = r.sharedMaterials[i], other = m == null ? null : swap(r.name, m.name.Split('.', ' ')[0]); if (other != null) special.Add((r, i, other)); } // Paint가 이름을 지우기 전에 본다
                WeaponAssembler.Paint(inst, dir, set); foreach (var (r, slot, m) in special) { Material[] all = r.sharedMaterials; all[slot] = m; r.sharedMaterials = all; }
                Transform model = new GameObject("Model").transform; model.SetParent(root.transform, false); model.localRotation = Quaternion.Euler(0, 90, 0); foreach (Transform t in tops) { Vector3 p = t.localPosition - origin, s = t.localScale; Quaternion q = t.localRotation; t.SetParent(model, false); t.localPosition = p; t.localRotation = q; t.localScale = s; } model.localPosition = Stand * Flip(shift);
                var by = new Dictionary<string, Transform>(); foreach (Transform t in model.GetComponentsInChildren<Transform>(true)) if (t != model) by[t.name] = t; foreach (Renderer r in root.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = ShadowCastingMode.Off;
                MotionData data = json == null ? null : MachineCatalog.Bake(name, model, by, json, $"{Out}/{name}_motion.asset"); if (data == null) return root;
                var motion = root.AddComponent<PartMotion>(); motion.data = data; motion.parts = data.parts.Select(p => by[p.name]).ToArray(); motion.points = by.Where(p => p.Key.StartsWith("P_Fx")).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value).ToArray(); motion.skins = root.GetComponentsInChildren<Renderer>(true); motion.range = 30f; return root;
            }
            catch { Object.DestroyImmediate(root); throw; } finally { Object.DestroyImmediate(inst); }
        }
        private static GameObject Keep(GameObject root) { try { return PrefabUtility.SaveAsPrefabAsset(root, $"{Out}/{root.name}.prefab"); } finally { Object.DestroyImmediate(root); } }
        private static Vector3 Flip(Vector3 v) => new Vector3(-v.x, v.y, v.z);

        // ---------- 헬멧 ----------
        private static void Visors(ViewBank bank)
        {
            Material glass = Mat("M_VisorGlass", "RPG/VisorGlass"); foreach (var (slot, file, linear) in new[] { ("_BreathMap", "mark_breath", false), ("_DustMap", "mark_dust", false), ("_RainMap", "mark_rain", true), ("_CrackMap", "mark_crack", true) }) glass.SetTexture(slot, Mark($"{Fp}/visor_marks/{file}.png", linear)); EditorUtility.SetDirty(glass);
            bank.helmets = Helmets.Select(h => { string n = "visor_frame_" + h.frame; GameObject g = Gear(n, n, Read($"{Fp}/{n}/{n}.motion.json"), swap: (_, m) => m == "VisorGlass" ? glass : null); if (!g.GetComponentsInChildren<Renderer>(true).Any(r => r.name == "Glass")) throw new InvalidOperationException(n + ": Glass가 없다"); foreach (Renderer r in g.GetComponentsInChildren<Renderer>(true)) r.receiveShadows = false; return new ViewBank.Helmet { item = h.item, frame = Keep(g) }; }).ToArray(); // 제 머리 그림자가 테두리에서 깜박이지 않게
            Material off = Mat("M_PipOff", "Universal Render Pipeline/Lit"); off.SetColor("_BaseColor", new Color(.05f, .07f, .08f)); off.SetFloat("_Smoothness", .6f); EditorUtility.SetDirty(off); bank.pipOff = off;
        }

        private static Texture2D Mark(string path, bool linear)
        {
            if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) throw new FileNotFoundException("그림이 없다: " + path); TextureWrapMode wrap = path.Contains("rain") ? TextureWrapMode.Repeat : TextureWrapMode.Clamp; TextureImporterAlphaSource alpha = TextureImporterAlphaSource.FromInput;
            if (ti.sRGBTexture == linear || ti.wrapMode != wrap || ti.alphaSource != alpha || ti.alphaIsTransparency || ti.maxTextureSize != 2048) { ti.textureType = TextureImporterType.Default; ti.sRGBTexture = !linear; ti.wrapMode = wrap; ti.alphaSource = alpha; ti.alphaIsTransparency = false; ti.maxTextureSize = 2048; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); } return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // ---------- 손목 단말기 ----------
        private static void Terminal(ViewBank bank)
        {
            Material screen = Mat("M_TerminalScreen", "Universal Render Pipeline/Unlit"); screen.SetColor("_BaseColor", Color.white); EditorUtility.SetDirty(screen); var json = Read($"{Fp}/wrist_terminal/wrist_terminal.motion.json");
            bank.terminal = Keep(Gear("wrist_terminal", "wrist_terminal", json, swap: (r, m) => r == "Lid" && m == "Screen" ? screen : null));
            // json의 쉬는 자세(Blender 모델 좌표)를 팔 메시의 묶인 자세로 LowerArm_L 기준으로 바꾼다
            GameObject arms = WeaponAssembler.Spawn($"{WeaponAssembler.Gear}/hands/arms_fp/arms_fp.fbx", true);
            try
            {
                SkinnedMeshRenderer skin = arms.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(s => s.bones.Any(b => b.name == "LowerArm_L") && s.bones.Any(b => b.name == "Hand_L")); if (skin == null) throw new InvalidOperationException("팔 메시에 LowerArm_L이 없다");
                Matrix4x4 Bind(string b) => skin.sharedMesh.bindposes[Array.FindIndex(skin.bones, x => x.name == b)]; float unit = skin.sharedMesh.bounds.size.magnitude > 10f ? 100f : 1f; Matrix4x4 rest = Matrix4x4.identity; // 거울 뒤집은 축: 자리 x와 X축의 부호가 바뀐다
                rest.SetColumn(0, new Vector4(1, 0, 0, 0)); rest.SetColumn(1, new Vector4(0, 0, -1, 0)); rest.SetColumn(2, new Vector4(0, 1, 0, 0)); rest.SetColumn(3, new Vector4(-.55f, .20f, -.25f, 1)); Matrix4x4 at = Bind("LowerArm_L") * Matrix4x4.Scale(Vector3.one * unit) * rest * Matrix4x4.Rotate(Quaternion.Inverse(Stand));
                Vector3 wrist = Bind("Hand_L").inverse.MultiplyPoint3x4(Vector3.zero) / unit; float far = Vector3.Distance(wrist, new Vector3(-.55f, .20f, -.25f)); if (far > .02f) throw new InvalidOperationException($"단말기의 원점(손목 관절)이 손목에서 {far:F2}m 어긋난다. 팔의 묶인 자세를 확인한다"); // 팔 쪽으로 물러난 10~22cm는 모델 안에 있다
                bank.terminalAt = at.GetColumn(3); bank.terminalTurn = Quaternion.LookRotation(at.GetColumn(2), at.GetColumn(1)); bank.terminalScale = at.lossyScale; Debug.Log($"[View] 손목 단말기: 원점이 손목 관절에서 {far * 1000f:F0}mm");
            }
            finally { Object.DestroyImmediate(arms); }
        }

        // ---------- 들고 쓰는 물건 ----------
        private static void Hands(ViewBank bank)
        {
            var json = Read($"{Fp}/fp_props/fp_props.motion.json"); var items = (Dictionary<string, object>)json["items"]; var clips = (Dictionary<string, object>)json["clips"]; Material flame = Mat("M_Flare", "Universal Render Pipeline/Lit"); var red = new Color(1f, .28f, .16f); flame.SetColor("_BaseColor", red); flame.SetColor("_EmissionColor", red.linear * 14f); flame.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; flame.EnableKeyword("_EMISSION"); EditorUtility.SetDirty(flame);
            Handholds.Hold grip = Grip(out Vector3 tilt); var made = new List<ViewBank.Prop>();
            foreach (var (name, item) in Props)
            {
                var body = (Dictionary<string, object>)items[name]; List<string> parts = ((List<object>)body["parts"]).Cast<string>().ToList(); parts.Remove(name); parts.Insert(0, name); GameObject g = Gear("fp_props", name, Only(clips, name), parts, Vector((List<object>)body["hold"]), (_, m) => m == "EmitFlare" ? flame : null);
                var h = g.AddComponent<Handholds>(); h.style = "Injector"; h.restAt = new Vector3(.13f, -.20f, .50f); h.restTurn = tilt; h.holds = new[] { grip }; made.Add(new ViewBank.Prop { item = item, prefab = Keep(g) }); // Injector = 한 손에 드는 작은 물건의 꺼내기
            }
            bank.props = made.ToArray(); bank.flare = Flare(json, items, flame);
        }

        /// <summary>한 물건의 동작만 남긴다: 다른 물건의 신호를 뺀다.</summary>
        private static Dictionary<string, object> Only(Dictionary<string, object> clips, string name)
        {
            var mine = new Dictionary<string, object>(); foreach (var c in clips) { var b = new Dictionary<string, object>((Dictionary<string, object>)c.Value); if (b.TryGetValue("events", out object e)) b["events"] = ((List<object>)e).Where(x => (string)((List<object>)x)[2] == "Fx_" + name).ToList(); mine[c.Key] = b; } return new Dictionary<string, object> { ["clips"] = mine };
        }

        /// <summary>수류탄을 쥔 자세(HoldGrenade)에서 오른손이 물건을 쥐는 자리를 잰다. 물건은 앞을 보며 왼쪽으로 14도, 위로 14도 기울어 있다(fp_props.py).</summary>
        private static Handholds.Hold Grip(out Vector3 tilt)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab); if (asset == null) throw new InvalidOperationException("팔 프리팹이 없다. 먼저 WeaponAssembler.Build를 돌린다"); string fbx = $"{WeaponAssembler.Gear}/hands/arms_fp/arms_fp.fbx"; GameObject inst = WeaponAssembler.Spawn(fbx, true);
            try
            {
                var by = new Dictionary<string, Transform>(); foreach (Transform t in inst.GetComponentsInChildren<Transform>(true)) by[t.name] = t; if (inst.TryGetComponent(out Animation player)) Object.DestroyImmediate(player); void Strike(string pose) { AnimationClip c = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>().FirstOrDefault(x => !x.name.StartsWith("__preview") && x.name.EndsWith(pose)); if (c == null) throw new InvalidOperationException("자세가 없다: " + pose); c.SampleAnimation(inst, 0f); }
                Strike("GripRifleR"); Vector3 across = Snap(by["UpperArm_R"].position - by["UpperArm_L"].position), ahead = Snap(Vector3.ProjectOnPlane(by["Hand_R"].position + by["Hand_L"].position - by["UpperArm_R"].position - by["UpperArm_L"].position, across)); Quaternion axes = Quaternion.LookRotation(ahead, Vector3.Cross(ahead, across));
                Strike("HoldGrenade"); Quaternion lean = Stand * PartMotion.Turn(new Vector3(0, -14, 14)) * Quaternion.Inverse(Stand), back = Quaternion.Inverse(axes * lean); tilt = lean.eulerAngles; for (int i = 0; i < 3; i++) tilt[i] = Mathf.DeltaAngle(0f, tilt[i]); Transform hand = by["Hand_R"];
                return new Handholds.Hold { name = "Grip", wrist = back * (hand.position - by["P_Grenade_R"].position), hand = back * hand.rotation, toward = Vector3.left, fingers = asset.GetComponent<ArmsRig>().right.fingers.Select(f => by[f.name].localRotation).ToArray() };
            }
            finally { Object.DestroyImmediate(inst); }
        }
        private static Vector3 Snap(Vector3 v) { int k = 0; for (int i = 1; i < 3; i++) if (Mathf.Abs(v[i]) > Mathf.Abs(v[k])) k = i; Vector3 o = Vector3.zero; o[k] = Mathf.Sign(v[k]); return o; }

        /// <summary>던진 뒤 바닥에서 타는 조명탄: 뚜껑이 없고 불꽃이 켜져 있다.</summary>
        private static GameObject Flare(Dictionary<string, object> json, Dictionary<string, object> items, Material flame)
        {
            GameObject g = Gear("fp_props", "Flare_Lit", null, new List<string> { "Fp_Flare", "Fp_FlareFlame" }, default, (_, m) => m == "EmitFlare" ? flame : null); Bounds b = default; bool first = true; foreach (Renderer r in g.GetComponentsInChildren<Renderer>(true)) { if (r.name != "Fp_Flare") continue; if (first) { b = r.bounds; first = false; } else b.Encapsulate(r.bounds); }
            var box = g.AddComponent<BoxCollider>(); box.center = b.center; box.size = b.size; var body = g.AddComponent<Rigidbody>(); body.mass = .3f; body.linearDamping = .1f; body.angularDamping = 1.5f; body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic; return Keep(g);
        }

        // ---------- 조종석 ----------
        private static void Cabins(ViewBank bank)
        {
            bank.cabins = new[] { "rover", "scout", "strider" }.Select(key =>
            {
                string name = "cockpit_" + key; var json = Read($"{Fp}/{name}/{name}.motion.json"); var mount = (Dictionary<string, object>)json["mount"]; var list = new List<ViewBank.Control>();
                foreach (var c in (Dictionary<string, object>)json["controls"]) { if (!(c.Value is Dictionary<string, object> d)) continue; bool stick = d.ContainsKey("axisForward"); float max = Number(d, "max"); list.Add(new ViewBank.Control { part = c.Key, stick = stick, axis = Vector((List<object>)d[stick ? "axisForward" : "axis"]), max = max, min = d.ContainsKey("min") ? Number(d, "min") : -max }); }
                GameObject g = Gear(name, name, json); PartMotion motion = g.GetComponent<PartMotion>(); foreach (ViewBank.Control c in list) if (motion.data.Part(c.part) < 0) Add(motion, g, c.part); string replaces = (string)mount["replaces"]; var car = AssetDatabase.LoadAssetAtPath<GameObject>($"{ShipAssembler.Dir}/{mount["vehicle"]}.prefab");
                if (car == null) Debug.LogWarning($"[View] {mount["vehicle"]} 프리팹이 없다"); else { Vector3 e = Vector((List<object>)mount["eye"]), seat = car.GetComponent<RPG.World.VehicleController>().seat.localPosition; if (Vector3.Distance(seat, new Vector3(e.x, e.z, e.y)) > .03f) Debug.LogWarning($"[View] {name}: 운전석 {seat}이 모델의 눈 자리 {e}와 다르다"); if (!car.GetComponentsInChildren<Transform>(true).Any(t => t.name == replaces)) throw new InvalidOperationException($"{name}: 차에 {replaces}가 없다"); }
                return new ViewBank.Cabin { replaces = replaces, prefab = Keep(g), controls = list.ToArray() };
            }).ToArray();
        }

        /// <summary>동작에는 없고 코드만 돌리는 부품(발판)을 더한다.</summary>
        private static void Add(PartMotion motion, GameObject g, string part)
        {
            Transform t = g.GetComponentsInChildren<Transform>(true).FirstOrDefault(x => x.name == part); if (t == null) throw new InvalidOperationException($"{g.name}: 부품 {part}이 없다"); bool top = t.parent.name == "Model"; var parts = motion.data.parts.ToList();
            parts.Add(new MotionPart { name = part, pos = t.localPosition, rot = t.localRotation, scale = t.localScale, move = top ? Quaternion.Euler(-90, 0, 0) : Quaternion.identity, unit = top ? 1f : 1f / t.parent.lossyScale.x }); motion.data.parts = parts.ToArray(); motion.parts = motion.parts.Append(t).ToArray(); EditorUtility.SetDirty(motion.data);
        }

        // ---------- 도우미 ----------
        internal static Dictionary<string, object> Read(string path) => (Dictionary<string, object>)MachineCatalog.Json.Read(File.ReadAllText(path));
        private static float Number(Dictionary<string, object> d, string key) => d.TryGetValue(key, out object v) && v is double n ? (float)n : 0f;
        private static Vector3 Vector(List<object> v) => new Vector3(Convert.ToSingle(v[0]), Convert.ToSingle(v[1]), Convert.ToSingle(v[2]));
        private static Material Mat(string name, string shader)
        {
            string path = $"{Out}/{name}.mat"; Shader s = Shader.Find(shader); if (s == null) throw new InvalidOperationException("셰이더가 없다: " + shader); var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(s); AssetDatabase.CreateAsset(m, path); } else if (m.shader != s) m.shader = s; return m;
        }
    }
}
