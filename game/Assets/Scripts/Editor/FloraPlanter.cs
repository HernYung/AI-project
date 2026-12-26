using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;
using Random = System.Random;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역의 외계 식물(World/Props/gear/flora, 종 표는 flora.json)을 심는다. RegionBuilder가 지형을 만들 때 부른다.
    /// 나무·덤불은 지형 나무로, 바닥 식물은 지형 풀로, 모양 그대로 부딪혀야 하는 것(쓰러진 나무, 뼈, 흙기둥)은 프리팹으로 따로 놓는다.
    /// 정글의 자리는 make_region.py가 정한 alien.bin 그대로다. 난수는 씨앗이 정해져 있어 다시 지어도 같은 자리에 난다.
    /// </summary>
    internal static class FloraPlanter
    {
        private const string Flora = WeaponAssembler.Gear + "/flora";
        [Serializable] private class Info { public string name, biome, attach, collider; public float spacing, slopeMax, scaleMin, scaleMax, weight, height, width, colliderRadius, colliderHeight; public bool detail; public float[] lodScreen; }
        [Serializable] private class Table { public Info[] plants; }

        /// <summary>심는 수의 위 한계: 정글의 덤불과 꽃, 황무지의 덤불, 물가의 갈대, 물에 뜬 잎.</summary>
        private const int Undergrowth = 6500, Scrub = 6000, Reeds = 420, Pads = 200;
        private const int Cell = 4;
        private static readonly string[] Big = { "tree_buttress", "tree_canopy", "tree_hangroot" }, Small = { "tree_fern", "tree_paddle", "tree_twist" };

        private static Dictionary<string, Info> table;
        private static Dictionary<string, Material> mats;
        private static Dictionary<string, int> index;
        private static readonly Dictionary<string, Vector3[]> forks = new Dictionary<string, Vector3[]>();
        private static TerrainData data;
        private static RegionBuilder.Region info;
        private static float[,,] ground;
        private static List<Vector4[]> roads, rivers;
        private static float[,] jungle;
        private static Crowd crowd;
        private static List<TreeInstance> trees;
        private static int big;

        /// <summary>둘레에 있는 것들을 빨리 찾는 격자.</summary>
        private class Crowd
        {
            private const float Size = 16f; private readonly Dictionary<(int, int), List<(float x, float z, float r, string kind)>> cells = new Dictionary<(int, int), List<(float x, float z, float r, string kind)>>();
            private static int At(float v) => Mathf.FloorToInt(v / Size);
            public void Add(float x, float z, float r, string kind) { var k = (At(x), At(z)); if (!cells.TryGetValue(k, out var l)) cells[k] = l = new List<(float x, float z, float r, string kind)>(); l.Add((x, z, r, kind)); }
            /// <summary>다른 것과는 몸이 닿지 않고, 같은 종과는 spacing만큼 떨어졌는가.</summary>
            public bool Free(float x, float z, float r, string kind, float spacing)
            {
                int far = Mathf.CeilToInt(Mathf.Max(r + 4f, spacing) / Size); for (int cz = At(z) - far; cz <= At(z) + far; cz++) for (int cx = At(x) - far; cx <= At(x) + far; cx++)
                    if (cells.TryGetValue((cx, cz), out var l)) foreach (var o in l) { float dx = o.x - x, dz = o.z - z, need = o.kind == kind ? Mathf.Max(spacing, r + o.r) : r + o.r; if (dx * dx + dz * dz < need * need) return false; }
                return true;
            }
        }

        // ---------- 심기 ----------
        /// <summary>나무 원형과 나무를 더한다. list에는 이미 심은 전나무·바위·마른 나무가 들어 있다.</summary>
        public static void Trees(TerrainData terrain, RegionBuilder.Region region, float[,,] splat, List<TreePrototype> protos, List<TreeInstance> list)
        {
            data = terrain; info = region; ground = splat; trees = list; mats = null; forks.Clear(); index = new Dictionary<string, int>(); crowd = new Crowd(); roads = Lines("roads"); rivers = Lines("rivers"); table = JsonUtility.FromJson<Table>(File.ReadAllText($"{Flora}/flora.json")).plants.ToDictionary(p => p.name);
            foreach (Info p in table.Values.Where(p => !p.detail && p.collider != "mesh" && p.attach != "wall" && p.attach != "wall_hang")) { index[p.name] = protos.Count; protos.Add(new TreePrototype { prefab = Prefab(p) }); }
            Wither(list); foreach (TreeInstance t in list) crowd.Add(t.position.x * info.size, t.position.z * info.size, t.prototypeIndex == 0 || t.prototypeIndex == 2 ? 1.2f : .9f * t.widthScale, "old");
            int Count(Action plant) { int before = list.Count; plant(); return list.Count - before; }
            int wild = Count(Jungle), low = Count(Undergrow), waste = Count(Waste), wet = Count(Shore);
            Debug.Log($"[Region] 외계 식물: 정글 나무와 덩굴 {wild}(큰 나무 {big}), 정글 덤불 {low}, 황무지 {waste}, 물가 {wet}, 원형 {index.Count}종");
        }

        /// <summary>군체가 물들인 붉은 땅에서는 푸른 나무를 걷어 내고, 셋에 하나쯤만 말라 죽은 채로 남긴다.</summary>
        private static void Wither(List<TreeInstance> list)
        {
            var r = new Random(70); int gone = 0, dead = 0; float usual = list.Where(t => t.prototypeIndex == 4).Select(t => t.widthScale).DefaultIfEmpty(1f).Average();
            for (int i = list.Count - 1; i >= 0; i--)
            {
                TreeInstance t = list[i]; if (t.prototypeIndex != 0 && t.prototypeIndex != 2 && t.prototypeIndex != 3 || Splat(t.position.x * info.size, t.position.z * info.size, 5) < .12f) continue;
                if (r.NextDouble() > .35) { list.RemoveAt(i); gone++; } else { t.prototypeIndex = 4; t.widthScale = t.heightScale = usual * Range(r, .75f, 1.2f); list[i] = t; dead++; }
            }
            Debug.Log($"[Region] 물든 땅의 나무: 걷어 냄 {gone}, 말라 죽음 {dead}");
        }

        /// <summary>alien.bin의 자리마다 새 나무 하나. 큰 나무는 저희끼리 떨어지고, 자리가 모자라면 작은 나무가 선다.</summary>
        private static void Jungle()
        {
            float[] f = RegionBuilder.Floats("alien"); int n = Mathf.CeilToInt(info.size / Cell); jungle = new float[n, n]; var r = new Random(71); big = 0;
            for (int i = 0; i < f.Length; i += 4)
            {
                float x = f[i], z = f[i + 1]; for (int cz = Mathf.Max(0, (int)(z - 18) / Cell); cz <= Mathf.Min(n - 1, (int)(z + 18) / Cell); cz++) for (int cx = Mathf.Max(0, (int)(x - 18) / Cell); cx <= Mathf.Min(n - 1, (int)(x + 18) / Cell); cx++)
                { float d = new Vector2((cx + .5f) * Cell - x, (cz + .5f) * Cell - z).magnitude; jungle[cz, cx] = Mathf.Max(jungle[cz, cx], Mathf.Clamp01((18f - d) / 9f)); }
                string first = Pick(r, Big), other = Pick(r, Small); if (r.NextDouble() < .62 && Try(r, first, x, z, 1f, "big", 11.5f)) { big++; Hang(r, first); } else Try(r, other, x, z, .5f);
            }
        }

        /// <summary>방금 심은 큰 나무의 가지에 덩굴과 이끼를 늘어뜨린다.</summary>
        private static void Hang(Random r, string tree)
        {
            TreeInstance t = trees[trees.Count - 1]; Vector3[] at = Forks(tree); if (at.Length == 0) return; int n = r.Next(0, 4); var foot = new Vector3(t.position.x * info.size, t.position.y * data.size.y, t.position.z * info.size);
            for (int i = 0; i < n; i++)
            {
                Vector3 p = foot + Quaternion.AngleAxis(t.rotation * Mathf.Rad2Deg, Vector3.up) * at[r.Next(at.Length)] * t.heightScale; string kind = r.NextDouble() < .45 ? "vine_hang" : "moss_hang"; Info v = table[kind];
                float room = p.y - RegionBuilder.Ground(p.x, p.z) - 1.2f, s = Mathf.Min(Range(r, v.scaleMin, v.scaleMax), room / v.height); if (s >= v.scaleMin * .7f) Add(kind, p, s, r);
            }
        }

        /// <summary>매달 자리: 줄기 재질의 점 가운데 밑동에서 떨어진 높은 것들.</summary>
        private static Vector3[] Forks(string tree)
        {
            if (forks.TryGetValue(tree, out var done)) return done; Transform part = AssetDatabase.LoadAssetAtPath<GameObject>($"{Flora}/{tree}/{tree}.prefab").transform.Find("LOD1"); Mesh mesh = part.GetComponent<MeshFilter>().sharedMesh; float tall = table[tree].height;
            int bark = Array.FindIndex(part.GetComponent<MeshRenderer>().sharedMaterials, m => m.name.EndsWith("trunk") || m.name.EndsWith("bark")); SubMeshDescriptor sub = mesh.GetSubMesh(Mathf.Max(0, bark));
            return forks[tree] = CreatureAssembler.Vertices(mesh).Skip(sub.firstVertex).Take(sub.vertexCount).Where(v => v.y > tall * .42f && v.y < tall * .85f && new Vector2(v.x, v.z).magnitude > tall * .1f).Where((v, i) => i % 7 == 0).ToArray();
        }

        /// <summary>정글 바닥: 덤불, 꽃, 균.</summary>
        private static void Undergrow()
        {
            var r = new Random(72); string[] kinds = table.Values.Where(p => p.biome == "jungle" && p.attach == "ground" && index.ContainsKey(p.name) && !p.name.StartsWith("tree_")).Select(p => p.name).ToArray(); Vector2 reach = Reach();
            for (int i = 0, made = 0; i < Undergrowth * 14 && made < Undergrowth; i++) { float x = Range(r, 0f, reach.x), z = Range(r, 0f, reach.y); if (r.NextDouble() > At(x, z) * (.35f + .65f * Clump(x, z, 11f))) continue; string k = Pick(r, kinds); if (Try(r, k, x, z, .35f + table[k].colliderRadius)) made++; }
        }

        /// <summary>황무지: 넓은 땅에 고루 흩지 않고, 길에서 보이는 곳을 중심으로 덤불과 잔돌을 무리 지어 심는다. 무리마다 주된 종이 하나 있다.</summary>
        private static void Waste()
        {
            var r = new Random(73); string[] kinds = table.Values.Where(p => p.biome == "waste" && index.ContainsKey(p.name)).Select(p => p.name).ToArray(); int made = 0, groups = 0, stones = 0;
            for (int i = 0; i < 40000 && made < Scrub; i++)
            {
                float cx, cz; if (r.NextDouble() < .72) { Vector4[] line = roads[r.Next(roads.Count)]; if (r.NextDouble() > line.Length / 261f) continue; int k = r.Next(1, line.Length - 1); Vector2 side = Beside(line, k) * (Range(r, 7f, 75f) * (r.Next(2) * 2 - 1)); cx = line[k].x + side.x; cz = line[k].y + side.y; } else { cx = Range(r, 8f, info.size - 8f); cz = Range(r, 8f, info.size - 8f); }
                if (!Clear(cx, cz, 2f) || Bare(cx, cz) < .5f || Steep(cx, cz) > 24f) continue; float wide = Range(r, 3f, 9f); int want = Mathf.RoundToInt(wide * Range(r, 1.6f, 2.6f)); string main = Pick(r, kinds), other = Pick(r, kinds); groups++;
                for (int k = 0; k < want * 3 && want > 0; k++)
                {
                    float a = Range(r, 0f, Mathf.PI * 2f), d = wide * (float)r.NextDouble(), x = cx + Mathf.Cos(a) * d, z = cz + Mathf.Sin(a) * d; if (Bare(x, z) <= 0f) continue; string kind = r.NextDouble() < .65 ? main : other; Info p = table[kind];
                    if (Try(r, kind, x, z, .35f + p.colliderRadius, null, Mathf.Min(p.spacing, p.width * .8f))) { made++; want--; }
                }
                for (int k = r.Next(2, 6); k > 0; k--)
                {
                    float a = Range(r, 0f, Mathf.PI * 2f), d = wide * Range(r, .3f, 1.2f), x = cx + Mathf.Cos(a) * d, z = cz + Mathf.Sin(a) * d, s = Range(r, .15f, .5f); if (Bare(x, z) <= 0f || !Clear(x, z, s) || Road(x, z) < s + .8f || !crowd.Free(x, z, s, "stone", s)) continue;
                    trees.Add(new TreeInstance { prototypeIndex = 1, position = new Vector3(x / info.size, (RegionBuilder.Ground(x, z) - s * .12f) / data.size.y, z / info.size), widthScale = s, heightScale = s * Range(r, .7f, 1.1f), rotation = Range(r, 0f, 6.28f), color = Color.white, lightmapColor = Color.white }); crowd.Add(x, z, s, "stone"); stones++;
                }
            }
            Debug.Log($"[Region] 황무지 무리 {groups}곳, 덤불 {made}, 잔돌 {stones}");
        }

        /// <summary>얕은 물가의 갈대와 호수에 뜬 잎. 물든 땅(군체)에는 나지 않는다.</summary>
        private static void Shore()
        {
            var r = new Random(74); int reeds = 0, pads = 0; float[] l = info.lake; Info reed = table["reed_joint"], pad = table["water_pads"];
            for (int i = 0; i < 60000 && (reeds < Reeds || pads < Pads); i++)
            {
                bool lake = r.NextDouble() < .7; float x, z, level;
                if (lake) { x = Range(r, l[0], l[2]); z = Range(r, l[1], l[3]); level = info.water; }
                else { Vector4[] line = rivers[r.Next(rivers.Count)]; int k = r.Next(1, line.Length - 1); Vector2 side = Beside(line, k) * (line[k].w * Range(r, .4f, 1f) * (r.Next(2) * 2 - 1)); x = line[k].x + side.x; z = line[k].y + side.y; level = line[k].z; }
                if (x < 4 || z < 4 || x > info.size - 4 || z > info.size - 4) continue; float deep = level - RegionBuilder.Ground(x, z); if (deep < -.1f || deep > 1.8f || Splat(x, z, 5) > .25f || Clump(x, z, 26f) < .45f || Road(x, z) < 3f) continue;
                if (deep < .5f) { if (reeds < Reeds && Try(r, reed.name, x, z, .5f)) reeds++; }
                else if (lake && pads < Pads && crowd.Free(x, z, 1f, pad.name, pad.spacing)) { Add(pad.name, new Vector3(x, level, z), Range(r, pad.scaleMin, pad.scaleMax), r); crowd.Add(x, z, 1f, pad.name); pads++; }
            }
        }

        /// <summary>배에서 떨어진 개척선 앞머리까지 걷는 길(tools/world/make_region.py의 BOW와 같다). 비워 둔다.</summary>
        private static readonly Vector2[] Climb = { new Vector2(452f, 562f), new Vector2(520f, 604f), new Vector2(580f, 640f), new Vector2(640f, 680f), new Vector2(654f, 703f), new Vector2(682f, 716f), new Vector2(706f, 720f), new Vector2(718f, 732f), new Vector2(721f, 747f), new Vector2(742f, 752f), new Vector2(768f, 764f), new Vector2(778f, 782f), new Vector2(787f, 799f), new Vector2(792f, 814f), new Vector2(786f, 825f), new Vector2(782.5f, 837f), new Vector2(783.5f, 844.5f) };

        /// <summary>모양 그대로 부딪히는 것: 정글의 쓰러진 나무와 그루터기, 황무지의 뼈·흙기둥·소금·간헐천. 황무지 것의 절반은 길에서 보이는 곳에 둔다.</summary>
        public static void Solid()
        {
            var root = new GameObject("Flora").transform; var r = new Random(75); var text = new List<string>(); Vector2 reach = Reach();
            foreach (var (kind, count) in new[] { ("log_fallen", 26), ("stump", 40), ("bone_ribs", 7), ("bone_skull", 5), ("mound_spire", 46), ("geyser_vent", 9), ("salt_cluster", 30) })
            {
                Info p = table[kind]; GameObject prefab = Prefab(p); int made = 0; bool wild = p.biome == "jungle"; float body = p.width * .4f;
                for (int i = 0; i < count * 400 && made < count; i++)
                {
                    float x, z; if (wild) { x = Range(r, 0f, reach.x); z = Range(r, 0f, reach.y); }
                    else if (i % 2 == 0) { Vector4[] line = roads[r.Next(roads.Count)]; int k = r.Next(1, line.Length - 1); Vector2 side = Beside(line, k) * (Range(r, 11f, 60f) * (r.Next(2) * 2 - 1)); x = line[k].x + side.x; z = line[k].y + side.y; }
                    else { x = Range(r, 10f, info.size - 10f); z = Range(r, 10f, info.size - 10f); }
                    if (kind == "geyser_vent" && x > 250f && x < 900f && z > 380f && z < 920f) continue; // 흰 간헐천은 추락 현장과 개척선 길에서 눈덩이처럼 튄다
                    if (!Clear(x, z, body) || r.NextDouble() > (wild ? At(x, z) : Bare(x, z)) || Steep(x, z) > p.slopeMax || Road(x, z) < body + 2f || !crowd.Free(x, z, body, kind, p.spacing)) continue;
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); Vector3 up = Vector3.Slerp(Vector3.up, data.GetInterpolatedNormal(x / info.size, z / info.size), .8f); go.transform.SetPositionAndRotation(new Vector3(x, RegionBuilder.Ground(x, z), z), Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, Range(r, 0f, 360f), 0f));
                    go.transform.localScale = Vector3.one * Range(r, p.scaleMin, p.scaleMax); crowd.Add(x, z, body, kind); made++;
                }
                text.Add($"{kind} {made}/{count}");
            }
            Debug.Log($"[Region] 부딪히는 식물과 뼈: {string.Join(", ", text)}");
        }

        // ---------- 바닥 식물(지형 풀) ----------
        /// <summary>풀 원형을 더하고 층마다 밀도를 만든다. 원래 있던 풀은 정글에서 절반 넘게 솎는다.</summary>
        public static List<int[,]> Details(List<DetailPrototype> protos, int[,] grass)
        {
            int d = grass.GetLength(0); var layers = new List<int[,]> { grass }; var r = new Random(76); (string kind, float chance)[] floor = { ("ground_blades", .5f), ("ground_fern", .32f), ("ground_pads", .2f), ("ground_curl", .06f), ("lichen_mat", .02f) };
            foreach (var (kind, _) in floor) { Info p = table[kind]; protos.Add(new DetailPrototype { usePrototypeMesh = true, useInstancing = true, prototype = Leaflet(p), renderMode = DetailRenderMode.VertexLit, minWidth = p.scaleMin, maxWidth = p.scaleMax, minHeight = p.scaleMin, maxHeight = p.scaleMax, noiseSpread = .3f, healthyColor = Color.white, dryColor = Color.white, alignToGround = .8f, density = 1f }); layers.Add(new int[d, d]); }
            float m = info.size / d;
            for (int z = 0; z < d; z++) for (int x = 0; x < d; x++)
            {
                float wx = (x + .5f) * m, wz = (z + .5f) * m, j = At(wx, wz);
                if (j > 0f)
                {
                    grass[z, x] = Mathf.RoundToInt(grass[z, x] * (1f - .6f * j)); if (Road(wx, wz) < 1.5f || Steep(wx, wz) > 34f) continue; float patch = Clump(wx, wz, 7f);
                    for (int k = 0; k < 4; k++) if (r.NextDouble() < floor[k].chance * j * Mathf.Lerp(.35f, 1.5f, k % 2 == 0 ? patch : 1f - patch)) layers[k + 1][z, x] = 1;
                }
                else if (r.NextDouble() < floor[4].chance && Splat(wx, wz, 2) + Splat(wx, wz, 4) > .5f && Splat(wx, wz, 3) < .1f && Steep(wx, wz) < 16f && Road(wx, wz) > 1.5f) layers[5][z, x] = 1;
            }
            return layers;
        }

        // ---------- 자리 고르기 ----------
        private static Vector2 Reach() => new Vector2(460f, 500f); // 정글이 있는 남서쪽
        private static float At(float x, float z) { int cx = (int)(x / Cell), cz = (int)(z / Cell); return cx < 0 || cz < 0 || cx >= jungle.GetLength(1) || cz >= jungle.GetLength(0) ? 0f : jungle[cz, cx]; }
        private static float Splat(float x, float z, int layer) { int n = ground.GetLength(0); return ground[Mathf.Clamp((int)(z / info.size * n), 0, n - 1), Mathf.Clamp((int)(x / info.size * n), 0, n - 1), layer]; }
        /// <summary>마른 땅인 정도: 모래와 자갈. 정글, 물든 땅, 물속은 아니다.</summary>
        private static float Bare(float x, float z) { float dry = Splat(x, z, 0) + Splat(x, z, 1) + Splat(x, z, 4); return At(x, z) > 0f || Splat(x, z, 5) > .15f || dry < .5f || Under(x, z) ? 0f : dry; }
        /// <summary>호수나 강에 잠기는 자리. 호수 높이는 호수 안에서만 뜻이 있다(배는 호수보다 낮은 땅에 있다).</summary>
        internal static bool Under(float x, float z) => info != null && (x > info.lake[0] && x < info.lake[2] && z > info.lake[1] && z < info.lake[3] && RegionBuilder.Ground(x, z) < info.water + .3f || River(x, z));
        private static bool River(float x, float z) { foreach (Vector4[] line in rivers) foreach (Vector4 a in line) { float dx = a.x - x, dz = a.y - z, reach = a.w * .85f; if (dx * dx + dz * dz < reach * reach) return true; } return false; }
        private static float Steep(float x, float z) => data.GetSteepness(x / info.size, z / info.size);
        private static float Clump(float x, float z, float size) => Mathf.Clamp01((Mathf.PerlinNoise(x / size + 31.7f, z / size + 7.3f) - .3f) * 2.2f);
        private static float Range(Random r, float a, float b) => a + (float)r.NextDouble() * (b - a);
        private static Vector2 Beside(Vector4[] line, int k) { Vector4 d = line[k + 1] - line[k - 1]; return new Vector2(d.y, -d.x).normalized; }

        /// <summary>길 가장자리까지의 거리(m). 40m보다 멀면 그냥 멀다.</summary>
        internal static float Road(float x, float z)
        {
            float best = 40f; var p = new Vector2(x, z);
            foreach (Vector4[] line in roads) for (int i = 0; i < line.Length - 1; i++) { Vector2 a = line[i]; if (Mathf.Abs(a.x - x) > 46f || Mathf.Abs(a.y - z) > 46f) continue; Vector2 ab = (Vector2)line[i + 1] - a; float t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(ab.sqrMagnitude, .01f)); best = Mathf.Min(best, (a + ab * t - p).magnitude - line[i].z); }
            return best;
        }

        /// <summary>배와 추락 고랑, 거주 모듈, 다른 배의 잔해, 군체의 둥지와 첨탑 자리는 비운다. 고랑 둘레의 꺾이고 탄 식물은 TracePlacer가 놓는다.</summary>
        private static bool Clear(float x, float z, float body)
        {
            for (int k = 1; k < Climb.Length; k++) { Vector2 e = Climb[k] - Climb[k - 1], q = new Vector2(x, z) - Climb[k - 1]; if ((q - e * Mathf.Clamp01(Vector2.Dot(q, e) / e.sqrMagnitude)).magnitude < 3.5f + body) return false; }
            foreach (RegionBuilder.Site s in info.sites) { float keep = s.name switch { "base" => 46f, "hab" => 19f, "relay" => 26f, "farm" => 30f, "wreck" => 34f, "mine" => 12f, "spire" => 24f, "nest" => 24f, _ => 0f }; if (keep > 0f && new Vector2(s.x - x, s.z - z).magnitude < keep + body) return false; }
            if (RegionBuilder.Scar(x, z, body)) return false;
            return x > 3f && z > 3f && x < info.size - 3f && z < info.size - 3f;
        }

        private static string Pick(Random r, string[] kinds) { float at = (float)r.NextDouble() * kinds.Sum(k => table[k].weight); foreach (string k in kinds) if ((at -= table[k].weight) <= 0f) return k; return kinds[kinds.Length - 1]; }

        /// <summary>자리가 맞으면 심는다. body = 다른 것과 겹치지 않을 반경, group이 있으면 그 무리끼리 spacing을 지킨다.</summary>
        private static bool Try(Random r, string kind, float x, float z, float body, string group = null, float spacing = 0f)
        {
            Info p = table[kind]; group ??= kind; if (spacing <= 0f) spacing = p.spacing; float steep = Steep(x, z); if (steep > p.slopeMax || !Clear(x, z, body) || Road(x, z) < body + 1f || !crowd.Free(x, z, body, group, spacing)) return false;
            float s = Range(r, p.scaleMin, p.scaleMax), sink = Mathf.Tan(steep * Mathf.Deg2Rad) * Mathf.Max(.1f, p.colliderRadius) * s * .7f; Add(kind, new Vector3(x, RegionBuilder.Ground(x, z) - sink, z), s, r); crowd.Add(x, z, body, group); return true;
        }

        private static void Add(string kind, Vector3 at, float s, Random r) => trees.Add(new TreeInstance { prototypeIndex = index[kind], position = new Vector3(at.x / info.size, at.y / data.size.y, at.z / info.size), widthScale = s, heightScale = s, rotation = (float)r.NextDouble() * Mathf.PI * 2f, color = Color.white, lightmapColor = Color.white });

        private static List<Vector4[]> Lines(string file)
        {
            float[] f = RegionBuilder.Floats(file); int at = 1; var all = new List<Vector4[]>(); for (int i = 0; i < (int)f[0]; i++) { var line = new Vector4[(int)f[at++]]; for (int k = 0; k < line.Length; k++, at += 4) line[k] = new Vector4(f[at], f[at + 1], f[at + 2], f[at + 3]); all.Add(line); } return all;
        }

        // ---------- 재질과 프리팹 ----------
        private static Material Mat(string k)
        {
            string a = $"{Flora}/_atlas/flora_{k}"; bool cut = k == "leaf" || k == "far"; bool trunk = k == "trunk"; string color = a + (cut || trunk ? "_color.png" : "_color.jpg");
            void Import(string path, bool srgb, bool normal, int size)
            {
                var t = (TextureImporter)AssetImporter.GetAtPath(path); var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default; bool keep = cut && srgb; if (t.textureType == type && t.sRGBTexture == srgb && t.maxTextureSize == size && t.anisoLevel == 4 && t.mipMapsPreserveCoverage == keep && t.streamingMipmaps) return;
                t.textureType = type; t.sRGBTexture = srgb; t.maxTextureSize = size; t.anisoLevel = 4; t.wrapMode = TextureWrapMode.Repeat; t.streamingMipmaps = true; t.mipMapsPreserveCoverage = keep; if (keep) { t.alphaIsTransparency = false; t.alphaTestReferenceValue = .4f; } t.SaveAndReimport(); // 멀어져도 잎이 성기지 않게
            }
            Import(color, true, false, 4096); string at = $"{Flora}/_atlas/M_flora_{k}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(at); if (m == null) { m = new Material(Shader.Find("RPG/Flora")); AssetDatabase.CreateAsset(m, at); } m.enableInstancing = true; m.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(color));
            if (k == "far") m.SetFloat("_UseMask", 0f);
            else if (trunk)
            {
                // 굵은 나무 줄기: UV를 쓰지 않는다. 색의 A가 높이라 그대로 두고, 이끼를 따로 단다
                string moss = $"{Flora}/_atlas/flora_moss"; Import(a + "_normal.png", false, true, 4096); Import(moss + "_color.png", true, false, 4096); Import(moss + "_normal.png", false, true, 4096); m.SetFloat("_Trunk", 1f); m.EnableKeyword("_TRUNK"); m.SetFloat("_UseMask", 0f);
                m.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(a + "_normal.png")); m.SetTexture("_MossMap", AssetDatabase.LoadAssetAtPath<Texture2D>(moss + "_color.png")); m.SetTexture("_MossBump", AssetDatabase.LoadAssetAtPath<Texture2D>(moss + "_normal.png"));
            }
            else { Import(a + "_normal.jpg", false, true, 4096); Import(a + "_mask.png", false, false, 2048); m.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(a + "_normal.jpg")); m.SetTexture("_MaskMap", AssetDatabase.LoadAssetAtPath<Texture2D>(a + "_mask.png")); }
            m.SetFloat("_Smoothness", cut ? .1f : 1f); m.SetFloat("_Occlusion", .6f); m.SetFloat("_TransStrength", 1.6f); m.SetColor("_BaseColor", cut ? new Color(1.22f, 1.25f, 1.18f) : new Color(1.12f, 1.12f, 1.12f)); /* 잎 그림이 어두워 우거진 그늘이 검게 뭉개진다: 잎을 밝히고 가림을 덜어 낸다 */ if (cut) { m.SetFloat("_AlphaClip", 1f); m.EnableKeyword("_ALPHATEST_ON"); m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = (int)RenderQueue.AlphaTest; } EditorUtility.SetDirty(m); return m;
        }

        private static GameObject Prefab(Info p)
        {
            var root = new GameObject(p.name); MeshRenderer[] src = Source(p); LOD[] lods = p.lodScreen.Select((h, i) => new LOD(h, new Renderer[] { Part(src, root.transform, i) })).ToArray();
            var g = root.AddComponent<LODGroup>(); g.fadeMode = LODFadeMode.CrossFade; g.animateCrossFading = true; g.SetLODs(lods); g.RecalculateBounds();
            if (p.collider == "capsule") { var c = root.AddComponent<CapsuleCollider>(); c.radius = p.colliderRadius; c.height = p.colliderHeight; c.center = Vector3.up * p.colliderHeight * .5f; }
            else if (p.collider == "mesh") root.AddComponent<MeshCollider>().sharedMesh = root.transform.Find("LOD1").GetComponent<MeshFilter>().sharedMesh;
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{Flora}/{p.name}/{p.name}.prefab"); Object.DestroyImmediate(root); return prefab;
        }

        /// <summary>지형 풀로 쓰는 작은 식물: 가까이서만 보이니 중간 모델 하나.</summary>
        private static GameObject Leaflet(Info p)
        {
            var go = new GameObject(p.name); MeshRenderer r = Part(Source(p), go.transform, 1); go.AddComponent<MeshFilter>().sharedMesh = r.GetComponent<MeshFilter>().sharedMesh; var m = go.AddComponent<MeshRenderer>(); m.sharedMaterials = r.sharedMaterials; m.shadowCastingMode = ShadowCastingMode.Off; Object.DestroyImmediate(r.gameObject);
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, $"{Flora}/{p.name}/{p.name}_detail.prefab"); Object.DestroyImmediate(go); return prefab;
        }

        private static MeshRenderer[] Source(Info p)
        {
            string fbx = $"{Flora}/{p.name}/{p.name}.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); // 재질 이름을 읽어야 하므로 재질 가져오기는 끄지 않는다
            if (mi.importAnimation || mi.animationType != ModelImporterAnimationType.None || mi.importNormals != ModelImporterNormals.Import) { mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.CalculateMikk; mi.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<MeshRenderer>(true);
        }

        private static MeshRenderer Part(MeshRenderer[] src, Transform root, int lod)
        {
            mats ??= new[] { "bark", "earth", "leaf", "far", "trunk" }.ToDictionary(k => k, Mat); MeshRenderer from = src.First(r => r.name.EndsWith($"LOD{lod}")); var part = new GameObject($"LOD{lod}"); part.transform.SetParent(root, false); part.AddComponent<MeshFilter>().sharedMesh = from.GetComponent<MeshFilter>().sharedMesh;
            var made = part.AddComponent<MeshRenderer>(); made.sharedMaterials = from.sharedMaterials.Select(m => mats[mats.Keys.First(k => m.name.Contains("flora_" + k))]).ToArray(); return made;
        }
    }
}
