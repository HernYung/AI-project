using System;
using System.IO;
using System.Linq;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 손동작을 1인칭 화면으로 이어 찍는다(동작마다 8장을 한 장에). 사격장 장면을 쓰고 아무것도 저장하지 않는다.
    /// 명령줄: -executeMethod RPG.EditorTools.HandShots.Run. 환경 변수 RPG_SHOTS = 폴더, HAND_ONLY = 이름에 들어 있는 낱말(쉼표로), HAND_BAKE = 1이면 먼저 손 자리를 다시 굽는다, HAND_SIDE = 1이면 옆에서도 찍는다.
    /// </summary>
    public static class HandShots
    {
        private const int W = 640, H = 360, Columns = 4, Count = 8;
        private static Camera eye, side;
        private static ViewModel view;
        private static string dir;
        private static string[] only;
        private static RenderTexture hdr, ldr;
        private static int made;

        public static void Run()
        {
            try
            {
                dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/HandShots"); Directory.CreateDirectory(dir); only = (Environment.GetEnvironmentVariable("HAND_ONLY") ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries);
                string bake = Environment.GetEnvironmentVariable("HAND_BAKE"); if (bake == "2") WeaponAssembler.Build(); else if (bake == "1") HandGripBaker.Bake(); EditorSceneManager.OpenScene(WeaponRangeBuilder.ScenePath); DynamicGI.UpdateEnvironment();
                hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                var stand = new GameObject("Stand").transform; stand.position = new Vector3(0, 0, -60); WeaponRangeBuilder.Target("ShotTarget", stand.position + Vector3.forward * 14f, 0f, true); var cam = Object.FindFirstObjectByType<ViewModel>().GetComponentInChildren<Camera>().gameObject; // 플레이어의 카메라 설정을 그대로 베낀다
                eye = Object.Instantiate(cam, stand).GetComponent<Camera>(); eye.transform.localPosition = new Vector3(0, 1.65f, 0); eye.transform.localRotation = Quaternion.identity; side = Object.Instantiate(cam, stand).GetComponent<Camera>(); view = stand.gameObject.AddComponent<ViewModel>(); view.Configure(eye, AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab)); view.Prepare(); if (Environment.GetEnvironmentVariable("HAND_ARMOR") == "1") view.DressArms(Resources.Load<RPG.FirstPerson.ViewBank>("View/ViewBank").armorArms, true);
                string tries = Environment.GetEnvironmentVariable("VIEW_TRY"); // "시야각,x,y,z;…": 자리를 바꿔 가며 쉬는 자세만 찍는다
                if (!string.IsNullOrEmpty(tries))
                {
                    int k = 0; string home = dir; foreach (string one in tries.Split(';')) { float[] v = one.Split(',').Select(s => float.Parse(s, System.Globalization.CultureInfo.InvariantCulture)).ToArray(); ViewModel.NearFov = v[0]; ViewModel.Shift = new Vector3(v[1], v[2], v[3]); dir = $"{home}/try{k++}"; Directory.CreateDirectory(dir); foreach (WeaponData w in WeaponAssembler.AllWeapons()) Weapon(w); }
                    return;
                }
                foreach (WeaponData w in WeaponAssembler.AllWeapons()) Weapon(w); Bare(); foreach (string t in new[] { "tool_axe", "tool_miner", "tool_scanner", "tool_flashlight", "tool_cutter", "tool_welder" }) Tool("supply", t); More();
                Debug.Log($"[Hands] 사진 {made}장: {dir}");
            }
            catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        private static bool Wants(string name) => only.Length == 0 || only.Any(name.Contains);

        private static void Weapon(WeaponData w)
        {
            string style = w.id; if (only.Length > 0 && !only.Any(o => o.StartsWith(w.id) || w.id.Contains(o.Split('.')[0]))) return;
            var held = Object.Instantiate(w.prefab, view.Mount, false); foreach (Renderer r in held.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off; var m = held.GetComponent<WeaponModel>(); m.Prepare(); var gun = held.GetComponent<Gun>(); gun.data = w; void Ammo(int n) => m.SetAmmo(n, w.magazine);
            view.SetGun(gun); style = view.Style; Ammo(w.magazine); if (Environment.GetEnvironmentVariable("HAND_GRIP") == "1") { Grips(w.id); Object.DestroyImmediate(held); return; } Film($"{w.id}.rest", null, 0.2f, 2); Aimed(w);
            if (w.singleLoad)
            {
                Ammo(w.magazine / 2); Chain($"{w.id}.load", (HandClips.LoadOpen(style), 3), (HandClips.LoadOne(style), 6), (HandClips.LoadClose(style, true), 3));
            }
            else { Ammo(m.magazineIsRound ? 0 : w.magazine / 2); if (style != "Rocket") Film($"{w.id}.reload", HandClips.Reload(style, false)); Ammo(0); Film($"{w.id}.empty", HandClips.Reload(style, true), 0, 12); }
            Ammo(w.magazine); bool full = w.id == "rifle_gauss" || w.id == "pistol_gauss" || w.id == "launcher_rocket"; if (full) { Film($"{w.id}.draw", HandClips.Draw(style, false)); Film($"{w.id}.stow", HandClips.Draw(style, true), 0, 4); Film($"{w.id}.inspect", HandClips.Action(style, "Inspect")); Film($"{w.id}.bash", HandClips.Action(style, "Bash")); }
            if (w.id == "rifle_gauss") { foreach (string g in new[] { "frag", "sticky" }) { view.SetGrenade(g); Film($"throw_{g}", HandClips.Action(style, g == "frag" ? "Throw" : "ThrowArm"), 0, 12); } view.SetGrenade("mine"); Film("throw_mine", HandClips.Action(style, "Lay")); Film("rifle_press", HandClips.Action(style, "Press")); Film("rifle_grab", HandClips.Action(style, "Grab")); Walk("rifle"); }
            Object.DestroyImmediate(held);
        }

        /// <summary>조준과 달리기 한 장씩.</summary>
        private static void Aimed(WeaponData w)
        {
            if (!Wants(w.id + ".aim")) return; const float dt = 1f / 60f; var sheet = new Texture2D(W * 2, H, TextureFormat.RGB24, false); void Go(bool aim, float speed) { for (float t = 0; t < 1.2f; t += dt) { view.Aim(aim, w, dt); view.Pose(dt, 1f, false, new Vector3(0, 0, speed), true); } }
            Columns2(true, 0f, 0); Columns2(false, 7.5f, 1); Go(false, 0f); File.WriteAllBytes($"{dir}/{w.id}.aim.jpg", sheet.EncodeToJPG(88)); Object.DestroyImmediate(sheet); made++;
            void Columns2(bool aim, float speed, int i) { Go(aim, speed); Skin(); Snap(eye, sheet, i * W, 0); }
        }

        /// <summary>손잡이를 쥔 오른손만 가까이: 오른쪽, 왼쪽(왼팔 숨김), 뒤 위.</summary>
        private static void Grips(string id)
        {
            var sheet = new Texture2D(W * 3, H, TextureFormat.RGB24, false); for (float t = 0; t < .7f; t += 1f / 60f) view.Pose(1f / 60f, 1f, false, Vector3.zero, true); Skin(); view.Near.localScale = Vector3.one; float near = side.nearClipPlane; side.nearClipPlane = .01f; side.fieldOfView = 34f;
            var hide = view.GetComponentsInChildren<SkinnedMeshRenderer>(true).ToDictionary(s => s, s => s.bones.Select(b => b != null && b.name.EndsWith("_L")).ToArray()); if (Environment.GetEnvironmentVariable("HAND_BOTH") != "1") foreach (var s in hide.Keys) CutLeft(s, hide[s]);
            Transform m = view.Mount; Vector3 c = m.position + m.rotation * new Vector3(0, -.03f, .02f); Vector3[] from = { new Vector3(.5f, .02f, .06f), new Vector3(-.5f, .02f, .06f), new Vector3(-.12f, .22f, -.42f) };
            for (int i = 0; i < 3; i++) { side.transform.position = c + m.rotation * from[i]; side.transform.LookAt(c); Snap(side, sheet, i * W, 0); }
            side.nearClipPlane = near; File.WriteAllBytes($"{dir}/{id}.grip.jpg", sheet.EncodeToJPG(88)); if (view.Style != "Pistol") { side.nearClipPlane = .01f; Vector3 f = view.Arms.left.hand.position + m.rotation * new Vector3(0f, 0f, .06f); Vector3[] see = { new Vector3(-.5f, .06f, .22f), new Vector3(.45f, -.06f, .2f), new Vector3(-.08f, -.5f, .12f) }; for (int i = 0; i < 3; i++) { side.transform.position = f + m.rotation * see[i]; side.transform.LookAt(f); Snap(side, sheet, i * W, 0); } side.nearClipPlane = near; File.WriteAllBytes($"{dir}/{id}.fore.jpg", sheet.EncodeToJPG(88)); } Object.DestroyImmediate(sheet); made++;
        }
        private static void CutLeft(SkinnedMeshRenderer s, bool[] left)
        {
            Mesh m = s.transform.Find("ShotSkin").GetComponent<MeshFilter>().sharedMesh; BoneWeight[] w = s.sharedMesh.boneWeights; if (w.Length == 0) return;
            for (int k = 0; k < m.subMeshCount; k++) { int[] t = m.GetTriangles(k); var keep = new System.Collections.Generic.List<int>(); for (int i = 0; i < t.Length; i += 3) if (!left[w[t[i]].boneIndex0]) { keep.Add(t[i]); keep.Add(t[i + 1]); keep.Add(t[i + 2]); } m.SetTriangles(keep, k); }
        }

        private static void Bare()
        {
            if (only.Length > 0 && !only.Any(o => o.StartsWith("bare"))) return; view.SetBare(); Film("bare.rest", null, 1f, 2); foreach (string a in new[] { "PunchR", "PunchL", "Heavy", "Block", "Grab", "Press", "Climb", "Inspect", "Throw" }) { if (a == "Throw") view.SetGrenade("frag"); Film("bare." + a, HandClips.Action("Bare", a), 0, a == "Block" ? 4 : 8); } Walk("bare");
        }

        /// <summary>조립되지 않은 도구 모형을 그 자리에서 손 자리를 구워 찍는다.</summary>
        private static void Tool(string cat, string name)
        {
            if (!Wants(name)) return; string folder = $"{WeaponAssembler.Gear}/{cat}/{name}", fbx = $"{folder}/{name}.fbx"; if (!File.Exists(fbx)) return; GameObject inst = WeaponAssembler.Spawn(fbx); WeaponAssembler.Paint(inst, folder, name); var root = new GameObject(name);
            Transform frame = inst.GetComponentsInChildren<Transform>().First(t => t.name == "Frame"), muzzle = inst.GetComponentsInChildren<Transform>().FirstOrDefault(t => t.name == "P_Muzzle"), hand = inst.GetComponentsInChildren<Transform>().FirstOrDefault(t => t.name == "P_HandL");
            Quaternion turn = Quaternion.identity; float best = float.MinValue; foreach (Vector3 f in new[] { Vector3.forward, Vector3.back, Vector3.left, Vector3.right }) { float d = muzzle != null ? Vector3.Dot(muzzle.position, f) : 0f; if (d > best) { best = d; turn = Quaternion.Inverse(Quaternion.LookRotation(f)); } }
            inst.transform.SetPositionAndRotation(turn * inst.transform.position, turn * inst.transform.rotation); inst.transform.SetParent(root.transform, true); Show(root, name);
        }

        /// <summary>다른 작업이 조립해 둔 손 도구 프리팹(HeldTool이 붙은 것).</summary>
        private static void More()
        {
            foreach (string path in AssetDatabase.FindAssets("t:Prefab", new[] { WeaponAssembler.Gear }).Select(AssetDatabase.GUIDToAssetPath))
            {
                var p = AssetDatabase.LoadAssetAtPath<GameObject>(path); string name = Path.GetFileNameWithoutExtension(path); if (p == null || !Wants("held_" + name) || !p.GetComponents<MonoBehaviour>().Any(b => b != null && b.GetType().Name == "HeldTool")) continue; Show(Object.Instantiate(p), "held_" + name);
            }
        }

        private static void Show(GameObject root, string name)
        {
            if (!root.TryGetComponent(out Handholds _)) HandGripBaker.Item(root, name); foreach (Renderer r in root.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off; view.SetItem(root); string s = view.Style; Film(name + ".rest", null, .2f, 2);
            foreach (string a in new[] { "Primary", "Heavy", "Thrust", "Block", "Look" }) { HandClip c = HandClips.Action(s, a); if (c != null && !(a == "Look" && s == "Scanner")) Film($"{name}.{a}", c, 0, c.hold ? 4 : 8); } Film($"{name}.draw", HandClips.Draw(s, false), 0, 4); Object.DestroyImmediate(root);
        }

        // ---------- 찍기 ----------
        private static void Film(string name, HandClip clip, float settle = 0f, int count = Count) => Chain(name, settle, (clip, count));
        private static void Chain(string name, params (HandClip clip, int count)[] clips) => Chain(name, 0f, clips);

        /// <summary>동작을 60fps로 흘리면서 고르게 찍어 한 장에 모은다.</summary>
        private static void Chain(string name, float settle, params (HandClip clip, int count)[] clips)
        {
            if (!Wants(name)) return; int total = clips.Sum(c => c.count), rows = (total + Columns - 1) / Columns; bool both = Environment.GetEnvironmentVariable("HAND_SIDE") == "1"; var sheet = new Texture2D(W * Columns, H * rows * (both ? 2 : 1), TextureFormat.RGB24, false); int n = 0; const float dt = 1f / 60f; view.StopAct();
            for (float t = 0; t < .5f + settle; t += dt) view.Pose(dt, 1f, false, Vector3.zero, true);
            foreach (var (clip, count) in clips)
            {
                if (clip != null) view.Act(clip); float length = clip != null ? clip.length : 1f, now = 0f;
                for (int i = 0; i < count; i++) { float to = length * (i + .5f) / count; if (clip != null && clip.hold && i == count - 1) to = length + .3f; while (now < to) { view.Pose(dt, 1f, false, Vector3.zero, true); now += dt; } Shoot(sheet, n++, rows, both); }
                if (clip != null && clips.Length > 1) while (now < length - dt * 1.5f) { view.Pose(dt, 1f, false, Vector3.zero, true); now += dt; }
            }
            view.StopAct(); if (clips[0].clip != null) Smooth(name, clips); File.WriteAllBytes($"{dir}/{name}.jpg", sheet.EncodeToJPG(88)); Object.DestroyImmediate(sheet); made++;
        }

        /// <summary>한 프레임(1/60초) 사이에 손목이나 아래팔이 튀는 곳이 있는지 잰다.</summary>
        private static void Smooth(string name, (HandClip clip, int count)[] clips)
        {
            ArmsRig rig = view.GetComponentInChildren<ArmsRig>(true); const float dt = 1f / 60f; for (float t = 0; t < .6f; t += dt) view.Pose(dt, 1f, false, Vector3.zero, true); float move = 0, turn = 0; string where = ""; Vector3 lp = rig.left.hand.position, rp = rig.right.hand.position; Quaternion lq = rig.left.lower.rotation, rq = rig.right.lower.rotation;
            foreach (var (clip, _) in clips)
            {
                view.Act(clip); for (float t = 0; t < clip.length + .2f && (clips.Length == 1 || t < clip.length - dt * 1.5f); t += dt)
                {
                    view.Pose(dt, 1f, false, Vector3.zero, true); void One(ArmsRig.Side s, ref Vector3 p, ref Quaternion q, string side) { if (eye.WorldToViewportPoint(s.hand.position).y < -.25f) { p = s.hand.position; q = s.lower.rotation; return; } float d = Vector3.Distance(s.hand.position, p), a = Quaternion.Angle(s.lower.rotation, q); if (d > move) { move = d; where = $"{side} {t:F2}초 화면 {eye.WorldToViewportPoint(s.hand.position):F2}"; } if (a > turn) { turn = a; where += $" / {a:F0}도 {side} {t:F2}초"; } p = s.hand.position; q = s.lower.rotation; }
                    One(rig.left, ref lp, ref lq, "왼"); One(rig.right, ref rp, ref rq, "오른");
                }
            }
            view.StopAct(); if (move > .14f || turn > 32f) Debug.Log($"[Hands] 튐 {name}: 손목 {move * 100:F0}cm, 아래팔 {turn:F0}도 ({where.Substring(0, Mathf.Min(110, where.Length))})");
        }

        /// <summary>걷기 → 달리기 → 뛰기 → 떨어지기 → 착지.</summary>
        private static void Walk(string name)
        {
            if (!Wants(name + "_move")) return; var sheet = new Texture2D(W * Columns, H * 3, TextureFormat.RGB24, false); const float dt = 1f / 60f; int n = 0; float vy = 0; void Step(float s, float speed, bool ground, Action each = null) { for (float t = 0; t < s; t += dt) { if (!ground) vy -= 20f * dt; view.Pose(dt, 1f, false, new Vector3(0, ground ? 0 : vy, speed), ground); } Shoot(sheet, n++, 3, false); }
            Step(1f, 4.5f, true); Step(.14f, 4.5f, true); Step(.14f, 4.5f, true); Step(.14f, 4.5f, true); Step(.9f, 7.5f, true); Step(.1f, 7.5f, true); Step(.1f, 7.5f, true); Step(.1f, 7.5f, true); vy = 7f; Step(.08f, 4f, false); Step(.55f, 4f, false); Step(.06f, 4f, true); Step(.2f, 0f, true);
            for (float t = 0; t < 1f; t += dt) view.Pose(dt, 1f, false, Vector3.zero, true); File.WriteAllBytes($"{dir}/{name}_move.jpg", sheet.EncodeToJPG(88)); Object.DestroyImmediate(sheet); made++;
        }

        /// <summary>한 프레임 안에서 여러 번 찍으면 스킨 그물이 옛 자세로 남는다. 그래서 지금 자세를 구운 그물로 바꿔 찍는다.</summary>
        private static void Skin()
        {
            foreach (var s in view.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Transform b = s.transform.Find("ShotSkin"); if (b == null) { b = new GameObject("ShotSkin").transform; b.SetParent(s.transform, false); b.gameObject.AddComponent<MeshFilter>().sharedMesh = new Mesh { indexFormat = IndexFormat.UInt32 }; var r = b.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterials = s.sharedMaterials; r.shadowCastingMode = ShadowCastingMode.Off; s.forceRenderingOff = true; }
                Mesh m = b.GetComponent<MeshFilter>().sharedMesh; s.BakeMesh(m, true); m.RecalculateBounds();
            }
        }

        private static void Shoot(Texture2D sheet, int i, int rows, bool both)
        {
            Skin();
            int all = both ? rows * 2 : rows; Snap(eye, sheet, i % Columns * W, (all - 1 - i / Columns) * H); if (!both) return;
            Transform m = view.Mount; side.transform.position = m.position + new Vector3(-.75f, .15f, -.05f); side.transform.LookAt(m.position + new Vector3(0, -.02f, .15f)); side.fieldOfView = 45f; Snap(side, sheet, i % Columns * W, (rows - 1 - i / Columns) * H);
        }

        private static void Snap(Camera cam, Texture2D sheet, int x, int y)
        {
            cam.targetTexture = hdr; cam.Render(); Graphics.Blit(hdr, ldr); RenderTexture old = RenderTexture.active; RenderTexture.active = ldr; sheet.ReadPixels(new Rect(0, 0, W, H), x, y, false); RenderTexture.active = old; cam.targetTexture = null;
        }
    }
}
