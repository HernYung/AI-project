using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 무기·수류탄·팔 모델(tools/world/gear_to_unity.py가 넣은 것)로 재질, 프리팹, 데이터 에셋을 만든다.
    /// 축 변환을 가정하지 않는다: 총은 기준점(P_Breech → P_Muzzle = 앞, P_Sight 쪽 = 위)으로, 수류탄은 안전핀 자리로, 팔은 어깨와 손으로 방향을 잰다.
    /// 수치 에셋(gear/data)은 없을 때만 기본값으로 만든다. 기본값으로 되돌리려면 그 에셋을 지우고 다시 돌린다.
    /// 명령줄: -executeMethod RPG.EditorTools.WeaponAssembler.BuildFromCommandLine
    /// </summary>
    public static class WeaponAssembler
    {
        public const string Gear = "Assets/World/Props/gear", Arms = Gear + "/arms", DataDir = Gear + "/data", FxDir = Gear + "/fx";
        public const string ArmsPrefab = Gear + "/hands/arms_fp/arms_fp.prefab", WorldPrefab = FxDir + "/WeaponWorld.prefab";

        // ship_kit.py·gear_kit.py의 EMIT과 같은 표: sRGB 색과 세기
        private static readonly Dictionary<string, (Color color, float power)> Emit = new Dictionary<string, (Color, float)>
        {
            ["EmitCoil"] = (new Color32(150, 214, 255, 255), 9f), ["EmitWhite"] = (new Color32(255, 238, 214, 255), 6f), ["EmitAmber"] = (new Color32(255, 150, 40, 255), 6f), ["EmitDot"] = (new Color32(255, 36, 8, 255), 1.1f),
            ["EmitGreen"] = (new Color32(90, 255, 130, 255), 4f), ["EmitRed"] = (new Color32(255, 40, 24, 255), 6f), ["EmitCyan"] = (new Color32(110, 220, 255, 255), 5f), ["EmitCrystal"] = (new Color32(132, 200, 244, 255), 1.5f), ["EmitTeal"] = (new Color32(110, 235, 215, 255), 4f), ["EmitViolet"] = (new Color32(170, 110, 255, 255), 4f), // 뒤의 둘은 군체(CreatureAssembler와 같은 값)
        };
        /// <summary>노리쇠가 뒤로 가는 거리(m). 모델마다 배출구 길이에 맞춰 정해 둔 값.</summary>
        private static readonly Dictionary<string, float> BoltTravel = new Dictionary<string, float> { ["pistol_gauss"] = .016f, ["smg_gauss"] = .030f, ["shotgun_breach"] = .042f, ["rifle_gauss"] = .05f, ["carbine_scout"] = .05f, ["lmg_support"] = .05f, ["sniper_marksman"] = .072f, ["sniper_rail"] = .09f, ["sniper_silent"] = .065f };
        private static readonly Dictionary<string, Material> mats = new Dictionary<string, Material>();

        // ---------- 기본 수치 ----------
        private static readonly (string id, string name, Action<WeaponData> set)[] Weapons =
        {
            ("pistol_gauss", "가우스 제식 권총", d => { Base(d, 1, FireMode.Semi, AmmoType.Light, 28, 400, 14, 1.5f); Shape(d, 520, 90, 1.6f, .25f, 1.1f, .35f, .035f, 1.25f); d.hip = new Vector3(.09f, -.13f, .48f); }),
            ("smg_gauss", "가우스 기관단총", d => { Base(d, 1, FireMode.Auto, AmmoType.Light, 15, 900, 36, 1.9f); Shape(d, 480, 80, 2.4f, .7f, .38f, .28f, .014f, 1.25f); }),
            ("shotgun_breach", "돌입 산탄총", d => { Base(d, 2, FireMode.Semi, AmmoType.Shell, 13, 75, 7, 3.6f); Shape(d, 380, 45, .6f, .3f, 3.6f, .8f, .07f, 1.2f); d.pellets = 10; d.pelletSpread = 5f; }),
            ("rifle_gauss", "가우스 제식 소총", d => { Base(d, 3, FireMode.Auto, AmmoType.Rifle, 26, 620, 32, 2.3f); Shape(d, 850, 260, 2f, .22f, .55f, .3f, .02f, 1.5f); d.hip = new Vector3(.12f, -.15f, .46f); }),
            ("carbine_scout", "정찰 소총", d => { Base(d, 3, FireMode.Burst, AmmoType.Rifle, 24, 950, 27, 2f); Shape(d, 780, 200, 1.7f, .18f, .5f, .2f, .017f, 1.9f); }),
            ("lmg_support", "지원 기관총", d => { Base(d, 3, FireMode.Auto, AmmoType.Rifle, 27, 720, 100, 4.6f); Shape(d, 850, 280, 3.2f, .5f, .6f, .5f, .02f, 1.3f); d.spreadMax = 4f; d.aimTime = .32f; }),
            ("sniper_marksman", "지정사수 소총", d => { Base(d, 4, FireMode.Semi, AmmoType.Heavy, 70, 200, 10, 2.6f); Shape(d, 950, 500, 3f, .04f, 1.9f, .4f, .04f, 4f); Scope(d, .28f); d.pierce = 1; }),
            ("sniper_rail", "레일 저격총", d => { Base(d, 4, FireMode.Charge, AmmoType.Heavy, 190, 45, 4, 3.4f); Shape(d, 2600, 900, 4f, .01f, 4.8f, .8f, .08f, 8f); Scope(d, .38f); d.pierce = 5; d.chargeTime = .7f; d.loudness = 2f; }),
            ("sniper_silent", "소음 저격총", d => { Base(d, 4, FireMode.Semi, AmmoType.Heavy, 85, 90, 6, 2.6f); Shape(d, 320, 260, 2.6f, .03f, 1.3f, .25f, .03f, 5f); Scope(d, .28f); d.loudness = .15f; }),
            ("launcher_grenade", "유탄 발사기", d => { Base(d, 5, FireMode.Semi, AmmoType.Grenade40, 0, 95, 6, 4.2f); Shape(d, 60, 250, 1.4f, .5f, 3f, .6f, .06f, 1.2f); d.shot = ShotKind.Launch; d.damageType = DamageType.Blast; }),
            ("launcher_rocket", "로켓 발사기", d => { Base(d, 5, FireMode.Semi, AmmoType.Rocket, 0, 40, 1, 3.4f); Shape(d, 90, 400, 1.6f, .2f, 4f, .8f, .08f, 1.8f); d.shot = ShotKind.Launch; d.damageType = DamageType.Blast; d.aimTime = .35f; d.hip = new Vector3(.17f, -.13f, .22f); }),
            ("flamethrower", "화염 방사기", d => { Base(d, 6, FireMode.Spray, AmmoType.Fuel, 7, 600, 100, 3.4f); Shape(d, 20, 11, 1f, 1f, .06f, .1f, .003f, 1.1f); d.shot = ShotKind.Flame; d.damageType = DamageType.Fire; d.status = StatusKind.Burning; d.statusSeconds = 4f; d.statusPerSecond = 12f; d.loudness = .6f; d.spreadPerShot = 0f; }),
            ("cannon_arc", "전기 마비포", d => { Base(d, 6, FireMode.Charge, AmmoType.Cell, 55, 70, 8, 2.8f); Shape(d, 1000, 32, 1.2f, .6f, 2.2f, .6f, .05f, 1.2f); d.shot = ShotKind.Arc; d.damageType = DamageType.Shock; d.status = StatusKind.Stunned; d.statusSeconds = 2.5f; d.chargeTime = .55f; }),
        };

        private static void Base(WeaponData d, int slot, FireMode mode, AmmoType ammo, float damage, float rpm, int magazine, float reload) { d.slot = slot; d.mode = mode; d.ammo = ammo; d.damage = damage; d.rpm = rpm; d.magazine = magazine; d.reloadTime = reload; }
        private static void Shape(WeaponData d, float speed, float range, float hip, float aim, float up, float side, float back, float zoom) { d.speed = speed; d.range = range; d.spreadHip = hip; d.spreadAim = aim; d.recoilUp = up; d.recoilSide = side; d.kickBack = back; d.zoom = zoom; }
        private static void Scope(WeaponData d, float time) { d.scope = true; d.aimTime = time; }

        /// <summary>수류탄 8종. keys = 모델 이름(Gren_*)에 들어 있을 만한 낱말.</summary>
        private static readonly (string id, string name, string[] keys, Action<GrenadeData> set)[] Grenades =
        {
            ("frag", "파편 수류탄", new[] { "frag", "shrap" }, d => { d.payload = Payload.Frag; d.fuseSeconds = 3f; d.radius = 8f; d.damage = 130; d.damageType = DamageType.Pierce; }),
            ("sticky", "부착 수류탄", new[] { "stick", "limpet", "attach", "adhes" }, d => { d.payload = Payload.Blast; d.fuse = Fuse.Stick; d.fuseSeconds = 2f; d.radius = 4f; d.damage = 220; d.speed = 17f; }),
            ("mine", "지뢰", new[] { "mine", "prox" }, d => { d.payload = Payload.Blast; d.fuse = Fuse.Mine; d.fuseSeconds = 1.2f; d.radius = 5f; d.damage = 210; d.speed = 7f; d.carry = 3; }),
            ("fire", "화염 수류탄", new[] { "fire", "incend", "flame", "therm", "burn" }, d => { d.payload = Payload.Fire; d.fuse = Fuse.Impact; d.radius = 3f; d.damage = 20; d.damageType = DamageType.Fire; Status(d, StatusKind.Burning, 4f, 12f); Zone(d, 3.2f, 9f, 24f); }),
            ("gas", "가스 수류탄", new[] { "gas", "toxic", "poison", "chem" }, d => { d.payload = Payload.Gas; d.fuseSeconds = 2f; d.radius = 4f; d.damage = 0; Status(d, StatusKind.Poisoned, 5f, 8f); Zone(d, 4.5f, 14f, 10f); }),
            ("smoke", "연막 수류탄", new[] { "smoke", "screen" }, d => { d.payload = Payload.Smoke; d.fuseSeconds = 1.6f; d.radius = 5f; d.damage = 0; Zone(d, 5.5f, 18f, 0f); }),
            ("shock", "전기 수류탄", new[] { "shock", "emp", "elec", "volt", "arc", "stun" }, d => { d.payload = Payload.Shock; d.fuseSeconds = 2f; d.radius = 6f; d.damage = 45; d.damageType = DamageType.Shock; Status(d, StatusKind.Stunned, 4f, 0f); }),
            ("blast", "폭발 수류탄", new[] { "blast", "explos", "conc", "he" }, d => { d.payload = Payload.Blast; d.fuseSeconds = 2.6f; d.radius = 5f; d.damage = 190; }),
        };
        private static void Status(GrenadeData d, StatusKind kind, float seconds, float perSecond) { d.status = kind; d.statusSeconds = seconds; d.statusPerSecond = perSecond; }
        private static void Zone(GrenadeData d, float radius, float seconds, float perSecond) { d.zoneRadius = radius; d.zoneSeconds = seconds; d.zonePerSecond = perSecond; }

        // ---------- 시작 ----------
        [MenuItem("RPG/무기 조립")]
        public static void Build()
        {
            var made = new List<string>(); var missing = new List<string>(); var failed = new List<string>();
            mats.Clear(); Directory.CreateDirectory(DataDir); Directory.CreateDirectory(FxDir); AssetDatabase.Refresh(); BuildWorld();
            foreach (var w in Weapons) Try(w.id, $"{Arms}/{w.id}/{w.id}.fbx", () => BuildWeapon(w.id, w.name, w.set));
            Try("grenades", $"{Arms}/grenades/grenades.fbx", () => BuildGrenades(missing, failed));
            Try("arms_fp", $"{Gear}/hands/arms_fp/arms_fp.fbx", BuildArms);
            AssetDatabase.SaveAssets(); HandGripBaker.Bake(); // 만든 총마다 손이 닿는 자리를 다시 굽는다
            Debug.Log($"[Weapon] 만든 것 {made.Count}: {string.Join(", ", made)}\n[Weapon] 모델이 없어 건너뜀 {missing.Count}: {string.Join(", ", missing)}\n[Weapon] 실패 {failed.Count}: {string.Join(", ", failed)}");

            void Try(string id, string fbx, Action act)
            {
                if (!File.Exists(fbx)) { missing.Add(id); return; }
                try { act(); made.Add(id); } catch (Exception e) { failed.Add(id); Debug.LogError($"[Weapon] {id} 실패: {e.Message}\n{e.StackTrace}"); }
            }
        }

        public static void BuildFromCommandLine()
        {
            try { Build(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        /// <summary>만들어진 무기 데이터(표의 순서).</summary>
        public static WeaponData[] AllWeapons() => Weapons.Select(w => AssetDatabase.LoadAssetAtPath<WeaponData>($"{DataDir}/W_{w.id}.asset")).Where(d => d != null && d.prefab != null).ToArray();
        public static GrenadeData[] AllGrenades() => Grenades.Select(g => AssetDatabase.LoadAssetAtPath<GrenadeData>($"{DataDir}/G_{g.id}.asset")).Where(d => d != null && d.prefab != null).ToArray();

        // ---------- 총 ----------
        /// <summary>총몸에 합쳐진 제식 조준기의 자리(뿌리 기준). 다른 조준기를 달면 숨길 수 있게 따로 떼어 낸다.</summary>
        private static readonly Dictionary<string, Bounds[]> OwnSights = new Dictionary<string, Bounds[]> { ["shotgun_breach"] = new[] { new Bounds(new Vector3(0, 0.1072f, -0.0020f), new Vector3(0.0320f, 0.0325f, 0.0220f)), new Bounds(new Vector3(0, 0.1010f, 0.3880f), new Vector3(0.0200f, 0.0280f, 0.0260f)) }, ["smg_gauss"] = new[] { new Bounds(new Vector3(0, 0.0872f, -0.0320f), new Vector3(0.0250f, 0.0245f, 0.0180f)), new Bounds(new Vector3(0, 0.0817f, 0.2420f), new Vector3(0.0176f, 0.0245f, 0.0280f)) }, ["carbine_scout"] = new[] { new Bounds(new Vector3(0, 0.1725f, -0.0872f), new Vector3(0.0370f, 0.0306f, 0.0284f)), new Bounds(new Vector3(0, 0.1694f, 0.0657f), new Vector3(0.0056f, 0.0228f, 0.0096f)) }, ["lmg_support"] = new[] { new Bounds(new Vector3(0, 0.2215f, 0.0150f), new Vector3(0.0400f, 0.0410f, 0.0200f)), new Bounds(new Vector3(0, 0.2147f, 0.1040f), new Vector3(0.0320f, 0.0475f, 0.0140f)) } };

        /// <summary>상자 안에 통째로 들어가는 조각(이어진 면 덩어리)만 OwnSight로 옮긴다. 원본 모델은 그대로 두고 나눈 메시를 따로 저장한다.</summary>
        private static void SplitSight(GameObject root, Transform frame, Bounds[] own, string path)
        {
            var f = frame.GetComponent<MeshFilter>(); Mesh src = f.sharedMesh; Vector3[] at = src.vertices.Select(v => root.transform.InverseTransformPoint(frame.TransformPoint(v))).ToArray(); var same = new Dictionary<Vector3Int, int>(); int[] up = new int[at.Length];
            for (int i = 0; i < at.Length; i++) { var k = Vector3Int.RoundToInt(at[i] * 200000f); if (!same.TryGetValue(k, out int j)) same[k] = j = i; up[i] = j; } int Top(int i) { while (up[i] != i) i = up[i] = up[up[i]]; return i; }
            var tris = Enumerable.Range(0, src.subMeshCount).Select(s => src.GetIndices(s, 0, true)).ToArray(); foreach (int[] t in tris) for (int i = 0; i < t.Length; i += 3) { int a = Top(t[i]); up[Top(t[i + 1])] = a; up[Top(t[i + 2])] = a; }
            var size = new Dictionary<int, Bounds>(); for (int i = 0; i < at.Length; i++) { int k = Top(i); if (size.TryGetValue(k, out Bounds b)) { b.Encapsulate(at[i]); size[k] = b; } else size[k] = new Bounds(at[i], Vector3.zero); } bool Mine(int i) { Bounds b = size[Top(i)]; return own.Any(o => o.Contains(b.min) && o.Contains(b.max)); }
            Mesh Cut(bool sight, string file) { Mesh m = Object.Instantiate(src); m.name = src.name + (sight ? "_OwnSight" : "_Body"); m.lodCount = 1; for (int s = 0; s < tris.Length; s++) { int[] t = tris[s]; var keep = new List<int>(); for (int i = 0; i < t.Length; i += 3) if (Mine(t[i]) == sight) { keep.Add(t[i]); keep.Add(t[i + 1]); keep.Add(t[i + 2]); } m.SetTriangles(keep, s); } m.Optimize(); m.RecalculateBounds(); string p = $"{path}_{file}.asset"; var had = AssetDatabase.LoadAssetAtPath<Mesh>(p); if (had == null) { AssetDatabase.CreateAsset(m, p); return m; } EditorUtility.CopySerialized(m, had); Object.DestroyImmediate(m); EditorUtility.SetDirty(had); return had; }
            Mesh sightMesh = Cut(true, "ownsight"); if (sightMesh.triangles.Length == 0) { Debug.LogError($"[Weapon] {root.name}: 떼어 낼 조준기를 찾지 못했다"); return; } var o = new GameObject("OwnSight"); o.transform.SetParent(frame, false); o.AddComponent<MeshFilter>().sharedMesh = sightMesh; var r = o.AddComponent<MeshRenderer>(); r.sharedMaterials = frame.GetComponent<MeshRenderer>().sharedMaterials; r.shadowCastingMode = frame.GetComponent<MeshRenderer>().shadowCastingMode; f.sharedMesh = Cut(false, "body");
            Debug.Log($"[Weapon] {root.name}: 제식 조준기 {sightMesh.triangles.Length / 3}면을 떼었다, 자리 {string.Join(" / ", size.Where(k => own.Any(q => q.Contains(k.Value.min) && q.Contains(k.Value.max))).Select(k => k.Value.center.ToString("F3")))}");
        }

        private static void BuildWeapon(string id, string title, Action<WeaponData> defaults)
        {
            string dir = $"{Arms}/{id}"; GameObject inst = Spawn($"{dir}/{id}.fbx"); var root = new GameObject(id);
            try
            {
                var by = Names(inst);
                Transform Opt(string n) => by.TryGetValue(n, out var t) ? t : null;
                Transform Need(string n) => Opt(n) ?? throw new InvalidOperationException($"{n}이(가) 없다. 있는 이름: {string.Join(", ", by.Keys.OrderBy(k => k))}");
                Need("Frame"); Need("P_HandL"); if (Opt("Magazine") != null) Need("P_MagOut");
                Vector3 muzzle = Need("P_Muzzle").position, breech = Need("P_Breech").position, sight = Need("P_Sight").position; // 월드 원점 = 손잡이 윗면 가운데
                if (Vector3.Distance(muzzle, breech) < .03f) throw new InvalidOperationException("P_Muzzle과 P_Breech가 거의 같은 자리다");
                Vector3 line = (muzzle - breech).normalized, forward = NearestAxis(line, Vector3.zero); if (Vector3.Dot(line, forward) < .99f) forward = line; // 8도 넘게 기울었으면 그대로 쓴다
                Vector3 high = Vector3.ProjectOnPlane(sight - breech, forward) + Vector3.ProjectOnPlane(breech, forward); // 손잡이 → 총열 → 조준선이 위로 쌓인다
                if (high.magnitude < .008f) throw new InvalidOperationException("P_Sight와 손잡이가 총열 축에 붙어 있어 위쪽을 알 수 없다");
                Vector3 up = NearestAxis(high.normalized, forward); Quaternion turn = Quaternion.Inverse(Quaternion.LookRotation(forward, up)); Seat(inst.transform, root.transform, turn, Vector3.zero);

                Bounds all = BoundsOf(root.transform, root.transform); if (all.size.z < .1f || all.size.z > 2.5f) throw new InvalidOperationException($"길이가 {all.size.z:F3}m다. 가져온 크기를 확인한다");
                Paint(inst, dir, id); var m = root.AddComponent<WeaponModel>(); var gun = root.AddComponent<Gun>(); gun.model = m;
                Transform Point(string n) { Transform from = Opt("P_" + n); if (from == null) return null; var p = new GameObject("Point_" + n).transform; p.SetParent(root.transform, false); p.position = from.position; return p; }
                m.muzzle = Point("Muzzle"); m.breech = Point("Breech"); m.sight = Point("Sight"); m.handL = Point("HandL"); m.eject = Point("Eject"); m.pilot = Point("Pilot"); m.exhaust = Point("Exhaust");
                if (m.sight.localPosition.z > m.muzzle.localPosition.z) Debug.LogWarning($"[Weapon] {id}: P_Sight가 총구보다 앞에 있다");
                m.sightBore = Opt("OwnSightBore"); m.sightFront = Opt("SightFront"); m.trigger = Opt("Trigger"); m.magazine = Opt("Magazine"); m.bolt = Opt("Bolt"); m.pump = Opt("Pump"); m.cylinder = Opt("Cylinder");
                if (m.bolt != null) m.boltTravel = BoltTravel.TryGetValue(id, out float back) ? back : Mathf.Clamp(BoundsOf(m.bolt, root.transform).size.z * .45f, .015f, .06f);
                if (m.pump != null) m.pumpTravel = Mathf.Clamp(BoundsOf(m.pump, root.transform).size.z * .4f, .04f, .1f);
                if (m.magazine != null) // P_MagOut은 탄창 원점이 옮겨 갈 자리다
                {
                    m.magOut = root.transform.InverseTransformVector(by["P_MagOut"].position - m.magazine.position); if (m.magOut.magnitude < .02f) throw new InvalidOperationException("P_MagOut이 탄창 원점과 같은 자리라 빠지는 방향을 알 수 없다");
                    m.magCenter = BoundsOf(m.magazine, root.transform).center; m.magazineIsRound = id == "launcher_rocket";
                }
                m.pipOn = Shared("EmitCoil"); m.pipOff = Shared("PipOff");
                m.pips = by.Where(p => p.Key.StartsWith("Pip_")).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value.GetComponent<Renderer>()).Where(r => r != null).ToArray(); foreach (Renderer r in m.pips) r.sharedMaterial = m.pipOn;
                var coils = new List<Renderer>(); var slots = new List<int>();
                foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true).Except(m.pips)) for (int i = 0; i < r.sharedMaterials.Length; i++) if (r.sharedMaterials[i] == m.pipOn) { coils.Add(r); slots.Add(i); }
                m.coils = coils.ToArray(); m.coilSlots = slots.ToArray();
                Transform screen = Point("Screen"); if (screen != null) { screen.localRotation = Quaternion.Euler(id == "rifle_gauss" ? 58f : 0f, 0f, 0f); /* 소총 화면은 위로 누웠다 */ screen.localPosition += screen.localRotation * Vector3.back * (id == "rifle_gauss" ? .0006f : .0015f); if (m.bolt != null && Opt("P_Screen").IsChildOf(m.bolt)) screen.SetParent(m.bolt, true); /* 화면이 슬라이드에 붙은 권총은 함께 물러난다 */ m.display = screen.gameObject.AddComponent<SegmentDisplay>(); screen.GetComponent<MeshRenderer>().sharedMaterial = m.pipOn; }

                WeaponData data = LoadOrMake<WeaponData>($"{DataDir}/W_{id}.asset", d => { d.id = id; d.displayName = title; defaults(d); d.singleLoad = m.magazine == null && (id == "shotgun_breach" || id == "launcher_grenade"); });
                m.chambers = data.magazine; gun.data = data; if (data.shot == ShotKind.Launch) { GrenadeData round = Round(id == "launcher_rocket", turn); if (data.projectile == null) data.projectile = round; }
                if (OwnSights.TryGetValue(id, out Bounds[] own)) SplitSight(root, Need("Frame"), own, $"{dir}/{id}");
                data.prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/{id}.prefab"); EditorUtility.SetDirty(data);
                Debug.Log($"[Weapon] {id}: 길이 {all.size.z:F2}m, 높이 {all.size.y:F2}m, 총구 {m.muzzle.localPosition:F3}, 조준 {m.sight.localPosition:F3}, 움직이는 부품 {string.Join("·", new[] { "Trigger", "Magazine", "Bolt", "Pump", "Cylinder" }.Where(by.ContainsKey))}, 막대등 {m.pips.Length}, 숫자창 {(m.display != null ? "있음" : "없음")}, 코일 {m.coils.Length}");
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        /// <summary>v에 가장 가까운 월드 축. not과 나란한 축은 뺀다.</summary>
        private static Vector3 NearestAxis(Vector3 v, Vector3 not)
        {
            Vector3 best = v; float dot = -2f;
            foreach (Vector3 a in new[] { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back }) if (Mathf.Abs(Vector3.Dot(a, not)) < .5f && Vector3.Dot(a, v) > dot) { dot = Vector3.Dot(a, v); best = a; }
            return best;
        }

        /// <summary>모형을 뿌리(월드 원점에 있다) 밑에 돌려 앉힌다. origin(지금 월드 자리)이 뿌리의 원점이 된다.</summary>
        private static void Seat(Transform model, Transform root, Quaternion turn, Vector3 origin) { model.SetPositionAndRotation(turn * (model.position - origin), turn * model.rotation); model.SetParent(root, true); }

        // ---------- 수류탄 ----------
        private static void BuildGrenades(List<string> missing, List<string> failed)
        {
            string dir = $"{Arms}/grenades"; GameObject inst = Spawn($"{dir}/grenades.fbx"); var left = Grenades.ToList();
            try
            {
                Paint(inst, dir, "grenades"); var bodies = inst.GetComponentsInChildren<Transform>(true).Where(t => t.name.StartsWith("Gren_")).ToList(); if (bodies.Count == 0) throw new InvalidOperationException("Gren_로 시작하는 물체가 없다");
                Transform pinned = bodies.FirstOrDefault(t => t.name == "Gren_Frag" || t.name == "Gren_HE" || t.name == "Gren_Gas"), pin = pinned == null ? null : pinned.Cast<Transform>().FirstOrDefault(c => c.name.StartsWith("Pin_")); // 안전핀이 꼭대기에 있는 종류로 위쪽을 잰다
                Vector3 up = Vector3.up; if (pin != null) up = NearestAxis((pin.position - pinned.position).normalized, Vector3.zero); else Debug.LogWarning("[Weapon] 안전핀(Pin_)을 찾지 못해 수류탄 위쪽을 +Y로 둔다");
                foreach (Transform body in bodies)
                {
                    string key = body.name.Substring(5).ToLowerInvariant(); int at = left.FindIndex(g => g.keys.Any(k => k.Length > 2 ? key.Contains(k) : key == k));
                    if (at < 0) { failed.Add(body.name); Debug.LogError($"[Weapon] 어떤 수류탄인지 모르는 모델: {body.name}. WeaponAssembler.Grenades의 keys에 낱말을 더한다"); continue; }
                    var kind = left[at]; left.RemoveAt(at);
                    try { BuildGrenade(body, Quaternion.FromToRotation(up, Vector3.up), kind.id, kind.name, kind.set, dir); } catch (Exception e) { failed.Add(body.name); Debug.LogError($"[Weapon] {body.name} 실패: {e.Message}"); }
                }
            }
            finally { Object.DestroyImmediate(inst); }
            missing.AddRange(left.Select(g => "grenades/" + g.id));
        }

        private static void BuildGrenade(Transform body, Quaternion turn, string id, string title, Action<GrenadeData> defaults, string dir)
        {
            var root = new GameObject("Grenade_" + id);
            try
            {
                Transform t = Object.Instantiate(body.gameObject, root.transform).transform; t.name = body.name; t.SetPositionAndRotation(body.position, body.rotation); t.localScale = body.lossyScale;
                Seat(t, root.transform, turn, BoundsOf(t, null).center); Bounds b = BoundsOf(root.transform, root.transform); // 원점 = 몸통 가운데(구르기 좋다)
                if (b.size.magnitude < .04f || b.size.magnitude > .8f) throw new InvalidOperationException($"크기가 {b.size}m다. 가져온 크기를 확인한다");
                GrenadeData data = LoadOrMake<GrenadeData>($"{DataDir}/G_{id}.asset", d => { d.id = id; d.displayName = title; defaults(d); }); data.halfHeight = b.extents.y;
                if (b.size.y > Mathf.Max(b.size.x, b.size.z) * .8f) { var c = root.AddComponent<CapsuleCollider>(); c.center = b.center; c.height = b.size.y; c.radius = Mathf.Min(b.size.x, b.size.z) / 2f; } else { var c = root.AddComponent<BoxCollider>(); c.center = b.center; c.size = b.size; }
                var rb = root.AddComponent<Rigidbody>(); rb.mass = .45f; rb.angularDamping = 1.5f; rb.linearDamping = .05f; rb.interpolation = RigidbodyInterpolation.Interpolate; Transform pin = t.Cast<Transform>().FirstOrDefault(c => c.name.StartsWith("Pin_")); root.AddComponent<Grenade>().pin = pin != null ? pin.gameObject : null;
                data.prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/Grenade_{id}.prefab"); EditorUtility.SetDirty(data); Debug.Log($"[Weapon] {body.name} → {title}, 크기 {b.size:F3}m");
            }
            finally { Object.DestroyImmediate(root); }
        }

        /// <summary>발사기가 쏘는 탄(앞 +Z). 탄약 모델(ammo)이 있으면 그것을, 없으면 기본 도형을 쓴다. turn = 총을 앞으로 돌린 회전(탄 머리도 같은 축을 본다).</summary>
        private static GrenadeData Round(bool rocket, Quaternion turn)
        {
            string id = rocket ? "rocket" : "round_40"; var root = new GameObject(id); float r = rocket ? .035f : .02f, half = rocket ? .22f : .045f;
            void Piece(PrimitiveType type, Vector3 at, Vector3 size, string mat)
            {
                var g = GameObject.CreatePrimitive(type); Object.DestroyImmediate(g.GetComponent<Collider>()); g.transform.SetParent(root.transform, false); g.transform.localPosition = at; g.transform.localScale = size;
                if (type == PrimitiveType.Cylinder) g.transform.localRotation = Quaternion.Euler(90, 0, 0); g.GetComponent<MeshRenderer>().sharedMaterial = Shared(mat);
            }
            string fbx = new[] { "supply", "arms", "field" }.Select(c => $"{Gear}/{c}/ammo/ammo.fbx").FirstOrDefault(File.Exists); Transform model = null;
            if (fbx != null)
            {
                GameObject all = Spawn(fbx); Paint(all, Path.GetDirectoryName(fbx).Replace('\\', '/'), "ammo"); if (Names(all).TryGetValue(rocket ? "Ammo_Rocket" : "Ammo_GL_HE", out Transform from)) { model = Object.Instantiate(from.gameObject).transform; model.SetPositionAndRotation(from.position, from.rotation); model.localScale = from.lossyScale; }
                Object.DestroyImmediate(all);
            }
            if (model != null) { Seat(model, root.transform, turn, BoundsOf(model, null).center); Bounds b = BoundsOf(root.transform, root.transform); half = b.extents.z; r = Mathf.Min(b.extents.x, b.extents.y); }
            else
            {
            Piece(PrimitiveType.Cylinder, Vector3.zero, new Vector3(r * 2, half * .8f, r * 2), "RoundBody"); Piece(PrimitiveType.Sphere, Vector3.forward * half * .8f, new Vector3(r * 1.9f, r * 1.9f, half * .6f), "RoundBody"); Piece(PrimitiveType.Cylinder, Vector3.forward * half * .3f, new Vector3(r * 2.1f, half * .05f, r * 2.1f), "EmitAmber");
            if (rocket) for (int i = 0; i < 2; i++) Piece(PrimitiveType.Cube, Vector3.back * half * .65f, i == 0 ? new Vector3(r * 5, .004f, half * .35f) : new Vector3(.004f, r * 5, half * .35f), "RoundBody");
            }
            var c = root.AddComponent<CapsuleCollider>(); c.direction = 2; c.height = half * 2; c.radius = r; var rb = root.AddComponent<Rigidbody>(); rb.mass = rocket ? 3f : .3f; rb.interpolation = RigidbodyInterpolation.Interpolate; root.AddComponent<Grenade>();
            GrenadeData data = LoadOrMake<GrenadeData>($"{DataDir}/G_{id}.asset", d => { d.id = id; d.displayName = rocket ? "로켓" : "40mm 유탄"; d.fuse = Fuse.Impact; d.payload = Payload.Blast; d.radius = rocket ? 6.5f : 4.5f; d.damage = rocket ? 320 : 120; d.speed = rocket ? 35f : 60f; d.thrustSpeed = rocket ? 110f : 0f; });
            data.prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{FxDir}/{id}.prefab"); EditorUtility.SetDirty(data); Object.DestroyImmediate(root); return data;
        }

        // ---------- 팔 ----------
        private static void BuildArms()
        {
            string dir = $"{Gear}/hands/arms_fp"; GameObject inst = Spawn($"{dir}/arms_fp.fbx", true); var root = new GameObject("arms_fp");
            try
            {
                var by = Names(inst); string[] lost = new[] { "UpperArm", "LowerArm", "Hand", "Thumb1" }.SelectMany(b => new[] { b + "_L", b + "_R" }).Concat(new[] { "P_Weapon_R", "P_Support_L" }).Where(b => !by.ContainsKey(b)).ToArray(); if (lost.Length > 0) throw new InvalidOperationException($"뼈나 기준점이 없다: {string.Join(", ", lost)}");
                var clips = AssetDatabase.LoadAllAssetsAtPath($"{dir}/arms_fp.fbx").OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")).ToArray(); if (inst.TryGetComponent(out Animation player)) Object.DestroyImmediate(player);
                void Strike(string pose) { AnimationClip c = clips.FirstOrDefault(x => x.name.EndsWith(pose)); if (c == null) throw new InvalidOperationException($"자세 {pose}가 없다. 있는 것: {string.Join(", ", clips.Select(x => x.name))}"); c.SampleAnimation(inst, 0f); }
                Strike("GripRifleR"); Vector3 across = NearestAxis((by["UpperArm_R"].position - by["UpperArm_L"].position).normalized, Vector3.zero), ahead = NearestAxis((by["Hand_R"].position + by["Hand_L"].position - by["UpperArm_R"].position - by["UpperArm_L"].position).normalized, across);
                Quaternion axes = Quaternion.LookRotation(ahead, Vector3.Cross(ahead, across)), back = Quaternion.Inverse(axes); // 자세는 무기 축 = 눈 축으로 만들어져 있다
                Transform[] Fingers(string sd) => by[$"Hand{sd}"].GetComponentsInChildren<Transform>(true).Where(t => t != by[$"Hand{sd}"] && t.name.EndsWith(sd) && !t.name.StartsWith("P_")).ToArray();
                ArmsRig.Side Limb(string sd)
                {
                    var s = new ArmsRig.Side { upper = by["UpperArm" + sd], lower = by["LowerArm" + sd], hand = by["Hand" + sd], fingers = Fingers(sd) }; Vector3 a = s.upper.position, e = s.lower.position, h = s.hand.position, thumb = by["Thumb1" + sd].position - h; s.upperLength = Vector3.Distance(a, e); s.lowerLength = Vector3.Distance(e, h);
                    s.upperOffset = Quaternion.Inverse(Quaternion.LookRotation(e - a, Vector3.ProjectOnPlane(e - a, h - a))) * s.upper.rotation; s.lowerOffset = Quaternion.Inverse(Quaternion.LookRotation(h - e, thumb)) * s.lower.rotation; s.thumb = Quaternion.Inverse(s.hand.rotation) * thumb; return s;
                }
                ArmsRig.Grip Hold(string pose, string sd, string mark) { Strike(pose); Transform h = by["Hand" + sd]; return new ArmsRig.Grip { hand = back * h.rotation, wrist = back * (h.position - by[mark].position), fingers = Fingers(sd).Select(t => t.localRotation).ToArray() }; }
                var rig = root.AddComponent<ArmsRig>(); rig.right = Limb("_R"); rig.pistol = Hold("GripPistol", "_R", "P_Weapon_R"); rig.rifle = Hold("GripRifleR", "_R", "P_Weapon_R"); rig.support = Hold("GripRifleL", "_L", "P_Support_L"); rig.left = Limb("_L"); HandGripBaker.Shapes(rig, Strike);
                if (rig.right.upperLength + rig.right.lowerLength < .3f || rig.right.upperLength + rig.right.lowerLength > .9f) throw new InvalidOperationException($"팔 길이가 {rig.right.upperLength + rig.right.lowerLength:F2}m다. 가져온 크기를 확인한다");
                Paint(inst, dir, "arms_fp"); inst.transform.SetParent(root.transform, true); foreach (var s in inst.GetComponentsInChildren<SkinnedMeshRenderer>()) { s.updateWhenOffscreen = true; s.shadowCastingMode = ShadowCastingMode.Off; }
                PrefabUtility.SaveAsPrefabAsset(root, ArmsPrefab); Debug.Log($"[Weapon] 팔: 길이 {rig.right.upperLength + rig.right.lowerLength:F2}m, 손가락 뼈 {rig.right.fingers.Length}, 손목 자리 {rig.rifle.wrist:F3}");
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }

        // ---------- 가져오기와 재질 ----------
        internal static GameObject Spawn(string fbx, bool clips = false)
        {
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
            bool heavy = fbx.StartsWith(Gear + "/people/") || fbx.StartsWith(Gear + "/hive/") || fbx.StartsWith(Gear + "/parts/"); // 조각이 촘촘한 것은 멀어지면 면을 줄인다
            if (mi.materialImportMode != ModelImporterMaterialImportMode.ImportViaMaterialDescription || !mi.preserveHierarchy || mi.importAnimation != clips || heavy && !mi.generateMeshLods)
            {
                mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; mi.preserveHierarchy = true; mi.importAnimation = clips; mi.animationType = clips ? ModelImporterAnimationType.Legacy : ModelImporterAnimationType.None; mi.animationCompression = ModelImporterAnimationCompression.Off; mi.importCameras = mi.importLights = false; mi.isReadable = false; mi.generateMeshLods |= heavy;
                mi.importNormals = ModelImporterNormals.Import; mi.importTangents = ModelImporterTangents.Import; mi.SaveAndReimport(); // 재질은 이름만 읽어 Paint가 바꿔 끼운다. 노멀은 블렌더에서 구운 접선 그대로
            }
            var inst = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(fbx)); inst.name = "Model"; inst.transform.position = Vector3.zero; return inst;
        }

        private static Dictionary<string, Transform> Names(GameObject go) { var d = new Dictionary<string, Transform>(); foreach (Transform t in go.GetComponentsInChildren<Transform>(true)) d[t.name] = t; return d; }

        /// <summary>t 아래 모든 메시를 감싸는 상자(던지면 빠지는 안전핀은 뺀다). space가 null이면 월드.</summary>
        public static Bounds BoundsOf(Transform t, Transform space)
        {
            Bounds b = default; bool first = true;
            foreach (MeshFilter f in t.GetComponentsInChildren<MeshFilter>(true))
            {
                if (f.sharedMesh == null || f.name.StartsWith("Pin_")) continue; Bounds m = f.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 p = f.transform.TransformPoint(m.center + Vector3.Scale(m.extents, new Vector3((i & 1) * 2 - 1, (i & 2) - 1, (i & 4) / 2 - 1))); if (space != null) p = space.InverseTransformPoint(p);
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p);
                }
            }
            if (first) throw new InvalidOperationException($"{t.name}에 메시가 없다"); return b;
        }

        /// <summary>FBX의 재질 이름을 보고 진짜 재질로 바꾼다: Emit*, Glass, Screen은 함께 쓰고 Frost*는 이 물건의 서리 유리, 나머지는 구운 재질.</summary>
        internal static void Paint(GameObject inst, string dir, string set)
        {
            Material baked = Baked(dir, set);
            foreach (Renderer r in inst.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = r.sharedMaterials.Select(m => { string n = m == null ? "" : m.name.Split('.', ' ')[0]; return Emit.ContainsKey(n) || n == "Glass" || n == "Screen" || n == "SightBlack" ? Shared(n) : n.StartsWith("Frost") ? Frost(dir, set, n) : baked; }).ToArray();
        }

        /// <summary>서리 낀 유리: 색과 비치는 정도를 그림(세트_이름.png)에서 읽는다.</summary>
        private static Material Frost(string dir, string set, string name)
        {
            string path = $"{dir}/{set}_{name}.png"; var ti = (TextureImporter)AssetImporter.GetAtPath(path); if (!ti.alphaIsTransparency || ti.maxTextureSize != 1024) { ti.alphaIsTransparency = true; ti.maxTextureSize = 1024; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            Material m = Asset($"{dir}/M_{set}_{name}.mat", "Universal Render Pipeline/Lit"); Transparent(m, false); m.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(path)); m.SetColor("_BaseColor", Color.white); m.SetFloat("_Smoothness", .6f); EditorUtility.SetDirty(m); return m;
        }

        private static Texture2D Tex(string path)
        {
            if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) throw new FileNotFoundException("텍스처가 없다: " + path);
            bool normal = path.Contains("_normal"), mask = path.Contains("_mask"); int size = mask ? 2048 : 4096; var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.maxTextureSize != size || ti.sRGBTexture != !(normal || mask) || ti.textureCompression != TextureImporterCompression.CompressedHQ)
            { ti.textureType = type; ti.maxTextureSize = size; ti.sRGBTexture = !(normal || mask); ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static Material Baked(string dir, string set)
        {
            Material m = Asset($"{dir}/M_{set}.mat", "Universal Render Pipeline/Lit"); m.enableInstancing = true; m.SetTexture("_BaseMap", Tex($"{dir}/{set}_color.jpg")); m.SetColor("_BaseColor", Color.white); m.SetTexture("_BumpMap", Tex($"{dir}/{set}_normal.jpg")); m.EnableKeyword("_NORMALMAP");
            Texture2D mask = Tex($"{dir}/{set}_mask.png"); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f); m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP"); m.SetFloat("_OcclusionStrength", 1f); EditorUtility.SetDirty(m); return m;
        }

        /// <summary>여러 무기가 함께 쓰는 재질.</summary>
        private static Material Shared(string name)
        {
            if (mats.TryGetValue(name, out Material done) && done != null) return done;
            Material m = Asset($"{FxDir}/M_{name}.mat", "Universal Render Pipeline/Lit"); m.enableInstancing = true;
            if (Emit.TryGetValue(name, out var e)) { m.SetColor("_BaseColor", e.color); m.SetFloat("_Smoothness", .5f); m.SetColor("_EmissionColor", e.color.linear * e.power); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); } // 에셋을 만든 뒤에 켜야 URP가 발광을 끄지 않는다
            else if (name == "Glass") { Transparent(m, false); Color c = new Color(.03f, .045f, .05f).gamma; c.a = .55f; m.SetColor("_BaseColor", c); m.SetFloat("_Smoothness", .92f); }
            else if (name == "Screen") { m.SetColor("_BaseColor", new Color(.015f, .02f, .025f)); m.SetFloat("_Smoothness", .85f); }
            else if (name == "SightBlack") { m.SetColor("_BaseColor", new Color(.003f, .003f, .0033f).gamma); m.SetFloat("_Metallic", 0f); m.SetFloat("_Smoothness", .04f); m.SetFloat("_SpecularHighlights", 0f); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); m.SetFloat("_EnvironmentReflections", 0f); m.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF"); } // 조준경 안쪽 벽: 빛을 먹는 무광
            else if (name == "PipOff") { m.SetColor("_BaseColor", new Color(.05f, .07f, .08f)); m.SetFloat("_Smoothness", .6f); }
            else { m.SetColor("_BaseColor", new Color32(62, 65, 58, 255)); m.SetFloat("_Metallic", .3f); m.SetFloat("_Smoothness", .5f); }
            EditorUtility.SetDirty(m); return mats[name] = m;
        }

        /// <summary>투명 섞기. add = 더하기 섞기(빛).</summary>
        private static void Transparent(Material m, bool add)
        {
            float dst = (float)(add ? BlendMode.One : BlendMode.OneMinusSrcAlpha); m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", add ? 2f : 0f); m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", dst); m.SetFloat("_SrcBlendAlpha", 1f); m.SetFloat("_DstBlendAlpha", dst); m.SetFloat("_ZWrite", 0f);
            m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.SetOverrideTag("RenderType", "Transparent"); m.renderQueue = (int)RenderQueue.Transparent;
        }

        /// <summary>있으면 그대로 고쳐 쓰고(GUID 유지) 없으면 만든다.</summary>
        private static Material Asset(string path, string shader)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m != null) return m; m = new Material(Shader.Find(shader)); AssetDatabase.CreateAsset(m, path); return m;
        }

        private static T LoadOrMake<T>(string path, Action<T> defaults) where T : ScriptableObject
        {
            var d = AssetDatabase.LoadAssetAtPath<T>(path); if (d != null) return d; d = ScriptableObject.CreateInstance<T>(); defaults(d); AssetDatabase.CreateAsset(d, path); return d;
        }

        // ---------- 효과 ----------
        /// <summary>효과·구역·탄자를 맡는 물체 하나. 장면마다 하나 놓는다.</summary>
        private static void BuildWorld()
        {
            var go = new GameObject("WeaponWorld"); var fx = go.AddComponent<WeaponFx>(); go.AddComponent<AreaZones>(); go.AddComponent<Ballistics>();
            Texture2D round = Draw("fx_glow", 128, (x, y) => Mathf.Pow(Mathf.Clamp01(1f - Mathf.Sqrt(x * x + y * y)), 2.2f)), line = Draw("fx_beam", 64, (x, y) => Mathf.Pow(Mathf.Clamp01(1f - Mathf.Abs(y)), 2f)), cloud = Draw("fx_puff", 256, Cloud);
            fx.glow = Particle("Glow", round, true, 2.4f, false); fx.beam = Particle("Beam", line, true, 2f, false); fx.fire = Particle("Fire", cloud, true, 1.5f, true); fx.puff = Particle("Puff", cloud, false, 1f, true);
            FxBuilder.Build(); PrefabUtility.SaveAsPrefabAsset(go, WorldPrefab); Object.DestroyImmediate(go);
        }

        private static float Cloud(float x, float y)
        {
            float r = Mathf.Sqrt(x * x + y * y), n = 0f, a = .5f, f = 2.2f; for (int i = 0; i < 5; i++) { n += a * Mathf.PerlinNoise(x * f + 17.3f * i + 40f, y * f + 9.1f * i + 40f); a *= .5f; f *= 2.05f; }
            return Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((1f - r) * 1.7f)) * Mathf.Clamp01((n - .22f) * 2f);
        }

        /// <summary>효과 텍스처를 계산해서 그린다(흰색, 알파만).</summary>
        private static Texture2D Draw(string name, int n, Func<float, float, float> alpha)
        {
            string path = $"{FxDir}/{name}.png";
            if (!File.Exists(path))
            {
                var t = new Texture2D(n, n, TextureFormat.RGBA32, false); for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) t.SetPixel(x, y, new Color(1, 1, 1, alpha((x + .5f) / n * 2 - 1, (y + .5f) / n * 2 - 1)));
                File.WriteAllBytes(path, t.EncodeToPNG()); Object.DestroyImmediate(t); AssetDatabase.ImportAsset(path); var ti = (TextureImporter)AssetImporter.GetAtPath(path); ti.wrapMode = TextureWrapMode.Clamp; ti.alphaIsTransparency = true; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static Material Particle(string name, Texture2D tex, bool add, float bright, bool soft)
        {
            Material m = Asset($"{FxDir}/M_Fx{name}.mat", "Universal Render Pipeline/Particles/Unlit"); Transparent(m, add); m.SetTexture("_BaseMap", tex); m.SetColor("_BaseColor", new Color(bright, bright, bright, 1f)); m.SetFloat("_Cull", 0f);
            if (soft) { m.SetFloat("_SoftParticlesEnabled", 1f); m.SetFloat("_SoftParticlesNearFadeDistance", 0f); m.SetFloat("_SoftParticlesFarFadeDistance", .6f); m.SetVector("_SoftParticleFadeParams", new Vector4(0f, 1f / .6f, 0f, 0f)); m.EnableKeyword("_SOFTPARTICLES_ON"); }
            EditorUtility.SetDirty(m); return m;
        }
    }
}
