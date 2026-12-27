using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;
using static RPG.EditorTools.CheckKit;
using Button = UnityEngine.UIElements.Button;
using Key = UnityEngine.InputSystem.Key;
using Object = UnityEngine.Object;
using Stack = RPG.Items.Stack;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 화면에서 "새로 시작"을 눌러 첫 한 시간을 사람이 하는 차례로 한 번에 지나가며 찍는다. 처음 하는 사람이 막힐 곳을 찾는 것이 목적이다.
    /// 자리마다 화면 글까지 든 눈높이 사진과 [Hour] 줄(목표, 화면에 보이는 글, 바라보는 것, 온 방법)을 남긴다. 걷다가 막히면 옮기고 "옮겨 붙임"이라고 적는다. 사진 폴더는 RPG_SHOTS 아래 hour.
    /// </summary>
    public static class FirstHour
    {
        [MenuItem("RPG/점검/첫 한 시간 이어 찍기")] public static void Run() => RunIn("FirstHour", "Assets/Scenes/Region01.unity");
        /// <summary>뒤 토막: 밤, 손전등, 개척선 조각. 한 번에 이으면 편집기 메모리가 8GB를 넘어 나눈다. 앞의 일은 마친 것으로 친다.</summary>
        public static void RunNight() => RunIn("FirstHourNight", "Assets/Scenes/Region01.unity");
        /// <summary>권총, 소총이 든 개인 상자, 채광기를 사람이 서는 앞, 왼쪽, 오른쪽 자리에서 집을 수 있는가. 점검이 자리를 찾아 주지 않는다.</summary>
        [MenuItem("RPG/점검/배 안 물건 집기")] public static void RunGrab() => RunIn("FirstHourGrab", "Assets/Scenes/Region01.unity");
        /// <summary>같은 점검. 채광기 자리를 지금 코드로 다시 놓고 잰다(장면은 저장하지 않는다).</summary>
        public static void RunGrabAgain() => RunIn("FirstHourGrab", "Assets/Scenes/Region01.unity", UseSetup.Again);
        public static void RunOut() => RunIn("FirstHourOut", "Assets/Scenes/Region01.unity");
        public static void RunCraft() => RunIn("FirstHourCraft", "Assets/Scenes/Region01.unity");
        public static void RunHunt() => RunIn("FirstHourHunt", "Assets/Scenes/Region01.unity");
        public static void RunRelay() => RunIn("FirstHourRelay", "Assets/Scenes/Region01.unity");
        /// <summary>추락 장면만.</summary>
        public static void RunCrash() => RunIn("FirstHourCrash", "Assets/Scenes/Region01.unity");
        /// <summary>첫 화면부터 이어서. 편집기에서는 놀이 중에 지역을 불러오는 순간 메모리가 8GB를 넘는다.</summary>
        public static void FromTitle() => RunIn("FirstHour", "Assets/Scenes/Title.unity");

        private const int Wide = 1600, High = 900;
        private static string dir, came; private static int count; private static float born; private static bool jumped;
        private static PanelSettings panel; private static RenderTexture ui, world, panelWas; private static bool clearWas; private static Color clearColor;
        private static Transform eye; private static Interactor hands; private static ShipController ship; private static CharacterController body;

        // ---------- 사진과 기록 ----------
        private static void Screens(bool on)
        {
            if (on)
            {
                panel = Resources.Load<PanelSettings>("UI/Panel"); panelWas = panel.targetTexture; clearWas = panel.clearColor; clearColor = panel.colorClearValue; ui = new RenderTexture(Wide, High, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); world = new RenderTexture(Wide, High, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                panel.targetTexture = ui; panel.clearColor = true; panel.colorClearValue = Color.clear; return;
            }
            if (panel != null) { panel.targetTexture = panelWas; panel.clearColor = clearWas; panel.colorClearValue = clearColor; } if (Camera.main != null) Camera.main.targetTexture = null; if (ui != null) { ui.Release(); world.Release(); } ui = world = null;
        }
        private static Texture2D top, back; private static readonly float[] linear = Enumerable.Range(0, 256).Select(i => Mathf.GammaToLinearSpace(i / 255f)).ToArray();
        private static void Grab(RenderTexture r, ref Texture2D to) { if (to == null) to = new Texture2D(Wide, High, TextureFormat.RGBA32, false); RenderTexture was = RenderTexture.active; RenderTexture.active = r; to.ReadPixels(new Rect(0, 0, Wide, High), 0, 0); RenderTexture.active = was; }
        private static byte Mix(byte u, byte b, float a, bool scene) => (byte)Mathf.RoundToInt(255f * Mathf.LinearToGammaSpace(Mathf.Clamp01(linear[u] + (scene ? linear[b] * a : 0f))));

        private static bool Seen(VisualElement e) { for (; e != null; e = e.parent) if (e.resolvedStyle.display == DisplayStyle.None || e.resolvedStyle.opacity < .05f || e.resolvedStyle.visibility == Visibility.Hidden) return false; return true; }
        /// <summary>지금 화면에 보이는 글.</summary>
        private static string Words() => string.Join(" / ", Object.FindObjectsByType<UIDocument>(FindObjectsSortMode.None).Where(d => d.rootVisualElement != null).SelectMany(d => d.rootVisualElement.Query<TextElement>().ToList()).Where(l => !string.IsNullOrWhiteSpace(l.text) && Seen(l)).Select(l => l.text.Replace('\n', ' ')).Distinct().Take(40));

        /// <summary>한 장 찍고 화면의 글을 적는다. 몇 틀 기다려 화면 판과 카메라가 그림에 다 그려진 뒤 읽는다.</summary>
        private static IEnumerator Shot(string name, string note = "")
        {
            Camera cam = Camera.main; if (cam != null) cam.targetTexture = world; for (int i = 0; i < 3; i++) yield return null;
            string file = $"{++count:00}_{name}"; Grab(ui, ref top); if (cam != null) Grab(world, ref back); var u = top.GetPixelData<Color32>(0); var v = back.GetPixelData<Color32>(0); // 그림 둘을 되풀이해 쓴다: 장마다 새로 만들면 편집기 메모리가 계속 는다
            for (int k = 0; k < u.Length; k++) { Color32 p = u[k], q = v[k]; if (p.a == 0 && cam != null) continue; float a = 1f - p.a / 255f; v[k] = new Color32(Mix(p.r, q.r, a, cam != null), Mix(p.g, q.g, a, cam != null), Mix(p.b, q.b, a, cam != null), 255); }
            File.WriteAllBytes($"{dir}/{file}.jpg", back.EncodeToJPG(88));
            Say($"사진 {file} | {Time.time - born:F0}초 | 시각 {(DayCycle.I != null ? DayCycle.I.Hour.ToString("F1") : "-")} | 온 방법 {came} | 목표 \"{Hud.Goal}\" | 바라보는 것 \"{(hands != null && hands.isActiveAndEnabled && hands.Current is Object o && o != null ? hands.Current.Prompt : "")}\" | 화면 글: {Words()}{(note.Length > 0 ? " | " + note : "")}"); came = "제자리";
        }
        private static float worst = 100f;
        private static void Say(string text) => Debug.Log("[Hour] " + text);

        // ---------- 걷기 ----------
        private static Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
        private static Vector3 In(Vector3 p) { Vector3 l = ship.transform.InverseTransformPoint(p); return new Vector3(-l.x, -l.z, l.y); } // ShipAssembler.Local의 거꾸로
        private static bool Aboard(Vector3 p) { Vector3 l = In(p); return Mathf.Abs(l.x) < 7.6f && Mathf.Abs(l.y) < 32f && l.z > 4.7f; }
        /// <summary>외벽 안쪽인가. 바깥으로 접히는 문을 배 밖에서 만지지 않게 한다.</summary>
        private static bool Within(Vector3 p) => Aboard(p) && Mathf.Abs(In(p).x) < 6f;
        private static float Flat(Vector3 d) => new Vector2(d.x, d.z).magnitude;
        private static Vector3 Land(Vector3 p, float up = 0f) { Terrain t = Terrain.activeTerrain; p.y = t.SampleHeight(p) + t.transform.position.y + up; return p; }
        private static void LookAt(Vector3 at) => Turn(at - eye.position);
        /// <summary>마우스로 도는 것과 같게: 좌우는 몸이, 위아래는 눈만 돈다. 눈만 돌리면 몸과 어깨가 화면에 끼어든다.</summary>
        private static void Turn(Vector3 way) { if (way.sqrMagnitude < .0001f) return; Vector3 e = Quaternion.LookRotation(way).eulerAngles; Man.rotation = Quaternion.Euler(0f, e.y, 0f); eye.localRotation = Quaternion.Euler(Mathf.Clamp(Mathf.DeltaAngle(0f, e.x), -85f, 85f), 0f, 0f); }
        /// <summary>진짜 입력(시점 막대)으로 고개를 돌려 본다: 앞, 위, 조금 아래, 발밑, 빨리 도는 도중. 헬멧 테와 몸이 얼마나 끼는지 본다.</summary>
        private static IEnumerator Mouselook(string where)
        {
            var walk = Man.GetComponent<FirstPersonController>(); bool was = walk.enabled; walk.enabled = true; var pad = UnityEngine.InputSystem.InputSystem.AddDevice<UnityEngine.InputSystem.Gamepad>("HourPad"); var turn = typeof(FirstPersonController).GetMethod("Look", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance); void Slide(float x, float y) { UnityEngine.InputSystem.InputSystem.QueueStateEvent(pad, new UnityEngine.InputSystem.LowLevel.GamepadState { rightStick = new Vector2(x, y) }); if (UnityEngine.Cursor.lockState != CursorLockMode.Locked) turn.Invoke(walk, null); /* 창 없이 돌리면 커서가 잠기지 않아 Look이 불리지 않는다 */ } // 마우스 움직임은 편집기 갱신에서 지워져 게임에 닿지 않는다. 시점 막대는 같은 길(Look)을 지난다
            foreach (var (name, pitch) in new[] { ("ahead", 0f), ("up", -30f), ("down30", 30f), ("feet", 70f) })
            {
                float end = Time.time + 5f; while (Time.time < end) { float gap = pitch - Mathf.DeltaAngle(0f, eye.localEulerAngles.x); if (Mathf.Abs(gap) < 1.5f) break; Slide(0f, -Mathf.Sign(gap) * Mathf.Clamp(Mathf.Abs(gap) / 25f, .3f, 1f)); yield return null; }
                Slide(0f, 0f); yield return .8f; yield return Shot($"look_{where}_{name}", $"고개 {Mathf.DeltaAngle(0f, eye.localEulerAngles.x):F0}도, 몸 {Man.eulerAngles.y:F0}도");
            }
            float back = Time.time + 5f; while (Time.time < back && Mathf.Abs(Mathf.DeltaAngle(0f, eye.localEulerAngles.x)) > 1.5f) { Slide(0f, Mathf.Sign(Mathf.DeltaAngle(0f, eye.localEulerAngles.x)) * .5f); yield return null; }
            float from = Man.eulerAngles.y; for (float t = Time.time + .35f; Time.time < t;) { Slide(1f, 0f); yield return null; } yield return Shot($"look_{where}_turning", $"빨리 도는 도중, 돈 각 {Mathf.DeltaAngle(from, Man.eulerAngles.y):F0}도"); Slide(0f, 0f); yield return null; UnityEngine.InputSystem.InputSystem.RemoveDevice(pad); typeof(GameInput).GetProperty("Pad").GetSetMethod(true).Invoke(null, new object[] { false }); // 검사가 쓴 패드의 단추 이름이 남지 않게
            walk.enabled = was;
        }

        private static bool arrived;
        /// <summary>충돌하며 걸어간다. 막히면 옆으로 비켜 본다. 끝내 못 가면 arrived가 거짓이다.</summary>
        private static IEnumerator Walk(Vector3 goal, float near = .3f, int dodges = 0)
        {
            arrived = false; float best = float.MaxValue, since = Time.time; int side = 0; float until = 0f; Vector3 aside = Vector3.zero;
            while (true)
            {
                Vector3 d = goal - Man.position; d.y = 0f; float left = d.magnitude; if (left < near) { arrived = true; yield break; }
                if (left < best - .15f) { best = left; since = Time.time; } else if (Time.time - since > 2.5f && Time.time > until) { if (side++ >= dodges) yield break; aside = Quaternion.Euler(0f, side % 2 == 0 ? 80f : -80f, 0f) * d.normalized; until = Time.time + 1.2f + side * .5f; since = until; best = float.MaxValue; }
                Vector3 way = Time.time < until ? aside : d.normalized; float step = 4.4f * Time.deltaTime; body.Move(way * Mathf.Min(step, left) + Vector3.down * (6f * Time.deltaTime));
                Turn(Quaternion.Slerp(eye.rotation, Quaternion.LookRotation(way + Vector3.down * .06f), 6f * Time.deltaTime) * Vector3.forward); yield return null;
            }
        }
        private static void Jump(Vector3 at, string why) { jumped = true; Stand(at); came = $"옮겨 붙임({why})"; Say($"옮겨 붙임: {why} → {at:F1}"); }

        /// <summary>배 안에서는 길 점검이 쓰는 길목(RegionPlayCheck.Route)을 따라가고 마지막만 곧장 걷는다.</summary>
        private static IEnumerator Through(Vector3 goal)
        {
            var nodes = RegionPlayCheck.Route.Select(r => S(r.x, r.y, r.floor)).ToArray(); Vector3 me = Man.position; bool Close(Vector3 a, Vector3 b, float far) => Mathf.Abs(In(a).z - In(b).z) < 1.3f && Flat(a - b) < far;
            int[] Near(Vector3 p) { float least = nodes.Where(n => Mathf.Abs(In(n).z - In(p).z) < 1.3f).Select(n => Flat(n - p)).DefaultIfEmpty(99f).Min(); return Enumerable.Range(0, nodes.Length).Where(i => Close(nodes[i], p, least + .4f)).ToArray(); }
            int from = -1, to = -1; foreach (int a in Near(me)) foreach (int b in Near(goal)) if (from < 0 || Mathf.Abs(a - b) < Mathf.Abs(from - to)) { from = a; to = b; }
            if (from >= 0 && from != to) for (int i = from; ; i += to > from ? 1 : -1) { yield return Walk(nodes[i], .12f, 1); if (!arrived) { Say($"길목 {i}에서 막힘 {In(Man.position):F1}"); break; } if (i == to) break; }
        }

        /// <summary>손이 닿고 몸이 들어가는 자리. 가까운 곳부터.</summary>
        private static bool Spot(Component thing, out Vector3 at, out Vector3 aim)
        {
            Physics.SyncTransforms(); bool inside = Aboard(Man.position) && Within(Man.position); float tall = eye.localPosition.y, best = float.MaxValue; at = aim = default;
            foreach (Collider c in thing.GetComponentsInChildren<Collider>().Where(c => c.enabled && !c.isTrigger)) foreach (float part in new[] { .5f, .8f, .25f }) for (float far = .7f; far < 4.5f; far += .3f) for (int a = 0; a < 360; a += 20)
            {
                Vector3 mark = new Vector3(c.bounds.center.x, Mathf.Lerp(c.bounds.min.y, c.bounds.max.y, part), c.bounds.center.z), side = mark + Quaternion.Euler(0f, a, 0f) * Vector3.forward * far;
                if (!Physics.Raycast(side + Vector3.up * .7f, Vector3.down, out RaycastHit floor, 3.2f, ~0, QueryTriggerInteraction.Ignore) || floor.normal.y < .75f || floor.collider.transform.IsChildOf(thing.transform)) continue; float gap = (floor.point - Man.position).sqrMagnitude; if (gap >= best || inside && !Within(floor.point)) continue;
                if (Physics.OverlapCapsule(floor.point + Vector3.up * .45f, floor.point + Vector3.up * 1.5f, .34f, ~0, QueryTriggerInteraction.Ignore).Any(x => !x.transform.IsChildOf(Man))) continue;
                Vector3 look = floor.point + Vector3.up * (tall + .05f); if (!Physics.Raycast(look, mark - look, out RaycastHit hit, 2.3f, ~0, QueryTriggerInteraction.Ignore)) continue;
                if (hit.collider.GetComponentInParent<IInteractable>() is Component i ? i != thing : !hit.collider.transform.IsChildOf(thing.transform)) continue; best = gap; at = floor.point; aim = mark;
            }
            return best < float.MaxValue;
        }

        /// <summary>사람처럼 비탈과 물, 물건을 돌아가는 길(3m 칸). 걸어서 갈 수 없으면 null을 돌려주고 적는다.</summary>
        private static List<Vector3> Route(Vector3 from, Vector3 to, float near, string what)
        {
            const float Cell = 3f, Margin = 160f; Terrain t = Terrain.activeTerrain; TerrainData d = t.terrainData; Vector3 zero = t.transform.position; float x0 = Mathf.Min(from.x, to.x) - Margin, z0 = Mathf.Min(from.z, to.z) - Margin; int w = Mathf.CeilToInt((Mathf.Abs(from.x - to.x) + Margin * 2f) / Cell), h = Mathf.CeilToInt((Mathf.Abs(from.z - to.z) + Margin * 2f) / Cell);
            Vector3 At(int i) => Land(new Vector3(x0 + (i % w + .5f) * Cell, 0f, z0 + (i / w + .5f) * Cell)); int Of(Vector3 p) => Mathf.Clamp((int)((p.z - z0) / Cell), 0, h - 1) * w + Mathf.Clamp((int)((p.x - x0) / Cell), 0, w - 1);
            var open = new sbyte[w * h]; bool Free(int i, Vector3 p) { if (open[i] == 0) { float u = (p.x - zero.x) / d.size.x, v = (p.z - zero.z) / d.size.z; open[i] = (sbyte)(u > .005f && v > .005f && u < .995f && v < .995f && d.GetSteepness(u, v) < 44f && !CreatureLand.Deep(p) && !Physics.CheckCapsule(p + Vector3.up * .9f, p + Vector3.up * 1.6f, .5f, ~0, QueryTriggerInteraction.Ignore) ? 1 : -1); } return open[i] > 0; }
            var cost = new float[w * h]; var back = new int[w * h]; for (int i = 0; i < cost.Length; i++) { cost[i] = float.MaxValue; back[i] = -1; } int s = Of(from), end = -1; cost[s] = 0f; var line = new SortedSet<(float, int)> { (Flat(to - from), s) }; var closed = new HashSet<int>();
            while (line.Count > 0)
            {
                var (_, k) = line.Min; line.Remove(line.Min); if (!closed.Add(k)) continue; Vector3 p = At(k); if (Flat(p - to) < Mathf.Max(near, Cell * 1.5f)) { end = k; break; }
                for (int dz = -1; dz <= 1; dz++) for (int dx = -1; dx <= 1; dx++)
                { int cx = k % w + dx, cz = k / w + dz; if (dx == 0 && dz == 0 || cx < 0 || cz < 0 || cx >= w || cz >= h) continue; int n = cz * w + cx; if (closed.Contains(n)) continue; Vector3 q = At(n); if (!Free(n, q)) continue; float far = Flat(q - p), tilt = Mathf.Abs(q.y - p.y) / far; if (tilt > .84f) continue; float c = cost[k] + far * (1f + tilt * 2f); if (c >= cost[n]) continue; cost[n] = c; back[n] = k; line.Add((c + Flat(to - q), n)); }
            }
            if (end < 0) { Say($"길 없음: {what} 곧은 거리 {Flat(to - from):F0}m, 살펴본 칸 {closed.Count}"); return null; }
            var path = new List<Vector3>(); float length = 0f, steep = 0f; for (int k = end; k >= 0; k = back[k]) { Vector3 p = At(k); if (path.Count > 0) { float f = Flat(path[^1] - p); length += f; steep = Mathf.Max(steep, Mathf.Atan2(Mathf.Abs(path[^1].y - p.y), f) * Mathf.Rad2Deg); } path.Add(p); }
            path.Reverse(); Say($"길: {what} 곧은 거리 {Flat(to - from):F0}m, 걷는 길 {length:F0}m({length / Mathf.Max(1f, Flat(to - from)):F2}배), 가장 가파른 곳 {steep:F0}도"); return path.Where((_, i) => i % 3 == 2 || i == path.Count - 1).ToList();
        }

        /// <summary>눈에서 그 생물의 가슴까지 가리는 것이 없다.</summary>
        private static bool Clear(Creature c, Vector3? eyeAt = null) { if (c == null || c.body == null) return false; Vector3 e = eyeAt ?? eye.position, to = c.body.Chest - e; return !Physics.Raycast(e, to.normalized, out RaycastHit hit, Mathf.Max(0f, to.magnitude - .2f), ~0, QueryTriggerInteraction.Ignore) || hit.collider.transform.IsChildOf(c.transform) || hit.collider.transform.IsChildOf(Man) && (hit.point - e).magnitude < 1f; }
        /// <summary>그 생물이 훤히 보이는 걸을 만한 자리로 옮긴다.</summary>
        private static bool Stance(Creature c, float near, float far)
        {
            for (float r = near; r <= far; r += 3f) for (int a = 0; a < 360; a += 12) { Vector3 p = Land(c.transform.position + Quaternion.Euler(0f, a, 0f) * Vector3.forward * r); Terrain t = Terrain.activeTerrain; if (t.terrainData.GetSteepness((p.x - t.transform.position.x) / t.terrainData.size.x, (p.z - t.transform.position.z) / t.terrainData.size.z) > 18f || CreatureLand.Deep(p) || Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .4f, ~0, QueryTriggerInteraction.Ignore) || !Clear(c, p + Vector3.up * 1.7f)) continue; Jump(p, "생물이 보이는 자리"); return true; }
            Say("생물이 보이는 자리가 없다"); return false;
        }
        /// <summary>화면 글과 창 없이 지금 눈에 보이는 그대로 찍는다.</summary>
        private static void Look(string name) { Camera main = Camera.main; RenderTexture was = main.targetTexture; main.targetTexture = world; main.Render(); Grab(world, ref back); File.WriteAllBytes($"{dir}/{count:00}_{name}.jpg", back.EncodeToJPG(88)); main.targetTexture = was; }
        /// <summary>화면 글 없이 한 곳을 당겨 찍는다.</summary>
        private static void Zoom(string name, Vector3 at, float wide)
        {
            Camera main = Camera.main; var far = new GameObject("HourZoom").AddComponent<Camera>(); far.CopyFrom(main); far.enabled = false; far.transform.SetPositionAndRotation(main.transform.position, Quaternion.LookRotation(at - main.transform.position)); far.nearClipPlane = Mathf.Clamp(Vector3.Distance(at, main.transform.position) - wide * .5f, .25f, 1.5f); far.fieldOfView = Mathf.Clamp(Mathf.Rad2Deg * 2f * Mathf.Atan(wide * .5f / Vector3.Distance(at, main.transform.position)), 4f, 60f); UnityEngine.Rendering.Universal.CameraExtensions.GetUniversalAdditionalCameraData(far).renderPostProcessing = true;
            far.targetTexture = world; far.Render(); Grab(world, ref back); File.WriteAllBytes($"{dir}/{count:00}_{name}_zoom.jpg", back.EncodeToJPG(88)); far.targetTexture = null; Object.Destroy(far.gameObject);
        }

        /// <summary>몸이 큰 물건(난파선 조각) 둘레에서 땅에 서서 겉면 바로 앞에 닿는 자리. 가까운 쪽부터.</summary>
        private static bool Shore(Component thing, out Vector3 at, out Vector3 aim)
        {
            at = aim = default; float best = float.MaxValue; Bounds b = default; bool any = false; foreach (Collider c in thing.GetComponentsInChildren<Collider>()) { if (c.isTrigger) continue; if (!any) { b = c.bounds; any = true; } else b.Encapsulate(c.bounds); } if (!any) return false;
            for (int a = 0; a < 360; a += 10) for (float r = new Vector2(b.extents.x, b.extents.z).magnitude + 3f; r > 1f; r -= .5f)
            {
                Vector3 p = Land(b.center + Quaternion.Euler(0f, a, 0f) * Vector3.forward * r), e = p + Vector3.up * 1.7f, way = Vector3.ProjectOnPlane(b.center - p, Vector3.up).normalized; if (Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .36f, ~0, QueryTriggerInteraction.Ignore)) continue; bool hitIt = false; RaycastHit hit = default;
                foreach (float down in new[] { 0f, .25f, .5f, .9f }) if (Physics.Raycast(e, (way + Vector3.down * down).normalized, out hit, 2.2f, ~0, QueryTriggerInteraction.Ignore) && hit.collider.transform.IsChildOf(thing.transform)) { hitIt = true; break; }
                if (!hitIt) continue; float gap = (p - Man.position).sqrMagnitude; if (gap < best) { best = gap; at = p; aim = hit.point; } break;
            }
            return best < float.MaxValue;
        }

        private static bool ready; private static Vector3 aimed;
        /// <summary>걸어가 바라본다. ready면 E를 누를 수 있다.</summary>
        private static IEnumerator Reach(Component thing, string what)
        {
            ready = false; if (thing == null) { Say($"없음: {what}"); yield break; } if (!Spot(thing, out Vector3 at, out aimed) && !Shore(thing, out at, out aimed)) { Say($"닿을 자리가 없음: {what} {thing.transform.position:F1}"); yield break; }
            if ((at - Man.position).magnitude > .4f) { came = "걸어서"; if (Aboard(Man.position) && Aboard(at)) yield return Through(at); yield return Walk(at, .25f, 2); if (!arrived || Mathf.Abs(Man.position.y - at.y) > .6f) Jump(at, $"{what}까지 걷다가 막힘"); }
            LookAt(aimed); yield return .35f; ready = hands.Current is Component c && c == thing && hands.Current.CanInteract; if (!ready) { Stand(at); LookAt(aimed); yield return .35f; ready = hands.Current is Component d && d == thing && hands.Current.CanInteract; }
            if (!ready) Say($"바라보아도 못 씀: {what}, 보이는 것 \"{hands.Current?.Prompt}\"");
        }
        private static IEnumerator Use(Component thing, string what) { yield return Reach(thing, what); if (!ready) yield break; yield return Tap(Key.E); yield return .3f; }

        private static Pickup Lying(string id) => Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Where(p => p.Stack != null && p.Stack.item.id == id).OrderBy(p => (p.transform.position - Man.position).sqrMagnitude).FirstOrDefault();
        private static ShipButton Pad(ShipButton.Kind k) => Object.FindObjectsByType<ShipButton>(FindObjectsSortMode.None).Where(b => b.kind == k).OrderBy(b => (b.transform.position - Man.position).sqrMagnitude).FirstOrDefault();
        private static Component Console() => ship.GetComponentsInChildren<ShipButton>().Where(b => b.kind == ShipButton.Kind.Door).OrderBy(b => b.name == "RampConsole" ? 0 : 1).FirstOrDefault();
        /// <summary>출발한 데서 얼마나 멀고 어느 쪽인가. 표시 없는 목표를 처음 하는 사람이 얼마나 찾아야 하는지 적는다.</summary>
        private static string Far(Vector3 p) => $"{(p - Man.position).magnitude:F0}m, 보는 쪽에서 {Vector3.SignedAngle(Vector3.ProjectOnPlane(eye.forward, Vector3.up), Vector3.ProjectOnPlane(p - Man.position, Vector3.up), Vector3.up):F0}도, 높이 차 {p.y - Man.position.y:F0}m";

        private static IEnumerator Lift(bool down)
        {
            var lift = Object.FindFirstObjectByType<ShipLift>(); if (lift.AtTop != down) lift.Call(!down); yield return Until(() => !lift.Moving && lift.AtTop == down, 14f); yield return Walk(S(0f, 17f, In(Man.position).z), .15f); came = "걸어서"; if (!arrived) Jump(S(0f, 17f, down ? ShipAssembler.BridgeFloor + .1f : ShipAssembler.UpperFloor + .3f), "승강기 바닥");
            ShipButton pad = Pad(ShipButton.Kind.Lift); if (pad != null) LookAt(pad.GetComponentInChildren<Collider>().bounds.center); yield return .4f; yield return Shot(down ? "lift_down" : "lift_up"); if (hands.Current is ShipButton b && b == pad && b.CanInteract) yield return Tap(Key.E); else { Say("승강기 단추를 바라보아도 안 잡혀 검사가 부른다"); lift.Call(down); }
            yield return .3f; yield return Until(() => !lift.Moving, 14f); Say($"승강기: {(down ? "내려감" : "올라감")}, 선 자리 {In(Man.position):F1}"); yield return .5f;
        }

        /// <summary>격납고 램프로 나간다(목표 글이 알려 주는 길). 처음이면 단추, 문턱, 땅에서 찍는다.</summary>
        private static IEnumerator Out(bool first)
        {
            if (ship.DoorPhase < 1f) { yield return Reach(Console(), "격납고 옆문 단추"); if (first) yield return Shot("cargo_button"); if (!ship.WantOpen) { if (ready) yield return Tap(Key.E); if (!ship.WantOpen) { Say("단추로 못 열어 검사가 연다"); ship.ToggleDoor(); } } yield return .5f; float asked = Time.time; yield return Until(() => ship.DoorPhase >= 1f, 25f); if (first) Say($"램프가 다 내려가기까지 {Time.time - asked:F0}초"); }
            if (Aboard(Man.position)) yield return Through(S(0f, 3.6f, ShipAssembler.LowerFloor)); yield return Walk(S(-2f, -3f, 0f)); yield return Walk(S(-3.3f, ShipAssembler.CargoY, 0f), .15f); came = "걸어서"; if (!arrived) Jump(S(-3.3f, ShipAssembler.CargoY, ShipAssembler.LowerFloor + .1f), "격납고 옆문 문턱");
            if (first) { LookAt(SiteShots.FirstView(ship).look); yield return 1f; yield return Shot("first_view", "고정 촬영 자리 first_out"); }
            yield return Walk(S(-5.5f, -3f, 0f)); yield return Walk(S(-16f, -3f, 0f), .3f, 2); if (!arrived) Jump(Land(S(-16f, -3f, 0f)), "화물 경사판"); if (first) { LookAt(SiteShots.FirstView(ship, true).look); yield return .8f; yield return Shot("first_ground", "고정 촬영 자리 first_foot"); }
        }
        private static IEnumerator Back()
        {
            if (Flat(S(-16f, -3f, 0f) - Man.position) > 6f) yield return Trek(Land(S(-16f, -3f, 0f)), "램프 앞으로", 1.5f); foreach (var (x, y) in new[] { (-5.5f, -3f), (-2f, -3f), (0f, 3.6f) }) { yield return Walk(S(x, y, 0f), .3f, 2); if (!arrived) break; } if (!arrived || !Aboard(Man.position)) Jump(S(0f, 3.6f, ShipAssembler.LowerFloor + .1f), "램프로 올라오기");
        }
        private static IEnumerator Trek(Vector3 goal, string what, float near = 2f, Func<bool> seen = null) { float was = Time.timeScale, at = Time.time; Vector3 from = Man.position; Time.timeScale = 3f; came = "걸어서"; bool tried = false, again = false; var way = Flat(goal - from) > 25f ? Route(from, goal, near, what) : null;
            if (way != null) foreach (Vector3 p in way) { yield return Walk(p, 1.6f, 4); if (seen != null && seen()) { arrived = true; break; } if (!arrived) { if (way.Count > 0 && !tried) { tried = true; way = Route(Man.position, goal, near, what + " 다시"); if (way != null) { again = true; break; } } break; } }
            if (again) foreach (Vector3 p in way) { yield return Walk(p, 1.6f, 4); if (seen != null && seen()) { arrived = true; break; } if (!arrived) break; }
            if (seen == null || !seen()) { if (way == null || arrived) yield return Walk(goal, near, 8); } Time.timeScale = was; if (seen != null && seen()) { Say($"걷기: {what}(으)로 가다가 {Flat(Man.position - from):F0}m에서 보임, {Time.time - at:F0}초"); yield break; } Say($"걷기: {what} {Flat(goal - from):F0}m, {Time.time - at:F0}초, {(arrived ? "닿음" : $"막힘 {Man.position:F1}, 남은 {Flat(goal - Man.position):F0}m")}"); if (!arrived) Jump(Land(goal + (from - goal).normalized * near), what + "까지 걷다가 막힘"); }

        internal static IEnumerator Script() => Host("hour", Play());
        internal static IEnumerator Late() => Host("hour_night", Night());
        internal static IEnumerator Grabs() => Host("hour_grab", Grab());
        internal static IEnumerator Fall() => Host("hour_crash", Crash());
        private static IEnumerator Host(string folder, IEnumerator play)
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"); dir = (string.IsNullOrEmpty(to) ? Path.GetFullPath("Temp/Shots") : to) + "/" + folder; if (Directory.Exists(dir)) Directory.Delete(dir, true); Directory.CreateDirectory(dir); count = 0; jumped = false; came = "제자리"; born = Time.time;
            string save = Path.Combine(Path.GetTempPath(), "RPG_FirstHour"); if (Directory.Exists(save)) Directory.Delete(save, true); SaveDisk.Folder = save; Screens(true); float whole = -1f; bool fell = false; while (true) { PlayerHealth me = PlayerHealth.I; if (me != null) { if (whole >= 0f && me.Health < whole - 2f || me.Dead && !fell) { Creature by = CreatureWorld.All.Where(c => c != null && !c.Dead).OrderBy(c => Flat(c.transform.position - Man.position)).FirstOrDefault(); Say($"{(me.Dead ? "쓰러짐" : "다침")}: 체력 {whole:F0} → {me.Health:F0}, 자리 {Man.position:F1}, 가까운 생물 {(by != null ? $"{by.data.id} {by.Now} {Flat(by.transform.position - Man.position):F1}m" : "없음")}"); } whole = me.Health; worst = Mathf.Min(worst, whole); fell = me.Dead; } bool more; try { more = play.MoveNext(); } catch { Screens(false); throw; } if (!more) break; yield return play.Current; } Time.timeScale = 1f; Screens(false);
        }

        private static IEnumerator Play()
        {
            // ---------- 첫 화면 ----------
            float pressedAt = Time.realtimeSinceStartup;
            if (SceneManager.GetActiveScene().name == "Title")
            {
                yield return 2f; yield return Shot("title"); Button start = Object.FindObjectsByType<UIDocument>(FindObjectsSortMode.None).SelectMany(d => d.rootVisualElement.Query<Button>().ToList()).FirstOrDefault(b => b.text == "새로 시작"); Report("첫 화면에 새로 시작이 있다", start != null); if (start == null) yield break;
                pressedAt = Time.realtimeSinceStartup; using (var e = NavigationSubmitEvent.GetPooled()) { e.target = start; start.SendEvent(e); } yield return Until(() => SceneManager.GetActiveScene().name == "Region01" && Object.FindFirstObjectByType<Opening>() != null && Camera.main != null, 60f);
            }
            else Say("첫 화면은 따로 찍었다(끊어 이은 자리: 편집기 메모리 한도). 여기서부터는 이어진다");
            Opening open = Object.FindFirstObjectByType<Opening>(); Report("새로 시작으로 추락이 시작된다", open != null, $"{SceneManager.GetActiveScene().name}, 실제 {Time.realtimeSinceStartup - pressedAt:F0}초 걸림"); if (open == null) yield break; Say("누른 뒤 추락까지 화면에 불러오는 중 표시가 있는지는 여기서 못 본다"); Camera.main.targetTexture = world;
            born = Time.time; eye = Camera.main.transform; hands = Man.GetComponent<Interactor>(); body = Man.GetComponent<CharacterController>(); ship = Object.FindFirstObjectByType<ShipController>(); Inventory bag = Inventory.I; ItemStore Store() => Inventory.I.Store; var screens = Object.FindFirstObjectByType<ItemScreens>();

            // ---------- 추락과 깨어남: 번짐이 얼마나 가는지 ----------
            yield return Until(() => Time.time - born > 5f, 9f); yield return Shot("crash_air"); yield return Until(() => Time.time - born > 11f, 9f); yield return Shot("crash_slide");
            Volume Blur() => Object.FindObjectsByType<Volume>(FindObjectsSortMode.None).FirstOrDefault(v => v.name == "Opening Blur"); string Now() => $"{open.Now}, 흐림 {open.Blurred:F2}, 걸음 {PlayerFeel.Move:F2}, 시선 {PlayerFeel.Look:F2}";
            yield return Until(() => open.Now == Opening.Stage.Wake, 20f); float wake = Time.time; yield return 3f; yield return Shot("wake_floor", Now()); yield return 3.5f; yield return Shot("wake_rise", Now()); yield return Until(() => open.Now >= Opening.Stage.Steady, 10f); float awake = Time.time, walks = -1f, clear = -1f;
            for (int i = 0; i < 4 && open.Now == Opening.Stage.Steady; i++) { yield return Shot($"steady_{(Time.time - awake):F0}s", Now()); float next = awake + (i + 1) * 2f; while (Time.time < next && open.Now == Opening.Stage.Steady) { if (walks < 0f && PlayerFeel.Move > .5f) walks = Time.time - awake; if (clear < 0f && open.Blurred <= .01f) clear = Time.time; yield return null; } }
            yield return Until(() => open.Now == Opening.Stage.Done, 10f); float done = Time.time, sharp = clear < 0f ? done : clear; yield return Shot("done_0s", Now()); Say($"깨어남: 눈뜬 뒤 {awake - wake:F1}초에 조작이 돌아오기 시작, 걸음이 절반 돌아온 것은 그 {walks:F1}초 뒤, 흐림이 사라진 것은 {sharp - awake:F1}초 뒤, 걸음이 다 돌아온 것은 {done - awake:F1}초 뒤"); yield return 3f; yield return Shot("done_3s", Now());
            Report("번짐이 연출 뒤에 남지 않는다", Blur() == null || !Blur().gameObject.activeInHierarchy); foreach (Volume v in Object.FindObjectsByType<Volume>(FindObjectsSortMode.None).Where(v => v.isActiveAndEnabled && v.weight > 0f)) Say($"켜진 후처리: {v.name}, 무게 {v.weight:F2}, 앞섬 {v.priority}, {(v.sharedProfile != null ? string.Join(",", v.sharedProfile.components.Where(c => c.active).Select(c => c.GetType().Name)) : "")}");
            yield return Mouselook("bridge"); Man.GetComponent<FirstPersonController>().enabled = false;

            // ---------- 함교: 화면 셋 ----------
            Say($"함교에서 권총까지 {(Lying("pistol_gauss") != null ? Far(Lying("pistol_gauss").transform.position) : "없음")}"); yield return Walk(S(0f, 18.9f, 0f), .1f); came = "걸어서"; foreach (var (x, id) in new[] { (-.66f, "console.drive"), (.12f, "console.comms"), (.78f, "console.life") }) { float from = Time.time; while (Time.time - from < 1.6f || !StoryEvents.Has(id) && Time.time - from < 5f) { LookAt(S(x, 20.12f, ShipAssembler.BridgeFloor + .92f)); yield return null; } Say($"{id}: {(StoryEvents.Has(id) ? $"{Time.time - from:F1}초 만에" : "바라보아도 안 됨")}, 눈에서 {(S(x, 20.12f, ShipAssembler.BridgeFloor + .92f) - eye.position).magnitude:F2}m"); } yield return .6f; yield return Shot("bridge_panels"); Report("함교 화면을 보면 다음 목표", Hud.Goal.StartsWith("무기고"), Hud.Goal);
            yield return Lift(true);

            // ---------- 무기고, 개인 상자 ----------
            Pickup gun = Lying("pistol_gauss"); var box = Object.FindObjectsByType<Storage>(FindObjectsSortMode.None).FirstOrDefault(s => s.name == "Personal Box"); yield return Shot("upper_deck", $"권총 {(gun != null ? Far(gun.transform.position) : "없음")}, 개인 상자 {(box != null ? Far(box.transform.position) : "없음")}, 옆 에어록 {Far(S(5.2f, 17.2f, ShipAssembler.UpperFloor))}");
            yield return Through(S(4.6f, 17.2f, ShipAssembler.UpperFloor)); yield return Walk(S(5.4f, 17.2f, 0f), .2f); LookAt(S(7.4f, 17.5f, ShipAssembler.UpperFloor + 1.3f)); yield return .6f; yield return Shot("airlock_locked", $"누를 수 있는지 {hands.Current != null && hands.Current.CanInteract}"); float route = Time.time;
            yield return Reach(gun, "무기고 권총"); yield return Shot("armory"); if (ready) { yield return Tap(Key.E); yield return .4f; } Stack held = Store().Find(Of("pistol_gauss")); Report("권총을 집었다", held != null); if (held != null) { yield return 1.5f; yield return Shot("pistol_taken", $"집은 뒤 손에 {(Man.GetComponent<WeaponArsenal>().Current != null ? "들려 있다" : "없다(직접 들어야 한다)")}"); }
            yield return Reach(box, "개인 상자"); yield return Shot("personal_box"); if (ready) { yield return Tap(Key.E); yield return .6f; yield return Shot("personal_box_open"); foreach (Stack s in box.Store.stacks.ToArray()) bag.TakeFrom(box.Store, s, s.count); yield return .3f; if (screens.Usable) screens.Close(); } Say($"소총까지 걸린 시간(에어록에서) {Time.time - route:F0}초"); Report("소총을 꺼냈다", Store().Count(Of("rifle_gauss")) == 1); Report("소총을 꺼내면 채광기 목표", Hud.Goal.StartsWith("정비소"), Hud.Goal); Report("처음 집은 권총이 손에 들린다", Man.GetComponent<WeaponArsenal>().Current != null); yield return .5f;
            Pickup tool = Lying("tool_miner"); Say($"채광기: {(tool != null ? $"배 안 {In(tool.transform.position):F1}, {Far(tool.transform.position)}" : "없음")}"); yield return Reach(tool, "채광기"); yield return Shot("miner"); if (ready) { yield return Tap(Key.E); yield return .4f; } Say($"장비를 다 챙기기까지(에어록에서) {Time.time - route:F0}초"); Report("다 챙기면 램프 목표", Hud.Goal.StartsWith("격납고 램프"), Hud.Goal);

            Say($"끝. 놀이 시간 {(Time.time - born) / 60f:F1}분(걷기 빨리 감기 포함), 옮겨 붙인 자리 {(jumped ? "있음(위 줄)" : "없음")}, 쓰러짐 {PlayerState.Down}, 체력 {PlayerHealth.I.Health:F0}");
        }

        // ---------- 토막: 앞이 막혀도 뒤를 볼 수 있게 저마다 제 시작 상태를 만들고 저장해 둔다 ----------
        private static readonly string[] Aboveboard = { "console.drive", "console.comms", "console.life" };
        /// <summary>앞의 일을 마친 상태를 만들어 "part" 칸에 저장한다. upto: 0 장비를 막 다 챙김, 1 모듈이 내려앉고 광석까지 캠, 2 통신까지 고침.</summary>
        private static IEnumerator Ready(string part, int upto)
        {
            yield return Begin(); Object.FindFirstObjectByType<Opening>().Skip(); yield return 1f; Man.GetComponent<FirstPersonController>().enabled = false; Inventory bag = Inventory.I; foreach (string id in Aboveboard) StoryEvents.Raise(id); yield return .3f;
            foreach (string id in new[] { "pistol_gauss", "rifle_gauss", "tool_miner" }) { if (bag.Store.Count(Of(id)) == 0) bag.Store.Add(Of(id), 1); StoryEvents.Raise("got." + id); yield return .3f; }
            if (upto > 0)
            {
                foreach (string id in new[] { "ship.left", "wasteland.seen" }) { StoryEvents.Raise(id); yield return .3f; } Time.timeScale = 4f; ship.rig.StartTest(); yield return Until(() => ship.hab.State == HabModule.Stage.Landed && StoryEvents.Has("opening.done"), 240f); Time.timeScale = 1f; Say($"거주 모듈 {ship.hab.State}, 첫날 시작 {StoryEvents.Has("opening.done")}"); if (!StoryEvents.Has("opening.done")) StoryEvents.Raise("opening.done"); yield return .4f;
                StoryEvents.Raise("hab.entered"); yield return .4f; StoryEvents.Raise("ore.mined", 5); bag.Store.Add(Of("ore_crystal"), 5); yield return .4f;
            }
            if (upto > 1) { StoryEvents.Raise("craft.made"); StoryEvents.Raise("craft.part_antenna"); yield return .4f; StoryEvents.Raise("comms.repaired"); yield return .4f; }
            bool kept = Save.Write("part_" + part); Say($"토막 {part}: 앞의 일은 검사가 마친 것으로 쳤다. 시작 저장 {(kept ? SaveDisk.PathOf("part_" + part) : "못 함: " + Save.WhyNot)}, 목표 \"{Hud.Goal}\""); Man.GetComponent<FirstPersonController>().enabled = false; hands.enabled = true;
        }

        /// <summary>한 마리에게 끊어 쏘며 몇 발마다 가까이 당겨 찍는다. 맞은 자리, 상처, 상태, 거리를 적는다.</summary>
        private static IEnumerator Fire(Creature foe, WeaponArsenal arms, int bursts, string name)
        {
            float hp = PlayerHealth.I.Health, begun = Time.time; arms.Scripted = true; Vector3 Chest() => foe.body.Chest;
            if (name == "hunter_0" || name == "hunter_1") // 맞은 순간부터의 피: 한 발만 쏘고 느린 시간으로 세 번 찍는다
            {
                float was = foe.Health, wait = Time.time + 1.5f; while (Time.time < wait && foe != null && foe.Health >= was) { LookAt(Chest()); arms.ScriptFire = true; yield return null; } arms.ScriptFire = false; float struck = Time.time; Time.timeScale = .1f;
                foreach (float after in new[] { .03f, .1f, .25f }) { while (Time.time < struck + after) yield return null; if (foe != null) Zoom($"{name}_blood_{after * 1000f:F0}ms", Chest(), foe.data.length * 1.2f); } Time.timeScale = 1f; Say($"피 사진 {name}: 체력 {was:F0} → {(foe != null ? foe.Health : 0f):F0}, 찍은 때 0.03, 0.1, 0.25초");
            }
            for (int i = 0; i < bursts && foe != null && !foe.Dead && !PlayerState.Down; i++)
            {
                float before = foe.Health, far = Flat(foe.transform.position - Man.position), end = Time.time + .3f; while (Time.time < end && foe != null && !foe.Dead) { LookAt(Chest()); arms.ScriptFire = true; yield return null; } arms.ScriptFire = false; if (foe == null) break; LookAt(Chest()); yield return null;
                yield return Shot($"{name}_{i}_close", $"가림 {!Clear(foe)}, 맞은 자리 \"{foe.LastWound}\", 체력 {before:F0} → {foe.Health:F0}, 상태 {foe.Now}, 거리 {far:F0} → {Flat(foe.transform.position - Man.position):F0}m"); if (foe != null) Zoom(name, Chest(), foe.data.length * 1.8f); float hold = Time.time + .9f; while (Time.time < hold && foe != null) { LookAt(Chest()); yield return null; } yield return Shot($"{name}_{i}_after", foe != null ? $"상태 {foe.Now}, 거리 {Flat(foe.transform.position - Man.position):F0}m, 죽음 {foe.Dead}" : "");
            }
            arms.ScriptFire = arms.Scripted = false; Say($"쏘기 {name}: {(foe == null || foe.Dead ? "쓰러짐" : "살아 있음")}, {Time.time - begun:F0}초, 내 체력 {hp:F0} → {PlayerHealth.I.Health:F0}");
        }

        internal static IEnumerator PartOut() => Host("hour_out", Outdoors());
        internal static IEnumerator PartCraft() => Host("hour_craft", Crafting());
        internal static IEnumerator PartHunt() => Host("hour_hunt", Hunting());
        internal static IEnumerator PartRelay() => Host("hour_relay", Relay());

        /// <summary>바깥에서 채굴까지.</summary>
        private static IEnumerator Outdoors()
        {
            yield return Ready("out", 0); Inventory bag = Inventory.I; ItemStore Store() => Inventory.I.Store; var screens = Object.FindFirstObjectByType<ItemScreens>(); Vector3 home = ship.transform.position; Vector3 H(float z) => ship.hab.transform.TransformPoint(new Vector3(0f, 0f, z)); Jump(S(0f, 3.6f, ShipAssembler.LowerFloor + .1f), "격납고"); yield return 1f; Stack side = Store().Find(Of("pistol_gauss")); if (side != null) { bag.Use(side); yield return 2f; LookAt(S(-5f, 3.6f, ShipAssembler.LowerFloor + 1.6f)); yield return .5f; yield return Shot("pistol_inside"); Jump(Land(S(-24f, -3f, 0f)), "권총 든 바깥 사진"); yield return .5f; LookAt(S(-60f, -20f, 3f)); yield return .8f; yield return Shot("pistol_outside"); bag.Stow(); Jump(S(0f, 3.6f, ShipAssembler.LowerFloor + .1f), "격납고"); yield return 1f; }
            // ---------- 첫 풍경 ----------
            yield return Out(true);
            yield return Mouselook("outside"); var watch = Object.FindFirstObjectByType<StoryWatch>(); Vector3 mark; if (watch.Find("wasteland.seen", out mark)) { Say($"주위를 둘러본다의 표시 {Far(mark)}"); float end = Time.time + 2.5f; while (Time.time < end) { LookAt(mark); yield return null; } } yield return 1f; yield return Shot("look_around"); Report("둘러보면 점검 목표", Hud.Goal.StartsWith("우주선의 외부"), Hud.Goal);

            // ---------- 돌아가 점검, 거주 모듈 ----------
            float back = Time.time; yield return Back();
            yield return Reach(Pad(ShipButton.Kind.Test), "램프 곁 점검 화면"); Say($"밖에서 점검 화면까지 {Time.time - back:F0}초(걷기 빨리 감기 포함)"); yield return Shot("inspect_button"); if (ready) yield return Tap(Key.E); else ship.rig.StartTest(); float test = Time.time; yield return Until(() => ship.hab.State == HabModule.Stage.Flying, 60f); yield return 1.5f; yield return Shot("hab_flying", $"점검 뒤 {Time.time - test:F0}초"); yield return Out(false);
            float hold = Time.time; yield return Until(() => StoryEvents.Has("opening.done"), 60f); yield return 1f; Vector3 hab = ship.hab.transform.position; yield return Shot("hab_goal", $"거주 모듈 {ship.hab.State}, {Far(hab)}, 밖에서 기다린 시간 {Time.time - hold:F0}초"); Report("거주 모듈이 내려앉아 첫날이 시작된다", StoryEvents.Has("opening.done"), Hud.Goal);
            yield return Trek(Land(H(-13f)), "거주 모듈 앞"); LookAt(hab + Vector3.up * 3f); yield return .6f; yield return Shot("hab_outside");
            var door = Object.FindFirstObjectByType<HabControl>(); yield return Use(door, "거주 모듈 문"); if (!ship.hab.WantOpen) ship.hab.ToggleDoor(); yield return Until(() => ship.hab.DoorPhase >= 1f && !ship.hab.Moving, 15f); Stand(Land(H(-13f))); yield return Walk(H(-5.3f)); yield return Walk(H(-3.1f)); if (!arrived || !StoryEvents.Has("hab.entered")) { yield return 1f; if (!StoryEvents.Has("hab.entered")) Jump(H(-2f) + Vector3.up * 2.6f, "거주 모듈 안"); } yield return 1f; LookAt(H(5f) + Vector3.up * 3.6f); yield return Shot("hab_inside"); Report("모듈에 들어가면 광석 목표", Hud.Goal.StartsWith("사이오닉"), Hud.Goal);

            // ---------- 잔해 ----------
            yield return Walk(H(-5.3f)); yield return Walk(H(-13f)); if (!arrived) Jump(Land(H(-13f)), "모듈에서 나오기"); var loot = Object.FindObjectsByType<MonoBehaviour>(FindObjectsSortMode.None).Where(m => (m is Pickup || m is Storage || m is LogPickup || m is HeldTool) && !Aboard(m.transform.position) && !m.transform.IsChildOf(ship.transform) && !m.transform.IsChildOf(ship.hab.transform) && !m.transform.IsChildOf(Man)).OrderBy(m => Flat(m.transform.position - home)).ToArray();
            Say($"배 밖에서 뒤지거나 주울 수 있는 것 {loot.Length}곳. 가까운 것부터: {string.Join(", ", loot.Take(8).Select(m => $"{m.GetType().Name} {(m as IInteractable)?.Prompt} 배에서 {Flat(m.transform.position - home):F0}m"))}"); if (loot.Length > 0 && Flat(loot[0].transform.position - home) < 200f) { yield return Trek(Land(loot[0].transform.position), "첫 잔해", 5f); LookAt(loot[0].transform.position); yield return .5f; yield return Shot("wreck_loot_far"); yield return Reach(loot[0], "첫 잔해"); yield return Shot("wreck_loot"); if (ready) { yield return Tap(Key.E); yield return .8f; yield return Shot("wreck_loot_used"); if (screens.Usable) screens.Close(); } } else yield return Shot("wreck_loot_none", "배에서 200m 안에 뒤질 잔해가 없다");

            // ---------- 첫 생물: 살피고, 쏘고, 달아나는지 본다 ----------
            var arms = Man.GetComponent<WeaponArsenal>(); Creature foe = CreatureWorld.All.Where(c => c != null && !c.Dead).OrderBy(c => Flat(c.transform.position - home)).FirstOrDefault(); Say($"살아 있는 생물 {CreatureWorld.All.Count(c => c != null && !c.Dead)}마리, 가장 가까운 것 {(foe != null ? $"{foe.data.name}, 배에서 {Flat(foe.transform.position - home):F0}m, {Far(foe.transform.position)}" : "없음")}, 처음 만남 신호 {(StoryEvents.Has("creature.near") ? "이미 왔음" : "아직")}");
            if (foe != null)
            {
                OreVein goal = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item != null && v.item.id == "ore_crystal").OrderBy(v => Flat(v.transform.position - home)).FirstOrDefault(); bool Seen() => Flat(foe.transform.position - Man.position) < 60f && Vector3.Angle(Vector3.ProjectOnPlane(eye.forward, Vector3.up), Vector3.ProjectOnPlane(foe.transform.position - Man.position, Vector3.up)) < 38f && Clear(foe); if (goal != null) yield return Trek(Land(goal.transform.position), "표시된 광맥", 7f, Seen); Report("광석으로 가는 길에서 첫 생물이 보인다", Seen(), $"거리 {Flat(foe.transform.position - Man.position):F0}m"); if (!Seen()) Stance(foe, 30f, 48f); if (Flat(foe.transform.position - Man.position) > 43f) yield return Trek(Land(foe.transform.position), "첫 생물", 40f, () => Flat(foe.transform.position - Man.position) < 43f && Clear(foe)); for (int i = 0; i < 4; i++) { float to = Time.time + 1f; while (Time.time < to) { LookAt(foe.body.Chest); yield return null; } yield return Shot($"creature_watch_{i}", $"거리 {Flat(foe.transform.position - Man.position):F0}m, 상태 {foe.Now}, 움직인 자리 {foe.transform.position:F1}, 살핌 신호 {StoryEvents.Has("creature.observed")}, 가림 {!Clear(foe)}"); Zoom("creature_watch", foe.body.Chest, foe.data.length * 1.8f); }
                Report("바라보면 살핀 것으로 친다", StoryEvents.Has("creature.observed") && StoryEvents.Has("firstcreature.done"), Hud.Goal);
                Stack rifle = Store().Find(Of("rifle_gauss")); if (rifle != null) { bag.Use(rifle); yield return 2f; } if (Flat(foe.transform.position - Man.position) > 24f) { yield return Trek(Land(foe.transform.position), "쏠 거리", 20f); if (!Clear(foe)) Stance(foe, 18f, 26f); } yield return Fire(foe, arms, 3, "graze"); Report("맞은 초식 동물은 플레이어에게서 멀어진다", foe == null || foe.Dead || foe.Now == Creature.State.Retreat || Flat(foe.transform.position - Man.position) > 26f, foe != null ? $"상태 {foe.Now}, 거리 {Flat(foe.transform.position - Man.position):F0}m" : "");
            }
            else yield return Shot("creature_none", "생물이 없다");

            // ---------- 광석 ----------
            worst = 100f; ItemData ore = Of("ore_crystal"), miner = Of("tool_miner"); OreVein[] veins = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item == ore).OrderBy(v => Flat(v.transform.position - home)).ToArray(); Say($"광석 목표의 표시: {(Objectives.I.Current != null && !string.IsNullOrEmpty(Objectives.I.Current.step.mark) ? "있음" : "없음")}. 결정 광맥 {veins.Length}곳, 배에서 {string.Join(", ", veins.Take(4).Select(v => $"{Flat(v.transform.position - home):F0}m"))}");
            Stack pick = Store().Find(miner); if (pick != null) foreach (OreVein v in veins.Take(2))
            {
                yield return Trek(Land(v.transform.position), v.name, 7f); LookAt(v.GetComponentInChildren<Collider>().bounds.center); yield return .5f; yield return Shot("ore_far"); yield return Reach(v, v.name); Say($"광맥 앞: {(ready ? "안내 글이 뜬다" : "안내 글이 안 뜬다")}"); bag.Use(pick); yield return 2f; HeldTool t = HeldTool.InHand; if (t == null) { Say("채광기를 손에 들지 못함"); break; }
                t.Scripted = true; t.ScriptUse = true; float dig = Time.time; bool took = false; while (v != null && v.Left > 0 && Time.time - dig < 25f) { Collider c = v.GetComponentInChildren<Collider>(); if (c != null) LookAt(new Vector3(c.bounds.center.x, Mathf.Lerp(c.bounds.min.y, c.bounds.max.y, .45f), c.bounds.center.z)); if (!took && Time.time - dig > 1.5f) { took = true; yield return Shot("ore_digging"); } yield return null; }
                t.ScriptUse = false; Say($"캐기 {Time.time - dig:F0}초"); yield return 1.5f; bag.Stow(); yield return 1f; yield return Shot("ore_lumps"); foreach (Pickup p in Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Where(p => p.Stack != null && p.Stack.item == ore && (p.transform.position - Man.position).magnitude < 12f).ToArray()) if (p != null) yield return Use(p, "광석 덩이");
            }
            else Say("채광기가 없어 캐지 못함"); yield return Shot("ore_done", $"가진 광석 {Store().Count(ore)}개"); Report("맞은 초식 동물이 되돌아와 덤비지 않는다", worst > 95f, $"가장 낮은 체력 {worst:F0}"); Report("광석을 모으면 제작기 목표", Hud.Goal.StartsWith("제작기"), Hud.Goal);

        }

        /// <summary>제작, 통신 수리, 캡슐.</summary>
        private static IEnumerator Crafting()
        {
            yield return Ready("craft", 1); Inventory bag = Inventory.I; ItemStore Store() => Inventory.I.Store; var screens = Object.FindFirstObjectByType<ItemScreens>(); Vector3 home = ship.transform.position; Vector3 H(float z) => ship.hab.transform.TransformPoint(new Vector3(0f, 0f, z)); ItemData ore = Of("ore_crystal"); Jump(Land(S(-16f, -3f, 0f)), "램프 앞"); yield return .5f;
            // ---------- 제작기, 첫 강화 ----------
            yield return Back();
            var maker = Object.FindFirstObjectByType<MassConverter>(); Say($"제작기 {(maker != null ? $"배 안 {In(maker.transform.position):F1}, {Far(maker.transform.position)}" : "없음")}"); yield return Reach(maker, "제작기"); yield return Shot("maker"); if (ready) { yield return Tap(Key.E); yield return .6f; yield return Shot("maker_open"); int fed = maker.Feed(Store(), ore, 3); yield return .4f; yield return Shot("maker_fed", $"광석 {fed}개, 에너지 {maker.Energy:F0}"); if (screens.Usable) screens.Close(); }
            Recipe Cheap() => RecipeTable.All.Where(r => maker.Why(r, Store()) == null).OrderBy(r => r.energy).FirstOrDefault(); Recipe made = RecipeTable.For(Of("part_antenna")); if (made != null && maker.Why(made, Store()) != null) { Report("광석 다섯으로 통신 부품을 만들 수 있다", false, maker.Why(made, Store())); made = null; } if (made == null) foreach (ShipReactor.Part p in ShipReactor.I.needs) { Recipe r = RecipeTable.For(Of(p.item)); if (r != null && maker.Why(r, Store()) == null) { made = r; break; } } made ??= Cheap(); if (made != null) { maker.Make(made, Store()); yield return Until(() => maker.PlateBusy && maker.Now == MassConverter.State.Idle, made.seconds + 5f); yield return .5f; yield return Shot("maker_made", $"만든 것 {made.item.displayName}. 목표의 \"통신 부품\"이라는 물건이 따로 있는지: {string.Join(",", ItemBook.Data.items.Where(i => i != null && i.displayName.Contains("통신")).Select(i => i.displayName).DefaultIfEmpty("없음"))}"); yield return Use(Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).FirstOrDefault(q => maker.Holds(q)), "만든 물건"); }
            Report("만들면 통신 수리 목표", Hud.Goal.StartsWith("통신 어레이"), Hud.Goal);
            var grow = PlayerGrowth.I; Say("첫 강화: " + string.Join(" / ", GrowthData.I.body.Select(b => $"{b.name}: {grow.BlockRaise(b) ?? "할 수 있다"} [{string.Join(", ", (b.levels[0].cost ?? new CostLine[0]).Select(c => $"{c.id} {grow.Stock(c.id)}/{c.amount}"))}]")));

            // ---------- 통신 수리 ----------
            var points = Object.FindObjectsByType<StoryPoint>(FindObjectsSortMode.None); StoryPoint array = points.FirstOrDefault(p => p.raise == "comms.repaired"); yield return Reach(array, "통신 정비반"); yield return Shot("comms_array"); if (ready) yield return Tap(Key.E); yield return 1f; yield return Shot("comms_repaired"); Report("고치면 신호를 기다리는 목표", StoryEvents.Has("comms.repaired"), Hud.Goal);
            if (StoryEvents.Has("comms.repaired")) { yield return 1f; LookAt(aimed); yield return .4f; if (hands.Current != null && hands.Current.CanInteract) yield return Tap(Key.E); float listen = Time.time; Time.timeScale = 3f; yield return Until(() => StoryEvents.Has("comms.first") || Time.time - listen > 420f, 430f); Time.timeScale = 1f; Say($"첫 교신까지 정비반 앞에서 {Time.time - listen:F0}초, {(StoryEvents.Has("comms.first") ? "알아들음" : "아직 못 알아들음")}"); yield return Shot("comms_first"); }

            // ---------- 캡슐 ----------
            yield return Out(false); yield return Trek(Land(H(-13f)), "배에서 거주 모듈로"); yield return Walk(H(-5.3f)); yield return Walk(H(-3.1f)); if (!arrived) Jump(H(-2f) + Vector3.up * 2.6f, "거주 모듈 안");
            var pod = Object.FindFirstObjectByType<GrowthCapsule>(); yield return Reach(pod, "시술 캡슐"); yield return Shot("capsule"); if (ready) { yield return Tap(Key.E); yield return 3.5f; yield return Shot("capsule_window", string.Join(" / ", GrowthData.I.body.Select(b => $"{b.name}: {grow.BlockRaise(b) ?? "할 수 있다"}"))); Look("capsule_inside"); var first = GrowthData.I.body.FirstOrDefault(b => grow.BlockRaise(b) == null); if (first != null) { pod.Operate(() => grow.Raise(first), 6f); yield return 2.8f; Look("capsule_surgery"); yield return Shot("capsule_surgery_ui"); yield return Until(() => pod.Now == GrowthCapsule.Stage.Inside, 12f); } else Say("할 수 있는 첫 강화가 없다"); yield return Tap(Key.Escape); yield return Until(() => pod.Now == GrowthCapsule.Stage.Empty, 6f); }

            Say($"제작 토막 끝. 체력 {PlayerHealth.I.Health:F0}");
        }

        private static readonly List<(int who, Vector3 at, float time)> trail = new List<(int, Vector3, float)>(); private static float tracked;
        private static void Track()
        {
            if (Time.time - tracked < .2f && trail.Count > 0) return; tracked = Time.time; trail.Add((0, Man.position, Time.time));
            foreach (Creature c in CreatureWorld.All) if (c != null && !c.Dead && c.data.id == "wild_stalker" && Flat(c.transform.position - Man.position) < 60f) trail.Add((c.GetInstanceID(), c.transform.position, Time.time));
        }
        /// <summary>위에서 본 자취: 가운데 흰 점이 플레이어(위가 북, 한 변 80m, 고리 10m). 짐승마다 색이 다르고 늦을수록 밝다. 마지막에 온 방향도 적는다.</summary>
        private static void Trail(string name)
        {
            const int N = 900; const float Half = 40f; var t = new Texture2D(N, N, TextureFormat.RGB24, false); var px = new Color32[N * N]; for (int i = 0; i < px.Length; i++) { float x = (i % N - N / 2f) / N * Half * 2f, y = (i / N - N / 2f) / N * Half * 2f, r = Mathf.Sqrt(x * x + y * y); px[i] = Mathf.Abs(Mathf.Repeat(r + 5f, 10f) - 5f) < .06f ? new Color32(70, 74, 70, 255) : new Color32(24, 27, 25, 255); }
            Vector3 me = Man.position; float first = trail.Count > 0 ? trail[0].time : 0f, last = trail.Count > 0 ? trail[^1].time : 1f; var ids = trail.Select(k => k.who).Where(k => k != 0).Distinct().ToList();
            void Dot(Vector3 at, float r, Color c) { int cx = Mathf.RoundToInt(((at.x - me.x) / Half + 1f) * N / 2f), cy = Mathf.RoundToInt(((at.z - me.z) / Half + 1f) * N / 2f), n = Mathf.CeilToInt(r); for (int y = -n; y <= n; y++) for (int x = -n; x <= n; x++) if (x * x + y * y <= r * r && cx + x >= 0 && cy + y >= 0 && cx + x < N && cy + y < N) px[(cy + y) * N + cx + x] = c; }
            foreach (var (who, at, time) in trail) { float k = Mathf.InverseLerp(first, last, time); if (who != 0) Dot(at, 2f + 2.5f * k, Color.HSVToRGB(ids.IndexOf(who) * .23f % 1f, .75f, .35f + .65f * k)); } Dot(me, 7f, Color.white);
            t.SetPixels32(px); t.Apply(); File.WriteAllBytes($"{dir}/{count + 1:00}_{name}.png", t.EncodeToPNG()); Object.Destroy(t);
            var ends = ids.Select(id => trail.Last(k => k.who == id)).Where(k => Flat(k.at - me) < 25f && last - k.time < 1f).Select(k => Mathf.Repeat(Mathf.Atan2(k.at.x - me.x, k.at.z - me.z) * Mathf.Rad2Deg, 360f)).OrderBy(a => a).ToList(); float gap = 0f; for (int i = 0; i < ends.Count; i++) gap = Mathf.Max(gap, Mathf.Repeat(ends[(i + 1) % ends.Count] - ends[i], 360f)); if (ends.Count == 1) gap = 360f;
            Say($"사냥꾼 자취: 쫓아온 것 {ids.Count}마리, 마지막에 25m 안 {ends.Count}마리, 온 방향 {string.Join(", ", ends.Select(a => $"{a:F0}도"))}, 둘러싼 폭 {360f - gap:F0}도");
        }

        /// <summary>먼저 덤비는 들짐승과의 싸움. 알아채고, 다가오고, 맞고, 쓰러지는 차례를 찍는다.</summary>
        private static IEnumerator Hunting()
        {
            yield return Ready("hunt", 1); Inventory bag = Inventory.I; var arms = Man.GetComponent<WeaponArsenal>(); Vector3 home = ship.transform.position; var dens = Object.FindObjectsByType<CreatureHabitat>(FindObjectsSortMode.None).Where(h => h.entries.Any(e => e.data != null && e.data.id == "wild_stalker")).OrderBy(h => Flat(h.transform.position - home)).ToArray(); Say($"사냥꾼(먼지추적자) 서식지 {dens.Length}곳, 배에서 {string.Join(", ", dens.Select(h => $"{Flat(h.transform.position - home):F0}m"))}"); if (dens.Length == 0) yield break;
            Stack rifle = bag.Store.Find(Of("rifle_gauss")); if (rifle != null) bag.Use(rifle); Vector3 den = dens[0].transform.position; Jump(Land(den + (home - den).normalized * (dens[0].radius + 75f)), "서식지 가장자리"); yield return 3f; Creature foe = null; Creature Hunter() => CreatureWorld.All.Where(c => c != null && !c.Dead && c.data.id == "wild_stalker").OrderBy(c => Flat(c.transform.position - Man.position)).FirstOrDefault(); yield return Until(() => (foe = Hunter()) != null, 20f); if (foe == null) { Report("사냥꾼이 나온다", false); yield break; }
            if (!Stance(foe, 34f, 60f)) { Report("사냥꾼이 보인다", false); yield break; } LookAt(foe.body.Chest); yield return .5f; yield return Shot("hunter_far", $"{Far(foe.transform.position)}, 상태 {foe.Now}"); Zoom("hunter", foe.body.Chest, foe.data.length * 3f); float from = Time.time; while (Time.time - from < 14f && !foe.Dead && !foe.Engaged) { LookAt(foe.body.Chest); yield return null; } yield return Shot("hunter_notice", $"알아채기까지 {Time.time - from:F1}초, 상태 {foe.Now}, {Far(foe.transform.position)}");
            from = Time.time; float whole = PlayerHealth.I.Health; float bitten = -1f; trail.Clear(); while (Time.time - from < 25f && !PlayerState.Down) { Track(); if (foe == null || foe.Dead) break; foe = Hunter() ?? foe; LookAt(foe.body.Chest); if (PlayerHealth.I.Health < whole - 1f) { bitten = Time.time - from; break; } yield return null; } Trail("hunter_trail"); yield return Shot("hunter_bite", $"쏘지 않고 기다림: {(bitten < 0f ? "25초 동안 다치지 않음" : $"{bitten:F1}초 만에 다침")}, 체력 {PlayerHealth.I.Health:F0}, {Far(foe.transform.position)}"); Report("쏘지 않으면 사냥꾼에게 다친다", bitten >= 0f, $"{bitten:F1}초, 체력 {whole:F0} → {PlayerHealth.I.Health:F0}"); Report("맞으면 주인공이 소리를 낸다", RPG.Audio.PlayerVoice.Last.StartsWith("hurt") || RPG.Audio.PlayerVoice.Last == "curse" || RPG.Audio.PlayerVoice.Last == "leg", RPG.Audio.PlayerVoice.Last);
            from = Time.time; float hp = PlayerHealth.I.Health, closest = 99f; int n = 0; while (Time.time - from < 60f && !PlayerState.Down && n < 9)
            {
                Creature next = CreatureWorld.All.Where(c => c != null && !c.Dead && c.data.id == "wild_stalker" && Flat(c.transform.position - Man.position) < 45f).OrderBy(c => Clear(c) ? 0 : 1).ThenBy(c => Flat(c.transform.position - Man.position)).FirstOrDefault(); if (next == null) { yield return .5f; if (Time.time - from > 25f) break; continue; }
                foe = next; LookAt(foe.body.Chest); float gap = Flat(foe.transform.position - Man.position); closest = Mathf.Min(closest, gap); if (!Clear(foe) || gap > 16f && Time.time - from < 40f) { yield return null; continue; } yield return Fire(foe, arms, 1, $"hunter_{n++}");
            }
            Report("사냥꾼이 가까이 달려든다", closest < 5f, $"가장 가까이 {closest:F1}m");
            Say($"사냥꾼과의 싸움: {Time.time - from:F0}초, 체력 {hp:F0} → {PlayerHealth.I.Health:F0}, 쓰러짐 {PlayerState.Down}, 남은 사냥꾼 {CreatureWorld.All.Count(c => c != null && !c.Dead && c.data.id == "wild_stalker")}"); yield return Shot("hunter_end"); Report("사냥꾼이 달려들어 싸움이 된다", n > 0); if (!PlayerState.Down) { Creature last = CreatureWorld.All.Where(c => c != null && !c.Dead && c.data.id == "wild_stalker").OrderBy(c => Flat(c.transform.position - Man.position)).FirstOrDefault(); if (last != null) { PlayerHealth.I.TakeDamage(new DamageInfo { amount = 900f, source = last.gameObject, point = eye.position, direction = Vector3.forward }); yield return .9f; yield return Shot("fallen_by"); Report("쓰러졌다", PlayerState.Down); } }
        }

        /// <summary>개척선 조각까지 가서 신호 증폭기를 뗀다.</summary>
        private static IEnumerator Relay()
        {
            yield return Ready("relay", 2); Jump(Land(S(-34f, -4f, 0f)), "램프 앞"); if (!StoryEvents.Has("comms.first")) { StoryEvents.Raise("comms.first"); yield return .5f; }
            var watch = Object.FindFirstObjectByType<StoryWatch>(); var points = Object.FindObjectsByType<StoryPoint>(FindObjectsSortMode.None);
            // ---------- 개척선 조각(통신 탑은 없다) ----------
            DayCycle.I.SetHour(9f); came = "시각을 건너뜀"; yield return 3f; if (watch.Find("relay.reached", out Vector3 relay)) { LookAt(relay); yield return .5f; yield return Shot("relay_goal", Far(relay)); int leg = 0; foreach (var (px, pz) in new[] { (452f, 562f), (520f, 604f), (580f, 640f), (620f, 664f), (640f, 680f), (654f, 703f), (682f, 716f), (706f, 720f), (718f, 732f), (721f, 747f), (742f, 752f), (768f, 764f), (778f, 782f), (787f, 799f), (792f, 814f), (786f, 825f), (782.5f, 837f), (783.5f, 844.5f) }) { if (px == 783.5f && GameObject.Find("P_WreckBow_Entry") == null || px == 782.5f && GameObject.Find("P_WreckBow_Entry") == null) continue; /* 지금 앞머리는 이 두 점을 덮고 있다 */ yield return Trek(Land(new Vector3(px, 0f, pz)), $"개척선 길 {++leg}", 4f); if (leg % 2 == 0) continue; int part = leg; LookAt(relay + Vector3.up * 6f); yield return .5f; yield return Shot($"relay_way_{part}", $"{Far(relay)}, 40m 안에 있는 것: {string.Join(", ", Object.FindObjectsByType<MonoBehaviour>(FindObjectsSortMode.None).Where(m => (m is Creature || m is Storage || m is OreVein || m is LogPickup) && Flat(m.transform.position - Man.position) < 40f).GroupBy(m => m.GetType().Name).Select(g => $"{g.Key} {g.Count()}"))}"); } Transform door = GameObject.Find("P_WreckBow_Entry")?.transform, core = GameObject.Find("P_WreckBow_Amp")?.transform; if (door != null && core != null) { bool before = jumped; jumped = false; Vector3 back = Vector3.ProjectOnPlane(door.position - core.position, Vector3.up).normalized; LookAt(core.position); yield return .6f; yield return Shot("bow_entry"); yield return Walk(door.position, .4f, 3); bool inside = arrived; yield return Walk(core.position + back * .9f, .3f, 3); bool there = arrived; LookAt(core.position); yield return .8f; yield return Shot("bow_amp"); StoryPoint unit = points.FirstOrDefault(p => p != null && p.raise == "relay.restored"); bool faced = hands != null && (hands.Current as Object) == unit; Report("새 앞머리의 증폭기까지 옮기지 않고 걸어서 닿는다", inside && there && !jumped, $"입구 {inside}, 증폭기 앞 {there}, 옮김 {jumped}, 자리 {Man.position:F1}, 남은 {Flat(core.position - Man.position):F1}m, 입구에서 증폭기 쪽 {Mathf.Atan2(-back.x, -back.z) * Mathf.Rad2Deg:F0}도"); Report("그 자리에서 증폭기를 바라보면 떼어 낼 수 있다", faced && unit.CanInteract, $"보이는 것 {(hands != null && hands.Current != null ? hands.Current.Prompt : "없음")}"); if (faced) { yield return Tap(Key.E); yield return 1f; yield return Shot("bow_taken"); Report("증폭기가 떼어진다", StoryEvents.Has("relay.restored"), Hud.Goal); } jumped |= before; goto taken; } yield return Trek(Land(relay), "개척선 조각", 18f); LookAt(relay + Vector3.up * 5f); yield return .8f; yield return Shot("relay_reached"); StoryPoint link = points.FirstOrDefault(p => p != null && p.raise == "relay.restored"); yield return Reach(link, "신호 증폭기"); yield return Shot("relay_part"); if (ready) { yield return Tap(Key.E); yield return 1f; yield return Shot("relay_done"); } taken:; }
            Say($"개척선 토막 끝. 체력 {PlayerHealth.I.Health:F0}, 목표 \"{Hud.Goal}\"");
        }

        private static IEnumerator Night()
        {
            yield return Begin(); Object.FindFirstObjectByType<Opening>().Skip(); yield return 1f; Man.GetComponent<FirstPersonController>().enabled = false; Inventory bag = Inventory.I; bag.Store.Add(Of("rifle_gauss"), 1); bag.Store.Add(Of("tool_miner"), 1); foreach (string id in new[] { "opening.done", "craft.made", "craft.part_antenna", "comms.repaired" }) StoryEvents.Raise(id);
            Say("뒤 토막: 앞의 일은 검사가 마친 것으로 쳤다"); var watch = Object.FindFirstObjectByType<StoryWatch>(); var points = Object.FindObjectsByType<StoryPoint>(FindObjectsSortMode.None); Vector3 home = ship.transform.position; Jump(Land(S(-34f, -4f, 0f)), "램프 앞");
            foreach (float r in new[] { 11f, 15f, 21f }) { Jump(Land(S(-r, 20f, 0f)), "뱃머리 옆 낮"); yield return .6f; LookAt(S(-6.5f, 20f, ShipAssembler.LowerFloor + 1.5f)); yield return .6f; yield return Shot($"bow_side_{r:F0}m"); } yield return Walk(S(-5f, 20f, 0f), .3f, 0); Say($"뱃머리 옆으로 걸어 들어가 멈춘 곳: 배 안 {In(Man.position):F1}"); LookAt(S(0f, 20f, ShipAssembler.LowerFloor + 1.5f)); yield return .5f; yield return Shot("bow_side_in"); foreach (var (tag, fx, fy, tx, ty) in new[] { ("right", 21f, 17f, 3f, 17f), ("nose", 0f, 44f, 0f, 20f) }) { Jump(Land(S(fx, fy, 0f)), "뱃머리 " + tag); LookAt(S(tx, ty, ShipAssembler.LowerFloor + 1.5f)); yield return .5f; yield return Shot("bow_" + tag); yield return Walk(Land(S(tx, ty, 0f)), .3f, 0); Say($"뱃머리 {tag}(으)로 걸어 들어가 멈춘 곳: 배 안 {In(Man.position):F1}"); LookAt(S(-6.5f, 20f, 9f)); yield return .5f; yield return Shot($"bow_{tag}_in"); } Jump(Land(S(-34f, -4f, 0f)), "램프 앞");
            // ---------- 밤 ----------
            float hour = DayCycle.I.Hour; Say($"여기까지 게임 시각 {hour:F1}시. 밤까지는 시각을 건너뛴다"); foreach (float h in new[] { 18.5f, 20.5f, 0f }) { DayCycle.I.SetHour(h); came = "시각을 건너뜀"; yield return 3f; LookAt(home + Vector3.up * 8f); yield return Shot($"night_{h:F0}h", $"밤 신호 {StoryEvents.Has("night.began")}"); }
            yield return TorchShots(bag);

            Say($"뒤 토막 끝. 체력 {PlayerHealth.I.Health:F0}");
        }

        /// <summary>가구 앞 한 걸음(0.75m, 1.05m)에 서서 물건을 본다. 앞은 둘레에서 걸을 수 있는 쪽의 한가운데. 정확히 볼 때와 10cm 빗겨 볼 때를 모두 잰다.</summary>
        private static IEnumerator Grab()
        {
            yield return Begin(); Object.FindFirstObjectByType<Opening>().Skip(); yield return 1f; Man.GetComponent<FirstPersonController>().enabled = false; hands.enabled = true;
            var box = Object.FindObjectsByType<Storage>(FindObjectsSortMode.None).FirstOrDefault(s => s.name == "Personal Box");
            foreach (var (thing, name) in new (Component, string)[] { (Lying("pistol_gauss"), "권총"), (box, "개인 상자"), (Lying("tool_miner"), "채광기") })
            {
                if (thing == null) { Report($"{name}이 있다", false); continue; } Physics.SyncTransforms(); Bounds b = default; bool any = false; foreach (Collider c in thing.GetComponentsInChildren<Collider>()) { if (c.isTrigger) continue; if (!any) { b = c.bounds; any = true; } else b.Encapsulate(c.bounds); }
                Vector3 at = b.center; float ground = ship.transform.TransformPoint(ShipAssembler.Local(In(at).x, In(at).y, In(at).z > ShipAssembler.UpperFloor ? ShipAssembler.UpperFloor : ShipAssembler.LowerFloor)).y, tall = eye.position.y - Man.position.y; Say($"{name}: 배 안 {In(at):F2}, 바닥에서 {at.y - ground:F2}m, 크기 {b.size:F2}, 보이는 모형 {WeaponAssembler.BoundsOf(thing.transform, null).size:F2}");
                foreach (Collider c in Physics.OverlapSphere(at, .8f, ~0, QueryTriggerInteraction.Ignore).Where(c => !c.transform.IsChildOf(thing.transform)).OrderBy(c => (c.ClosestPointOnBounds(at) - at).sqrMagnitude).Take(9)) Say($"  곁: {c.name}/{(c.transform.parent != null ? c.transform.parent.name : "")} {c.GetType().Name} 배 안 {In(c.bounds.center):F2} 크기 {c.bounds.size:F2}");
                bool Free(Vector3 p) => !Physics.CheckCapsule(p + Vector3.up * .45f, p + Vector3.up * 1.5f, .32f, ~0, QueryTriggerInteraction.Ignore) && Physics.Raycast(p + Vector3.up * .5f, Vector3.down, .7f, ~0, QueryTriggerInteraction.Ignore);
                Vector3 Spot(float turn, float far) => new Vector3(at.x, ground + .05f, at.z) + Quaternion.Euler(0f, turn, 0f) * Vector3.forward * far;
                Vector3 open = Vector3.zero; var map = new List<string>(); for (int a = 0; a < 360; a += 15) { float far = -1f; for (float d = .5f; d < 1.9f && far < 0f; d += .1f) if (Free(Spot(a, d))) far = d; if (far > 0f) { open += Quaternion.Euler(0f, a, 0f) * Vector3.forward / far; map.Add($"{a}도 {far:F1}m"); } } Say($"  설 수 있는 쪽: {string.Join(", ", map)}");
                if (open == Vector3.zero) { Report($"{name}: 앞에 설 자리가 있다", false); continue; } float front = Mathf.Atan2(open.x, open.z) * Mathf.Rad2Deg;
                foreach (var (side, turn) in new[] { ("앞", 0f), ("왼쪽", -40f), ("오른쪽", 40f) })
                {
                    Vector3 stand = default; bool found = false; for (float d = .55f; d < 2f && !found; d += .05f) if (Free(stand = Spot(front + turn, d))) found = true; if (!found) { Report($"{name} {side}: 설 자리", false); continue; }
                    stand += (stand - new Vector3(at.x, stand.y, at.z)).normalized * .12f; Stand(stand); int good = 0, all = 0; var miss = new List<string>(); Vector3 across = Vector3.Cross(Vector3.up, (at - stand)).normalized; across.y = 0f;
                    foreach (var (how, off) in new[] { ("가운데", Vector3.zero), ("왼쪽 10cm", across * -.10f), ("오른쪽 10cm", across * .10f), ("위 10cm", Vector3.up * .10f), ("아래 10cm", Vector3.down * .10f) })
                    { LookAt(at + off); yield return .12f; all++; if (hands.Current is Component c && c == thing && hands.Current.CanInteract) good++; else { Physics.Raycast(eye.position + eye.forward * .4f, eye.forward, out RaycastHit hit, 3f, ~0, QueryTriggerInteraction.Ignore); miss.Add($"{how}→{(hands.Current is Component o ? o.name : hit.collider != null ? hit.collider.name + "/" + hit.collider.transform.parent?.name : "허공")} {hit.distance + .4f:F2}m"); } }
                    LookAt(at); yield return .2f; Report($"{name} {side}: 한 걸음 앞에서 집힌다", good == all, $"{good}/{all}, 거리 {Flat(at - Man.position):F2}m, 눈에서 {(at - eye.position).magnitude:F2}m {string.Join(", ", miss)}"); yield return Shot($"grab_{thing.name}_{turn:F0}");
                }
            }
        }

        private static IEnumerator Crash() { yield return Begin(); foreach (float at in new[] { .7f, 1.5f, 2.6f, 3.6f, 4.4f, 5.2f, 6.2f, 7.2f, 8.2f, 9.2f, 9.8f, 10.3f, 10.6f, 10.8f, 11f, 11.2f }) { yield return Until(() => Time.time - born > at, 5f); yield return Shot($"crash_{at * 100f:0000}"); } }

        /// <summary>지역에서 바로 시작하는 토막의 준비.</summary>
        private static IEnumerator Begin()
        {
            yield return Until(() => Object.FindFirstObjectByType<Opening>() != null && Camera.main != null, 20f); Camera.main.targetTexture = world; born = Time.time; eye = Camera.main.transform; hands = Man.GetComponent<Interactor>(); body = Man.GetComponent<CharacterController>(); ship = Object.FindFirstObjectByType<ShipController>(); yield return Resources.UnloadUnusedAssets(); GC.Collect(); // 불러오는 동안 쌓인 것을 비운다: 편집기 메모리 한도
        }

        /// <summary>밤 0시에 손전등으로 배 밑을 비춘다. 뱃머리, 그리고 비행정 밑(막히면 뒤쪽).</summary>
        private static IEnumerator TorchShots(Inventory bag)
        {
            ItemData torch = Of("tool_flashlight"); if (bag.Store.Count(torch) == 0) { Say("손전등은 아직 없어 검사가 쥐여 준다"); bag.Store.Add(torch, 1); } if (Weather.I != null) Weather.I.Set(WeatherKind.Clear, true); bag.Use(bag.Store.Find(torch)); yield return 2f; HeldTool t = HeldTool.InHand; if (t == null || t.lamp == null) { Say("손전등을 들지 못함"); yield break; }
            foreach (var (name, spots) in new[] { ("torch_bow", new[] { new Vector3(6.5f, 12f, 7.5f), new Vector3(6.5f, 24f, 9f), new Vector3(-6.5f, 20f, 9f) }), ("torch_pod", new[] { new Vector3(-14f, 8.5f, 8.6f), new Vector3(7f, -21f, 7.5f) }) })
            {
                bool found = false; foreach (Vector3 s in spots) { Vector3 goal = S(s.x, s.y, s.z); for (float far = 2f; far < 9f && !found; far += 1f) for (int a = 0; a < 360 && !found; a += 20) { Vector3 p = Land(goal + Quaternion.Euler(0f, a, 0f) * Vector3.forward * far), e = p + Vector3.up * 1.7f; if (goal.y - e.y < .3f || Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .4f, ~0, QueryTriggerInteraction.Ignore)) continue; if (!Physics.Raycast(e, goal - e, out RaycastHit hit, 12f, ~0, QueryTriggerInteraction.Ignore) || hit.distance < 3f || hit.distance > 8f || !hit.collider.transform.IsChildOf(ship.transform)) continue; Vector3 away = Vector3.ProjectOnPlane(e - S(0f, s.y, s.z), Vector3.up).normalized; if (Physics.Linecast(e + away * 25f, e, out RaycastHit wall, ~0, QueryTriggerInteraction.Ignore) && wall.collider.transform.IsChildOf(ship.transform)) continue; /* 외판과 방 사이 빈 속은 사람이 못 들어간다 */ found = true; Jump(p, "손전등 사진 자리"); LookAt(goal); Say($"{name}: 자리 {s}, 외판 {hit.collider.name} {hit.distance:F1}m"); } if (found) break; }
                if (!found) { Say($"{name}: 설 자리가 없다"); continue; } t.lamp.enabled = true; yield return 1.2f; yield return Shot(name, $"불 {t.lamp.enabled}");
            }
            Jump(Land(S(-34f, -4f, 0f)), "램프 앞"); LookAt(Land(S(-46f, -4f, 0f)) + Vector3.up * .5f); t.lamp.enabled = true; yield return 1.2f; yield return Shot("torch_far", "12m 앞 땅");
            t.lamp.enabled = false; bag.Stow(); yield return .5f;
        }
    }
}
