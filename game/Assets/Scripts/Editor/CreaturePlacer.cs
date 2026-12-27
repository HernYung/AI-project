using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역에 생물을 둔다: 서식지, 군체의 구조물, 땅 정보(깊은 물과 안전한 둘레). 열린 장면에 지형이 있어야 한다. 다시 부르면 지우고 새로 둔다.
    /// 배 둘레는 비우고, 배에서 멀어질수록 사나운 야생, 큰길의 뒤쪽부터 군체가 나온다. 모델이 아직 없는 종은 건너뛴다(대역은 환경 변수 RPG_STANDINS=1일 때만 쓴다).
    /// </summary>
    public static class CreaturePlacer
    {
        private const string Source = "Assets/World/Region01/Source~";
        /// <summary>배 둘레의 안전한 반경, 건널 수 있는 물 깊이, 큰길에서 떨어지는 거리(m).</summary>
        public const float SafeRadius = 130f, Wade = 1.4f, Aside = 40f;

        [Serializable] private class Site { public string name; public float x, z; }
        [Serializable] private class Region { public float size, water; public float[] lake; public Site[] sites; }

        /// <summary>서식지 표: 이름, 기준 자리(region.json), 거기서 동쪽·북쪽으로, 반경, 종과 수.</summary>
        private static readonly (string name, string site, float east, float north, float radius, string who)[] Homes =
        {
            ("Farm", "farm", 70, 60, 70, "wild_scuttler 6, wild_hulkback 2, wild_longarm 3"),
            ("Waste_South", "base", 330, -160, 110, "wild_longarm 4, wild_scuttler 6, wild_skyray 2, wild_basker 1"),
            ("Waste_East", "base", 420, 130, 100, "wild_stalker 4, wild_burrower 2"),
            ("Mine_Road", "mine", 130, -110, 90, "wild_stalker 4, wild_scuttler 6"),
            ("Mine", "mine", 0, 20, 60, "wild_crystalback 3, wild_burrower 1, wild_basker 2"),
            ("Relay", "relay", -130, 150, 80, "wild_skyray 3, wild_stalker 4, wild_crystalback 1"),
            ("Jungle_Edge", "jungle", 210, 170, 90, "wild_lurker 4, wild_scuttler 6, wild_brachiator 3"),
            ("Jungle", "jungle", 60, 60, 120, "wild_lurker 5, wild_sporebag 5, wild_brachiator 4"),
            ("Jungle_Deep", "jungle", 20, -10, 90, "wild_apex 1, wild_sporebag 4"),
            ("Shore", "nest", -190, -60, 80, "wild_scuttler 6, wild_sheller 4, wild_burrower 2"),
            ("Gate", "gate", 0, 0, 80, "hive_warrior 3, hive_runner 6, hive_watcher 1, hive_onearm 1"),
            ("Wreck", "wreck", 0, 0, 70, "hive_mimic 1, hive_builder 3, hive_molter 2, wild_scuttler 5"),
            ("Nest", "nest", 0, 0, 80, "hive_warrior 4, hive_builder 3, hive_overseer 1, hive_siege 1, hive_molter 1"),
            ("Nest_Watch", "nest", 90, -60, 60, "hive_watcher 2, hive_spitter 1, hive_mimic 1, hive_onearm 1"),
            ("Spire", "spire", 0, 0, 90, "hive_warrior 4, hive_spitter 2, hive_overseer 1, hive_watcher 1, hive_gullet 2"),
        };

        /// <summary>큰길 옆 표: 배에서 길을 따라 이만큼 간 곳. 군체는 뒤쪽에만 있다.</summary>
        private static readonly (float along, string who)[] Roadside = { (330, "wild_scuttler 5"), (560, "wild_stalker 3"), (800, "wild_stalker 4, wild_crystalback 1"), (1050, "hive_runner 5, hive_watcher 1") };

        /// <summary>구조물 표: 종, 기준 자리, 안쪽과 바깥 반경, 수.</summary>
        private static readonly (string who, string site, float near, float far, int count)[] Built =
        { ("hive_nest", "nest", 0, 22, 2), ("hive_egg", "nest", 10, 45, 10), ("hive_turret", "nest", 28, 50, 3), ("hive_wall", "nest", 32, 55, 6), ("hive_spire", "spire", 0, 12, 1), ("hive_nest", "spire", 14, 24, 1), ("hive_egg", "spire", 1, 14, 9), ("hive_wall", "spire", 14, 26, 5), ("hive_turret", "spire", 10, 36, 2), ("hive_egg", "wreck", 8, 30, 4) };

        /// <summary>첨탑은 함선 높이(약 23m)에 맞춘다. 모델은 24m다. 멀리서 보이는 상징은 나중에 하이브가 맡는다.</summary>
        private const float SpireScale = .96f;
        /// <summary>첨탑 자리의 반경은 이 밑동 가장자리부터 잰다. 안쪽에 놓으면 첨탑 속에 묻힌다.</summary>
        private static float Foot(string site, string who) => site == "spire" && who != "hive_spire" ? 6.8f * SpireScale : 0f;

        /// <summary>군체 자리의 장식(gear/hive의 기계 표 프리팹): 이름, 세트, 기준 자리, 안쪽과 바깥 반경, 수.</summary>
        private static readonly (string name, string set, string site, float near, float far, int count)[] Dress =
        {
            ("hive_creep_large", "hive_creep", "spire", 0, 22, 14), ("hive_creep_strip", "hive_creep", "spire", 1, 26, 9), ("hive_creep_small", "hive_creep", "spire", 1, 34, 18), ("hive_egg_husk", "hive_egg", "spire", 2, 16, 5), ("hive_pillar", "hive_inner", "spire", 3, 18, 4), ("hive_pod_light", "hive_inner", "spire", 1, 16, 6),
            ("hive_creep_large", "hive_creep", "nest", 6, 40, 9), ("hive_creep_strip", "hive_creep", "nest", 8, 48, 6), ("hive_creep_small", "hive_creep", "nest", 6, 52, 9), ("hive_egg_husk", "hive_egg", "nest", 12, 42, 4), ("hive_wall_broken", "hive_wall", "nest", 34, 52, 2), ("hive_pod_light", "hive_inner", "nest", 10, 38, 4), ("hive_creep_small", "hive_creep", "wreck", 6, 30, 5),
        };

        private static Region info;
        private static Terrain ground;
        private static CreatureLand land;
        private static List<string> absent;

        [MenuItem("RPG/첫 지역에 생물 두기")]
        public static void Place()
        {
            ground = Object.FindFirstObjectByType<Terrain>(); if (ground == null) throw new InvalidOperationException("장면에 지형이 없다. 첫 지역을 먼저 만든다"); info = JsonUtility.FromJson<Region>(File.ReadAllText($"{Source}/region.json")); absent = new List<string>();
            GameObject old = GameObject.Find("Creatures"); if (old != null) Object.DestroyImmediate(old); Transform root = new GameObject("Creatures").transform; List<Vector4[]> roads = Lines("roads.bin"); int wet = Land(root), homes = 0, built = 0;
            foreach (var h in Homes) { Vector3 at = At(h.site); homes += Home(root, h.name, at.x + h.east, at.z + h.north, h.radius, h.who); }
            Vector4[] main = roads.OrderByDescending(Length).First(); foreach (var r in Roadside) { Vector3 at = Along(main, r.along, out Vector3 dir), side = Vector3.Cross(Vector3.up, dir) * (Aside * (homes % 2 == 0 ? 1f : -1f)); Vector3 goal = At("relay"), gap = at + side - goal; gap.y = 0f; if (gap.magnitude < 150f) { side += gap.normalized * (150f - gap.magnitude); Debug.Log($"[Creature] Road_{r.along:F0}: 개척선 앞머리와 {gap.magnitude:F0}m라 떨어뜨린다"); } homes += Home(root, $"Road_{r.along:F0}", at.x + side.x, at.z + side.z, 45f, r.who); }
            var random = new System.Random(41); foreach (var b in Built) built += Build(root, b.who, At(b.site), b.near + Foot(b.site, b.who), b.far + Foot(b.site, b.who), b.count, random); int dressed = 0; foreach (var b in Dress) dressed += Decorate(root, b.name, b.set, At(b.site), b.near + Foot(b.site, b.name), b.far + Foot(b.site, b.name), b.count, random);
            Debug.Log($"[Creature] 지역 배치: 서식지 {homes}곳, 구조물 {built}개, 장식 {dressed}개, 깊은 물 {wet}칸, 모델이 없어 건너뛴 종 {absent.Count}({string.Join(", ", absent)})");
        }

        private static Vector3 At(string site) { Site s = Array.Find(info.sites, x => x.name == site); if (s == null) throw new InvalidOperationException($"region.json에 {site} 자리가 없다"); return new Vector3(s.x, High(s.x, s.z), s.z); }
        private static float High(float x, float z) => ground.SampleHeight(new Vector3(x, 0f, z)) + ground.transform.position.y;
        private static float Steep(float x, float z) { Vector3 size = ground.terrainData.size, p = ground.transform.position; return ground.terrainData.GetSteepness((x - p.x) / size.x, (z - p.z) / size.z); }
        private static float Length(Vector4[] line) { float sum = 0f; for (int i = 1; i < line.Length; i++) sum += Vector2.Distance(line[i - 1], line[i]); return sum; }

        /// <summary>줄 자료: 줄 수, 그리고 줄마다 점 수와 점(네 값씩). 앞의 둘이 x와 z다.</summary>
        private static List<Vector4[]> Lines(string file)
        {
            byte[] raw = File.ReadAllBytes($"{Source}/{file}"); int at = 0; float Next() { float v = BitConverter.ToSingle(raw, at); at += 4; return v; } var all = new List<Vector4[]>(); int lines = (int)Next();
            for (int i = 0; i < lines; i++) { var line = new Vector4[(int)Next()]; for (int k = 0; k < line.Length; k++) line[k] = new Vector4(Next(), Next(), Next(), Next()); all.Add(line); } return all;
        }

        private static Vector3 Along(Vector4[] line, float far, out Vector3 dir)
        {
            for (int i = 1; i < line.Length; i++) { Vector2 a = line[i - 1], b = line[i]; float d = Vector2.Distance(a, b); if (far > d && i < line.Length - 1) { far -= d; continue; } Vector2 v = (b - a).normalized, p = a + v * Mathf.Min(far, d); dir = new Vector3(v.x, 0f, v.y); return new Vector3(p.x, 0f, p.y); }
            dir = Vector3.forward; return new Vector3(line[0].x, 0f, line[0].y);
        }

        /// <summary>깊은 물 지도: 호수와 강에서 Wade보다 깊은 칸. 여울은 저절로 비어 건널 수 있다.</summary>
        private static int Land(Transform root)
        {
            land = root.gameObject.AddComponent<CreatureLand>(); land.corner = new Vector2(ground.transform.position.x, ground.transform.position.z); land.size = Mathf.CeilToInt(info.size / land.cell); land.deep = new byte[(land.size * land.size + 7) / 8]; land.safe = At("base"); land.safeRadius = SafeRadius; float c = land.cell;
            void Mark(int x, int z, float water) { if (water - High(land.corner.x + (x + .5f) * c, land.corner.y + (z + .5f) * c) > Wade) land.SetDeep(x, z); }
            for (int z = (int)(info.lake[1] / c); z < info.lake[3] / c; z++) for (int x = (int)(info.lake[0] / c); x < info.lake[2] / c; x++) Mark(x, z, info.water);
            foreach (Vector4[] river in Lines("rivers.bin")) for (int i = 1; i < river.Length; i++)
            {
                Vector4 a = river[i - 1], b = river[i]; int n = Mathf.Max(1, Mathf.CeilToInt(Vector2.Distance(a, b) / c)); for (int k = 0; k <= n; k++) { Vector4 p = Vector4.Lerp(a, b, k / (float)n); int r = Mathf.CeilToInt(p.w / c), px = (int)(p.x / c), pz = (int)(p.y / c); for (int dz = -r; dz <= r; dz++) for (int dx = -r; dx <= r; dx++) if (dx * dx + dz * dz <= r * r) Mark(px + dx, pz + dz, p.z); }
            }
            int count = 0; foreach (byte v in land.deep) for (int k = v; k != 0; k &= k - 1) count++; return count;
        }

        private static bool Wet(float x, float z) { int i = Mathf.FloorToInt((x - land.corner.x) / land.cell), k = Mathf.FloorToInt((z - land.corner.y) / land.cell); return i < 0 || k < 0 || i >= land.size || k >= land.size || (land.deep[(k * land.size + i) >> 3] & 1 << ((k * land.size + i) & 7)) != 0; }

        /// <summary>쓸 수 있는 종인가. 대역은 게임에 넣지 않는다.</summary>
        private static CreatureData Ready(string id)
        {
            CreatureData d = CreatureAssembler.Load(id); bool ok = d != null && d.prefab != null && (Environment.GetEnvironmentVariable("RPG_STANDINS") == "1" || !AssetDatabase.GetAssetPath(d.prefab).StartsWith(CreatureStandIn.Dir)); if (!ok && !absent.Contains(id)) absent.Add(id); return ok ? d : null;
        }

        private static int Home(Transform root, string name, float x, float z, float radius, string who)
        {
            var list = new List<CreatureHabitat.Entry>(); foreach (string part in who.Split(',')) { string[] p = part.Trim().Split(' '); CreatureData d = Ready(p[0]); if (d != null) list.Add(new CreatureHabitat.Entry { data = d, count = int.Parse(p[1]) }); } if (list.Count == 0) return 0;
            var h = new GameObject("Habitat_" + name).AddComponent<CreatureHabitat>(); h.transform.SetParent(root, false); h.transform.position = new Vector3(x, High(x, z), z); h.radius = radius; h.entries = list.ToArray(); return 1;
        }

        /// <summary>몸의 윤곽 아홉 자리 가운데 하늘(1)이나 그늘진 땅(0.8)을 등진 몫. 해가 드는 같은 빛깔의 땅을 등지면 바위로 보인다.</summary>
        private static float Outline(Vector3 eye, Vector3 at, Vector3 sun)
        {
            Vector3 side = Vector3.Cross(Vector3.up, at - eye).normalized; float sum = 0f;
            foreach (float x in new[] { -2.4f, 0f, 2.4f }) foreach (float y in new[] { 1f, 2f, 3f })
            { Vector3 p = at + side * x + Vector3.up * y, to = (p - eye).normalized; if (!Physics.Raycast(p + to * 3f, to, out RaycastHit hit, 2500f, ~0, QueryTriggerInteraction.Ignore)) sum += 1f; else if (Vector3.Dot(hit.normal, sun) < .1f || Physics.Raycast(hit.point + hit.normal * .3f, sun, 1500f, ~0, QueryTriggerInteraction.Ignore)) sum += .8f; }
            return sum / 9f;
        }

        /// <summary>거주 모듈에서 뱃머리를 돌아(ship = 뱃머리 앞) 광맥으로 걸을 때 고개를 돌리지 않아도 그 몸이 보이는 자리의 수(열두 곳 가운데).</summary>
        private static int Ahead(Vector3 ship, Vector3 ore, Vector3 body)
        {
            Vector3 way = Vector3.ProjectOnPlane(ore - ship, Vector3.up); int n = 0;
            for (int i = 0; i < 12; i++) { Vector3 e = ship + way * (i * .07f); e.y = High(e.x, e.z) + 1.7f; Vector3 to = body - e; if (to.magnitude > 58f || to.magnitude < 20f || Vector3.Angle(way, Vector3.ProjectOnPlane(to, Vector3.up)) > 33f) continue; if (!Physics.Raycast(e, to.normalized, to.magnitude - 4f, ~0, QueryTriggerInteraction.Ignore)) n++; } return n;
        }

        /// <summary>처음 만나는 생물: 첫 광맥 둘레 15~60m의 트인 빈터에 있는 순한 초식 무리(돌등수). 길에서 바로 보이고, 가장 평평하고 넓은 곳을 고른다.</summary>
        internal static void Grazers(Vector3 ship, Vector3 ore)
        {
            GameObject root = GameObject.Find("Creatures"); CreatureData d = Ready("wild_hulkback"); if (root == null || d == null) { Debug.LogWarning("[Creature] 첫 무리를 두지 못했다"); return; } Physics.SyncTransforms(); if (ground == null) ground = Object.FindFirstObjectByType<Terrain>();
            Vector3 way = Vector3.ProjectOnPlane(ship - ore, Vector3.up).normalized, seen = ore + way * 22f; seen.y = High(seen.x, seen.z) + 1.7f; Vector3 best = default; int views = 0; var hull = Object.FindFirstObjectByType<RPG.World.ShipController>(); Vector3 bend = hull != null ? hull.transform.TransformPoint(ShipAssembler.Local(0f, 38f, 0f)) : ship; float score = float.MaxValue, stands = 0f; RPG.World.SkyData sky = RPG.World.SkyData.Default; Vector3 sun = Quaternion.AngleAxis((sky.startHour - 12f) * 15f, RPG.World.SkyData.Direction(sky.pole)) * RPG.World.SkyData.Direction(sky.sunNoon); Vector3 size = ground.terrainData.size, zero = ground.transform.position;
            Vector3 cross = new Vector3(way.z, 0f, -way.x) * 28f; for (float gx = -60f; gx <= 60f; gx += 4f) for (float gz = -60f; gz <= 60f; gz += 4f)
            {
                var p = new Vector3(ore.x + gx, 0f, ore.z + gz); float gap = (p - new Vector3(ore.x, 0f, ore.z)).magnitude; if ((p - new Vector3(ship.x, 0f, ship.z)).magnitude < 45f || gap < 15f || gap > 60f || Wet(p.x, p.z)) continue; float steep = 0f; for (int k = 0; k < 8; k++) steep = Mathf.Max(steep, Steep(p.x + Mathf.Cos(k * .785f) * 7f, p.z + Mathf.Sin(k * .785f) * 7f)); if (steep > 16f) continue;
                p.y = High(p.x, p.z); Vector3 body = p + Vector3.up * 2f, look = body - seen; int west = Ahead(bend - cross, ore, body), mid = Ahead(bend, ore, body), east = Ahead(bend + cross, ore, body); if (west + mid + east == 0) continue; int trees = ground.terrainData.treeInstances.Count(t => { var q = new Vector2(t.position.x * size.x + zero.x, t.position.z * size.z + zero.z); var from = new Vector2(seen.x, seen.z); var to = new Vector2(p.x, p.z); float u = Mathf.Clamp01(Vector2.Dot(q - from, to - from) / (to - from).sqrMagnitude); return (q - to).magnitude < 9f || u > .1f && (q - Vector2.Lerp(from, to, u)).magnitude < 2.5f; });
                int ahead = west + mid + east; float clear = Outline(seen, p, sun), s = Mathf.Max(0, 12 - ahead) * 8f + (4 - Mathf.Min(west, 1) - Mathf.Min(mid, 1) * 2 - Mathf.Min(east, 1)) * 20f + steep + trees * 6f + (1f - clear) * 45f + (Physics.Raycast(p + Vector3.up * 2f, sun, 900f, ~0, QueryTriggerInteraction.Ignore) ? 20f : 0f); if (s < score) { score = s; best = p; stands = clear; views = ahead; } // 윤곽이 드러나고 몸에 해가 드는 곳
            }
            if (score == float.MaxValue) { Debug.LogWarning("[Creature] 첫 무리를 둘 빈터가 없다"); return; }
            TerrainData soil = ground.terrainData; TreeInstance[] all = soil.treeInstances, kept = all.Where(t => new Vector2(t.position.x * size.x + zero.x - best.x, t.position.z * size.z + zero.z - best.z).magnitude > 12f).ToArray(); if (kept.Length < all.Length) { soil.SetTreeInstances(kept, false); EditorUtility.SetDirty(soil); } // 밝은 빈터
            Home(root.transform, "First_Grazers", best.x, best.z, 3f, "wild_hulkback 2"); var h = root.transform.Find("Habitat_First_Grazers").GetComponent<CreatureHabitat>(); h.gentle = true; h.minPlayerDistance = 38f; Debug.Log($"[Creature] 첫 무리 {best:F0}: 광맥에서 {Vector3.Distance(best, ore):F0}m, 배에서 {Vector3.Distance(best, ship):F0}m, 걸림 {score:F0}, 하늘이나 그늘을 등진 몫 {stands:P0}, 걷는 길 세 갈래의 서른여섯 곳 가운데 앞에 보이는 곳 {views}, 비운 식물 {all.Length - kept.Length}");
        }

        /// <summary>부수거나 싸우지 않는 장식. 땅에 맞춰 기울인다.</summary>
        private static int Decorate(Transform root, string name, string set, Vector3 at, float near, float far, int count, System.Random random)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/hive/{set}/machines/{name}.prefab"); if (prefab == null) { if (!absent.Contains(name)) absent.Add(name); return 0; } bool flat = set == "hive_creep"; int made = 0; Vector3 size = ground.terrainData.size;
            var taken = flat ? new List<Vector3>() : root.GetComponentsInChildren<Creature>().Select(c => c.transform.position).Concat(root.GetComponentsInChildren<Transform>().Where(t => t.name.StartsWith("Dress_")).Select(t => t.position)).ToList();
            for (int i = 0; i < count * 60 && made < count; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2f, r = Mathf.Lerp(near, far, Mathf.Pow((float)random.NextDouble(), 1.5f)), x = at.x + Mathf.Cos(a) * r, z = at.z + Mathf.Sin(a) * r; var p = new Vector3(x, High(x, z) - .02f, z); if (Wet(x, z) || Steep(x, z) > (flat ? 28f : 20f) || taken.Any(t => (t - p).magnitude < (flat ? 3.5f : 4.5f))) continue;
                Vector3 up = ground.terrainData.GetInterpolatedNormal((x - ground.transform.position.x) / size.x, (z - ground.transform.position.z) / size.z); var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.name = (flat ? "Creep_" : "Dress_") + name; go.transform.SetPositionAndRotation(p, Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, (float)random.NextDouble() * 360f, 0f)); taken.Add(p); made++;
            }
            return made;
        }

        private static int Build(Transform root, string who, Vector3 at, float near, float far, int count, System.Random random)
        {
            CreatureData d = Ready(who); if (d == null) return 0; int made = 0; var taken = root.GetComponentsInChildren<Creature>().Select(c => c.transform.position).ToList();
            for (int i = 0; i < count * 60 && made < count; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2f, r = Mathf.Lerp(near, far, (float)random.NextDouble()), x = at.x + Mathf.Cos(a) * r, z = at.z + Mathf.Sin(a) * r; if (Wet(x, z) || Steep(x, z) > 22f) continue; var p = new Vector3(x, High(x, z) - .05f, z); if (taken.Any(t => (t - p).magnitude < d.radius + 5f)) continue;
                var go = (GameObject)PrefabUtility.InstantiatePrefab(d.prefab, root); bool guards = who == "hive_wall" || who == "hive_turret"; go.transform.SetPositionAndRotation(p, Quaternion.Euler(0f, guards ? Mathf.Atan2(x - at.x, z - at.z) * Mathf.Rad2Deg : (float)random.NextDouble() * 360f, 0f)); if (who == "hive_spire") go.transform.localScale = Vector3.one * SpireScale; taken.Add(p); made++; // 방벽과 포탑은 바깥을 본다
            }
            if (made < count) Debug.LogWarning($"[Creature] {who}: 둘 자리가 모자라 {made}/{count}개만 두었다"); return made;
        }
    }
}
