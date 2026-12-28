using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.World;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 만들어 둔 모델을 장면에서 쓰게 하는 자리. StorySetup.Place 끝에서 부른다(배와 플레이어, 지형이 있은 뒤, 저장 ID를 적기 전).
    /// 배 안: 개인 상자, 제작기, 동력로, 동면 장치, 깨어난 승무원. 밖: 광맥, 떨어진 배의 잔해(WreckPlacer), 새 차량(CraftAssembler).
    /// 처음에 자원 없이 얻는 총은 무기고의 권총과 개인 상자의 소총 둘뿐이다(ITM-0002, 0003). Audit가 살핀다.
    /// </summary>
    public static class UseSetup
    {
        public static readonly string[] FreeGuns = { "pistol_gauss", "rifle_gauss" };
        private const string People = "Assets/World/Characters", CrewDir = "Assets/World/Story/Crew";

        public static void Place(ShipController ship, Vector3 relay)
        {
            Transform inside = ship.interior.transform; PersonalBox(inside); Converter(inside); FirstTool(inside); Cryo(ship, Reactor(inside));
            if (Object.FindFirstObjectByType<Terrain>() != null) { Ores(); Vector3 home = ship.transform.position; OreVein near = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item != null && v.item.id == "ore_crystal").OrderBy(v => (v.transform.position - home).sqrMagnitude).FirstOrDefault(); if (near != null) CreaturePlacer.Grazers(home, near.transform.position); WreckPlacer.Place(relay); CraftAssembler.Park(ship); SalvageSetup.Place(ship); }
            Physics.SyncTransforms(); List<string> extra = Audit(); if (extra.Count > 0) Debug.LogError("[Use] 처음부터 그냥 얻는 총이 더 있다: " + string.Join(", ", extra)); Tally();
        }

        /// <summary>놓인 물건을 모두 분해하면 나오는 에너지. 광석의 몫(1,400)과 견주려고 적는다.</summary>
        private static void Tally()
        {
            float scrap = 0f; var worths = new Dictionary<string, float>(); void Melt(ItemData d, int n) { float w = d != null ? RPG.Items.MassConverter.Worth(d) * n : 0f; scrap += w; if (w > 0f) worths[d.displayName] = (worths.TryGetValue(d.displayName, out float was) ? was : 0f) + w; }
            foreach (Pickup p in Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None)) { var so = new SerializedObject(p); Melt(so.FindProperty("item").objectReferenceValue as ItemData, so.FindProperty("count").intValue); }
            foreach (Storage s in Object.FindObjectsByType<Storage>(FindObjectsSortMode.None)) foreach (ItemAmount a in s.startsWith) Melt(a.item, a.count);
            Debug.Log($"[Use] 놓인 물건을 모두 분해하면 에너지 {scrap:F0}: {string.Join(", ", worths.OrderByDescending(w => w.Value).Take(8).Select(w => $"{w.Key} {w.Value:F0}"))}");
        }

        internal static Vector3 Way(float dx, float dy) => new Vector3(-dx, 0f, -dy); // Blender 방향 → 배의 로컬 방향
        internal static Transform Find(Transform under, string name) => under.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name);
        internal static GameObject Put(string path, Transform parent, string name)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (prefab == null) { Debug.LogWarning($"[Use] {path}: 프리팹이 없어 {name}을 놓지 못했다"); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent); go.name = name; return go;
        }
        private static T Need<T>(GameObject g) where T : Component => g.TryGetComponent(out T had) ? had : g.AddComponent<T>();

        // ---------- 배 안 ----------
        /// <summary>선원 침대 앞의 개인 상자. 가우스 소총과 먹을 것 조금이 들어 있다.</summary>
        private static void PersonalBox(Transform inside)
        {
            GameObject box = Put(ItemCatalog.FootlockerPath, inside, "Personal Box"); if (box == null) return; box.transform.localPosition = ShipAssembler.Local(-1.95f, 14.2f, ShipAssembler.UpperFloor + .03f); box.transform.localRotation = Quaternion.Euler(0f, 180f, 0f); // 긴 쪽이 침대를 따라, 앞은 통로 쪽
            var s = box.GetComponent<Storage>(); s.title = "내 개인 상자"; var list = new List<ItemAmount>(); void Add(string id, int n) { ItemData d = ItemBook.Find(id); if (d != null) list.Add(new ItemAmount { item = d, count = n }); else Debug.LogWarning("[Use] 없는 물건: " + id); }
            Add("rifle_gauss", 1); Add("ammo_rifle", 64); Add("ration", 2); Add("water", 1); s.startsWith = list.ToArray(); PrefabUtility.RecordPrefabInstancePropertyModifications(s);
        }

        /// <summary>정비실의 장식 기계 자리에 진짜 제작기를 놓는다. 첫날 목표가 이것을 쓴다.</summary>
        private static void Converter(Transform inside)
        {
            if (inside.GetComponentInChildren<MassConverter>(true) != null) return; GameObject go = Put(ItemCatalog.ConverterPath, inside, "Ship Converter"); if (go == null) return;
            Transform old = Find(inside, "machine.376"); if (old != null) old.gameObject.SetActive(false); go.transform.localPosition = ShipAssembler.Local(2.55f, 14.8f, ShipAssembler.LowerFloor + .03f); go.transform.localRotation = Quaternion.LookRotation(Way(-1f, 0f));
        }

        /// <summary>정비실에 채광기 하나. 제작기는 비어 있고 광석은 채광기로만 캐므로, 이것이 없으면 첫 광석을 얻을 길이 없다(임시 배치).</summary>
        private static void FirstTool(Transform inside)
        {
            // 작업대의 충돌 모양은 위가 막힌 1.9m 상자라, 물건이 상판이 아니라 그 속의 아래 선반에 놓이고 시선도 막혔다. 보이는 모양 그대로 바꾼다
            Transform bench = Find(inside, "bench.377"); if (bench == null) { Debug.LogError("[Use] 정비소 작업대가 없어 채광기를 놓지 못했다"); return; }
            foreach (BoxCollider b in bench.GetComponentsInChildren<BoxCollider>(true)) { b.enabled = false; if (PrefabUtility.IsPartOfPrefabInstance(b)) PrefabUtility.RecordPrefabInstancePropertyModifications(b); }
            var shape = Need<MeshCollider>(bench.gameObject); shape.sharedMesh = bench.GetComponent<MeshFilter>().sharedMesh; Physics.SyncTransforms();
            foreach (Pickup old in inside.GetComponentsInChildren<Pickup>(true)) if (old.name.StartsWith("tool_miner")) Object.DestroyImmediate(old.gameObject);
            if (!Rest(inside, "tool_miner", -2.9f, 12.4f, .55f, 1.05f, -1f)) Debug.LogError("[Use] 작업대 상판에 채광기를 얹을 빈자리가 없다"); StorySetup.Lamp(inside, "Workshop Lamp", -2.6f, 12.4f, ShipAssembler.LowerFloor + 2.2f);
        } // 공구 벽 앞 작업대 위

        /// <summary>가구 상판의 빈자리에 물건을 얹는다. 네 모서리가 같은 높이의 상판에 닿고 다른 것과 겹치지 않는 자리 가운데 앞쪽에 가까운 곳.</summary>
        private static bool Rest(Transform inside, string id, float x, float y, float wide, float deep, float wall)
        {
            // 모두 배 안 좌표로 잰다. 배가 조금 기울어 있어도 상판에 나란히 눕는다. 통이나 모터처럼 충돌 모양이 없는 소품도 겹치지 않게 꼭짓점으로 피한다
            var prefab = Resources.Load<GameObject>("Items/World/" + id); if (prefab == null) return false; var box = prefab.GetComponent<BoxCollider>(); float floor = ShipAssembler.LowerFloor, best = float.MaxValue; Vector3 at = default, half = box.size * .5f, heart = ShipAssembler.Local(x, y, floor); Quaternion turn = default;
            bool Top(Vector3 p, out float h) { h = 0f; if (!Physics.Raycast(inside.TransformPoint(new Vector3(p.x, floor + 1.7f, p.z)), -inside.up, out RaycastHit hit, 1.1f, ~0, QueryTriggerInteraction.Ignore) || Vector3.Dot(hit.normal, inside.up) < .95f) return false; h = inside.InverseTransformPoint(hit.point).y - floor; return true; }
            var things = new List<Vector2>(); foreach (MeshFilter m in inside.GetComponentsInChildren<MeshFilter>())
            {
                if (m.sharedMesh == null || m.GetComponentInParent<Pickup>() != null || !m.TryGetComponent(out Renderer seen) || (seen.bounds.ClosestPoint(inside.TransformPoint(heart + Vector3.up)) - inside.TransformPoint(heart + Vector3.up)).magnitude > deep + .3f) continue;
                foreach (Vector3 v in m.sharedMesh.vertices) { Vector3 p = inside.InverseTransformPoint(m.transform.TransformPoint(v)); if (Mathf.Abs(p.x - heart.x) < wide + .5f && Mathf.Abs(p.z - heart.z) < deep + .5f && Top(p, out float h) && p.y - floor > h + .015f && p.y - floor < h + .45f) things.Add(new Vector2(p.x, p.z)); }
            }
            foreach (float yaw in new[] { 0f, 180f, 8f, 172f, -8f, 188f, 16f, 164f, -16f, 196f, 25f, 155f, -25f, 205f }) for (float dx = -wide; dx <= wide; dx += .04f) for (float dy = -deep; dy <= deep; dy += .04f)
            {
                Vector3 p = ShipAssembler.Local(x + dx, y + dy, floor); Quaternion q = Quaternion.Euler(0f, yaw, 0f); if (!Top(p, out float h) || h < .7f || h > 1.15f) continue; bool flat = true;
                foreach (float a in new[] { -.9f, 0f, .9f }) foreach (float c in new[] { -1f, 1f }) if (flat && (!Top(p + q * new Vector3(half.x * c, 0f, half.z * a), out float k) || Mathf.Abs(k - h) > .012f)) flat = false; if (!flat) continue;
                Quaternion back = Quaternion.Inverse(q); if (things.Any(t => { Vector3 l = back * new Vector3(t.x - p.x, 0f, t.y - p.z); return Mathf.Abs(l.x) < half.x + .03f && Mathf.Abs(l.z) < half.z + .02f; })) continue;
                float cost = dx * wall + wide + Mathf.Abs(dy) * .4f + Mathf.Abs(Mathf.DeltaAngle(0f, yaw * 2f)) * .003f; if (cost < best) { best = cost; at = new Vector3(p.x, floor + h + half.y, p.z); turn = q; }
            }
            Debug.Log($"[Use] {id}: 상판의 소품 점 {things.Count}개, 자리 {(best < float.MaxValue ? "찾음" : "없음")}");
            if (best == float.MaxValue) return false; var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, inside); go.transform.localRotation = turn; go.transform.localPosition = at - turn * box.center + Vector3.up * .002f; if (go.TryGetComponent(out Rigidbody still)) { still.isKinematic = true; PrefabUtility.RecordPrefabInstancePropertyModifications(still); }
            Debug.Log($"[Use] {id}: 바닥에서 {at.y - half.y - floor:F2}m, 배 안 {at:F2}, 돌림 {turn.eulerAngles.y:F0}"); return true;
        }
        /// <summary>지은 장면에서 채광기 자리만 다시 놓는다(점검이 저장하지 않고 쓴다).</summary>
        internal static void Again() { var ship = Object.FindFirstObjectByType<ShipController>(); foreach (Transform t in ship.interior.GetComponentsInChildren<Transform>(true).Where(t => t.name == "Workshop Lamp").ToArray()) Object.DestroyImmediate(t.gameObject); FirstTool(ship.interior.transform); }

        private static ShipReactor Reactor(Transform inside)
        {
            Transform core = Find(inside, "Reactor"), body = core == null ? null : core.GetComponentsInChildren<Collider>(true).Select(c => c.transform).FirstOrDefault() ?? Find(inside, "Col.605"); if (body == null) { Debug.LogWarning("[Use] 배에 동력로가 없다"); return null; }
            var r = Need<ShipReactor>(body.gameObject); Vector3 at = body.TryGetComponent(out Collider hull) ? hull.bounds.center : body.position; r.lamps = inside.GetComponentsInChildren<Light>(true).Where(l => l.name.StartsWith("Light.cyan") && (l.transform.position - at).magnitude < 5f).ToArray(); return r;
        }

        // 깨어난 승무원: 동면 장치의 크루, 서 있는 모형, 자리(Blender), 바닥, 보는 쪽. 누가 무슨 일을 하는지는 정해지지 않은 임시 배치다(CHR-0003은 제안만 있다)
        private static readonly (string crew, string model, float x, float y, float floor, float dx, float dy)[] Stations =
        {
            ("Crew_A", "astro_engineer", -1.6f, 13.9f, ShipAssembler.LowerFloor, -1f, 0f), ("Crew_B", "astro_medic", -2.6f, 17.3f, ShipAssembler.UpperFloor, -1f, 0f),
            ("Crew_C", "astro_miner", 2.3f, 9.3f, ShipAssembler.LowerFloor, 0f, -1f), ("Crew_D", "astro_pilot", 1.9f, 18f, ShipAssembler.BridgeFloor, 0f, 1f),
        };

        private static void Cryo(ShipController ship, ShipReactor reactor)
        {
            Transform inside = ship.interior.transform; int made = 0; var shell = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/people/cryo_pod_states/machines/cryo_pod_states.prefab"); PartMotion source = shell != null ? shell.GetComponent<PartMotion>() : null;
            foreach (Transform states in inside.GetComponentsInChildren<Transform>(true).Where(t => t.name == "cryo_pod_states").ToArray())
            {
                Transform at = states.parent; var by = new Dictionary<string, Transform>(); foreach (Transform t in states.GetComponentsInChildren<Transform>(true)) by[t.name] = t; Transform who = at.Cast<Transform>().FirstOrDefault(t => t.name.StartsWith("Crew_")); GameObject Of(string n) => by.TryGetValue(n, out Transform t) ? t.gameObject : null;
                var pod = Need<CryoPod>(at.gameObject); pod.warning = who == null; pod.crew = who != null ? who.name.ToLowerInvariant().Replace("crew_", "") : ""; pod.sleeper = who != null ? who.gameObject : null; pod.bed = Of("Bed_Empty"); pod.glass = Of("Glass_Light"); pod.signOn = Of("Sign_OK"); pod.signOff = Of("Sign_Off"); made++;
                if (source != null && source.data != null) { var m = Need<PartMotion>(states.gameObject); m.data = source.data; m.parts = source.parts.Select(p => by.TryGetValue(p.name, out Transform t) ? t : states).ToArray(); m.points = source.points.Select(p => by.TryGetValue(p.name, out Transform t) ? t : states).ToArray(); m.range = source.range; m.reach = source.reach; pod.motion = m; }
                if (who == null) continue; int k = System.Array.FindIndex(Stations, s => s.crew == who.name); if (k < 0) continue; var (_, model, x, y, floor, dx, dy) = Stations[k]; var go = new GameObject("Awake " + who.name); go.transform.SetParent(inside, false); go.AddComponent<CrewIdle>().number = 1 + (who.name[who.name.Length - 1] - 'A'); var c2 = go.AddComponent<CapsuleCollider>(); c2.center = Vector3.up * .9f; c2.height = 1.8f; c2.radius = .3f; go.transform.localRotation = Quaternion.LookRotation(Way(dx, dy)); go.transform.localPosition = Free(inside, x, y, floor, go.name); go.SetActive(false); pod.awake = go;
            }
            if (made == 0) Debug.LogWarning("[Use] 동면 장치(cryo_pod_states)가 없다. MachineCatalog 뒤에 배를 다시 만든다"); else Debug.Log($"[Use] 동면 장치 {made}개, 동력로 {(reactor != null ? "있음" : "없음")}");
        }

        /// <summary>사람이 설 만한 가까운 빈자리.</summary>
        private static Vector3 Free(Transform inside, float x, float y, float floor, string name)
        {
            Physics.SyncTransforms();
            foreach (var (ox, oy) in new[] { (0f, 0f), (.35f, 0f), (-.35f, 0f), (0f, .35f), (0f, -.35f), (.6f, .6f), (-.6f, .6f), (.6f, -.6f), (-.6f, -.6f), (1f, 0f), (0f, 1f), (0f, -1f) })
            {
                Vector3 p = inside.TransformPoint(ShipAssembler.Local(x + ox, y + oy, floor)), up = inside.up; if (Physics.CheckCapsule(p + up * .5f, p + up * 1.5f, .3f, ~0, QueryTriggerInteraction.Ignore) || !Physics.Raycast(p + up * .4f, -up, out RaycastHit hit, .8f, ~0, QueryTriggerInteraction.Ignore)) continue; return inside.InverseTransformPoint(hit.point);
            }
            Vector3 at = inside.TransformPoint(ShipAssembler.Local(x, y, floor)); Debug.LogWarning($"[Use] {name}: 설 자리가 막혀 있다, 막은 것 {string.Join(" | ", System.Array.ConvertAll(Physics.OverlapCapsule(at + inside.up * .5f, at + inside.up * 1.5f, .3f, ~0, QueryTriggerInteraction.Ignore), c => $"{c.transform.root.name}/{c.name} {c.GetType().Name} {c.bounds.min:F1}~{c.bounds.max:F1}"))}"); return ShipAssembler.Local(x, y, floor + .03f);
        }

        /// <summary>우주복 입은 사람을 서 있는 자세로 굳힌 프리팹. 움직이지 않는다.</summary>
        internal static GameObject Standing(string id)
        {
            string path = $"{CrewDir}/Awake_{id}.prefab", dir = $"{People}/{id}"; var had = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (had != null) return had; var fbx = AssetDatabase.LoadAssetAtPath<GameObject>($"{dir}/{id}.fbx"); if (fbx == null || !File.Exists($"{dir}/{id}_mask.png")) { Debug.LogWarning($"[Use] {id}: 서 있는 모형이 없다"); return null; }
            Directory.CreateDirectory(CrewDir); var root = new GameObject("Awake_" + id);
            try
            {
                GameObject body = Object.Instantiate(fbx); body.name = "Model"; AnimationClip stand = AssetDatabase.LoadAllAssetsAtPath($"{dir}/{id}.fbx").OfType<AnimationClip>().FirstOrDefault(c => c.name.EndsWith("Stand")); if (stand != null) stand.SampleAnimation(body, 0f);
                foreach (Animator a in body.GetComponentsInChildren<Animator>(true)) Object.DestroyImmediate(a); foreach (Animation a in body.GetComponentsInChildren<Animation>(true)) Object.DestroyImmediate(a);
                WeaponAssembler.Paint(body, dir, id); body.transform.SetParent(root.transform, false); body.transform.localRotation = Quaternion.Euler(0f, 90f, 0f) * body.transform.localRotation;
                var skins = body.GetComponentsInChildren<Renderer>(true); var far = skins.Where(r => r.name.EndsWith("_LOD1")).ToArray(); var near = skins.Except(far).ToArray(); var g = root.AddComponent<LODGroup>(); g.SetLODs(far.Length > 0 ? new[] { new LOD(.25f, near), new LOD(.02f, far) } : new[] { new LOD(.02f, near) }); g.RecalculateBounds();
                var c2 = root.AddComponent<CapsuleCollider>(); c2.center = Vector3.up * .92f; c2.height = 1.84f; c2.radius = .32f; return PrefabUtility.SaveAsPrefabAsset(root, path);
            }
            finally { Object.DestroyImmediate(root); }
        }

        // ---------- 광맥 ----------
        // 종류, 어느 자리에서, 방향(도), 거리(m). 첫날 광석 다섯 개는 배 가까이의 결정 광맥에서 캔다
        private static readonly (string piece, string site, float turn, float far)[] Veins =
        {
            ("Ore_IronVein", "base", 45f, 82f), ("Ore_CopperVein", "base", 310f, 96f), ("Ore_IronVein", "base", 250f, 115f),
            ("Ore_CrystalVein", "mine", 20f, 24f), ("Ore_CrystalVein", "mine", 80f, 38f), ("Ore_CrystalVein", "mine", 150f, 30f), ("Ore_IronVein", "mine", 210f, 34f), ("Ore_CopperVein", "mine", 270f, 40f), ("Ore_IceVein", "mine", 320f, 52f),
        };

        // 첫 지역의 몫(2026-12-26 결정): 에너지 1,400 안팎 = 모든 강화의 절반(약 1,000) + 제작 400. 결정 하나가 12. 배 둘레와 광산 길목이 30개(360)이고 나머지는 멀고 위험할수록 크게 모아 둔다. 다시 생기지 않는다
        // 자리, 방향(도), 거리(m), 결정 수, 큰 덩이의 배율
        private static readonly (string site, float turn, float far, int count, float size)[] Troves = { ("base", 340f, 74f, 18, 1.5f), ("farm", 60f, 44f, 12, 2.0f), ("relay", 320f, 46f, 15, 2.2f), ("mine", 335f, 56f, 18, 2.4f), ("nest", 200f, 44f, 20, 2.6f), ("spire", 240f, 42f, 20, 2.6f) };

        /// <summary>멀리서 보이는 큰 결정 무리: 큰 것 하나에 절반, 둘레의 작은 둘에 나머지. 큰 것은 스스로 옅게 빛난다.</summary>
        private static void Trove(Transform root, GameObject prefab, RegionBuilder.Site s, float turn, float far, int count, float size)
        {
            if (!Spot(s.x, s.z, turn, far, size, 22f, out Vector3 at, out Vector3 up)) { Debug.LogWarning($"[Use] 큰 결정: {s.name} 둘레에 놓을 자리가 없다"); return; }
            OreVein Put(Vector3 p, Vector3 n, float k, int chunks, float yaw) { var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.name = $"Ore_CrystalTrove {s.name} {k:F1} {yaw:F0}"; go.transform.SetPositionAndRotation(p - n * (.12f * k), Quaternion.FromToRotation(Vector3.up, n) * Quaternion.Euler(0f, yaw, 0f)); go.transform.localScale *= k; var v = Need<OreVein>(go); v.item = ItemBook.Find("ore_crystal"); v.chunks = chunks; return v; }
            int big = (count + 1) / 2, rest = count - big; OreVein main = Put(at, up, size, big, turn); Bounds b = WeaponAssembler.BoundsOf(main.transform, null);
            Material glow = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Props/gear/field/ores/M_ores_glow.mat"), plain = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Props/gear/field/ores/M_ores.mat");
            if (glow == null && plain != null) { glow = new Material(plain) { name = "M_ores_glow" }; AssetDatabase.CreateAsset(glow, "Assets/World/Props/gear/field/ores/M_ores_glow.mat"); }
            if (glow != null) { glow.EnableKeyword("_EMISSION"); glow.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; glow.SetTexture("_EmissionMap", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/World/Props/gear/field/ores/ores_glow.png")); glow.SetColor("_EmissionColor", new Color(.55f, .78f, 1f) * 1.6f); EditorUtility.SetDirty(glow); }
            var lamp = new GameObject("Glow").AddComponent<Light>(); lamp.transform.SetParent(main.transform, true); lamp.transform.position = new Vector3(b.center.x, b.max.y + .4f, b.center.z); lamp.type = LightType.Point; lamp.color = new Color(.62f, .82f, 1f); lamp.range = 16f; lamp.intensity = 5f; lamp.shadows = LightShadows.None;
            // 큰 결정을 품고 활처럼 휜 무더기로 모여 자란다. 가운데로 갈수록 크고, 끝은 잔결정이다
            Terrain land = Object.FindFirstObjectByType<Terrain>(); int n = Mathf.Clamp(rest, 4, 11); var share = new int[n]; for (int i = 0; i < rest; i++) share[i % n]++; float wide = Mathf.Max(b.extents.x, b.extents.z), bend = 7f + size * 1.6f; int lost = 0; var dice = new System.Random(s.name.Sum(c => c) * 31 + count);
            for (int i = 0; i < n; i++)
            {
                float side = i % 2 == 0 ? 1f : -1f, step = i / 2 + 1, k = size * Mathf.Lerp(.62f, .24f, (step - 1f) / Mathf.Max(1f, n / 2 - 1f)) * (.85f + (float)dice.NextDouble() * .3f), a = side * (wide * .8f + step * (.75f + size * .24f)) / bend, back = (i % 3 - 1) * (1.2f + size * .55f) + (float)(dice.NextDouble() - .5) * 1.8f; // 세 줄로 겹쳐 무더기로 보이게
                Vector3 mid = at + Quaternion.Euler(0f, turn, 0f) * Vector3.back * bend, p = mid + Quaternion.Euler(0f, turn + a * Mathf.Rad2Deg, 0f) * Vector3.forward * (bend + back); p.y = land.SampleHeight(p) + land.transform.position.y; Vector3 tp = p - land.transform.position; TerrainData td = land.terrainData; Vector3 nn = Vector3.Slerp(Vector3.up, td.GetInterpolatedNormal(tp.x / td.size.x, tp.z / td.size.z), .7f).normalized;
                if (Vector3.Angle(nn, Vector3.up) > 29f || FloraPlanter.Under(p.x, p.z) || FloraPlanter.Road(p.x, p.z) < 1.2f) { lost += share[i]; continue; }
                Quaternion lean = Quaternion.AngleAxis((float)dice.NextDouble() * 9f, Quaternion.Euler(0f, dice.Next(360), 0f) * Vector3.forward); if (share[i] > 0) Put(p, (lean * nn).normalized, k, share[i], dice.Next(360) + i * .01f);
            }
            main.chunks += lost;
            if (glow != null) foreach (OreVein v in root.GetComponentsInChildren<OreVein>()) if (v.name.StartsWith("Ore_CrystalTrove " + s.name)) foreach (Renderer r in v.GetComponentsInChildren<Renderer>()) r.sharedMaterials = r.sharedMaterials.Select(m => m == plain ? glow : m).ToArray();
            Debug.Log($"[Use] 큰 결정 {s.name}: {at:F0}, {count}개, 키 {b.size.y:F1}m");
        }

        private static void Ores()
        {
            var info = JsonUtility.FromJson<RegionBuilder.Region>(File.ReadAllText("Assets/World/Region01/Source~/region.json")); Transform root = new GameObject("Ore Veins").transform; int made = 0;
            GameObject seam = GameObject.Find("Natural Vein"); if (seam != null) foreach (Transform t in seam.transform) if (t.name.Contains("Vein") && ItemBook.Find("ore_" + t.name.Substring(4, t.name.IndexOf("Vein") - 4).ToLowerInvariant()) is ItemData ore) { Need<OreVein>(t.gameObject).item = ore; t.name += $" {t.GetSiblingIndex()}"; } // 현장 담당이 놓은 드러난 광맥도 저장되게
            foreach (var (piece, site, turn, far) in Veins)
            {
                if (site == "mine" && seam != null) continue;
                RegionBuilder.Site s = info.sites.FirstOrDefault(o => o.name == site); if (s == null) continue; GameObject prefab; try { prefab = GearCatalog.Piece("field/ores", piece); } catch (System.Exception e) { Debug.LogWarning("[Use] " + e.Message); return; }
                if (!Spot(s.x, s.z, turn, far, 1.6f, 22f, out Vector3 at, out Vector3 up)) { Debug.LogWarning($"[Use] {piece}: {site} 둘레에 놓을 자리가 없다"); continue; }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.name = $"{piece} {made}"; go.transform.SetPositionAndRotation(at - up * .12f, Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, made * 77f, 0f)); var v = Need<OreVein>(go); v.item = ItemBook.Find("ore_" + piece.Substring(4, piece.Length - 8).ToLowerInvariant()); made++;
            }
            GameObject crystal = GearCatalog.Piece("field/ores", "Ore_CrystalVein"); foreach (var t in Troves) if (info.sites.FirstOrDefault(o => o.name == t.site) is RegionBuilder.Site place) Trove(root, crystal, place, t.turn, t.far, t.count, t.size);
            // 녹은 형태: 추출기로 빠는 샘. 배에서 가까운 하나와 멀리 셋
            int pools = 0; foreach (var (site, turn, far) in new[] { ("base", 120f, 95f), ("farm", 200f, 60f), ("mine", 120f, 60f), ("nest", 60f, 70f) }) if (info.sites.FirstOrDefault(o => o.name == site) is RegionBuilder.Site s && Spot(s.x, s.z, turn, far, 2.6f, 9f, out Vector3 at, out Vector3 up)) { PsiPoolMaker.Place(root, site, at, up, 40 + pools++); Debug.Log($"[Use] 사이오닉 샘 {site}: {at:F0}"); }
            var home = UnityEngine.Object.FindFirstObjectByType<RPG.World.ShipController>(); if (home != null) OpenSetup.Settle(home.gameObject); // 뒤에 놓은 물건이 가린 문을 다시 본다
            BreakSetup.Place(root, info.sites.Select(s => (s.name, s.x, s.z)));
            foreach (OreVein v in Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None)) if (PrefabUtility.IsPartOfPrefabInstance(v)) PrefabUtility.RecordPrefabInstancePropertyModifications(v);
            int sum = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item != null && v.item.id == "ore_crystal").Sum(v => v.chunks); Debug.Log($"[Use] 광맥 {made}/{Veins.Length}개, 지역의 결정 {sum}개 = 에너지 {sum * 12}"); if (sum * 12 < 1250 || sum * 12 > 1550) Debug.LogWarning("[Use] 지역의 에너지가 정한 몫(1,400 안팎)에서 벗어났다");
        }

        /// <summary>어느 자리에서 그 방향과 거리쯤, 비탈지지 않고 물에 잠기지 않고 다른 것과 겹치지 않는 곳.</summary>
        internal static bool Spot(float x, float z, float turn, float far, float body, float steep, out Vector3 at, out Vector3 up)
        {
            Terrain land = Object.FindFirstObjectByType<Terrain>(); TerrainData d = land.terrainData; Vector3 zero = land.transform.position; float size = d.size.x; Physics.SyncTransforms(); at = up = Vector3.up; int slope = 0, wet = 0, road = 0, tree = 0; var hits = new Dictionary<string, int>();
            for (int step = 0; step < 90; step++)
            {
                float a = (turn + (step % 2 == 0 ? 1 : -1) * (step / 2 % 15) * 6f) * Mathf.Deg2Rad, r = far + step / 30 * 14f; var p = new Vector3(x + Mathf.Sin(a) * r, 0f, z + Mathf.Cos(a) * r); float u = (p.x - zero.x) / size, v = (p.z - zero.z) / size; if (u < .02f || v < .02f || u > .98f || v > .98f || d.GetSteepness(u, v) > steep) { slope++; continue; }
                p.y = land.SampleHeight(p) + zero.y; if (FloraPlanter.Under(p.x, p.z) || FloraPlanter.Under(p.x + body, p.z) || FloraPlanter.Under(p.x - body, p.z) || FloraPlanter.Under(p.x, p.z + body) || FloraPlanter.Under(p.x, p.z - body)) { wet++; continue; } if (FloraPlanter.Road(p.x, p.z) < body + 1.5f) { road++; continue; } if (d.treeInstances.Any(t => new Vector2(t.position.x * size + zero.x - p.x, t.position.z * size + zero.z - p.z).sqrMagnitude < (body + 1f) * (body + 1f))) { tree++; continue; }
                Collider block = Physics.OverlapSphere(p + Vector3.up * (body + .3f), body, ~0, QueryTriggerInteraction.Ignore).FirstOrDefault(c => !(c is TerrainCollider)); if (block != null) { hits.TryGetValue(block.name, out int n); hits[block.name] = n + 1; continue; } at = p; up = Vector3.Slerp(Vector3.up, d.GetInterpolatedNormal(u, v), .7f).normalized; return true;
            }
            Debug.LogWarning($"[Use] 빈자리 없음 ({x:F0}, {z:F0}) {far:F0}m: 비탈 {slope}, 물 {wet}, 길 {road}, 나무 {tree}, 겹침 {string.Join(", ", hits.Select(h => h.Key + " " + h.Value))}"); return false;
        }

        // ---------- 살피기 ----------
        /// <summary>장면의 상자, 놓인 물건, 시작 소지품에서 그냥 얻는 총 가운데 정한 둘이 아닌 것. 정한 둘도 하나씩이어야 한다.</summary>
        public static List<string> Audit()
        {
            var got = new List<(string id, string where)>(); void See(ItemData d, int n, Object at) { if (d != null && d.kind == ItemKind.Weapon) for (int i = 0; i < Mathf.Max(1, n); i++) got.Add((d.id, at.name)); }
            foreach (Storage s in Object.FindObjectsByType<Storage>(FindObjectsInactive.Include, FindObjectsSortMode.None)) foreach (ItemAmount a in s.startsWith) See(a.item, a.count, s);
            foreach (Pickup p in Object.FindObjectsByType<Pickup>(FindObjectsInactive.Include, FindObjectsSortMode.None)) { var so = new SerializedObject(p); See(so.FindProperty("item").objectReferenceValue as ItemData, so.FindProperty("count").intValue, p); }
            foreach (Inventory b in Object.FindObjectsByType<Inventory>(FindObjectsInactive.Include, FindObjectsSortMode.None)) { SerializedProperty list = new SerializedObject(b).FindProperty("startsWith"); for (int i = 0; i < list.arraySize; i++) See(list.GetArrayElementAtIndex(i).FindPropertyRelative("item").objectReferenceValue as ItemData, 1, b); }
            var bad = got.Where(g => !FreeGuns.Contains(g.id)).Select(g => $"{g.id}({g.where})").ToList(); foreach (var twice in got.Where(g => FreeGuns.Contains(g.id)).GroupBy(g => g.id).Where(k => k.Count() > 1)) bad.Add($"{twice.Key} {twice.Count()}자루"); return bad;
        }
        /// <summary>장면에서 그냥 얻는 총의 이름.</summary>
        internal static bool Has(string id) => Object.FindObjectsByType<Storage>(FindObjectsInactive.Include, FindObjectsSortMode.None).Any(s => s.startsWith.Any(a => a.item != null && a.item.id == id)) || Object.FindObjectsByType<Pickup>(FindObjectsInactive.Include, FindObjectsSortMode.None).Any(p => (new SerializedObject(p).FindProperty("item").objectReferenceValue as ItemData)?.id == id);
    }
}
