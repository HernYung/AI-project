using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Machines;
using RPG.Player;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 움직이는 장비(gear/갈래/이름의 fbx + motion.json)를 쓸 수 있는 프리팹으로 만들고, 전시 장면을 짓고, 사진을 찍는다. 있는 것만 만든다.
    /// 뿌리는 앞 +Z(Blender의 +X), 위 +Y, 원점 = Blender 원점. 세트(부모 없는 물체 여럿)는 물건마다 나눈다. 결과: 폴더/machines/이름.prefab, 이름_motion.asset
    /// base·supply·field는 GearCatalog가 맡고, 그 가운데 motion.json이 있는 것과 포탑, tool_*만 여기서 한 번 더 만든다.
    /// 명령줄: -executeMethod RPG.EditorTools.MachineCatalog.BuildFromCommandLine (사진 폴더 RPG_SHOTS, RPG_ONLY = 이름 일부를 쉼표로. 사진은 텍스처를 모두 올리므로 RPG_ONLY로 나눠 돌릴 때만 찍고, 장면에도 그것만 놓인다)
    /// </summary>
    public static class MachineCatalog
    {
        /// <summary>환경 변수 RPG_GEAR로 다른 폴더를 주면(시험용, 텍스처 없이도 만든다) 장면도 그 옆에 둔다.</summary>
        private static readonly string Try = Environment.GetEnvironmentVariable("RPG_GEAR") ?? "", Root = Try != "" ? Try : WeaponAssembler.Gear;
        public static readonly string ScenePath = Try != "" ? Try + "/MachineCatalog.unity" : "Assets/Scenes/MachineCatalog.unity";
        private static readonly string[] Skip = { "arms", "hands", "data", "fx", "fp" }, Old = { "base", "supply", "field" };
        /// <summary>입거나 끼우는 것: 움직임만 붙이고 쓰임은 붙이지 않는다.</summary>
        private static readonly string[] Worn = { "wear", "mods", "parts" };
        /// <summary>군체의 것과 사람의 흔적: 움직임만 있고 사람이 다루지 않는다. 군체의 체력과 싸움은 CreatureAssembler가 붙인다.</summary>
        private static bool Still(string group, string dir) => group == "hive" || group == "people" && !dir.EndsWith("/cryo_pod_states");
        /// <summary>물건 이름이 json에 없는 세트: 물건마다 맨 위 부품(붙은 것은 +).</summary>
        private static readonly Dictionary<string, string> Told = new Dictionary<string, string>
        {
            ["camp_life"] = "Camp_Bag Camp_BagRoll Camp_Board Camp_Chair Camp_Dishes Camp_Flag+Flag_Cloth Camp_Lamp+Lamp_Crank Camp_Line+Line_Shirt+Line_SockA+Line_SockB+Line_Towel+Line_Trousers Camp_Overalls Camp_Photo Camp_Plant Camp_Recorder+ReelA+ReelB Camp_Stove+Stove_Flame+Stove_Kettle+Stove_Knob+Stove_Lid Camp_ToolRoll",
            ["cryo_crew"] = "Crew_A Crew_B Crew_C Crew_D",
        };
        private static readonly string[] Clips = { "Idle", "Work", "Start", "Stop", "Open", "Deploy", "Use", "Fire", "Reload", "Break", "Walk", "Fly", "Turn" };
        private static readonly string[] Main = { "Open", "Work", "Use", "Fire", "Walk", "Fly", "Deploy", "Start", "Turn", "Reload", "Break", "Idle" };
        private static readonly string Only = Environment.GetEnvironmentVariable("RPG_ONLY") ?? "";

        // ---------- 만들기 ----------
        [MenuItem("RPG/기계 프리팹 만들기")]
        public static void Build()
        {
            AssetDatabase.Refresh(); int made = 0, same = 0; var failed = new List<string>(); string[] only = Only.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries); Directory.CreateDirectory(Notes);
            foreach (string dir in Folders().Where(d => only.Length == 0 || only.Any(d.Contains)))
            {
                string stamp = Stamp(dir), note = $"{Notes}/{dir.Replace('/', '_').Replace(':', '_')}.txt"; if (File.Exists(note)) { string[] was = File.ReadAllLines(note); if (was[0] == stamp && was.Skip(1).All(File.Exists)) { same++; continue; } }
                try { var paths = BuildSet(dir).Select(AssetDatabase.GetAssetPath).ToList(); made += paths.Count; File.WriteAllLines(note, paths.Prepend(stamp)); } catch (Exception e) { failed.Add(dir); Debug.LogError($"[Machine] {dir} 실패: {e.Message}\n{e.StackTrace}"); }
                AssetDatabase.SaveAssets(); EditorUtility.UnloadUnusedAssetsImmediate(); // 세트마다 내린다. 다 쥐고 있으면 텍스처가 8GB를 넘는다
            }
            AssetDatabase.SaveAssets(); EditorUtility.UnloadUnusedAssetsImmediate(); Debug.Log($"[Machine] 프리팹 {made}개, 바뀌지 않아 건너뜀 {same}세트, 실패 {failed.Count}: {string.Join(", ", failed)}");
        }

        /// <summary>모델 폴더와 만드는 코드가 그대로인지 견주는 표시. 모두 다시 만들려면 Library/MachineCatalog를 지운다.</summary>
        private const string Notes = "Library/MachineCatalog";
        private static string Stamp(string dir) => string.Join("|", Directory.GetFiles(dir).Where(f => !f.EndsWith(".meta") && !f.EndsWith(".mat")).Concat(new[] { "MachineCatalog", "WeaponAssembler", "HandGripBaker" }.Select(c => $"Assets/Scripts/Editor/{c}.cs")).OrderBy(f => f, StringComparer.Ordinal).Select(f => $"{Path.GetFileName(f)}:{new FileInfo(f).Length}:{File.GetLastWriteTimeUtc(f).Ticks}"));

        private static IEnumerable<string> Folders()
        {
            foreach (string group in Directory.GetDirectories(Root).Select(Path.GetFileName).Where(g => !Skip.Contains(g)))
                foreach (string dir in Directory.GetDirectories($"{Root}/{group}").Select(d => d.Replace('\\', '/')))
                {
                    string id = Path.GetFileName(dir); if (!File.Exists($"{dir}/{id}.fbx") || Try == "" && !File.Exists($"{dir}/{id}_mask.png")) continue; // 아직 넣는 중
                    if (Try != "" || !Old.Contains(group) || File.Exists($"{dir}/{id}.motion.json") || id.StartsWith("turret_") || id.StartsWith("tool_")) yield return dir;
                }
        }

        /// <summary>만들어 둔 프리팹 전부.</summary>
        internal static IEnumerable<string> Paths() => Directory.GetDirectories(Root, "machines", SearchOption.AllDirectories).Where(d => !Skip.Any(s => d.Replace('\\', '/').StartsWith($"{Root}/{s}/"))).SelectMany(d => Directory.GetFiles(d, "*.prefab")).Select(p => p.Replace('\\', '/'));
        public static List<GameObject> All() => Paths().Select(AssetDatabase.LoadAssetAtPath<GameObject>).Where(p => p != null).ToList();
        internal static string GroupOf(GameObject p) => AssetDatabase.GetAssetPath(p).Split('/')[4];

        internal static List<GameObject> BuildSet(string dir, bool paint = true)
        {
            string id = Path.GetFileName(dir), outDir = $"{dir}/machines"; Directory.CreateDirectory(outDir); GameObject inst = WeaponAssembler.Spawn($"{dir}/{id}.fbx"); var made = new List<GameObject>();
            try
            {
                if (paint && File.Exists($"{dir}/{id}_mask.png")) WeaponAssembler.Paint(inst, dir, id); string json = $"{dir}/{id}.motion.json"; var motion = File.Exists(json) ? (Dictionary<string, object>)Json.Read(File.ReadAllText(json)) : null; if (motion != null && !motion.ContainsKey("clips")) motion["clips"] = new Dictionary<string, object>(); // 물건 이름만 적힌 세트
                if (Told.TryGetValue(id, out string told)) { motion ??= new Dictionary<string, object> { ["clips"] = new Dictionary<string, object>() }; motion["items"] = told.Split(' ').ToDictionary(i => i.Split('+')[0], i => (object)new Dictionary<string, object> { ["parts"] = i.Split('+').Cast<object>().ToList() }); }
                if (motion != null) { var names = new HashSet<string>(inst.GetComponentsInChildren<Transform>(true).Select(t => t.name)); foreach (var c in (Dictionary<string, object>)motion["clips"]) foreach (string part in ((Dictionary<string, object>)((Dictionary<string, object>)c.Value)["tracks"]).Keys) if (!names.Contains(part)) Debug.LogError($"[Machine] {id}/{c.Key}: 부품 {part}이 FBX에 없다"); }
                foreach (var (name, tops) in Items(inst.transform, id, motion))
                {
                    var root = new GameObject(name);
                    try { Assemble(root, name, tops, motion, dir, outDir); made.Add(PrefabUtility.SaveAsPrefabAsset(root, $"{outDir}/{name}.prefab")); } finally { Object.DestroyImmediate(root); }
                }
            }
            finally { if (inst != null) Object.DestroyImmediate(inst); }
            return made;
        }

        /// <summary>면을 덜 줄일 부품(음수일수록 원래 모양을 오래 지킨다). PartsLodShots 사진을 보고 정한다.</summary>
        private static readonly Dictionary<string, float> Firm = new Dictionary<string, float> { };
        private static readonly string[] SetNames = { "kit_", "parts_", "mods_" };
        /// <summary>맨 위 물체들이 서로 붙어 있으면(틈이 전체 크기의 15% 안) 부모 없이 내보낸 한 물건이다(레이저 울타리). 세트의 물건은 떨어져 있다.</summary>
        private static bool Together(List<Transform> tops)
        {
            var left = tops.Select(t => WeaponAssembler.BoundsOf(t, null)).ToList(); Bounds all = left[0]; foreach (Bounds b in left) all.Encapsulate(b); var near = new List<Bounds> { left[0] }; left.RemoveAt(0);
            for (int i = 0; i < near.Count; i++) { Bounds wide = near[i]; wide.Expand(all.size.magnitude * .3f); for (int k = left.Count - 1; k >= 0; k--) if (wide.Intersects(left[k])) { near.Add(left[k]); left.RemoveAt(k); } } return left.Count == 0;
        }

        /// <summary>맨 위 물체를 물건으로 묶는다. 메시가 있는 맨 위 물체가 하나면 그것이 물건. 여럿이면 세트: 이름이 앞부분까지 같은 것(Kit_Box와 Kit_BoxLid)은 한 물건이다.</summary>
        private static List<(string name, List<Transform> tops)> Items(Transform inst, string id, Dictionary<string, object> motion)
        {
            if (inst.GetComponent<MeshFilter>() != null) throw new InvalidOperationException("맨 위 물체가 합쳐져 들어왔다. preserveHierarchy를 확인한다");
            var tops = inst.Cast<Transform>().ToList(); var solid = tops.Where(t => t.GetComponentInChildren<MeshFilter>() != null).ToList();
            if (solid.Count == 0) throw new InvalidOperationException("메시가 없다"); if (solid.Count == 1) return new List<(string, List<Transform>)> { (id, tops) };
            if ((motion == null || !motion.ContainsKey("items")) && !SetNames.Any(id.StartsWith) && Together(solid)) return new List<(string, List<Transform>)> { (id, tops) };
            var list = new List<(string name, List<Transform> tops)>();
            if (motion != null && motion.TryGetValue("items", out object told)) // 세트가 물건을 적어 두었으면 그대로
                foreach (var item in (Dictionary<string, object>)told) { var names = item.Value is Dictionary<string, object> say && say.TryGetValue("parts", out object parts) ? ((List<object>)parts).Cast<string>().ToList() : new List<string> { item.Key }; var mine = solid.Where(t => names.Contains(t.name)).OrderBy(t => t.name == item.Key ? 0 : 1).ToList(); if (mine.Count > 0) { list.Add((item.Key, mine)); solid = solid.Except(mine).ToList(); } }
            var taken = list.SelectMany(i => i.tops).ToList();
            foreach (Transform t in solid.OrderBy(t => t.name.Length)) { int at = list.FindIndex(i => t.name.StartsWith(id.StartsWith("mods_") ? i.name + "_" : i.name)); if (at >= 0) list[at].tops.Add(t); else list.Add((t.name, new List<Transform> { t })); }
            foreach (Transform p in tops.Except(solid).Except(taken)) { int at = -1; for (int i = 0; i < list.Count; i++) if (p.name.Contains(list[i].name) && (at < 0 || list[i].name.Length > list[at].name.Length)) at = i; if (at < 0) at = list.IndexOf(list.OrderBy(i => (i.tops[0].position - p.position).sqrMagnitude).First()); list[at].tops.Add(p); } // 기준점은 이름이나 가까운 것으로
            return list;
        }

        private static void Assemble(GameObject root, string name, List<Transform> tops, Dictionary<string, object> json, string dir, string outDir)
        {
            string group = Path.GetFileName(Path.GetDirectoryName(dir)), low = name.ToLowerInvariant(); Vector3 origin = name == Path.GetFileName(dir) ? Vector3.zero : tops[0].position;
            var model = new GameObject("Model").transform; model.SetParent(root.transform, false); model.localRotation = Quaternion.Euler(0, 90, 0);
            foreach (Transform t in tops) { Vector3 p = t.localPosition - origin, s = t.localScale; Quaternion r = t.localRotation; t.SetParent(model, false); t.localPosition = p; t.localRotation = r; t.localScale = s; } // 부모는 원점에 있는 배율 1의 빈 뿌리였다
            var by = new Dictionary<string, Transform>(); foreach (Transform t in model.GetComponentsInChildren<Transform>(true)) if (t != model) by[t.name] = t;
            Bounds b = WeaponAssembler.BoundsOf(root.transform, null); if (b.size.magnitude < .02f || b.size.magnitude > (group == "landmarks" ? 500f : 80f)) throw new InvalidOperationException($"{name}: 크기가 {b.size}m다");

            if (Firm.TryGetValue(name, out float firm)) foreach (Renderer r in root.GetComponentsInChildren<Renderer>()) r.meshLodSelectionBias = firm;
            MotionData data = Bake(name, model, by, json, $"{outDir}/{name}_motion.asset"); PartMotion motion = null; bool Has(string c) => data != null && data.Find(c) >= 0;
            if (data != null)
            {
                motion = root.AddComponent<PartMotion>(); motion.data = data; motion.parts = data.parts.Select(p => by[p.name]).ToArray(); motion.points = FxPoints(by); motion.skins = root.GetComponentsInChildren<Renderer>(); motion.range = Mathf.Clamp(b.size.magnitude * 25f, 40f, 220f); motion.reach = b.extents.magnitude + b.center.magnitude + 2.5f;
            }
            bool sways = Still(group, dir) || low.StartsWith("path_bridge"), worn = Worn.Contains(group) || sways, turret = !worn && (by.ContainsKey("Yaw") || low.StartsWith("turret_")) && by.Keys.Any(k => k.StartsWith("P_Muzzle")), robot = !worn && (Has("Walk") || Has("Fly")), held = !turret && !robot && (low.StartsWith("tool_") || low.StartsWith("melee_") || group == "tools" && b.size.magnitude < 1.9f && !by.Keys.Any(k => k.StartsWith("P_Use")));
            if (motion != null && sways) motion.idles = Has("Idle"); /* 밧줄다리는 흔들릴 뿐 켜고 끌 것이 없다 */ if (name == "cryo_pod_states") foreach (string off in new[] { "Glass_Heavy", "Sign_Off", "Sign_Warn", "Strips_Warn" }) by[off].gameObject.SetActive(false); // 상태 조각이 겹쳐 있다: 비어 있고 멀쩡한 모습이 기본
            Collider[] solids = low.StartsWith("hive_creep") ? Array.Empty<Collider>() : Collide(root, model, b, motion, held); if (motion != null && !held && !robot) motion.solids = solids.Where(c => !motion.idles && motion.parts.Any(p => c.transform.IsChildOf(p))).ToArray(); Fade(root, b); string title = Title(name);
            if (held) MakeTool(root, name, title, low, by, motion, solids, b);
            else if (robot) MakeRobot(root, name, low, title, by, motion, b, json, Has("Fly"), outDir);
            else if (motion != null && !worn)
            {
                var m = root.AddComponent<Machine>(); m.title = title; m.motion = motion; m.startsOn = turret || data.clips.All(c => c.name == "Idle"); m.runs = low.StartsWith("bld_"); m.maxHealth = turret || Has("Break") ? 250f + b.size.magnitude * 100f : 0f; Glows(root, out m.glows, out m.glowSlots);
            }
            if (turret) MakeTurret(root, name, low, by, motion, outDir, b);
            bool dome = low.Contains("shield_generator"), holo = by.ContainsKey("Holo"); if ((dome || holo) && root.TryGetComponent(out Machine host)) { var fx = root.AddComponent<MachineFx>(); fx.machine = host; if (dome) { fx.shield = b.size.magnitude * 1.2f; fx.center = Vector3.up * b.extents.y; } if (holo) fx.hologram = by["Holo"].gameObject; }
            Debug.Log($"[Machine] {group}/{name}: 크기 {b.size:F2}m, 부품 {(data == null ? 0 : data.parts.Length)}, 동작 {(data == null ? "없음" : string.Join("·", data.clips.Select(c => c.name)))}, 쓰임 {string.Join("·", root.GetComponents<MonoBehaviour>().Where(c => !(c is PartMotion)).Select(c => c.GetType().Name))}");
        }

        private static readonly (string key, string title)[] Titles =
        {
            ("bunker", "벙커"), ("command", "지휘소"), ("comm_tower", "통신탑"), ("fuel_depot", "연료 저장소"), ("watchtower", "감시탑"), ("silo", "저장고"), ("reactor", "원자로"), ("chem_lab", "화학 실험대"), ("charging", "충전소"), ("decoy", "미끼 투사기"), ("recycler", "재활용기"), ("research", "연구대"), ("radar", "레이더"), ("repair_station", "수리소"), ("shield_generator", "방어막 발생기"), ("siren", "경보기"), ("teleport", "순간이동기"), ("weapon_bench", "무기 작업대"), ("laser_fence", "레이저 울타리"), ("med_pod", "치료 캡슐"), ("hydroponic", "수경 재배기"), ("drink", "음료 기계"), ("fridge", "냉장고"), ("chair", "의자"), ("desk", "책상"), ("builder", "건설 도구"), ("mule", "짐꾼 로봇"), ("crawler", "정찰 로봇"), ("sentry", "경비 로봇"),
            ("cryo_pod", "동면 장치"), ("lost_pod", "탈출 캡슐"), ("turret", "포탑"), ("airlock", "에어록"), ("door", "문"), ("gate", "출입문"), ("hatch", "해치"), ("elevator", "승강기"), ("lift", "승강기"), ("crate", "상자"), ("chest", "상자"), ("locker", "사물함"), ("bunk", "침대"), ("bed", "침대"), ("drone", "드론"), ("robot", "로봇"), ("walker", "보행 로봇"),
            ("inject", "치료 주입기"), ("extinguish", "소화기"), ("flashlight", "손전등"), ("lamp", "전등"), ("lantern", "전등"), ("jackhammer", "천공기"), ("miner", "채광기"), ("drill", "천공기"), ("welder", "용접기"), ("cutter", "절단기"), ("scanner", "탐지기"), ("binocular", "쌍안경"), ("breaker", "파쇄기"), ("grapple", "갈고리 발사기"), ("hacker", "해킹 단말기"), ("medbeam", "치료 광선기"), ("tool_repair", "수리 도구"), ("sampler", "시료 채취기"), ("shovel", "접이식 삽"), ("mortar", "자동 박격포"), ("barrack", "막사"), ("greenhouse", "온실"), ("workshop", "작업장"), ("crusher", "광석 분쇄기"), ("assembler", "조립 로봇팔"), ("axe", "도끼"), ("furnace", "용광로"), ("smelter", "용광로"), ("press", "압착기"), ("generator", "발전기"), ("pump", "펌프"), ("crane", "기중기"),
        };
        /// <summary>모형 이름을 화면에 쓸 이름으로. 표에 없으면 이름 그대로.</summary>
        private static string Title(string name) { string low = name.ToLowerInvariant(); foreach (var (key, title) in Titles) if (low.Contains(key)) return title; return name.Replace('_', ' '); }

        // ---------- 동작 굽기 ----------
        /// <summary>json의 동작 가운데 이 물건의 부품만 골라 굽는다. Yaw·Pitch는 동작이 없어도 넣는다(코드가 돌린다). 넣을 것이 없으면 null.</summary>
        internal static MotionData Bake(string name, Transform model, Dictionary<string, Transform> by, Dictionary<string, object> json, string path)
        {
            var clips = new List<(string name, Dictionary<string, object> body)>(); var used = new List<string>(); Dictionary<string, object> own = null; if (json != null && json.TryGetValue("items", out object told) && ((Dictionary<string, object>)told).TryGetValue(name, out object item) && item is Dictionary<string, object> mineOnly && mineOnly.TryGetValue("clips", out object each)) own = (Dictionary<string, object>)each; // 세트 안 물건마다 길이와 신호가 다르다. 적지 않았으면 함께 쓰는 동작 그대로
            if (json != null) foreach (var c in (Dictionary<string, object>)json["clips"])
            {
                var body = (Dictionary<string, object>)c.Value; var mine = ((Dictionary<string, object>)body["tracks"]).Keys.Where(by.ContainsKey).ToList(); if (mine.Count == 0) continue;
                if (own != null) { if (!own.TryGetValue(c.Key, out object o)) continue; body = new Dictionary<string, object>(body); foreach (var kv in (Dictionary<string, object>)o) if (kv.Key == "length" || kv.Key == "loop" || kv.Key == "events") body[kv.Key] = kv.Value; } used.AddRange(mine);
               
                string clip = Clips.Contains(c.Key) ? c.Key : Clips.FirstOrDefault(k => c.Key.EndsWith("_" + k) || c.Key.StartsWith(k + "_")) ?? c.Key; if (clips.Any(x => x.name == clip)) clip = c.Key; clips.Add((clip, body)); // 세트는 Kit_Open처럼 적기도 한다
            }
            foreach (string k in new[] { "Yaw", "Pitch" }) if (by.ContainsKey(k)) used.Add(k); used = used.Distinct().ToList(); if (used.Count == 0) return null;
            var data = AssetDatabase.LoadAssetAtPath<MotionData>(path); if (data == null) { data = ScriptableObject.CreateInstance<MotionData>(); AssetDatabase.CreateAsset(data, path); }
            data.parts = used.Select(k => { Transform t = by[k]; bool top = t.parent == model; return new MotionPart { name = k, pos = t.localPosition, rot = t.localRotation, scale = t.localScale, move = top ? Quaternion.Euler(-90, 0, 0) : Quaternion.identity, unit = top ? 1f : 1f / t.parent.lossyScale.x }; }).ToArray();
            string[] marks = FxPoints(by).Select(t => t.name).ToArray(); data.clips = clips.Select(c => Clip(name, c.name, c.body, used, by, marks)).ToArray(); EditorUtility.SetDirty(data); return data;
        }

        private static MotionClip Clip(string item, string name, Dictionary<string, object> body, List<string> used, Dictionary<string, Transform> by, string[] marks)
        {
            var cues = Lists(body, "events"); return new MotionClip
            {
                name = name, length = Num(body["length"]), loop = body.TryGetValue("loop", out object loop) && loop is bool on && on,
                tracks = ((Dictionary<string, object>)body["tracks"]).Where(t => by.ContainsKey(t.Key)).Select(t => Track(used.IndexOf(t.Key), (Dictionary<string, object>)t.Value)).ToArray(), cueAt = cues.Select(e => Num(e[0])).ToArray(),
                cues = cues.Select(e => Enum.TryParse((string)e[1], true, out FxCue q) ? q : throw new InvalidOperationException($"{item}/{name}: 모르는 신호 {e[1]}")).ToArray(),
                cuePoint = cues.Select((e, i) => { int at = e.Count > 2 && e[2] is string p ? Array.FindIndex(marks, m => m == p || m == "P_" + p) : -1; return at >= 0 ? at : marks.Length > 0 ? i % marks.Length : 0; }).ToArray(),
            };
        }

        private static MotionTrack Track(int part, Dictionary<string, object> t)
        {
            var track = new MotionTrack { part = part, linear = t.TryGetValue("ease", out object e) && (string)e == "linear" };
            void Keys(string kind, out float[] at, out Vector3[] v) { var k = Lists(t, kind); at = k.Select(x => Num(x[0])).ToArray(); v = k.Select(x => { var p = (List<object>)x[1]; return new Vector3(Num(p[0]), Num(p[1]), Num(p[2])); }).ToArray(); }
            Keys("pos", out track.posAt, out track.pos); Keys("rot", out track.rotAt, out track.rot); Keys("scale", out track.scaleAt, out track.scale); return track;
        }

        private static List<List<object>> Lists(Dictionary<string, object> d, string key) => d.TryGetValue(key, out object o) && o is List<object> l ? l.Cast<List<object>>().ToList() : new List<List<object>>();
        private static float Num(object o) => Convert.ToSingle(o, CultureInfo.InvariantCulture);
        private static Transform[] FxPoints(Dictionary<string, Transform> by) => by.Where(p => p.Key.StartsWith("P_Fx")).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value).ToArray();

        // ---------- 콜라이더, 컬링 ----------
        /// <summary>손에 드는 것은 상자 하나, 나머지는 부품마다 모양 그대로. 아주 작은 움직이는 부품은 뺀다.</summary>
        private static Collider[] Collide(GameObject root, Transform model, Bounds b, PartMotion motion, bool held)
        {
            if (held || b.size.magnitude < .5f) { var c = root.AddComponent<BoxCollider>(); c.center = b.center; c.size = Vector3.Max(b.size, Vector3.one * .06f); return new Collider[] { c }; }
            var list = new List<Collider>();
            foreach (MeshFilter f in model.GetComponentsInChildren<MeshFilter>())
            {
                if (motion != null && Leaves(motion, f.transform)) continue; bool moves = motion != null && motion.parts.Any(p => f.transform.IsChildOf(p)); if (moves && f.GetComponent<MeshRenderer>().bounds.size.magnitude < .15f) continue;
                var c = f.gameObject.AddComponent<MeshCollider>(); c.sharedMesh = f.sharedMesh; list.Add(c);
            }
            return list.ToArray();
        }

        /// <summary>쏠 때 멀리 날아가는 부품(발사관 속 미사일). 진짜 탄이 여기에 걸리지 않게 콜라이더를 붙이지 않는다.</summary>
        private static bool Leaves(PartMotion m, Transform t) => m.data.clips.Any(c => c.name == "Fire" && c.tracks.Any(k => t.IsChildOf(m.parts[k.part]) && k.pos.Any(p => p.magnitude > 1.5f)));

        private static void Fade(GameObject root, Bounds b)
        {
            float size = b.size.magnitude, faces = root.GetComponentsInChildren<MeshFilter>(true).Sum(f => Enumerable.Range(0, f.sharedMesh.subMeshCount).Sum(i => (float)f.sharedMesh.GetIndexCount(i))) / 3f; // 작은데 촘촘한 것(우주복, 크루)은 일찍 끈다
            var g = root.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(size < 6f && faces > 15000f ? .035f : size > 3f ? .006f : .012f, root.GetComponentsInChildren<Renderer>()) }); g.RecalculateBounds();
        }

        /// <summary>발광 재질 자리를 모은다(꺼지면 어둡게).</summary>
        private static void Glows(GameObject root, out Renderer[] at, out int[] slots)
        {
            var r = new List<Renderer>(); var s = new List<int>(); foreach (Renderer x in root.GetComponentsInChildren<Renderer>()) for (int i = 0; i < x.sharedMaterials.Length; i++) if (x.sharedMaterials[i] != null && x.sharedMaterials[i].name.StartsWith("M_Emit")) { r.Add(x); s.Add(i); }
            at = r.ToArray(); slots = s.ToArray();
        }

        // ---------- 쓰임 ----------
        private static Transform Point(GameObject root, Transform from, string name, Transform parent = null) { var p = new GameObject(name).transform; p.SetPositionAndRotation(from.position, root.transform.rotation); p.SetParent(parent != null ? parent : root.transform, true); return p; }

        private static void MakeTurret(GameObject root, string name, string low, Dictionary<string, Transform> by, PartMotion motion, string outDir, Bounds b)
        {
            var t = root.AddComponent<GunTurret>(); t.motion = motion; t.machine = root.GetComponent<Machine>(); t.yaw = motion.data.Part("Yaw"); t.pitch = motion.data.Part("Pitch"); Transform yaw = by.TryGetValue("Yaw", out Transform y) ? y : root.transform, pitch = by.TryGetValue("Pitch", out Transform p) ? p : yaw;
            var marks = by.Where(k => k.Key.StartsWith("P_Muzzle")).OrderBy(k => k.Key, StringComparer.Ordinal).Select(k => k.Value).ToList();
            foreach (Transform m in marks) if (!m.IsChildOf(pitch)) Debug.LogWarning($"[Machine] {name}: {m.name}이 {pitch.name}의 자식이 아니다. 그 부품에 붙여 쓴다");
            t.muzzles = marks.Select(m => Point(root, m, "Point_" + m.name.Substring(2), m.IsChildOf(pitch) ? m.parent : pitch)).ToArray(); Vector3 mid = marks.Aggregate(Vector3.zero, (a, m) => a + m.position) / marks.Count; t.muzzleAt = new Vector3(mid.x - yaw.position.x, mid.y - pitch.position.y, mid.z - pitch.position.z); float rise = Mathf.Atan2(t.muzzleAt.y, t.muzzleAt.z) * Mathf.Rad2Deg; if (rise > 35f && low.Contains("mortar")) t.tilt = rise; Followers(t);
            if (t.yaw >= 0 && t.tilt <= 0f && t.muzzleAt.z < Mathf.Abs(t.muzzleAt.x) + Mathf.Abs(t.muzzleAt.y)) Debug.LogWarning($"[Machine] {name}: 총구가 앞(+X)에 있지 않다 {t.muzzleAt:F2}"); t.gun = GunData(name, low, outDir); t.turnSpeed = Mathf.Lerp(180f, 70f, b.size.magnitude / 8f);
        }

        /// <summary>Pitch와 같은 시각에 열쇠를 찍은 부품은 포신을 미는 막대다. 두 각의 짝을 모아 곡선으로 만들고, 든 각도 그 안으로 묶는다.</summary>
        private static void Followers(GunTurret t)
        {
            if (t.pitch < 0) return; var pairs = new SortedDictionary<int, SortedDictionary<int, float>>();
            foreach (MotionClip c in t.motion.data.clips)
            {
                MotionTrack p = c.tracks.FirstOrDefault(x => x.part == t.pitch); if (p == null || p.rot.Length < 10) continue;
                foreach (MotionTrack f in c.tracks) if (f.part != t.pitch && f.part != t.yaw && f.linear && f.rot.Length == p.rot.Length && f.rot.All(v => Mathf.Abs(v.x) + Mathf.Abs(v.z) < .01f)) { if (!pairs.TryGetValue(f.part, out var map)) pairs[f.part] = map = new SortedDictionary<int, float>(); for (int i = 0; i < p.rot.Length; i++) map[Mathf.RoundToInt(p.rot[i].y)] = f.rot[i].y; }
            }
            if (pairs.Count == 0) return; t.followers = pairs.Keys.ToArray(); t.follow = pairs.Values.Select(m => { var curve = new AnimationCurve(m.Select(k => new Keyframe(k.Key, k.Value)).ToArray()); for (int i = 0; i < curve.length; i++) curve.SmoothTangents(i, 0f); return curve; }).ToArray(); t.pitchUp = -pairs.Values.Max(m => m.Keys.First()); t.pitchDown = pairs.Values.Min(m => m.Keys.Last());
        }

        /// <summary>포탑 총 수치. 없을 때만 만든다.</summary>
        private static WeaponData GunData(string name, string low, string outDir)
        {
            string path = $"{outDir}/{name}_gun.asset"; var d = AssetDatabase.LoadAssetAtPath<WeaponData>(path); if (d != null) return d; bool Any(params string[] k) => k.Any(low.Contains);
            d = ScriptableObject.CreateInstance<WeaponData>(); d.id = name; d.displayName = Title(name); d.mode = FireMode.Auto; d.damage = 18f; d.rpm = 420f; d.speed = 850f; d.range = 90f; d.spreadAim = .5f;
            if (Any("flame", "fire")) { d.shot = ShotKind.Flame; d.damageType = DamageType.Fire; d.damage = 8f; d.rpm = 500f; d.range = 13f; d.status = StatusKind.Burning; d.statusSeconds = 3f; d.statusPerSecond = 10f; d.loudness = .6f; }
            else if (Any("arc", "tesla", "shock", "volt")) { d.shot = ShotKind.Arc; d.damageType = DamageType.Shock; d.damage = 45f; d.rpm = 60f; d.range = 26f; d.status = StatusKind.Stunned; d.statusSeconds = 1.2f; }
            else if (Any("missile", "rocket", "mortar", "launcher"))
            {
                d.shot = ShotKind.Launch; d.damageType = DamageType.Blast; d.rpm = 30f; d.range = 110f; d.projectile = AssetDatabase.LoadAssetAtPath<GrenadeData>($"{WeaponAssembler.DataDir}/G_{(Any("mortar") ? "round_40" : "rocket")}.asset"); if (d.projectile == null) throw new InvalidOperationException("탄 데이터가 없다. WeaponAssembler를 먼저 돌린다");
            }
            else if (Any("drone")) { d.damage = 11f; d.rpm = 360f; d.range = 28f; d.spreadAim = 1.2f; d.loudness = .7f; }
            else if (Any("rail", "cannon", "heavy")) { d.damage = 140f; d.rpm = 40f; d.speed = 1800f; d.range = 160f; d.spreadAim = .1f; d.pierce = 2; d.mode = FireMode.Charge; }
            AssetDatabase.CreateAsset(d, path); return d;
        }

        private static void MakeRobot(GameObject root, string name, string low, string title, Dictionary<string, Transform> by, PartMotion motion, Bounds b, Dictionary<string, object> json, bool flies, string outDir)
        {
            var r = root.AddComponent<Robot>(); r.title = title; r.motion = motion; r.flies = flies; r.height = b.size.y; r.length = b.size.z; r.radius = Mathf.Max(.15f, Mathf.Min(b.size.x, b.size.z) * .5f); r.gap = 1.6f + b.extents.z + r.radius * .5f; r.altitude = flies ? 1.7f + b.extents.y : 0f;
            if (flies && json.TryGetValue("hover", out object hover)) r.altitude = Num(hover); // 부서질 때 떨어지는 높이와 같아야 바닥에 닿는다
            var guns = by.Where(k => k.Key.StartsWith("P_Muzzle")).OrderBy(k => k.Key, StringComparer.Ordinal).ToList(); if (guns.Count > 0) { r.muzzles = guns.Select(k => Point(root, k.Value, "Point_" + k.Key.Substring(2), k.Value.parent)).ToArray(); r.gun = GunData(name, low, outDir); }
            foreach (var kv in json) if (kv.Value is double v && v > .05 && kv.Key.ToLowerInvariant().Contains("speed")) r.walkSpeed = (float)v; r.topSpeed = flies ? 8f : Mathf.Max(r.walkSpeed * 2.2f, 3.5f);
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = CreatureWorld.Layer; // 제 발밑을 살필 때 제 몸이 걸리지 않게
        }

        private static void MakeTool(GameObject root, string name, string title, string low, Dictionary<string, Transform> by, PartMotion motion, Collider[] solids, Bounds b)
        {
            var t = root.AddComponent<HeldTool>(); t.title = title; t.motion = motion; t.solids = solids; t.rest = -b.min.y + .01f; bool Any(params string[] k) => k.Any(low.Contains);
            t.kind = low.StartsWith("melee_") ? HeldTool.Kind.Melee : Any("inject", "med", "syringe", "stim") ? HeldTool.Kind.Medic : Any("extinguish") ? HeldTool.Kind.Extinguisher : Any("light", "lamp", "lantern") ? HeldTool.Kind.Lamp : Any("binoc", "scope") ? HeldTool.Kind.Binocular : Any("hack") ? HeldTool.Kind.Hacker : Any("weld", "repair") ? HeldTool.Kind.Welder : Any("scan", "detect", "survey") ? HeldTool.Kind.Scanner : Any("sampl") ? HeldTool.Kind.Extractor : Any("mine", "drill", "jackhammer", "pick") ? HeldTool.Kind.Miner : Any("axe", "cut", "saw", "hammer", "wrench", "blade", "shovel", "crowbar", "spread", "break") ? HeldTool.Kind.Melee : HeldTool.Kind.Other;
            if (t.kind == HeldTool.Kind.Medic) t.charges = 4; if (t.kind == HeldTool.Kind.Melee) t.power = 45f; t.tip = new[] { "P_Muzzle", "P_Tip", "P_Tool", "P_Fx" }.Select(k => by.FirstOrDefault(p => p.Key.StartsWith(k)).Value).FirstOrDefault(p => p != null);
            if (t.tip == null) { t.tip = new GameObject("Point_Tip").transform; t.tip.SetParent(root.transform, false); t.tip.localPosition = new Vector3(b.center.x, b.center.y, b.max.z); }
            if (t.kind == HeldTool.Kind.Lamp) { var l = Point(root, t.tip, "Beam").gameObject.AddComponent<Light>(); l.type = LightType.Spot; l.spotAngle = 62f; l.innerSpotAngle = 25f; l.range = 35f; l.intensity = 14f; l.color = new Color(.9f, .95f, 1f); l.shadows = LightShadows.Soft; l.enabled = false; t.lamp = l; if (low.Contains("flashlight")) TorchBeam.Fit(l); }
            foreach (var part in by) if (low == "melee_knife" && part.Key.Contains("Sheath")) part.Value.gameObject.SetActive(false); // 뽑아 든 칼 옆에 칼집이 떠 있지 않게
            if (AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab) != null) HandGripBaker.Item(root, name); // 새로 조립하면 손 자리가 지워지므로 여기서 다시 굽는다
        }

        // ---------- 전시 장면 ----------
        public static void Scene(List<GameObject> items)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab)); Material dark = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f);
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Ground"; floor.transform.localScale = new Vector3(80, 1, 80); floor.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Ground", new Color32(104, 96, 84, 255), .1f);
            float z = 6f; var shots = new List<(string name, Bounds b)>();
            foreach (var group in items.GroupBy(GroupOf))
            {
                float x = 0, deep = 0; Bounds row = default; bool first = true; int part = 0; bool small = group.All(p => WeaponAssembler.BoundsOf(p.transform, null).size.magnitude < 2f); float limit = small ? 9f : 40f, space = small ? .5f : 2f;
                void Close() { if (!first) shots.Add(($"machine_{group.Key}_{part++}", row)); z += deep + (small ? 1.5f : 4f); x = deep = 0; first = true; }
                foreach (GameObject p in group.OrderByDescending(p => WeaponAssembler.BoundsOf(p.transform, null).size.y))
                {
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(p); go.transform.rotation = Quaternion.Euler(0, 180, 0); Bounds b = WeaponAssembler.BoundsOf(go.transform, null); if (x > 0 && x + b.size.x > limit) Close(); // 앞이 보는 쪽(-Z)
                    float up = go.TryGetComponent(out Robot r) && r.flies ? r.altitude : small ? .88f - b.min.y : go.GetComponent<HeldTool>() != null || b.min.y < -.02f && b.size.magnitude < 2f ? -b.min.y : 0f; go.transform.position = new Vector3(x - b.min.x - limit / 2f, up, z - b.min.z); b = WeaponAssembler.BoundsOf(go.transform, null);
                    if (small) { var s = GameObject.CreatePrimitive(PrimitiveType.Cube); s.name = "Stand"; s.transform.position = new Vector3(b.center.x, .43f, b.center.z); s.transform.localScale = new Vector3(b.size.x + .15f, .86f, b.size.z + .15f); s.GetComponent<MeshRenderer>().sharedMaterial = dark; }
                    if (first) { row = b; first = false; } else row.Encapsulate(b); x += b.size.x + space; deep = Mathf.Max(deep, b.size.z);
                }
                Close(); z += 6f;
            }
            Player(); EditorSceneManager.SaveScene(scene, ScenePath); string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir) || Only.Length == 0) return; Directory.CreateDirectory(dir); Shots(dir, shots, items); EditorSceneManager.OpenScene(ScenePath);
        }

        internal static void Player()
        {
            var player = new GameObject("Player"); player.transform.position = new Vector3(0, .05f, 0); var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0, .9f, 0); c.stepOffset = .35f; c.slopeLimit = 48f;
            var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(player.transform, false); cam.transform.localPosition = new Vector3(0, 1.65f, 0); cam.nearClipPlane = .03f; cam.farClipPlane = 2000f; cam.fieldOfView = 70f; cam.tag = "MainCamera"; var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; cam.gameObject.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = cam.transform; so.ApplyModifiedPropertiesWithoutUndo(); player.AddComponent<Interactor>(); PlayerKit.Add(player, PlayerKit.Arms.All);
        }

        // ---------- 사진 ----------
        /// <summary>갈래별 줄 사진(machine_갈래_번호)과 움직임 연속 사진(motion_갈래_번호: 물건마다 한 줄, 가장 큰 동작 여섯 순간).</summary>
        private static void Shots(string dir, List<(string name, Bounds b)> rows, List<GameObject> items)
        {
            var cam = new GameObject("ShotCam").AddComponent<Camera>(); cam.nearClipPlane = .03f; cam.farClipPlane = 2000f; cam.fieldOfView = 32f; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; DynamicGI.UpdateEnvironment();
            void Snap(int w, int h, Texture2D into, int x, int y)
            {
                var hdr = RenderTexture.GetTemporary(w, h, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr; cam.aspect = w / (float)h; for (int i = 0; i < 2; i++) cam.Render();
                Graphics.Blit(hdr, rt); RenderTexture.active = rt; into.ReadPixels(new Rect(0, 0, w, h), x, y); RenderTexture.active = null; cam.targetTexture = null; RenderTexture.ReleaseTemporary(hdr); RenderTexture.ReleaseTemporary(rt);
            }
            void Look(Bounds b, float wide, Vector3 from) { float far = Mathf.Max(b.size.x / wide, b.size.y) / 2f / Mathf.Tan(16f * Mathf.Deg2Rad) * 1.15f + b.extents.z; cam.transform.position = b.center + from.normalized * far; cam.transform.LookAt(b.center); }
            foreach (var (name, b) in rows) { var t = new Texture2D(1920, 640, TextureFormat.RGB24, false); Look(b, 3f, new Vector3(0, .35f, -1f)); Snap(1920, 640, t, 0, 0); File.WriteAllBytes($"{dir}/{name}.png", t.EncodeToPNG()); Object.DestroyImmediate(t); }

            const int W = 320, H = 260, N = 6, Per = 5; int sheets = 0; Vector3 stage = new Vector3(0, 0, -200);
            foreach (var group in items.Where(p => p.TryGetComponent(out PartMotion m) && m.data.clips.Length > 0).GroupBy(GroupOf))
            {
                var list = group.ToList();
                for (int s = 0; s * Per < list.Count; s++)
                {
                    var page = list.Skip(s * Per).Take(Per).ToList(); var t = new Texture2D(W * N, H * page.Count, TextureFormat.RGB24, false); var said = new List<string>();
                    for (int r = 0; r < page.Count; r++)
                    {
                        var go = Object.Instantiate(page[r], stage, Quaternion.Euler(0, 145, 0)); var m = go.GetComponent<PartMotion>(); string clip = Main.FirstOrDefault(m.Has) ?? m.data.clips[0].name; float length = m.Length(clip), last = m.data.clips[m.data.Find(clip)].loop ? N : N - 1; Bounds all = default;
                        for (int k = 0; k < N; k++) { m.Sample(clip, length * k / last); Bounds b = WeaponAssembler.BoundsOf(go.transform, null); if (k == 0) all = b; else all.Encapsulate(b); }
                        float up = Mathf.Max(0f, -all.min.y); go.transform.position += Vector3.up * up; all.center += Vector3.up * up; Look(all, W / (float)H, new Vector3(0, .4f, -1f)); for (int k = 0; k < N; k++) { m.Sample(clip, length * k / last); Snap(W, H, t, W * k, H * (page.Count - 1 - r)); }
                        said.Add($"{page[r].name} {clip}"); Object.DestroyImmediate(go);
                    }
                    File.WriteAllBytes($"{dir}/motion_{group.Key}_{s}.png", t.EncodeToPNG()); Object.DestroyImmediate(t); sheets++; Debug.Log($"[Machine] motion_{group.Key}_{s}: {string.Join(", ", said)}");
                }
            }
            Debug.Log($"[Machine] 사진 {rows.Count}장, 움직임 {sheets}장: {dir}");
        }

        public static void BuildFromCommandLine()
        {
            int mips = QualitySettings.globalTextureMipmapLimit;
            try { QualitySettings.globalTextureMipmapLimit = 2; Build(); Scene(All().Where(p => Only.Length == 0 || Only.Split(',').Any(AssetDatabase.GetAssetPath(p).Contains)).ToList()); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } // 텍스처는 1/4 크기로 올린다. 프리팹에는 영향이 없다
            finally { if (Application.isBatchMode) { EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorUtility.UnloadUnusedAssetsImmediate(); } QualitySettings.globalTextureMipmapLimit = mips; AssetDatabase.SaveAssets(); }
        }

        /// <summary>motion.json을 읽는 작은 해석기(편집기에서만). 사전, 목록, 글, double, bool, null.</summary>
        internal static class Json
        {
            public static object Read(string s) { int i = 0; return Value(s, ref i); }
            private static void Gap(string s, ref int i) { while (i < s.Length && (char.IsWhiteSpace(s[i]) || s[i] == ',' || s[i] == ':')) i++; }
            private static object Value(string s, ref int i)
            {
                Gap(s, ref i); char c = s[i];
                if (c == '{') { i++; var d = new Dictionary<string, object>(); for (Gap(s, ref i); s[i] != '}'; Gap(s, ref i)) { string k = (string)Value(s, ref i); d[k] = Value(s, ref i); } i++; return d; }
                if (c == '[') { i++; var l = new List<object>(); for (Gap(s, ref i); s[i] != ']'; Gap(s, ref i)) l.Add(Value(s, ref i)); i++; return l; }
                if (c == '"')
                {
                    var b = new System.Text.StringBuilder(); for (i++; s[i] != '"'; i++) { if (s[i] != '\\') { b.Append(s[i]); continue; } i++; if (s[i] == 'u') { b.Append((char)Convert.ToInt32(s.Substring(i + 1, 4), 16)); i += 4; } else b.Append(s[i] == 'n' ? '\n' : s[i] == 't' ? '\t' : s[i]); }
                    i++; return b.ToString();
                }
                int from = i; while (i < s.Length && ",]} \r\n\t".IndexOf(s[i]) < 0) i++; string w = s.Substring(from, i - from); if (w == "true") return true; if (w == "false") return false; if (w == "null") return null; return double.Parse(w, CultureInfo.InvariantCulture);
            }
        }
    }
}
