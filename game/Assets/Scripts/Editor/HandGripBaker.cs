using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 손이 물건에 닿는 자리(Handholds)를 굽는다. 손을 정한 방향에서 물건에 대고, 손바닥이 닿으면 멈춘 뒤, 손가락을 마디마다 겉면에 닿을 때까지 감는다.
    /// WeaponAssembler.Build가 끝에 부른다. 도구·근접 무기는 조립하는 쪽이 저장하기 전에 HandGripBaker.Item(뿌리, 이름)을 한 번 부르면 된다(HeldTool이 붙은 프리팹은 Bake가 알아서 찾는다).
    /// </summary>
    public static class HandGripBaker
    {
        private const int Layer = 31;
        private const float PalmReach = 0.072f, PalmDepth = 0.021f;
        private static readonly string[] Names = { "Index", "Middle", "Ring", "Pinky", "Thumb" };
        private static readonly float[] Radius = { .0130f, .0134f, .0129f, .0118f, .0142f }, Tip = { .025f, .025f, .025f, .023f, .031f };
        private static readonly Vector3 Up = Vector3.up, Down = Vector3.down, Right = Vector3.right, Left = Vector3.left, Fwd = Vector3.forward, Back = Vector3.back;

        // ---------- 팔: 손 틀과 손 모양 ----------
        /// <summary>팔 프리팹을 만들 때 부른다. strike(자세 이름) = 그 자세로 뼈를 놓는다.</summary>
        public static void Shapes(ArmsRig rig, Action<string> strike)
        {
            var pose = new Dictionary<string, (Quaternion[] r, Quaternion[] l)>();
            foreach (string p in new[] { "Open", "Fist", "HoldGrenade", "GripRifleL" }) { strike(p); pose[p] = (rig.right.fingers.Select(t => t.localRotation).ToArray(), rig.left.fingers.Select(t => t.localRotation).ToArray()); }
            Frame(rig.right); Frame(rig.left); var list = new List<ArmsRig.Shape>();
            // u = 편 손(0)에서 주먹(1)까지: 검지·중지·약지·새끼, 엄지는 따로
            void Add(string name, float index, float middle, float ring, float pinky, float thumb, string thumbTo = "HoldGrenade")
            {
                Quaternion[] Mix(ArmsRig.Side s, Quaternion[] open, Quaternion[] fist, Quaternion[] th) => s.fingers.Select((t, i) => { int f = Finger(t.name); return f == 4 ? Quaternion.SlerpUnclamped(open[i], th[i], thumb) : Quaternion.SlerpUnclamped(open[i], fist[i], f == 0 ? index : f == 1 ? middle : f == 2 ? ring : pinky); }).ToArray();
                list.Add(new ArmsRig.Shape { name = name, right = Mix(rig.right, pose["Open"].r, pose["Fist"].r, pose[thumbTo].r), left = Mix(rig.left, pose["Open"].l, pose["Fist"].l, pose[thumbTo].l) });
            }
            Add("Open", .04f, .02f, .04f, .06f, .10f); Add("Flat", -.08f, -.10f, -.10f, -.10f, 0f); Add("Relax", .20f, .27f, .34f, .40f, .30f); Add("Loose", .50f, .56f, .62f, .66f, .60f); Add("Grab", .44f, .48f, .52f, .56f, .70f); Add("Rung", .74f, .76f, .78f, .80f, .85f, "Fist");
            Add("Fist", 1, 1, 1, 1, 1, "Fist"); Add("Point", .02f, .92f, .96f, 1f, .75f, "Fist"); Add("Hook", .42f, .85f, .92f, .95f, .55f, "Fist"); Add("Claw", .46f, .48f, .56f, .62f, .55f); Add("Grenade", .5f, .5f, .5f, .5f, 1f); Add("ThumbFist", 1, 1, 1, 1, 1, "Fist"); Add("ThumbWrap", .5f, .5f, .5f, .5f, 1f, "GripRifleL");
            rig.shapes = list.ToArray();
        }

        private static int Finger(string bone) => Array.FindIndex(Names, bone.StartsWith);

        /// <summary>손가락 뿌리 세 곳의 알고 있는 자리(hands_build.py의 FING)로 손 로컬의 손끝 쪽과 손등 쪽을 푼다.</summary>
        private static void Frame(ArmsRig.Side s)
        {
            Vector3 At(string n) => s.hand.InverseTransformPoint(s.fingers.First(t => t.name.StartsWith(n + "1")).position); Vector3 a = At("Index"), b = At("Pinky"), c = At("Thumb");
            var p = Matrix4x4.identity; p.SetColumn(0, new Vector4(.98f, .39f, 0, 0)); p.SetColumn(1, new Vector4(.88f, -.385f, -.04f, 0)); p.SetColumn(2, new Vector4(.18f, .24f, -.10f, 0)); var q = Matrix4x4.identity; q.SetColumn(0, a); q.SetColumn(1, b); q.SetColumn(2, c);
            Matrix4x4 m = q * p.inverse; s.frame = Quaternion.LookRotation(m.GetColumn(0), m.GetColumn(2));
        }

        // ---------- 자리 하나 굽기 ----------
        private enum Way { Wrap, Flat, Hook }
        /// <summary>잡는 법. at = 손바닥이 향하는 물건 위의 점, toward = 손바닥이 보는 쪽, fingers = 손끝 쪽(모두 뿌리 기준).</summary>
        private sealed class Def { public string name, part, shape; public bool left; public Vector3 at, toward, fingers; public Way way; public float reach = PalmReach, gap; public float most = 1f; }
        private static Def L(string name, string part, Vector3 at, Vector3 toward, Vector3 fingers, Way way = Way.Wrap, string shape = null, float reach = PalmReach, float gap = 0f, float most = 1f) => new Def { name = name, part = part, left = true, at = at, toward = toward, fingers = fingers, way = way, shape = shape, reach = reach, gap = gap, most = most };
        private static Def R(string name, string part, Vector3 at, Vector3 toward, Vector3 fingers, Way way = Way.Wrap, string shape = null, float reach = PalmReach, float gap = 0f, float most = 1f) { Def d = L(name, part, at, toward, fingers, way, shape, reach, gap, most); d.left = false; return d; }

        private static readonly Collider[] touched = new Collider[8];
        private static bool Touch(Vector3 a, Vector3 b, float r) => Physics.OverlapCapsuleNonAlloc(a, b, r, touched, 1 << Layer, QueryTriggerInteraction.Ignore) > 0;

        /// <summary>물건은 월드 원점에 돌리지 않고 놓여 있어야 한다. contacts = 겉면에 닿은 손가락 수.</summary>
        private static Handholds.Hold Make(ArmsRig rig, Def d, out int contacts)
        {
            ArmsRig.Side s = d.left ? rig.left : rig.right; Vector3 n = d.toward.normalized, f = Vector3.ProjectOnPlane(d.fingers, n).normalized; Quaternion turn = Quaternion.LookRotation(f, -n) * Quaternion.Inverse(s.frame); Vector3 thumb = Vector3.Cross(f, -n) * (d.left ? -1f : 1f); contacts = 0;
            Quaternion[] open = rig.Fingers("Open", d.left), fist = rig.Fingers("Fist", d.left), wrapA = rig.Fingers("Grenade", d.left), wrapB = rig.Fingers("ThumbWrap", d.left), fixedShape = d.shape != null ? rig.Fingers(d.shape, d.left) : null;
            Set(s, fixedShape ?? open); Vector3 wrist = d.at - n * (PalmDepth + d.gap) - f * d.reach; s.hand.SetPositionAndRotation(wrist, turn);
            if (d.way == Way.Hook)
            {
                Vector3 Joint(string b) => s.fingers.First(t => t.name.StartsWith(b)).position; Vector3 hook = d.shape == "Point" ? Joint("Index3") + (Joint("Index3") - Joint("Index2")).normalized * .025f : d.shape == "Hook" ? (Joint("Index3") + Joint("Index2")) / 2f : (Joint("Index3") + Joint("Middle3")) / 2f; wrist += d.at - hook + n * -.004f; contacts = 1;
            }
            else
            {
                Vector3[] pads = { f * .070f + thumb * .025f, f * .070f - thumb * .020f, f * .028f - thumb * .010f }; bool clear = false; float best = 0f; // 손바닥을 7cm 밖에서부터 다가가 닿는 곳
                for (float back = d.gap > 0f ? 0f : .07f; back > -.045f && d.gap <= 0f; back -= .001f)
                {
                    bool hit = false; foreach (Vector3 p in pads) { Vector3 c = wrist - n * back + p + n * (PalmDepth - .016f); hit |= Touch(c, c + n * .0005f, .0155f); }
                    if (!hit) { clear = true; best = back; } else if (clear) break;
                }
                wrist -= n * best;
            }
            s.hand.position = wrist; var pose = (Quaternion[])(fixedShape ?? open).Clone();
            if (d.way == Way.Wrap) for (int i = 0; i < 5; i++) { if (Close(s, i, pose, open, fist, wrapA, wrapB, d.most)) contacts++; }
            return new Handholds.Hold { name = d.name, left = d.left, part = d.part, wrist = wrist, hand = turn, toward = n, fingers = pose };
        }

        private static void Set(ArmsRig.Side s, Quaternion[] pose) { for (int i = 0; i < s.fingers.Length; i++) s.fingers[i].localRotation = pose[i]; }

        /// <summary>손가락 하나를 뿌리부터 감는다. 닿은 마디까지는 멈추고 그다음 마디만 더 감는다.</summary>
        private static bool Close(ArmsRig.Side s, int finger, Quaternion[] pose, Quaternion[] open, Quaternion[] fist, Quaternion[] wrapA, Quaternion[] wrapB, float most)
        {
            int[] j = Enumerable.Range(1, 3).Select(k => Array.FindIndex(s.fingers, t => t.name.StartsWith(Names[finger] + k))).ToArray(); float r = Radius[finger] - .0010f; Vector3 along = s.fingers[j[2]].localPosition.normalized;
            Vector3 End(int k) => k < 2 ? s.fingers[j[k + 1]].position : s.fingers[j[2]].position + s.fingers[j[2]].TransformDirection(along) * (Tip[finger] - r * .6f);
            bool Hit(int k) { Vector3 a = s.fingers[j[k]].position, b = End(k); return Touch(Vector3.Lerp(a, b, k == 0 ? .45f : .30f), b, r); }
            if (finger == 4) // 엄지는 두 가지 감는 길 가운데 더 일찍 닿는 쪽
            {
                float bestU = 2f; Quaternion[] bestTo = wrapA;
                foreach (Quaternion[] to in new[] { wrapA, wrapB }) for (float u = 0f; u <= 1f; u += .02f) { foreach (int i in j) s.fingers[i].localRotation = Quaternion.Slerp(open[i], to[i], u); if (Hit(1) || Hit(2)) { if (u > .02f && u < bestU) { bestU = u; bestTo = to; } break; } }
                float use = bestU <= 1f ? bestU - .02f : .8f; foreach (int i in j) { pose[i] = Quaternion.Slerp(open[i], bestTo[i], use); s.fingers[i].localRotation = pose[i]; } return bestU <= 1f;
            }
            var at = new float[3]; void Put() { for (int k = 0; k < 3; k++) s.fingers[j[k]].localRotation = Quaternion.SlerpUnclamped(open[j[k]], fist[j[k]], at[k]); }
            Put(); while ((Hit(0) || Hit(1) || Hit(2)) && at[0] > -.25f) { at[0] -= .02f; Put(); } // 처음부터 파묻혔으면 더 편다
            int frozen = 0; bool contact = false;
            while (frozen < 3)
            {
                bool moved = false; for (int k = frozen; k < 3; k++) if (at[k] < most) { at[k] += .015f; moved = true; } if (!moved) break; Put();
                for (int k = 2; k >= frozen; k--) if (Hit(k)) { for (int i = frozen; i < 3; i++) at[i] -= .015f; Put(); frozen = k + 1; contact = true; break; }
            }
            for (int k = 0; k < 3; k++) pose[j[k]] = s.fingers[j[k]].localRotation; return contact;
        }

        /// <summary>물건의 겉면을 검사용 콜라이더로 만든다.</summary>
        private static List<GameObject> Solid(GameObject root)
        {
            var made = new List<GameObject>();
            foreach (MeshFilter m in root.GetComponentsInChildren<MeshFilter>()) { if (m.sharedMesh == null || m.sharedMesh.vertexCount < 3 || !m.TryGetComponent(out MeshRenderer _)) continue; var g = new GameObject("HandSolid") { layer = Layer }; g.transform.SetPositionAndRotation(m.transform.position, m.transform.rotation); g.transform.localScale = m.transform.lossyScale; g.AddComponent<MeshCollider>().sharedMesh = m.sharedMesh; made.Add(g); }
            Physics.SyncTransforms(); return made;
        }
        private static void Clear(List<GameObject> made) { foreach (GameObject g in made) Object.DestroyImmediate(g); Physics.SyncTransforms(); }

        // ---------- 총 ----------
        private static readonly Vector3 DiagF = new Vector3(.89f, 0, .45f), DiagN = new Vector3(.30f, .95f, 0);

        private static (string style, Vector3 feed, Def[] holds) Weapon(string id)
        {
            Def Under(string part, float y, float z) => L("Fore", part, new Vector3(0, y, z), DiagN, DiagF); Def Post(float x, float y, float z) => L("Fore", null, new Vector3(x, y, z), Right, Fwd + Up * .15f);
            Def Side(float x, float y, float z, float lean = -.10f) => L("Mag", "Magazine", new Vector3(x, y, z), Right, Fwd + Up * lean); Def Cup(float y, float z) => L("Mag", "Magazine", new Vector3(0, y, z), Up, new Vector3(.9f, 0, .42f)); Def Slap(float y, float z) => L("Slap", "Magazine", new Vector3(0, y, z), Up, new Vector3(.75f, 0, .66f), Way.Flat, "Flat");
            Def LeftKnob(float x, float y, float z) => L("Bolt", "Bolt", new Vector3(x, y, z), new Vector3(.75f, -.15f, -.65f), new Vector3(.30f, .62f, .30f), Way.Hook, "Claw"); Def RightKnob(float x, float y, float z) => R("Bolt", "Bolt", new Vector3(x, y, z), new Vector3(-.72f, -.10f, -.68f), new Vector3(-.35f, .60f, .30f), Way.Hook, "Claw"); Def Over(float y, float z) => L("Bolt", "Bolt", new Vector3(0, y, z), Down, new Vector3(1f, 0, .30f));
            Def Knob(float x, float y, float z) => L("Bolt", "Bolt", new Vector3(x, y, z), Right, Fwd, Way.Wrap, null, .114f, .006f); // 손바닥을 총 쪽으로 보고 손가락이 손잡이 앞을 돌아 감는다
            Vector3 none = Vector3.zero;
            return id switch
            {
                "pistol_gauss" => ("Pistol", none, new[] { L("Fore", null, new Vector3(-.03f, -.078f, .012f), new Vector3(.93f, 0, -.30f), new Vector3(.30f, -.05f, 1f)), Cup(-.128f, -.030f), Over(.061f, .004f) }),
                "smg_gauss" => ("Smg", none, new[] { Post(-.02f, -.030f, .135f), Side(-.014f, -.085f, .135f), Slap(-.112f, .13f), Over(.075f, .125f) }),
                "shotgun_breach" => ("Shotgun", new Vector3(-.012f, -.046f, .160f), new[] { Under("Pump", -.016f, .300f) }),
                "rifle_gauss" => ("Rifle", none, new[] { Under(null, -.027f, .340f), Side(-.027f, -.105f, .160f), Slap(-.153f, .160f), Knob(-.092f, .106f, .115f) }),
                "carbine_scout" => ("Bullpup", none, new[] { Post(-.02f, -.035f, .110f), Side(-.019f, -.070f, -.152f), Slap(-.109f, -.155f), LeftKnob(-.041f, .082f, -.033f) }),
                "lmg_support" => ("Lmg", none, new[] { Under(null, .006f, .375f), Cup(-.157f, .205f), Slap(-.157f, .205f), RightKnob(.071f, .097f, .114f) }),
                "sniper_marksman" => ("Marksman", none, new[] { Under(null, -.003f, .355f), Cup(-.120f, .146f), Slap(-.120f, .146f), RightKnob(.043f, .072f, .032f) }),
                "sniper_rail" => ("Rail", none, new[] { Under(null, -.044f, .348f), Cup(-.106f, .153f), Slap(-.106f, .153f), RightKnob(.070f, .048f, .012f) }),
                "sniper_silent" => ("Silent", none, new[] { Under(null, .016f, .260f), Cup(-.111f, -.155f), Slap(-.111f, -.155f), RightKnob(.026f, .072f, -.140f) }),
                "launcher_grenade" => ("Launcher", new Vector3(-.135f, .096f, .130f), new[] { Post(-.02f, -.055f, .328f), L("Cylinder", "Cylinder", new Vector3(-.08f, .062f, .180f), new Vector3(.96f, -.25f, 0), new Vector3(.2f, .75f, .62f)) }),
                "launcher_rocket" => ("Rocket", none, new[] { Post(-.02f, -.055f, .278f), L("Mag", "Magazine", new Vector3(0, .080f, .500f), Up, new Vector3(1f, 0, -.12f)), L("Nose", "Magazine", new Vector3(0, .120f, .636f), Back, new Vector3(.85f, .52f, 0), Way.Flat, "Flat") }),
                "flamethrower" => ("Flamer", none, new[] { Post(-.02f, -.062f, .350f), Cup(-.123f, .190f) }),
                "cannon_arc" => ("Cell", none, new[] { L("Fore", null, new Vector3(-.121f, .029f, .175f), Right, new Vector3(0, .80f, .60f)), Side(-.034f, -.062f, .140f), Slap(-.089f, .140f) }),
                _ => ("Rifle", none, Array.Empty<Def>()),
            };
        }

        [MenuItem("RPG/손 자리 굽기")]
        public static void Bake()
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab); if (asset == null) return; var rig = Object.Instantiate(asset).GetComponent<ArmsRig>(); rig.transform.position = new Vector3(0, 100, 0);
            try
            {
                foreach (WeaponData w in WeaponAssembler.AllWeapons()) if (Environment.GetEnvironmentVariable("HAND_QUICK") != "pistol" || w.id == "pistol_gauss") Gun(rig, w); if (Environment.GetEnvironmentVariable("HAND_QUICK") is "1" or "pistol") { AssetDatabase.SaveAssets(); return; } /* 총만 되풀이해 볼 때 */ ArmsRig.PropEntry[] props = Props(rig);
                using (var scope = new PrefabUtility.EditPrefabContentsScope(WeaponAssembler.ArmsPrefab)) scope.prefabContentsRoot.GetComponent<ArmsRig>().props = props;
                foreach (string path in AssetDatabase.FindAssets("t:Prefab", new[] { WeaponAssembler.Gear }).Select(AssetDatabase.GUIDToAssetPath)) // 다른 작업이 조립한 손 도구
                {
                    var p = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (p == null || !p.GetComponents<MonoBehaviour>().Any(b => b != null && b.GetType().Name == "HeldTool")) continue; using var scope = new PrefabUtility.EditPrefabContentsScope(path); GameObject copy = Object.Instantiate(p); copy.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                    try { Handholds made = Item(rig, copy, Path.GetFileNameWithoutExtension(path)); Handholds to = scope.prefabContentsRoot.TryGetComponent(out Handholds had) ? had : scope.prefabContentsRoot.AddComponent<Handholds>(); EditorUtility.CopySerialized(made, to); } finally { Object.DestroyImmediate(copy); }
                }
                AssetDatabase.SaveAssets();
            }
            finally { Object.DestroyImmediate(rig.gameObject); }
        }

        private static void Gun(ArmsRig rig, WeaponData w)
        {
            string path = AssetDatabase.GetAssetPath(w.prefab); GameObject copy = Object.Instantiate(w.prefab); copy.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity); var (style, feed, defs) = Weapon(w.id); List<GameObject> solid = Solid(copy); var holds = new List<Handholds.Hold>(); string note = "";
            try
            {
                Handholds.Hold main = Handle(rig, copy, w.id); holds.Add(main); var grip = new ArmsRig.Grip { hand = main.hand, wrist = main.wrist, fingers = main.fingers }; if (w.id == "pistol_gauss") solid.AddRange(RightHand(rig, grip)); // 권총은 왼손이 오른손을 감싼다
                HashSet<Collider> bolt = Of(copy, solid, "Bolt"); foreach (Def d in defs) { int touch; if (d.name == "Bolt" && w.id == "rifle_gauss") holds.Add(Knob(rig, d, copy, w.id, out touch)); else if (d.name == "Fore" && w.id == "pistol_gauss") holds.Add(Cover(rig, d, w.id, out touch)); else if (d.name == "Bolt" && w.id == "pistol_gauss") holds.Add(Best(rig, d, bolt, w.id, out touch)); else holds.Add(Make(rig, d, out touch)); note += $" {d.name}({(d.way == Way.Wrap ? touch + "/5" : d.way.ToString())})"; }
            }
            finally { Clear(solid); Object.DestroyImmediate(copy); }
            using (var scope = new PrefabUtility.EditPrefabContentsScope(path))
            {
                GameObject root = scope.prefabContentsRoot; Handholds h = root.TryGetComponent(out Handholds had) ? had : root.AddComponent<Handholds>(); h.style = style; h.feed = feed; h.holds = holds.ToArray();
                if (style == "Shotgun") root.GetComponent<WeaponModel>().magazine = null; // 통을 빼지 않고 한 발씩 밀어 넣는다
            }
            if (style == "Shotgun" && !w.singleLoad) { w.singleLoad = true; EditorUtility.SetDirty(w); } Debug.Log($"[Hands] {w.id} → {style}, 닿은 손가락:{note}");
        }

        // ---------- 권총 손잡이 ----------
        /// <summary>
        /// 방아쇠가 있는 손잡이를 오른손으로 쥔다. 손잡이의 앞뒤 면과 기운 각을 재고, 손을 손잡이 축에 맞춰 세운 뒤 여러 각도와 깊이로 대어 본다.
        /// 엄지와 검지 사이가 손잡이 뒤 위쪽에 붙고, 중지·약지·새끼가 앞을 돌아 왼쪽 면에 닿고, 검지 끝이 방아쇠에 가는 자세가 점수가 좋다.
        /// </summary>
        private static Handholds.Hold Handle(ArmsRig rig, GameObject copy, string id)
        {
            ArmsRig.Side s = rig.right; Quaternion[] open = rig.Fingers("Open", false), fist = rig.Fingers("Fist", false), wrapA = rig.Fingers("Grenade", false), wrapB = rig.Fingers("ThumbWrap", false); bool In(Vector3 p, float r) => Touch(p, p + Vector3.up * .0002f, r);
            // 손잡이 재기: 높이마다 뒤 면과 앞 면. 앞은 손잡이 안에서 앞으로 나가며 처음 비는 곳(방아쇠울은 그보다 앞이다)
            var ys = new List<float>(); var backs = new List<float>(); var fronts = new List<float>(); float z0 = 0f;
            for (float y = -.030f; y > -.100f; y -= .005f)
            {
                float zb = 1f, zf = -1f, run = 0f; for (float z = -.085f; z < .075f; z += .001f) { bool solid = Slice(y, z); if (solid) { if (zb > .9f) zb = z; zf = z; run = 0f; } else if (zb < .9f) { run += .001f; if (run > .006f) { if (zf - zb > .018f) break; zb = 1f; run = 0f; } } }
                if (zb < .9f && zf - zb > .018f && zf - zb < .085f) { ys.Add(y); backs.Add(zb); fronts.Add(zf); }
            }
            bool Slice(float y, float z) => Physics.Raycast(new Vector3(-.08f, y, z), Vector3.right, .16f, 1 << Layer);
            if (ys.Count < 4) { Debug.LogWarning($"[Hands] {id}: 손잡이를 재지 못했다"); return new Handholds.Hold { name = "Grip", wrist = rig.rifle.wrist, hand = rig.rifle.hand, toward = Left, fingers = (Quaternion[])rig.rifle.fingers.Clone() }; }
            float Fit(List<float> v, out float at) { float my = ys.Average(), mv = v.Average(), k = ys.Select((y, i) => (y - my) * (v[i] - mv)).Sum() / ys.Sum(y => (y - my) * (y - my)); at = mv - k * my; return k; }
            float slope = Mathf.Clamp((Fit(backs, out float back0) + Fit(fronts, out float front0)) / 2f, -.1f, .55f), midY = -.045f, backAt = Mean(backs, midY), frontAt = Mean(fronts, midY), half = Half(midY, (backAt + frontAt) / 2f);
            float Mean(List<float> v, float y) { int best = 0; for (int i = 1; i < ys.Count; i++) if (Mathf.Abs(ys[i] - y) < Mathf.Abs(ys[best] - y)) best = i; return v[best]; }
            float Half(float y, float z) => Physics.Raycast(new Vector3(.08f, y, z), Vector3.left, out RaycastHit h, .16f, 1 << Layer) ? Mathf.Clamp(h.point.x, .006f, .04f) : .015f;
            Vector3 axis = new Vector3(0, 1, slope).normalized, ahead = Vector3.ProjectOnPlane(Fwd, axis).normalized; Transform trig = copy.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Trigger" || t.name == "Part_Trigger"); Vector3 pull = trig != null && trig.GetComponentInChildren<Renderer>() != null ? trig.GetComponentInChildren<Renderer>().bounds.center : new Vector3(0, -.018f, frontAt + .032f);
            Transform J(int f, int k) => s.fingers.First(t => t.name.StartsWith(Names[f] + k)); Vector3 TipOf(int f) { Transform j = J(f, 3); return j.position + j.TransformDirection(j.localPosition.normalized) * (Tip[f] - Radius[f] * .6f); }
            float Gap(Vector3 a, Vector3 b, float own) { for (float q = .003f; q < .05f; q += .0015f) if (Touch(a, b, q)) return q - own; return .05f - own; }
            Handholds.Hold best = null; float least = float.MaxValue; string note = "";
            foreach (float yaw in new[] { 8f, 17f, 26f, 35f }) foreach (float pitch in new[] { -18f, -12f, -6f, 0f }) foreach (float high in new[] { -.027f, -.021f, -.015f, -.009f, -.003f }) foreach (float deep in new[] { .066f, .074f, .082f, .090f })
            {
                Vector3 up = Quaternion.AngleAxis(pitch, Right) * axis, fwd = Vector3.ProjectOnPlane(ahead, up).normalized, side = Vector3.Cross(up, fwd), f = (fwd * Mathf.Cos(yaw * Mathf.Deg2Rad) + side * Mathf.Sin(yaw * Mathf.Deg2Rad)).normalized, n = Vector3.Cross(f, up).normalized; if (n.x > 0f) n = -n;
                Quaternion turn = Quaternion.LookRotation(f, -n) * Quaternion.Inverse(s.frame); Set(s, open); s.hand.SetPositionAndRotation(Vector3.zero, turn); Vector3 mid = J(1, 1).position, row = (J(1, 1).position + J(2, 1).position + J(3, 1).position) / 3f;
                // 손가락 뿌리 줄이 손잡이 앞쪽 오른 모서리에 오게 두고, 손바닥 쪽으로 다가가 닿으면 멈춘다. deep = 손목에서 앞 면까지
                float topY = -.030f + high; Vector3 wrist = new Vector3(0, topY, backAt + slope * (topY - midY)) + ahead * ((frontAt - backAt) * .5f) - f * deep - Vector3.Project(mid, up); Vector3[] pads = { row * .92f, row * .55f + up * .012f, row * .55f - up * .014f, row * .28f - up * .012f };
                float near = float.NaN; for (float off = .07f; off > -.02f; off -= .001f) { bool hit = false; foreach (Vector3 p in pads) hit |= In(wrist - n * off + p + n * .004f, .0155f); if (hit) { near = off + .001f; break; } } if (float.IsNaN(near)) continue; wrist -= n * near; s.hand.position = wrist;
                var pose = (Quaternion[])open.Clone(); int touch = 0; float cost = 0f; string tips = "";
                for (int k = 1; k < 4; k++)
                {
                    if (Close(s, k, pose, open, fist, wrapA, wrapB, 1.12f)) touch++; Vector3 a = J(k, 2).position, b = J(k, 3).position, t = TipOf(k); if (k == 3 && t.x > 0f) { /* 새끼손가락이 손잡이 밑의 상자에 걸려 펴지면 약손가락만큼 굽힌다 */ for (int q = 1; q < 4; q++) { int me = Array.FindIndex(s.fingers, x => x.name.StartsWith(Names[3] + q)), by = Array.FindIndex(s.fingers, x => x.name.StartsWith(Names[2] + q)); float span = Quaternion.Angle(open[by], fist[by]); pose[me] = Quaternion.SlerpUnclamped(open[me], fist[me], span < 1f ? 1f : Quaternion.Angle(open[by], pose[by]) / span); s.fingers[me].localRotation = pose[me]; } a = J(k, 2).position; b = J(k, 3).position; t = TipOf(k); cost += .02f; } float g2 = Mathf.Abs(Gap(a, b, Radius[k])), g3 = Mathf.Abs(Gap(b, t, Radius[k])); cost += g2 * 1.2f + g3 * 1.6f; // 가운데 마디와 끝마디가 겉면에
                    float over = Mathf.Max(0f, t.x + half * .4f); cost += over * 4f; float ahead1 = Mathf.Max(0f, Vector3.Dot(t - new Vector3(0, t.y, frontAt + slope * (t.y - midY)), Fwd)); cost += ahead1 * 2f; tips += $" {t.x * 1000f:F0}/{g3 * 1000f:F0}"; // 끝이 왼쪽 면까지 돌아가고, 앞으로 튀어나오지 않는다
                }
                if (Close(s, 4, pose, open, fist, wrapA, wrapB, 1f)) touch++; Vector3 th = TipOf(4); float thumb = Mathf.Abs(Gap(J(4, 3).position, th, Radius[4])); cost += thumb * .8f + Mathf.Max(0f, th.x + half * .3f) * .8f;
                Vector3 web = (J(4, 2).position + J(0, 1).position) * .5f; cost += Mathf.Abs(Gap(web - up * .004f, web + up * .004f, .017f)) * 1.2f; for (int k = 0; k < 4; k++) if (In(J(k, 1).position, Radius[k] * .55f)) cost += .03f; if (In(wrist + row * .3f, .010f) || In(wrist, .016f)) cost += .05f;
                // 검지: 마디마다 굽혀 보고 끝이 방아쇠 앞면에 가장 가까운 것
                int[] ij = Enumerable.Range(1, 3).Select(k => Array.FindIndex(s.fingers, t => t.name.StartsWith("Index" + k))).ToArray(); float reach = 1f, fan = 0f; Vector3 use = Vector3.zero; Quaternion Lifted(Quaternion q, float deg) => Quaternion.Inverse(s.fingers[ij[0]].parent.rotation) * Quaternion.AngleAxis(deg, n) * s.fingers[ij[0]].parent.rotation * q; /* 검지 뿌리를 손바닥 면 안에서 위로 벌린다 */ foreach (float lift in new[] { 0f, 7f, 14f, 21f }) for (float a = -.1f; a <= .9f; a += .1f) for (float b = 0f; b <= .9f; b += .1f) for (float c = 0f; c <= .6f; c += .2f)
                {
                    s.fingers[ij[0]].localRotation = Lifted(Quaternion.SlerpUnclamped(open[ij[0]], fist[ij[0]], a), lift); s.fingers[ij[1]].localRotation = Quaternion.SlerpUnclamped(open[ij[1]], fist[ij[1]], b); s.fingers[ij[2]].localRotation = Quaternion.SlerpUnclamped(open[ij[2]], fist[ij[2]], c); Vector3 t = TipOf(0); float d = (t - (pull + Fwd * (Radius[0] + .002f))).magnitude + Mathf.Abs(b - a) * .003f + lift * .0001f; if (d >= reach) continue;
                    if (Touch(Vector3.Lerp(J(0, 1).position, J(0, 2).position, .5f), J(0, 2).position, Radius[0] * .7f) || Touch(J(0, 2).position, Vector3.Lerp(J(0, 2).position, J(0, 3).position, .9f), Radius[0] * .7f)) d += .012f; if (Touch(J(0, 3).position, Vector3.Lerp(J(0, 3).position, t, .8f), Radius[0] * .6f)) d += .008f; if (d < reach) { reach = d; use = new Vector3(a, b, c); fan = lift; }
                }
                for (int k = 0; k < 3; k++) { pose[ij[k]] = Quaternion.SlerpUnclamped(open[ij[k]], fist[ij[k]], use[k]); if (k == 0) pose[ij[0]] = Lifted(pose[ij[0]], fan); s.fingers[ij[k]].localRotation = pose[ij[k]]; } cost += Mathf.Max(0f, -.006f - high) * 2.2f + reach * 1.6f + Mathf.Abs(yaw - 22f) * .00025f + Mathf.Abs(pitch) * .0004f;
                if (cost >= least) continue; least = cost; best = new Handholds.Hold { name = "Grip", wrist = wrist, hand = turn, toward = n, fingers = pose }; note = $"돌림 {yaw}, 숙임 {pitch}, 높이 {high * 1000f:F0}, 깊이 {deep * 1000f:F0}, 손끝(왼쪽 자리/틈 mm){tips}, 엄지 {th.x * 1000f:F0}/{thumb * 1000f:F0}, 검지 {reach * 1000f:F0} 벌림 {fan}, 닿음 {touch}/4";
            }
            Debug.Log($"[Hands] {id} 손잡이: 뒤 {backAt * 1000f:F0} 앞 {frontAt * 1000f:F0} 반폭 {half * 1000f:F0} 기울기 {slope:F2} | {note} | 점수 {least * 1000f:F0}"); return best;
        }

        /// <summary>권총을 받치는 왼손: 손바닥은 손잡이 왼쪽 빈 곳에 대고, 네 손가락은 방아쇠울 아래에서 오른손 손가락 위를 돌아 감싼다.</summary>
        private static Handholds.Hold Cover(ArmsRig rig, Def d, string id, out int contacts)
        {
            ArmsRig.Side s = rig.left; Handholds.Hold best = null; float least = float.MaxValue; string note = ""; contacts = 0; Transform J(int f, int k) => s.fingers.First(t => t.name.StartsWith(Names[f] + k)); Vector3 TipOf(int f) { Transform j = J(f, 3); return j.position + j.TransformDirection(j.localPosition.normalized) * (Tip[f] - Radius[f] * .6f); }
            foreach (float yaw in new[] { 0f, 12f, 24f, 36f }) foreach (float y in new[] { -.062f, -.070f, -.078f, -.086f }) foreach (float z in new[] { -.030f, -.018f, -.006f, .006f }) foreach (float reach in new[] { .066f, .078f }) foreach (float droop in new[] { -.25f, -.10f, .05f })
            {
                float a = yaw * Mathf.Deg2Rad; Handholds.Hold h = Make(rig, L(d.name, d.part, new Vector3(-.03f, y, z), new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)), new Vector3(-Mathf.Sin(a), droop, Mathf.Cos(a)), Way.Wrap, null, reach), out int c); s.hand.SetPositionAndRotation(h.wrist, h.hand); Set(s, h.fingers); float cost = (5 - c) * .012f; string tips = "";
                for (int k = 0; k < 4; k++) { Vector3 t = TipOf(k), m = J(k, 3).position; cost += Mathf.Max(0f, .012f - t.x) * 1.2f + Mathf.Max(0f, Mathf.Max(t.z, m.z) - .062f) * 1.5f; if (k == 0) cost += Mathf.Max(0f, t.y + .050f) * 2f; tips += $" {t.x * 1000f:F0}/{t.z * 1000f:F0}"; }
                Vector3 th = TipOf(4); cost += Mathf.Max(0f, th.x + .012f) * 2f + Mathf.Max(0f, -.02f - th.z) * .6f + Mathf.Abs(h.wrist.x + .05f) * .3f + Mathf.Abs(yaw - 14f) * .0002f; if (cost >= least) continue; least = cost; best = h; contacts = c; note = $"돌림 {yaw}, 자리 {y * 1000f:F0}/{z * 1000f:F0}, 숙임 {droop}, 손끝(오른쪽/앞 mm){tips}, 엄지 {th * 1000f:F0}, 닿음 {c}/5";
            }
            Debug.Log($"[Hands] {id} 받치는 손잡이: {note} | 점수 {least * 1000f:F0}"); return best;
        }

        /// <summary>부품 이름에 딸린 콜라이더들.</summary>
        private static HashSet<Collider> Of(GameObject copy, List<GameObject> solid, string part)
        {
            Transform p = copy.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == part); if (p == null) return new HashSet<Collider>(); var meshes = new HashSet<Mesh>(p.GetComponentsInChildren<MeshFilter>(true).Select(m => m.sharedMesh)); return new HashSet<Collider>(solid.Select(g => g.GetComponent<MeshCollider>()).Where(c => c != null && meshes.Contains(c.sharedMesh)));
        }

        /// <summary>장전 손잡이나 슬라이드를 여러 자리와 각도로 쥐어 보고, 손가락과 엄지가 그 부품에 가장 가까이 닿는 것을 고른다.</summary>
        private static Handholds.Hold Best(ArmsRig rig, Def d, HashSet<Collider> on, string id, out int contacts)
        {
            ArmsRig.Side s = d.left ? rig.left : rig.right; bool knob = d.gap > 0f; int[] use = knob ? new[] { 0, 1, 4 } : new[] { 0, 1, 2, 3, 4 }; Handholds.Hold best = null; float least = float.MaxValue; string note = ""; contacts = 0; var tries = new List<Def>();
            if (knob) foreach (float reach in new[] { .100f, .108f, .116f, .124f, .132f }) foreach (float gap in new[] { .001f, .006f, .011f, .016f }) foreach (float dy in new[] { -.018f, -.026f, -.034f }) foreach (float up in new[] { -.15f, .10f, .35f }) foreach (float back in new[] { 0f, .3f, .6f })
                tries.Add(L(d.name, d.part, d.at + Up * dy, Right + Back * back, Fwd + Up * up, Way.Wrap, null, reach, gap));
            else foreach (float reach in new[] { .060f, .072f, .084f, .096f }) foreach (float dz in new[] { -.010f, 0f, .010f, .020f }) foreach (float lean in new[] { 0f, .2f, .4f }) foreach (float tilt in new[] { -.15f, 0f, .15f, .3f })
                tries.Add(L(d.name, d.part, d.at + Fwd * dz, Down + Right * tilt, new Vector3(1f, 0f, lean), Way.Wrap, null, reach));
            float Gap(int f)
            {
                Transform[] j = Enumerable.Range(1, 3).Select(k => s.fingers.First(t => t.name.StartsWith(Names[f] + k))).ToArray(); Vector3 tip = j[2].position + j[2].TransformDirection(j[2].localPosition.normalized) * (Tip[f] - Radius[f] * .6f); float near = .06f;
                for (int k = 1; k < 3; k++) { Vector3 a = j[k].position, b = k == 1 ? j[2].position : tip; for (float r = .004f; r < near; r += .001f) { int n = Physics.OverlapCapsuleNonAlloc(a, b, r, touched, 1 << Layer, QueryTriggerInteraction.Ignore); bool hit = false; for (int i = 0; i < n; i++) hit |= on.Contains(touched[i]); if (hit) { near = r; break; } } }
                return near - Radius[f];
            }
            foreach (Def t in tries)
            {
                Handholds.Hold h = Make(rig, t, out int c); Set(s, h.fingers); float[] g = use.Select(Gap).ToArray(); float cost = g.Sum(v => Mathf.Abs(v)) + g.Count(v => v < -.006f) * .01f;
                Vector3 f = Vector3.ProjectOnPlane(t.fingers, t.toward).normalized, n = t.toward.normalized; for (float a = .01f; a < .09f; a += .02f) if (Touch(h.wrist + f * a + n * .004f, h.wrist + f * a + n * .0045f, .015f)) cost += .02f; // 손등과 손바닥이 총에 파묻히면 버린다
                if (cost < least) { least = cost; best = h; contacts = c; note = $"손가락 틈(mm) {string.Join(" ", g.Select(v => (v * 1000f).ToString("F0")))}, 자리 {t.at:F3}, 방향 {t.toward:F2}/{t.fingers:F2}, 닿는 거리 {t.reach:F3}, 띄움 {t.gap:F3}"; }
            }
            Debug.Log($"[Hands] {id} {d.name} 고름({tries.Count}가지 가운데): {note}, 점수 {least * 1000f:F0}"); return best;
        }

        /// <summary>옆으로 튀어나온 장전 손잡이를 검지와 중지로 앞에서 걸고 엄지로 뒤나 위에서 누르는 자세를 찾는다. 마디마다 따로 굽혀 보고 손잡이에 닿는 것을 고른다.</summary>
        private static Handholds.Hold Knob(ArmsRig rig, Def d, GameObject copy, string id, out int contacts)
        {
            ArmsRig.Side s = d.left ? rig.left : rig.right; Transform part = copy.GetComponentsInChildren<Transform>(true).First(t => t.name == "Bolt"); var v = part.GetComponentsInChildren<MeshFilter>(true).SelectMany(m => m.sharedMesh.vertices.Select(p => m.transform.TransformPoint(p))).ToList(); float min = v.Min(p => p.x); v = v.Where(p => p.x < min + .030f).ToList();
            Vector3 Mid(float a, float b) { var q = v.Where(p => p.x >= min + a && p.x <= min + b).ToList(); if (q.Count == 0) q = v; return new Vector3(min + (a + b) / 2f, (q.Min(p => p.y) + q.Max(p => p.y)) / 2f, (q.Min(p => p.z) + q.Max(p => p.z)) / 2f); }
            Vector3 k0 = Mid(0f, .012f), k1 = Mid(.018f, .030f), mid = (k0 + k1) / 2f; const float R = .0105f; float Far(Vector3 a, Vector3 b, out Vector3 dir) { float best = 9f; dir = Vector3.zero; for (int i = 0; i <= 6; i++) { Vector3 p = Vector3.Lerp(k0, k1, i / 6f), ab = b - a, q = a + ab * Mathf.Clamp01(Vector3.Dot(p - a, ab) / ab.sqrMagnitude); float w = (q - p).magnitude; if (w < best) { best = w; dir = (q - p) / Mathf.Max(w, 1e-5f); } } return best - R; }
            Quaternion[] open = rig.Fingers("Open", d.left), fist = rig.Fingers("Fist", d.left); Quaternion[][] thumbs = { rig.Fingers("Grenade", d.left), rig.Fingers("ThumbWrap", d.left), fist }; int[][] J = Enumerable.Range(0, 5).Select(f => Enumerable.Range(1, 3).Select(k => Array.FindIndex(s.fingers, t => t.name.StartsWith(Names[f] + k))).ToArray()).ToArray();
            Vector3 End(int f) => s.fingers[J[f][2]].position + s.fingers[J[f][2]].TransformDirection(s.fingers[J[f][2]].localPosition.normalized) * (Tip[f] - Radius[f] * .6f);
            // 손가락 하나를 대 본다: 틈(m), 어긋나면 큰 값
            float Try(int f, bool front) { Vector3 a = s.fingers[J[f][0]].position, b = s.fingers[J[f][1]].position, c = s.fingers[J[f][2]].position, e = End(f); float r = Radius[f]; float g0 = Far(Vector3.Lerp(a, b, .3f), b, out _) - r, g1 = Far(b, c, out Vector3 d1) - r, g2 = Far(c, e, out Vector3 d2) - r; if (Mathf.Min(g0, g1, g2) < -.0025f) return 1f; float g = Mathf.Min(g1, g2); Vector3 way = g1 < g2 ? d1 : d2; if (front && way.z < .55f) return 1f; if (!front && way.z > .25f) return 1f; return Touch(b, c, r - .003f) || Touch(c, e, r - .003f) ? 1f : Mathf.Abs(g); }
            // 손가락 끝까지 자연스러운 굽힘만: 마디 굽힘이 서로 크게 다르지 않게
            var curls = new List<Vector3>(); for (float a = 0f; a <= 1.01f; a += .1f) for (float b = 0f; b <= 1.01f; b += .1f) for (float c = 0f; c <= 1.01f; c += .125f) if (Mathf.Abs(a - b) < .55f && Mathf.Abs(b - c) < .45f) curls.Add(new Vector3(a, b, c));
            float Fit(int f, Quaternion[] pose, float stop) { float best = 1f; Vector3 keep = new Vector3(.5f, .6f, .6f); foreach (Vector3 u in curls) { for (int k = 0; k < 3; k++) s.fingers[J[f][k]].localRotation = Quaternion.Slerp(open[J[f][k]], fist[J[f][k]], u[k]); float g = Try(f, true); if (g < best) { best = g; keep = u; if (g < stop) break; } } for (int k = 0; k < 3; k++) { pose[J[f][k]] = Quaternion.Slerp(open[J[f][k]], fist[J[f][k]], keep[k]); s.fingers[J[f][k]].localRotation = pose[J[f][k]]; } return best; }
            float Press(Quaternion[] pose) { float best = 1f; for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) for (float u = 0f; u <= 1.21f; u += .05f) for (float w = 0f; w <= 1.01f; w += .25f) { if (a == b && w > 0f) continue; foreach (int i in J[4]) s.fingers[i].localRotation = Quaternion.SlerpUnclamped(open[i], Quaternion.Slerp(thumbs[a][i], thumbs[b][i], w), u); float g = Try(4, false); if (g < best) { best = g; for (int k = 0; k < 3; k++) pose[J[4][k]] = s.fingers[J[4][k]].localRotation; } } foreach (int i in J[4]) s.fingers[i].localRotation = pose[i]; return best; }
            Handholds.Hold made = null; float least = float.MaxValue; string note = ""; int count = 0; contacts = 0;
            foreach (float back in new[] { -.25f, 0f, .3f, .6f }) foreach (float down in new[] { -.3f, 0f, .35f }) foreach (float up in new[] { -.1f, .2f, .5f }) foreach (float reach in new[] { .088f, .100f, .112f, .124f }) foreach (float deep in new[] { .030f, .038f, .046f }) foreach (float side in new[] { .024f, .034f, .044f })
            {
                Vector3 n = (Right + Back * back + Down * down).normalized, f = Vector3.ProjectOnPlane(Fwd + Up * up, n).normalized; Quaternion turn = Quaternion.LookRotation(f, -n) * Quaternion.Inverse(s.frame); Vector3 thumb = Vector3.Cross(f, -n) * (d.left ? -1f : 1f); Vector3 wrist = mid - n * deep - f * reach - thumb * side; count++;
                bool sunk = false; for (float a = .01f; a < .09f; a += .02f) foreach (float b in new[] { -.022f, .022f }) { Vector3 c = wrist + f * a + thumb * b; sunk |= Touch(c, c + n * .0005f, .0165f) || Far(c, c + f * .01f, out _) < .012f; } if (sunk) continue;
                s.hand.SetPositionAndRotation(wrist, turn); var pose = (Quaternion[])open.Clone(); Set(s, pose); float g0 = Fit(0, pose, .0008f); if (g0 > .012f || g0 > least) continue; float g1 = Fit(1, pose, .0008f), g4 = Press(pose); float cost = g0 + Mathf.Min(g1, .02f) * .7f + Mathf.Min(g4, .03f) + .001f * (Mathf.Abs(back) + Mathf.Abs(down) + Mathf.Abs(up)); if (cost >= least) continue;
                int c2 = 0; for (int i = 2; i < 4; i++) for (float u = .92f; u > .2f; u -= .06f) { foreach (int k in J[i]) { pose[k] = Quaternion.Slerp(open[k], fist[k], u); s.fingers[k].localRotation = pose[k]; } Vector3 p1 = s.fingers[J[i][1]].position, p2 = s.fingers[J[i][2]].position; if (!Touch(p1, p2, Radius[i]) && !Touch(p2, End(i), Radius[i])) { c2++; break; } } /* 약지와 새끼는 검지를 따라 말아 쥔다 */ least = cost; contacts = c2 + (g0 < .002f ? 1 : 0) + (g1 < .002f ? 1 : 0) + (g4 < .002f ? 1 : 0); made = new Handholds.Hold { name = d.name, left = d.left, part = d.part, wrist = wrist, hand = turn, toward = n, fingers = pose };
                note = $"검지 {g0 * 1000f:F1} 중지 {g1 * 1000f:F1} 엄지 {g4 * 1000f:F1}mm, 뒤 {back} 아래 {down} 위 {up}, 거리 {reach} 깊이 {deep} 옆 {side}";
            }
            Debug.Log($"[Hands] {id} 손잡이 {k0:F3}~{k1:F3}, {count}가지: {note}"); return made ?? Make(rig, d, out contacts);
        }

        /// <summary>쥔 오른손의 손가락과 손바닥을 검사용 콜라이더로.</summary>
        private static List<GameObject> RightHand(ArmsRig rig, ArmsRig.Grip g)
        {
            ArmsRig.Side s = rig.right; s.hand.SetPositionAndRotation(g.wrist, g.hand); Set(s, g.fingers); var made = new List<GameObject>();
            void Cap(Vector3 a, Vector3 b, float r) { var o = new GameObject("HandSolid") { layer = Layer }; o.transform.SetPositionAndRotation((a + b) / 2, Quaternion.FromToRotation(Vector3.up, b - a)); var c = o.AddComponent<CapsuleCollider>(); c.radius = r; c.height = Vector3.Distance(a, b) + r * 2; made.Add(o); }
            foreach (Transform t in s.fingers) { int f = Finger(t.name); Transform next = s.fingers.FirstOrDefault(x => x.parent == t); Cap(t.position, next != null ? next.position : t.position + t.TransformDirection(t.localPosition.normalized) * Tip[f], Radius[f]); }
            Physics.SyncTransforms(); return made;
        }

        // ---------- 소품: 탄과 수류탄 ----------
        private static ArmsRig.PropEntry[] Props(ArmsRig rig)
        {
            const string dir = WeaponAssembler.Gear + "/hands/props"; Directory.CreateDirectory(dir); AssetDatabase.Refresh(); var list = new List<ArmsRig.PropEntry>();
            void Save(string id, GameObject root, params Def[] defs)
            {
                foreach (Component c in root.GetComponentsInChildren<Component>(true).Where(c => c is Collider || c is Rigidbody || c is Grenade).OrderBy(c => c is Rigidbody ? 1 : 0)) Object.DestroyImmediate(c); root.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity); foreach (Renderer r in root.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                Transform pin = root.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name.StartsWith("Pin_")); var h = root.AddComponent<Handholds>(); h.pin = pin; List<GameObject> solid = Solid(root); string note = "";
                h.holds = defs.Select(d => { Handholds.Hold made = Make(rig, d, out int touch); note += $" {d.name}({(d.way == Way.Wrap ? touch + "/5" : d.way.ToString())})"; return made; }).ToArray(); Clear(solid); list.Add(new ArmsRig.PropEntry { id = id, prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/{id}.prefab") }); Object.DestroyImmediate(root); Debug.Log($"[Hands] 소품 {id}, 닿은 손가락:{note}");
            }
            foreach (GrenadeData g in WeaponAssembler.AllGrenades())
            {
                GameObject o = Object.Instantiate(g.prefab); o.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity); Bounds b = WeaponAssembler.BoundsOf(o.transform, null); Transform pin = o.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name.StartsWith("Pin_")); Vector3 ring = b.center + Up * b.extents.y; bool hook = false;
                if (pin != null) { Bounds p = pin.GetComponent<Renderer>().bounds; ring = new Vector3(p.max.x - .012f, p.center.y - .004f, p.center.z); hook = true; }
                bool flat = b.size.y < .07f; Save("gren_" + g.id, o, flat ? L("Body", null, new Vector3(0, b.min.y, 0), Up, new Vector3(.35f, 0, 1f)) : L("Body", null, new Vector3(b.min.x, b.center.y - .012f, b.center.z), new Vector3(1f, 0, -.18f), new Vector3(.15f, .18f, 1f)), R("Pin", hook ? "Pin" : null, ring, hook ? new Vector3(-.75f, -.45f, -.35f) : new Vector3(-.35f, -.90f, .10f), hook ? new Vector3(-.70f, .10f, .70f) : new Vector3(-.88f, -.40f, .25f), Way.Hook, hook ? "Hook" : "Point"));
            }
            var shot = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.FxDir + "/round_40.prefab"); var pinch = new Vector3(.62f, .78f, -.10f); var push = new Vector3(.55f, -.20f, .85f);
            if (shot != null) Save("round_40", Object.Instantiate(shot), L("Body", null, new Vector3(-.014f, -.018f, -.022f), pinch, push, reach: .098f, gap: .012f));
            string fbx = new[] { "supply", "arms", "field" }.Select(c => $"{WeaponAssembler.Gear}/{c}/ammo/ammo.fbx").FirstOrDefault(File.Exists); var rocket = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.FxDir + "/rocket.prefab");
            if (fbx != null && rocket != null)
            {
                GameObject all = WeaponAssembler.Spawn(fbx); WeaponAssembler.Paint(all, Path.GetDirectoryName(fbx).Replace('\\', '/'), "ammo"); Transform Of(string n) => all.GetComponentsInChildren<Transform>(true).First(t => t.name == n); Transform shell = Of("Ammo_Shell"), like = Of("Ammo_Rocket"); Transform seated = rocket.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name.StartsWith("Ammo_Rocket"));
                Quaternion turn = seated != null ? seated.rotation * Quaternion.Inverse(like.rotation) : Quaternion.identity; var root = new GameObject("shell"); Transform m = Object.Instantiate(shell.gameObject, root.transform).transform; m.SetPositionAndRotation(Vector3.zero, turn * shell.rotation); m.localScale = shell.lossyScale; m.position -= WeaponAssembler.BoundsOf(m, null).center; Object.DestroyImmediate(all);
                Save("shell", root, L("Body", null, new Vector3(-.007f, -.010f, -.012f), pinch, push, reach: .118f, gap: .022f));
            }
            return list.ToArray();
        }

        // ---------- 도구와 근접 무기 ----------
        private static readonly (string style, string[] words)[] Styles =
        {
            ("Injector", new[] { "inject", "syringe", "stim" }), ("Shield", new[] { "shield" }), ("Spear", new[] { "spear", "lance", "pike", "halberd", "glaive" }), ("Pick", new[] { "pick", "shovel" }), ("Hammer", new[] { "hammer", "maul", "sledge" }), ("Axe", new[] { "axe" }), ("Blade", new[] { "blade", "knife", "machete", "sword", "cleaver", "dagger", "saber" }), ("Baton", new[] { "baton", "club", "mace", "wrench" }),
            ("Flashlight", new[] { "flash", "lantern", "lamp", "flare" }), ("Welder", new[] { "weld" }), ("Scanner", new[] { "scan", "hack", "binoc", "sampler", "detector" }), ("Drill", new[] { "miner", "drill", "breaker", "chain", "jack" }), ("Cutter", new[] { "cutter", "medbeam", "repair", "builder", "exting", "grapple" }),
        };
        public static string StyleOf(string name) { string n = name.ToLowerInvariant(); foreach (var (style, words) in Styles) if (words.Any(n.Contains)) return style; return "Tool"; }

        /// <summary>도구나 근접 무기의 손 자리를 굽는다. root = 앞 +Z, 위 +Y, 원점이 손잡이 윗면 가운데인 뿌리(장면에 있는 것). 이름으로 갈래를 고르고, P_HandL(또는 Point_HandL)이 있으면 왼손 자리도 만든다.</summary>
        public static Handholds Item(GameObject root, string name)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab); if (asset == null) throw new InvalidOperationException("팔 프리팹이 없다. 먼저 WeaponAssembler.Build를 돌린다"); var rig = Object.Instantiate(asset).GetComponent<ArmsRig>();
            try { return Item(rig, root, name); } finally { Object.DestroyImmediate(rig.gameObject); }
        }

        private static Handholds Item(ArmsRig rig, GameObject root, string name)
        {
            Vector3 oldAt = root.transform.position; Quaternion oldTurn = root.transform.rotation; Transform parent = root.transform.parent; root.transform.SetParent(null, false); root.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            Handholds h = root.TryGetComponent(out Handholds had) ? had : root.AddComponent<Handholds>(); string style = StyleOf(name); h.style = style; List<GameObject> solid = Solid(root); string note = "";
            try
            {
                var all = root.GetComponentsInChildren<Transform>(true); Transform Find(params string[] n) => all.FirstOrDefault(t => n.Contains(t.name)); var holds = new List<Handholds.Hold>(); Bounds b = WeaponAssembler.BoundsOf(root.transform, null); bool pole = Find("Trigger", "Part_Trigger") == null, tall = (style == "Spear" || style == "Hammer") && b.size.y > b.size.z * 2f; Vector3 Lay(Vector3 v) => tall ? new Vector3(v.x, v.z, -v.y) : v; /* 창과 망치는 선 모델을 앞으로 눕혀 드니 쥐는 방향도 함께 돌린다 */
                if (pole) // 손잡이가 막대: 오른손이 옆에서 감싼다. 손잡이가 앞뒤로 누웠는지 위아래로 섰는지는 원점 둘레의 모양으로 안다
                {
                    bool lying = style == "Spear" || b.size.z > b.size.y * 2.2f; Handholds.Hold g = Make(rig, lying ? R("Grip", null, Lay(new Vector3(0, -.02f, 0)), Lay(Up * .8f + Left * .6f), Lay(new Vector3(-.85f, .1f, .35f))) : R("Grip", null, new Vector3(0, -.055f, 0), Left, Fwd), out int touch); holds.Add(g); note += $" Grip({touch}/5)";
                }
                else holds.Add(Handle(rig, root, name));
                Transform point = Find("P_HandL", "Point_HandL");
                if (point != null)
                {
                    bool two = style == "Drill" || style == "Cutter" || style == "Scanner" || style == "Welder" || style == "Spear" || style == "Hammer" || style == "Tool"; string hold = two ? "Fore" : "Upper"; Vector3 p = point.position; Handholds.Hold best = null; int most = -1; string how = ""; // 여러 방향에서 쥐어 보고 가장 많이 닿는 것
                    foreach (var (label, toward, fingers) in new[] { ("아래", DiagN, DiagF), ("옆", Right, Fwd), ("옆 가로대", Right, new Vector3(0, .8f, .6f)), ("뒤", new Vector3(.25f, -.45f, .86f), new Vector3(.35f, .80f, .45f)), ("위", Down, new Vector3(1f, 0, .25f)) })
                    {
                        if (!two && label != "옆" || style == "Shield") continue; Handholds.Hold made = Make(rig, L(hold, null, p, Lay(toward), Lay(fingers)), out int touch); float far = Vector3.Distance(made.wrist, p); if (far > .16f) touch -= 2; if (label == "위") touch--; /* 위에서 쥐면 팔꿈치가 들려 소매 끝이 보인다 */ if (touch > most) { most = touch; best = made; how = label; }
                    }
                    if (best != null) { holds.Add(best); if (style == "Hammer") holds.Add(new Handholds.Hold { name = "Upper", part = best.part, left = true, wrist = best.wrist, hand = best.hand, toward = best.toward, fingers = best.fingers }); note += $" {hold}({most}/5 {how})"; }
                }
                if (name.ToLowerInvariant().Contains("tool_miner")) // 위 손잡이(가운데 (0, .2085, .162), 앞뒤로 누운 봉)를 왼손이 위에서 감싸 쥔다
                {
                    Handholds.Hold best = null; int most = -1; string how = "";
                    foreach (var (lean, roll) in new[] { (.4f, .5f), (.25f, .3f), (.25f, .5f), (0f, .3f), (-.25f, 0f) }) foreach (float reach in new[] { .066f, .076f, .086f }) /* 왼쪽 뒤에서 뻗은 팔이 먼저다: 옆에서 가로지르면 날을 가린다 */ { Handholds.Hold made = Make(rig, L("Fore", null, new Vector3(0, .229f, .162f), Down + Right * roll, new Vector3(1f, roll, lean), Way.Wrap, null, reach), out int touch); if (touch > most) { most = touch; best = made; how = $"기울기 {lean}, 굴림 {roll}, 거리 {reach}"; } }
                    holds.RemoveAll(q => q.left); holds.Add(best); note += $" 위 손잡이({most}/5 {how})";
                }
                h.holds = holds.ToArray(); float low = Mathf.Min(-.17f, -b.max.y - .045f);
                (h.restAt, h.restTurn) = style switch { "Axe" => (new Vector3(.19f, -.25f, .42f), new Vector3(10, -8, 10)), "Pick" => (new Vector3(.19f, -.25f, .42f), new Vector3(10, -8, 10)), "Hammer" => (new Vector3(.24f, -.44f, .36f), new Vector3(44, -22, 22)), "Blade" => (new Vector3(.19f, -.20f, .40f), new Vector3(28, -14, 14)), "Baton" => (new Vector3(.19f, -.20f, .40f), new Vector3(24, -12, 12)), "Spear" => (new Vector3(.22f, -.30f, .24f), new Vector3(76, -12, 0)), "Shield" => (new Vector3(-.02f, -.30f, .45f), Vector3.zero), "Flashlight" => (new Vector3(.17f, -.13f, .40f), new Vector3(0, -3, 0)), "Injector" => (new Vector3(.15f, -.19f, .40f), new Vector3(-6, -14, 4)), _ => (new Vector3(.14f, Mathf.Max(low, -.30f), .38f), Vector3.zero) };
                string low1 = name.ToLowerInvariant(); if (low1.Contains("miner")) { h.restAt = new Vector3(.30f, -.48f, .34f); h.restTurn = new Vector3(-22f, -48f, 4f); } // 낮게 들고 앞을 들어, 위 손잡이를 쥔 왼팔이 굴착 날을 가리지 않게
                else if (low1.Contains("melee_chain")) { h.restAt = new Vector3(.22f, -.42f, .44f); h.restTurn = new Vector3(-30f, -20f, 8f); }
                else if (low1.Contains("tool_flashlight")) { h.restAt = new Vector3(.15f, -.11f, .38f); h.restTurn = new Vector3(2f, -20f, -8f); } // ㄱ자 머리의 옆모습이 보이게
            }
            finally { Clear(solid); root.transform.SetParent(parent, false); root.transform.SetPositionAndRotation(oldAt, oldTurn); }
            Debug.Log($"[Hands] 도구 {name} → {style}:{note}"); return h;
        }
    }
}
