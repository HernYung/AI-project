using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using RPG.Creatures;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 땅을 걷는 종의 디딘 발. Feet은 걷기와 달리기 동작을 초당 60장으로 펼쳐 발마다 땅에 닿는 때와 닿는 점을 재고(CreatureAssembler가 프리팹에 넣는다),
    /// Run은 그 종을 걷기·살피기·달리기 빠르기로 옮기며 닿은 점이 땅 위에서 밀리는 빠르기(m/s)를 고치기 전 규칙과 견준다. 장면도 플레이도 필요 없다.
    /// </summary>
    public static class GaitCheck
    {
        private sealed class Shape
        {
            public Transform root; public SkinnedMeshRenderer[] skins; public List<Transform> tips = new List<Transform>(); public int[] leg; private readonly Mesh mesh = new Mesh(); private readonly List<Vector3> temp = new List<Vector3>();
            public List<string> names = new List<string>(); public Transform[] main;

            public Shape(Transform root)
            {
                this.root = root; skins = root.GetComponentsInChildren<SkinnedMeshRenderer>(); var l = new List<int>(); var m = new List<Transform>();
                foreach (SkinnedMeshRenderer s in skins) foreach (BoneWeight w in s.sharedMesh.boneWeights)
                {
                    Transform t = s.bones[w.boneIndex0]; string key = ""; for (Transform u = t; u != null && u != root; u = u.parent) if (u.name.StartsWith("Leg_") || u.name.StartsWith("Arm_")) { key = Regex.Replace(u.name, "_\\d+$", ""); break; }
                    int k = key == "" ? -1 : names.IndexOf(key); if (key != "" && k < 0) { k = names.Count; names.Add(key); } l.Add(k); m.Add(t);
                }
                leg = l.ToArray(); main = m.ToArray();
            }

            public Vector3[] Points(bool world)
            {
                var all = new List<Vector3>(leg.Length); foreach (SkinnedMeshRenderer s in skins) { s.BakeMesh(mesh, true); mesh.GetVertices(temp); Matrix4x4 m = world ? s.transform.localToWorldMatrix : root.worldToLocalMatrix * s.transform.localToWorldMatrix; foreach (Vector3 v in temp) all.Add(m.MultiplyPoint3x4(v)); } return all.ToArray();
            }

            public void Free() => Object.DestroyImmediate(mesh);
        }

        private static AnimationClip Clip(Animation a, string name) => a == null ? null : AnimationUtility.GetAnimationClips(a.gameObject).FirstOrDefault(c => c != null && c.name.Split('|').Last() == name);

        internal static CreatureBody.Foot[] Feet(Transform root, Animation anim, float height)
        {
            var was = root.GetComponentsInChildren<Transform>(true).Select(t => (t, t.localPosition, t.localRotation, t.localScale)).ToArray(); var shape = new Shape(root); var feet = new Dictionary<int, CreatureBody.Foot>();
            foreach (string name in new[] { "Walk", "Run" })
            {
                AnimationClip c = Clip(anim, name); if (c == null) continue; int n = Mathf.Max(12, Mathf.RoundToInt(c.length * 60f)); var pose = new List<Vector3[]>(); void Set(int k) => c.SampleAnimation(anim.gameObject, (k % n) * c.length / n); for (int k = 0; k < n; k++) { Set(k); pose.Add(shape.Points(false)); }
                for (int f = 0; f < shape.names.Count; f++)
                {
                    int[] own = Enumerable.Range(0, shape.leg.Length).Where(i => shape.leg[i] == f).ToArray(); float[] low = pose.Select(p => own.Min(i => p[i].y)).ToArray(); float floor = low.OrderBy(y => y).ElementAt(n / 12), touch = Mathf.Max(floor, 0f) + Mathf.Max(.008f, height * .01f); if (floor > height * .05f || floor < -height * .1f) continue; // 땅에 안 닿는 팔
                    // 닿아 있고 뒤로 가고 있는 가장 긴 구간
                    var on = new bool[n]; for (int k = 0; k < n; k++) { int q = (k + 1) % n; if (low[k] >= touch || low[q] >= touch) continue; float back = Median(own.Where(i => pose[k][i].y < low[k] + .004f + height * .001f).Select(i => pose[k][i].z - pose[q][i].z)); on[k] = back > 0f; }
                    int best = 0, start = 0; if (on.All(x => x)) continue; for (int k = 0; k < n; k++) { if (on[k] && !on[(k + n - 1) % n]) { int len = 0; while (on[(k + len) % n]) len++; if (len > best) { best = len; start = k; } } } if (best < 2) continue;
                    Set(start + best / 2); Vector3[] mid = pose[(start + best / 2) % n]; float least = low[(start + best / 2) % n]; int[] touchers = own.Where(i => mid[i].y < least + .004f + height * .002f).ToArray(); Transform tip = touchers.GroupBy(i => shape.main[i]).OrderByDescending(g => g.Count()).First().Key; Vector3 sole = Vector3.zero; foreach (int i in touchers) sole += mid[i]; sole = tip.InverseTransformPoint(root.TransformPoint(sole / touchers.Length));
                    if (!feet.TryGetValue(f, out CreatureBody.Foot foot))
                    {
                        var chain = new List<Transform>(); for (Transform u = tip; u != null && u != root; u = u.parent) { chain.Insert(0, u); if (Regex.IsMatch(u.name, "^(Leg|Arm)_.*_01$")) break; } if (chain.Count < 2 || !Regex.IsMatch(chain[0].name, "_01$")) continue; feet[f] = foot = new CreatureBody.Foot { bones = chain.ToArray() };
                    }
                    else if (foot.bones.Last() != tip) sole = foot.bones.Last().InverseTransformPoint(tip.TransformPoint(sole));
                    var span = new Vector2((float)start / n, (float)best / n); if (name == "Walk") { foot.walk = span; foot.walkSole = sole; } else { foot.run = span; foot.runSole = sole; }
                }
            }
            foreach (var (t, p, r, s) in was) { t.localPosition = p; t.localRotation = r; t.localScale = s; } shape.Free(); return feet.Values.ToArray();
        }

        private static float Median(IEnumerable<float> all) { float[] a = all.OrderBy(x => x).ToArray(); return a.Length == 0 ? 0f : a[a.Length / 2]; }

        [MenuItem("RPG/점검/발 미끄러짐")] public static void Run()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); bool bad = false; string only = System.Environment.GetEnvironmentVariable("RPG_ONLY") ?? "";
            foreach (CreatureCatalog.Entry e in CreatureCatalog.All)
            {
                CreatureData d = CreatureAssembler.Load(e.id); if (e.structure || d == null || d.prefab == null || d.flies || d.Rooted || only != "" && !only.Split(',').Contains(e.id)) continue;
                GameObject g = Object.Instantiate(d.prefab, Vector3.zero, Quaternion.identity); var body = g.GetComponent<CreatureBody>(); body.Prepare(d); var shape = new Shape(g.transform);
                Debug.Log($"[Gait] {e.id}: {string.Join(", ", body.feet.Select(f => $"{f.bones.Last().name}({f.bones.Length}) 걷기 {f.walk.x:F2}+{f.walk.y:F2} 달리기 {f.run.x:F2}+{f.run.y:F2}"))}");
                foreach (var (what, speed, fast) in new[] { ("걷기", d.walkSpeed, false), ("살피러 갈 때", Mathf.Lerp(d.walkSpeed, d.runSpeed, .25f), false), ("달리기", d.runSpeed, true) })
                {
                    bool wasRun = speed >= (d.clipWalk + d.clipRun) * (fast ? .42f : .55f); float wasRate = Mathf.Clamp(speed / Mathf.Max(.1f, wasRun ? d.clipRun : d.clipWalk), .4f, 1.9f); CreatureClip now = CreatureBody.Gait(d, speed, fast, out float rate); // 앞의 것은 12월 25일에 고치기 전 규칙
                    var before = Slide(shape, body, wasRun ? CreatureClip.Run : CreatureClip.Walk, speed, wasRate, false); var free = Slide(shape, body, now, speed, rate, false); var after = Slide(shape, body, now, speed, rate, true); bad |= after.speed > .15f || after.speed < 0f;
                    Debug.Log($"[GaitTable]|{e.id}|{what}|{speed:F2}|{(wasRun ? "달리기" : "걷기")} x{wasRate:F2}|{before.speed:F2}|{before.drift * 100f:F1}|{(now == CreatureClip.Run ? "달리기" : "걷기")} x{rate:F2}|{free.speed:F2}|{free.drift * 100f:F1}|{after.speed:F2}|{after.drift * 100f:F1}|{(after.speed > before.speed + .01f ? "나빠짐" : "")}");
                }
                shape.Free(); Object.DestroyImmediate(g);
            }
            Debug.Log($"[GaitCheck] {(bad ? "실패" : "통과")}: 디딘 발이 밀리는 빠르기의 가운데 값이 0.15m/s 아래"); if (Application.isBatchMode) RunMany.Exit(bad ? 3 : 0);
        }

        /// <summary>초당 60장으로 여러 걸음을 옮기며 잰다. speed = 닿아 있는 발의 가장 낮은 점들이 밀리는 빠르기의 가운데 값, drift = 한 번 디딜 때 밀린 거리의 가운데 값(m).</summary>
        private static (float speed, float drift) Slide(Shape shape, CreatureBody body, CreatureClip clip, float speed, float rate, bool pin)
        {
            const float dt = 1f / 60f; AnimationClip c = Clip(body.anim, clip.ToString()); bool run = clip == CreatureClip.Run; float height = body.transform.lossyScale.y * .001f; var slips = new List<float>(); var drifts = new List<float>(); Transform root = shape.root; root.position = Vector3.zero; Vector3[] last = null; int frames = Mathf.CeilToInt(c.length / rate * 60f * 5f); var sum = new Vector3[body.feet.Length]; var was = new bool[body.feet.Length]; float phase = 0f, before = 0f;
            int[][] own = body.feet.Select(f => { int k = shape.names.IndexOf(Regex.Replace(f.bones[0].name, "_\\d+$", "")); return Enumerable.Range(0, shape.leg.Length).Where(i => shape.leg[i] == k).ToArray(); }).ToArray(); body.Pin(-1, 0f, 10f); body.Pin(-1, 0f, 10f);
            for (int k = 0; k < frames; k++)
            {
                root.position += Vector3.forward * (speed * dt); phase = Mathf.Repeat(k * dt * rate / c.length, 1f); c.SampleAnimation(body.anim.gameObject, phase * c.length); if (pin) body.Pin((int)clip, phase, dt); Vector3[] now = shape.Points(true);
                for (int f = 0; f < own.Length && last != null && k > frames / 5; f++)
                {
                    Vector2 on = run ? body.feet[f].run : body.feet[f].walk; bool down = on.y > 0f && Mathf.Repeat(phase - on.x, 1f) < on.y && Mathf.Repeat(before - on.x, 1f) < on.y;
                    if (!down) { if (was[f]) drifts.Add(sum[f].magnitude); was[f] = false; sum[f] = Vector3.zero; continue; }
                    float low = own[f].Min(i => last[i].y); int[] sole = own[f].Where(i => last[i].y < low + .004f + height).ToArray(); var v = new Vector3(Median(sole.Select(i => now[i].x - last[i].x)), 0f, Median(sole.Select(i => now[i].z - last[i].z))); slips.Add(v.magnitude / dt); sum[f] += v; was[f] = true;
                }
                last = now; before = phase;
            }
            return (slips.Count == 0 ? -1f : Median(slips), Median(drifts));
        }
    }
}
