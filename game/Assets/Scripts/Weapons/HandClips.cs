using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 손동작 자료 모음. 갈래(Handholds.style)와 이름으로 찾는다. 시간은 초, 자리는 cm, 회전은 도(pitch + = 앞이 아래로, yaw + = 앞이 오른쪽으로, roll + = 위가 왼쪽으로 눕는다).
    /// 총의 왼쪽을 보이려면 roll을 -로(위가 오른쪽으로), 오른쪽을 보이려면 +로 둔다. 실제 장전 시간은 WeaponData.reloadTime이 정하고 여기 적힌 시간은 비율로만 쓴다.
    /// </summary>
    public static class HandClips
    {
        /// <summary>갈래별 장전 자료.</summary>
        private sealed class Mag
        {
            /// <summary>전체 빠르기(클수록 느리고 묵직하다).</summary>
            public float slow = 1f;
            /// <summary>탄창을 갈 때와 노리쇠를 당길 때 물건의 자리와 각도.</summary>
            public Vector3 work, workTurn, boltAt, boltTurn;
            /// <summary>다 썼을 때 탄창을 떨어뜨리고 새것을 가져온다. 아니면 손으로 빼 간다.</summary>
            public bool drop = true;
            /// <summary>넣은 뒤 밑을 손바닥으로 친다.</summary>
            public bool slap = true;
            /// <summary>노리쇠를 당기는 손: 0 없음, 1 왼손, 2 오른손.</summary>
            public int bolt = 1;
            /// <summary>노리쇠 손잡이를 들어 올리는 각(볼트액션).</summary>
            public float lift;
            /// <summary>통을 비틀어 잠그는 각.</summary>
            public float lockTurn;
            /// <summary>탄창을 끼울 때 기울어 들어오는 각.</summary>
            public float tip = -14f;
        }

        private static readonly Dictionary<string, Mag> Mags = new Dictionary<string, Mag>
        {
            ["Pistol"] = new Mag { slow = 0.80f, work = V(-8, 7, -4), workTurn = V(-24, 14, -26), boltAt = V(-8, 4, -2), boltTurn = V(-6, -14, 10), slap = false, tip = -8f },
            ["Smg"] = new Mag { slow = 0.90f, work = V(-9, 14, 0), workTurn = V(-26, 16, -40), boltAt = V(-8, 5, 2), boltTurn = V(-8, -10, 24) },
            ["Rifle"] = new Mag { work = V(-9, 13, 1), workTurn = V(-26, 18, -42), boltAt = V(-7, 8, 2), boltTurn = V(-9, 16, -26) },
            ["Bullpup"] = new Mag { work = V(-12, 15, 16), workTurn = V(-32, 20, -42), boltAt = V(-8, 8, 10), boltTurn = V(-10, 18, -26), tip = 12f },
            ["Silent"] = new Mag { slow = 1.05f, work = V(-12, 15, 17), workTurn = V(-32, 20, -42), boltAt = V(-8, 5, 14), boltTurn = V(-8, -14, 26), bolt = 2, tip = 12f, drop = false },
            ["Marksman"] = new Mag { slow = 1.05f, work = V(-9, 14, 2), workTurn = V(-24, 18, -42), boltAt = V(-7, 5, 3), boltTurn = V(-6, -12, 26), bolt = 2 },
            ["Rail"] = new Mag { slow = 1.25f, work = V(-9, 13, 0), workTurn = V(-21, 17, -40), boltAt = V(-7, 4, 3), boltTurn = V(-4, -12, 24), bolt = 2, lift = -58f, drop = false },
            ["Lmg"] = new Mag { slow = 1.55f, work = V(-10, 16, 0), workTurn = V(-20, 22, -44), boltAt = V(-6, 6, 2), boltTurn = V(-5, -16, 28), bolt = 2, drop = false },
            ["Flamer"] = new Mag { slow = 1.35f, work = V(-10, 17, 0), workTurn = V(-22, 22, -44), bolt = 0, drop = false, slap = false, lockTurn = 38f },
            ["Cell"] = new Mag { slow = 1.10f, work = V(-3, 9, 7), workTurn = V(-14, 16, -20), bolt = 0, drop = false },
        };

        private delegate HandClip Maker();
        private static readonly Dictionary<string, HandClip> made = new Dictionary<string, HandClip>();
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { made.Clear(); draws.Clear(); stows.Clear(); }
        private static Vector3 V(float x, float y, float z) => new Vector3(x, y, z);
        private static HandClip Get(string key, Maker make) { if (!made.TryGetValue(key, out HandClip c)) made[key] = c = make(); return c; }

        // 화면 밖 왼쪽 아래의 탄 주머니(눈 기준 cm)
        private const float PX = -25f, PY = -56f, PZ = 16f;

        // ---------- 장전 ----------
        public static HandClip Reload(string style, bool empty)
        {
            if (style == "Rocket") return Get("Rocket.Reload", Rocket); if (!Mags.TryGetValue(style, out Mag m)) { style = "Rifle"; m = Mags[style]; }
            return Get($"{style}.Reload{(empty ? "Empty" : "")}", () => MagSwap(style, m, empty));
        }

        /// <summary>탄창 갈기. 왼손이 탄창을 쥐고 빼서 주머니로 가져가고(다 썼으면 떨어뜨리고), 새것을 끼워 치고, 노리쇠를 당긴다.</summary>
        private static HandClip MagSwap(string style, Mag m, bool empty)
        {
            float k = m.slow, twist = m.lockTurn; bool drop = empty && m.drop, bolt = empty && m.bolt > 0;
            float grab = 0.36f * k, gone = drop ? 0.50f * k : 0.84f * k, fresh = gone + 0.10f * k, line = fresh + 0.34f * k, seat = line + 0.20f * k, done = seat + (m.slap ? 0.30f : twist > 0 ? 0.24f : 0.10f) * k;
            float pull = done + 0.32f * k, up = pull + (m.lift != 0 ? 0.10f * k : 0f), back = up + 0.17f * k, shut = back + 0.12f * k, down = shut + (m.lift != 0 ? 0.10f * k : 0f), settle = bolt ? down + 0.05f * k : done, end = settle + 0.48f * k;
            var c = new HandClip($"{style}.{(empty ? "ReloadEmpty" : "Reload")}", end); Vector3 w = m.work, r = m.workTurn, b = m.boltAt, q = m.boltTurn;

            // 물건: 먼저 살짝 내려갔다가(예비 동작) 눈앞으로 들어 올려 기울인다
            c.W(0, 0, 0, 0, stop: true).W(0.10f * k, 0.6f, -1.2f, 0.5f, 3, 0, 3);
            if (drop) c.W(0.20f * k, w.x * .5f, w.y * .9f, w.z * .6f, r.x * 1.15f, r.y * .4f, -r.z * .45f).W(0.38f * k, w.x, w.y, w.z, r.x, r.y, r.z); // 옆으로 털어 빈 탄창을 떨군다
            else c.W(grab, w.x, w.y, w.z, r.x, r.y, r.z).W(grab + 0.12f * k, w.x + .6f, w.y - 1.4f, w.z, r.x + 5, r.y, r.z - 4);
            c.W(fresh, w.x, w.y - .6f, w.z, r.x + 3, r.y + 2, r.z + 3).W(seat - 0.05f, w.x + .4f, w.y - .3f, w.z, r.x + 1, r.y, r.z - 2).W(seat + 0.09f * k, w.x, w.y + 1f, w.z, r.x - 4, r.y, r.z + 2);
            if (bolt) c.W(pull - 0.02f, b.x, b.y, b.z, q.x, q.y, q.z).W(back, b.x + .3f, b.y - .4f, b.z - 2.4f, q.x - 3, q.y, q.z + 3).W(shut + 0.02f, b.x, b.y, b.z + .8f, q.x + 2, q.y, q.z); else if (done > seat + 0.12f * k) c.W(done, w.x, w.y, w.z, r.x, r.y, r.z);
            c.W(settle + 0.26f * k, -.5f, -.9f, -.6f, 1.5f, 0, 1).W(end, 0, 0, 0, stop: true);

            // 탄창
            c.P("Magazine", 0);
            if (drop) c.P("Magazine", 0.17f * k).P("Magazine", 0.27f * k, "Out", 1, 0, 0, stop: false).P("Magazine", gone - 0.08f, "Out", 1.1f, -75, 0, 20, 0, 15, jump: true).P("Magazine", gone - 0.07f, "Eye", PX, PY, PZ, 10, 0, 10); // 새 탄창은 손이 닿기 전에 주머니 자리에 와 있어야 손이 떨어진 탄창을 쫓지 않는다
            else { c.P("Magazine", grab + 0.03f * k); if (twist > 0) c.P("Magazine", grab + 0.16f * k, "Gun", 0, 0, 0, 0, 0, twist); c.P("Magazine", grab + (twist > 0 ? .34f : .22f) * k, "Out", 1, 0, 0, 0, 0, twist, stop: false).P("Magazine", gone, "Eye", PX, PY, PZ, 10, 0, 10); }
            c.P("Magazine", fresh, "Eye", PX, PY, PZ, 10, 0, 10).P("Magazine", line, "Out", 1.12f, 0, 0, m.tip, 0, twist + 6, stop: false).P("Magazine", line + 0.08f * k, "Out", 0.72f, 0, 0, m.tip * .2f, 0, twist, stop: false).P("Magazine", seat, "Gun", 0, 0, 0, 0, 0, twist);
            if (twist > 0) c.P("Magazine", seat + 0.03f * k, "Gun", 0, 0, 0, 0, 0, twist).P("Magazine", seat + 0.17f * k); c.P("Magazine", end);

            // 왼손
            c.L(0, "Rest").L(0.09f * k, "Rest", "Open", 3f, false);
            if (drop) c.LE(gone - 0.06f, PX - 3, PY + 2, PZ - 8, 10, 0, 20, stop: true).Reach(true, fresh, "Mag", 6f, 0.05f * k); else c.Reach(true, grab, "Mag", 6f, 0.12f * k).L(gone, "Mag").L(fresh, "Mag");
            c.L(line, "Mag").L(seat + (twist > 0 ? 0.17f * k : 0f), "Mag"); if (m.slap) c.L(seat + 0.12f * k, "Slap", "Flat", 7f, false).L(seat + 0.20f * k, "Slap", "Flat").L(seat + 0.28f * k, "Slap", "Open", 5f, false); else c.L(done, "Mag", "Open", 5f, false);
            bool leftBolt = bolt && m.bolt == 1; if (leftBolt && (style == "Pistol" || style == "Smg")) c.LE(done + 0.13f * k, -15, -13, 32, -22, 12, 42, "Open"); // 손바닥을 위에서 아래로 뒤집는 중간 자세
            if (leftBolt) c.Reach(true, pull, "Bolt", 6f, 0.11f * k).L(back, "Bolt").L(back + 0.06f * k, "Bolt", "Open", 3f, false, z: -3f);
            float home = leftBolt ? end - 0.10f * k : done + 0.24f * k; c.L(home - 0.09f * k, "Rest", "Open", 5f, false).L(home, "Rest").L(end, "Rest");

            // 노리쇠와 오른손
            if (bolt)
            {
                float lift = m.lift; c.P("Bolt", 0).P("Bolt", pull); if (lift != 0) c.P("Bolt", up, "Gun", 0, 0, 0, 0, 0, lift); c.P("Bolt", back, "Out", 1, 0, 0, 0, 0, lift); if (leftBolt) c.P("Bolt", back + 0.03f * k, "Out", 1);
                c.P("Bolt", shut, "Gun", 0, 0, 0, 0, 0, lift); if (lift != 0) c.P("Bolt", down); c.P("Bolt", end);
                if (!leftBolt) c.R(0, "Rest").R(done - 0.06f * k, "Rest").R(done + 0.05f * k, "Rest", "Open", 4f, false).Reach(false, pull, "Bolt", 5f, 0.11f * k).R(down, "Bolt").R(end - 0.20f * k, "Rest", "Open", 4f, false).R(end - 0.09f * k, "Rest").R(end, "Rest");
                c.B(back, "BoltBack", 0, 0, -0.35f, -10, 0, 0).B(shut, "Bolt", 0, 0.03f, 0.40f, 22, 0, leftBolt ? 14 : -14);
            }
            (float slide, float draw) = style switch { "Pistol" or "Smg" => (.11f, .07f), "Lmg" or "Rail" => (.20f, .14f), "Shotgun" => (.21f, .14f), "Flamer" or "Cell" => (.18f, .13f), _ => (.15f, .09f) }; c.B(seat - slide, "Seat"); if (bolt) c.B(back - draw, "Rack");
            c.B(drop ? 0.18f * k : grab + 0.05f * k, "MagOut", 0, -0.12f, 0, 18, 0, -8).B(seat, "MagIn", 0, 0.30f, 0, -34, 0, 10); if (m.slap) c.B(seat + 0.20f * k, "Slap", 0, 0.34f, 0.05f, -36, 4, 8); return c;
        }

        /// <summary>로켓: 발사관을 왼쪽으로 돌려 몸 앞에 가로로 놓고, 왼손이 로켓을 포구에 밀어 넣은 뒤 손바닥으로 끝까지 민다.</summary>
        private static HandClip Rocket()
        {
            var c = new HandClip("Rocket.Reload", 3.4f); const float Y = -78f;
            c.W(0, 0, 0, 0, stop: true).W(.14f, 1, -2, -1, 4, 3, 0).W(.55f, 14, -7, 20, -5, Y, -4).W(.95f, 13, -8, 20, -3, Y, -5).W(1.75f, 13, -7.4f, 20, -4, Y, -4).W(2.25f, 14, -7, 20, -4, Y - 1, -4).W(2.42f, 15.5f, -7, 20, -5, Y - 2, -5).W(3.05f, .5f, -2, -1, 3, -3, 2).W(3.4f, 0, 0, 0, stop: true);
            c.P("Magazine", 0, "Eye", -75, -62, 30, 0, Y, 0, show: false).P("Magazine", .62f, "Eye", -75, -62, 30, 0, Y, 0, show: false).P("Magazine", .63f, "Eye", -75, -62, 30, 0, Y, 0).P("Magazine", 1.22f, "Out", 1.06f, -1.5f, 0, 4, 0, 0, stop: false).P("Magazine", 1.36f, "Out", .92f, 0, 0, stop: false).P("Magazine", 1.72f, "Out", .30f).P("Magazine", 2.05f, "Out", .30f).P("Magazine", 2.28f, "Out", .075f, stop: false).P("Magazine", 2.36f).P("Magazine", 3.4f);
            c.L(0, "Rest").L(.12f, "Rest", "Open", 4f, false).LE(.5f, -52, -48, 22, 0, 20, 20, "Open").L(.72f, "Mag").L(1.72f, "Mag").L(1.83f, "Mag", "Open", 6f, false).L(1.94f, "Nose", "Flat", 5f, false).L(2.03f, "Nose", "Flat").L(2.29f, "Nose", "Flat").L(2.45f, "Nose", "Open", 8f, false).L(2.95f, "Rest", "Open", 5f, false).L(3.08f, "Rest").L(3.4f, "Rest");
            return c.B(1.30f, "MagOut", .12f, 0, 0, 0, 8, 0).B(2.36f, "MagIn", .40f, 0, 0, 0, 26, -14).B(2.62f, "Bolt", 0, .1f, 0, -10, 0, 0);
        }

        /// <summary>한 발씩 채우는 무기: 여는 동작.</summary>
        public static HandClip LoadOpen(string style) => Get(style + ".Open", () =>
        {
            if (style == "Launcher") return new HandClip("Launcher.LoadOpen", .80f).W(0, 0, 0, 0, stop: true).W(.10f, .5f, -1.2f, 0, 3, 0, 3).W(.34f, -1, 5, 3, -9, 14, -10).W(.80f, 1, 5, 3, -8, 20, -14, true)
                .L(0, "Rest").L(.08f, "Rest", "Open", 4f, false).Reach(true, .30f, "Cylinder", 5f, .11f).L(.52f, "Cylinder").LE(.80f, PX, PY + 8, PZ + 4, 10, 0, 20, "Grab", true)
                .P("Cylinder", 0).P("Cylinder", .33f).P("Cylinder", .54f, "Out", 1).P("Cylinder", .80f, "Out", 1).B(.33f, "MagOut", 0, .1f, 0, -10, 0, 6).B(.54f, "Bolt", -.2f, 0, 0, 0, -10, 12);
            return new HandClip("Shotgun.LoadOpen", .46f).W(0, 0, 0, 0, stop: true).W(.10f, .5f, -1.2f, 0, 3, 0, 3).W(.46f, -5, 9, -2, -20, 13, -36, true).L(0, "Rest").L(.09f, "Rest", "Open", 4f, false).LE(.46f, PX + 2, PY + 8, PZ + 4, 10, 0, 20, "Grab", true);
        });

        /// <summary>한 발: 주머니에서 꺼내 밀어 넣고 돌아간다. 이어서 되풀이해도 끊기지 않는다.</summary>
        public static HandClip LoadOne(string style) => Get(style + ".One", () =>
        {
            if (style == "Launcher") return new HandClip("Launcher.LoadOne", .72f).Prop("round_40").W(0, 1, 5, 3, -8, 20, -14, true).W(.40f, .6f, 4.6f, 3, -7, 20, -15).W(.50f, .8f, 5.3f, 4, -9, 21, -12).W(.72f, 1, 5, 3, -8, 20, -14, true).P("Cylinder", 0, "Out", 1).P("Cylinder", .72f, "Out", 1)
                .P("Prop", 0, "Eye", PX + 2, PY + 12, PZ + 10).P("Prop", .27f, "Feed", -2, 1, -9, 8, 14, 0, false).P("Prop", .36f, "Feed", 0, 0, -3, stop: false).P("Prop", .47f, "Feed", 0, 0, 4.5f).P("Prop", .475f, "Feed", 0, 0, 4.5f, show: false).P("Prop", .72f, "Eye", PX + 2, PY + 12, PZ + 10, show: false)
                .L(0, "Body").L(.40f, "Body").L(.47f, "Body", "Point").L(.56f, "Body", "Open", 5f, false).L(.72f, "Body").B(.47f, "MagIn", 0, 0, .28f, 12, 0, 4).B(.52f, "Index");
            return new HandClip("Shotgun.LoadOne", .52f).Prop("shell").W(0, -5, 9, -2, -20, 13, -36, true).W(.28f, -5, 8.6f, -2, -19, 13, -37).W(.37f, -5, 9.8f, -2, -22, 13, -34).W(.52f, -5, 9, -2, -20, 13, -36, true)
                .P("Prop", 0, "Eye", PX + 6, PY + 16, PZ + 10, -10, 10, 0).P("Prop", .21f, "Feed", -3, -4.5f, -1, 0, 8, 0, false).P("Prop", .27f, "Feed", -1, -1.6f, 0, stop: false).P("Prop", .34f, "Feed", 1, 1.6f, .5f).P("Prop", .345f, "Feed", 1, 1.6f, .5f, show: false).P("Prop", .52f, "Eye", PX + 6, PY + 16, PZ + 10, -10, 10, 0, show: false)
                .L(0, "Body").L(.30f, "Body").L(.35f, "Body", "Point").L(.42f, "Body", "Open", 4f, false).L(.52f, "Body").B(.34f, "MagIn", .05f, .22f, 0, -20, 0, 8);
        });

        /// <summary>닫는 동작. 다 썼던 산탄총은 펌프를 한 번 당긴다.</summary>
        public static HandClip LoadClose(string style, bool pump) => Get(style + ".Close" + pump, () =>
        {
            if (style == "Launcher") return new HandClip("Launcher.LoadClose", .78f).W(0, 1, 5, 3, -8, 20, -14, true).W(.24f, 0, 5, 3, -9, 16, -10).W(.34f, 2, 5, 3, -9, 18, -16).W(.62f, .3f, -1, -.4f, 2, 0, 1).W(.78f, 0, 0, 0, stop: true)
                .P("Cylinder", 0, "Out", 1).P("Cylinder", .24f, "Out", 1).P("Cylinder", .35f).P("Cylinder", .78f)
                .LE(0, PX, PY + 8, PZ + 4, 10, 0, 20, "Grab", true).L(.15f, "Cylinder", "Flat", 6f, false).L(.24f, "Cylinder", "Flat").L(.36f, "Cylinder", "Flat").L(.44f, "Cylinder", "Open", 5f, false).L(.58f, "Rest", "Open", 5f, false).L(.67f, "Rest").L(.78f, "Rest").B(.35f, "Bolt", .32f, 0, 0, 0, 14, -18);
            var c = new HandClip("Shotgun.LoadClose", pump ? 1.0f : .52f).W(0, -5, 9, -2, -20, 13, -36, true); float rest = pump ? .26f : .30f; c.LE(0, PX + 2, PY + 8, PZ + 4, 10, 0, 20, "Grab", true).L(rest - .09f, "Rest", "Open", 5f, false).L(rest, "Rest");
            if (pump) c.W(.32f, -2, 4, -3, -9, 3, -10).W(.46f, -1.5f, 3.4f, -6, -13, 2, -8).W(.60f, -2, 3.6f, -1, -6, 2, -9).P("Pump", 0).P("Pump", .32f).P("Pump", .45f, "Out", 1).P("Pump", .49f, "Out", 1).P("Pump", .60f).P("Pump", 1f).B(.45f, "BoltBack", 0, 0, -.45f, -16, 0, 6).B(.60f, "Bolt", 0, .05f, .5f, 24, 0, -8);
            return c.W(c.length - .16f, -.4f, -.8f, 0, 2, 0, 1).W(c.length, 0, 0, 0, stop: true).L(c.length, "Rest");
        });

        // ---------- 꺼내기와 넣기 ----------
        private static bool Heavy(string s) => s == "Lmg" || s == "Rocket" || s == "Rail" || s == "Flamer" || s == "Cell" || s == "Launcher" || s == "Drill" || s == "Axe" || s == "Pick" || s == "Hammer";
        private static bool Small(string s) => s == "Pistol" || s == "Injector" || s == "Flashlight" || s == "Scanner" || s == "Blade" || s == "Baton" || s == "Cutter" || s == "Welder" || s == "Tool" || s == "Shield";
        private static bool TwoHanded(string s) => s != "Injector" && s != "Flashlight" && s != "Blade" && s != "Baton" && s != "Axe" && s != "Pick" && s != "Hammer" && s != "Tool" && s != "Shield";

        /// <summary>꺼내기(stow면 넣기). 매 프레임 불리므로 할당 없이 찾는다.</summary>
        public static HandClip Draw(string style, bool stow) { Dictionary<string, HandClip> all = stow ? stows : draws; if (!all.TryGetValue(style, out HandClip c)) all[style] = c = MakeDraw(style, stow); return c; }
        private static readonly Dictionary<string, HandClip> draws = new Dictionary<string, HandClip>(), stows = new Dictionary<string, HandClip>();
        private static HandClip MakeDraw(string style, bool stow)
        {
            if (style == "Bare") return stow ? new HandClip("Bare.Stow", .22f).R(0, "Rest").RE(.22f, 20, -50, 16, 20, 0, 40).L(0, "Rest").LE(.22f, -20, -50, 16, 20, 0, 40) : new HandClip("Bare.Draw", .34f).RE(0, 20, -50, 16, 20, 0, 40).R(.34f, "Rest").LE(0, -20, -50, 16, 20, 0, 40).L(.34f, "Rest");
            bool two = TwoHanded(style); HandClip c;
            if (Small(style)) // 오른쪽 허리에서 뽑아 가운데로 민다
            {
                if (stow) { c = new HandClip(style + ".Stow", .24f).W(0, 0, 0, 0, stop: true).W(.07f, -.5f, 1.5f, -2, -6, 0, 0).W(.24f, 9, -34, -16, 46, 8, -14); return two ? c.L(0, "Rest").LE(.18f, -20, -46, 22, 10, 0, 30) : c; }
                c = new HandClip(style + ".Draw", .46f).W(0, 9, -34, -18, 52, 10, -16, true).W(.20f, 3, -5, -9, 6, 4, -8).W(.32f, -.6f, 1.4f, 1.6f, -5, 0, 1).W(.46f, 0, 0, 0, stop: true); return two ? c.LE(0, -20, -46, 20, 10, 0, 30).L(.28f, "Rest", "Open", 5f, false).L(.36f, "Rest").L(.46f, "Rest") : c;
            }
            // 긴 물건: 총구가 아래를 본 채로 올라와 어깨에 얹힌다. 무거우면 한 번 더 처진다
            bool heavy = Heavy(style); float k = heavy ? 1.35f : 1f; if (stow) return new HandClip(style + ".Stow", .24f).W(0, 0, 0, 0, stop: true).W(.06f, 0, 1.2f, -1, -4, 0, 0).W(.24f, 3, -42, -12, 34, -22, 18);
            c = new HandClip(style + ".Draw", .56f * k).W(0, 3, -44, -14, 40, -30, 24, true).W(.24f * k, 1, -8, -5, 10, -8, 9).W(.38f * k, -.4f, heavy ? .8f : 1.6f, .6f, -5, 1, -2); if (heavy) c.W(.48f * k, 0, -1.4f, 0, 2.5f, 0, .6f); c.W(.56f * k, 0, 0, 0, stop: true).B(.38f * k, "Ready", 0, heavy ? -.18f : -.08f, 0, heavy ? 12 : 6, 0, 0);
            return two ? c.LE(0, -22, -48, 20, 10, 0, 30).L(.22f * k, "Rest", "Open", 6f, false).L(.31f * k, "Rest").L(.56f * k, "Rest") : c;
        }

        // ---------- 그 밖의 동작 ----------
        /// <summary>갈래에 맞는 동작. 갈래 전용이 없으면 함께 쓰는 것을 준다. 없으면 null.</summary>
        public static HandClip Action(string style, string action) => Get($"{style}:{action}", () => Special(style, action) ?? Common(style, action));

        private static HandClip Common(string style, string action)
        {
            bool gun = Mags.ContainsKey(style) || style == "Shotgun" || style == "Launcher" || style == "Rocket";
            switch (action)
            {
                case "Throw": return Toss("Throw", true);
                case "ThrowArm": return Toss("ThrowArm", false);
                case "Lay": // 지뢰: 켜고 낮게 밀어 던진다
                    return new HandClip("Lay", 1.10f).Prop("Grenade").W(0, 0, 0, 0, stop: true).W(.24f, 8, -30, -8, 34, 8, 16).W(.76f, 8, -30, -8, 34, 8, 16).W(1.10f, 0, 0, 0, stop: true)
                        .P("Prop", 0, "Eye", -24, -50, 22).P("Prop", .28f, "Eye", -6, -13, 38, -34, 10, 0, false).P("Prop", .44f, "Eye", -6, -14, 38, -36, 10, 0).P("Prop", .60f, "Eye", -20, -34, 20, 20, 10, -10).P("Prop", .76f, "Eye", -9, -15, 56, -30, 5, 0, false).P("Prop", .765f, "Eye", -9, -15, 56, -30, 5, 0, show: false)
                        .L(0, "Body").L(.76f, "Body").LE(.88f, -10, -14, 50, -30, 0, -60, "Open").L(1.02f, "Rest", "Open", 5f, false).L(1.10f, "Rest").R(0, "Rest").R(.16f, "Rest").Reach(false, .36f, "Pin", 5f, .1f, "Point").R(.44f, "Pin", "Point").R(.52f, "Pin", "Point", 8f, false).R(.74f, "Rest").R(1.1f, "Rest").B(.38f, "Arm").B(.76f, "Release", 0, .1f, .3f, 8, 0, 0);
                case "Bash":
                    if (style == "Pistol") return new HandClip("Bash", .52f).W(0, 0, 0, 0, stop: true).W(.13f, 4, 3, -9, -30, 12, 16).W(.23f, -8, 5, 17, -16, -16, 46).W(.29f, -9, 2, 15, -4, -20, 52).W(.52f, 0, 0, 0, stop: true).L(0, "Rest").LE(.12f, -15, -24, 26, -20, 10, 20, "Loose").LE(.24f, -20, -26, 22, -20, 10, 20, "Loose").L(.40f, "Rest", "Open", 5f, false).L(.48f, "Rest").L(.52f, "Rest").B(.22f, "Hit", 0, 0, .3f, 10, 0, 0);
                    return new HandClip("Bash", .66f).W(0, 0, 0, 0, stop: true).W(.15f, 5, 1, -8, -8, 14, 10).W(.27f, -5, 6, 14, -14, -72, 16).W(.33f, -9, 5, 18, -10, -92, 14).W(.42f, -8, 2, 12, -4, -74, 10).W(.66f, 0, 0, 0, stop: true).B(.28f, "Hit", 0, -.1f, .35f, 14, -20, 0);
                case "Inspect":
                    if (style == "Bare") return new HandClip("Bare.Inspect", 2.8f).R(0, "Rest").RE(.5f, 9, -13, 34, -58, -30, -70, "Open").RE(1.0f, 9, -12, 34, -60, -32, -74, "Relax").RE(1.4f, 9, -12, 34, -60, -30, -70, "Fist").RE(1.9f, 10, -12, 34, -58, -22, 96, "Open").RE(2.3f, 10, -13, 34, -56, -22, 98, "Relax").R(2.8f, "Rest")
                        .L(0, "Rest").LE(.6f, -10, -14, 34, -58, -30, -70, "Open").LE(1.1f, -10, -13, 34, -60, -30, -72, "Relax").LE(1.5f, -10, -13, 34, -60, -30, -70, "Fist").LE(2.0f, -11, -13, 34, -58, -22, 96, "Open").L(2.8f, "Rest");
                    if (!gun) return new HandClip("Inspect", 2.6f).W(0, 0, 0, 0, stop: true).W(.45f, -8, 7, -4, -10, 45, -20).W(1.05f, -8, 7, -4, -14, 60, -30).W(1.60f, -7, 6, -4, -8, -40, 26).W(2.10f, -7, 6, -4, -6, -52, 34).W(2.6f, 0, 0, 0, stop: true);
                    float a = Heavy(style) ? .75f : 1f; // 왼쪽을 보이고, 뒤집어 오른쪽을 보인다
                    return new HandClip("Inspect", 3.3f).W(0, 0, 0, 0, stop: true).W(.12f, .5f, -1, 0, 2, -2, 2).W(.62f, -7, 5, 4, -10, 52 * a, -20 * a).W(1.35f, -7.5f, 5.6f, 4, -13, 62 * a, -30 * a).W(1.72f, -5, 4, 0, -14, 6, 4).W(2.12f, -9, 5, 0, -10, -40 * a, 34 * a).W(2.75f, -9.4f, 5.4f, 0, -12, -47 * a, 42 * a).W(3.08f, -.8f, -.8f, 0, 1, -3, 3).W(3.3f, 0, 0, 0, stop: true)
                        .L(0, "Rest").L(1.35f, "Rest").L(1.50f, "Rest", "Open", 5f, false).LE(1.95f, -17, -30, 28, -10, 0, 30).LE(2.55f, -18, -30, 28, -12, 0, 30, "Loose").L(2.88f, "Rest", "Open", 5f, false).L(3.02f, "Rest").L(3.3f, "Rest").B(1.72f, "Shift", 0, -.08f, 0, 8, 0, 0).B(3.03f, "Shift", 0, -.10f, 0, 8, 0, 0);
                case "Work": return new HandClip("Work", 1.4f).Loop().Shake(.3f).W(0, -5, 3, 6, 0, -4, 0, true).W(.7f, -4.6f, 2.6f, 6.6f, 1, -3, .8f).W(1.4f, -5, 3, 6, 0, -4, 0, true);
                case "Primary": return new HandClip("Use", .5f).W(0, 0, 0, 0, stop: true).W(.12f, 1, -.6f, -4, -5, 2, 0).W(.24f, -5, 3, 9, 3, -5, 0).W(.5f, 0, 0, 0, stop: true).B(.22f, "Hit", 0, 0, .1f, 5, 0, 0);
                case "Press": // 단추 누르기: 왼손 검지
                    return new HandClip("Press", .62f).L(0, "Rest").LE(.18f, -9, -14, 24, -6, -6, 78, "Point").LE(.30f, -4, -8, 41, -4, -4, 84, "Point").LE(.36f, -4, -8.4f, 42.5f, 0, -4, 84, "Point", true).LE(.46f, -8, -12, 30, -8, -6, 80, "Point").L(.62f, "Rest").B(.34f, "Press", 0, 0, -.06f, 4, 0, 0);
                case "Vault": // 타 넘기: 왼손으로 윗면을 짚고 밀어 낸다. 오른손은 든 것을 몸에 붙인다
                    return new HandClip("Vault", .72f).W(0, 0, 0, 0, stop: true).W(.18f, 5, -7, -8, 16, -18, 24).W(.46f, 5, -8, -9, 18, -20, 28).W(.72f, 0, 0, 0, stop: true).L(0, "Rest").LE(.13f, -13, -14, 36, -24, 6, 6, "Open").LE(.22f, -11, -23, 41, 4, 16, 2, "Open", true).LE(.38f, -14, -27, 25, 18, 20, 0, "Open").LE(.52f, -18, -34, 12, 30, 16, 6, "Loose").L(.72f, "Rest").B(.21f, "Grab", 0, -.06f, 0, 6, 0, 3);
                case "Grab": // 왼손으로 집어 온다
                    return new HandClip("Grab", .72f).L(0, "Rest").LE(.18f, -12, -16, 26, -12, -4, 30, "Open").LE(.34f, -5, -11, 46, 2, -6, 40, "Open").LE(.42f, -5, -12, 47, 6, -6, 40, "Grab", true).LE(.58f, -14, -26, 24, 4, 0, 30, "Grab").L(.72f, "Rest").B(.41f, "Grab", 0, -.05f, 0, 5, 0, 0);
            }
            return null;
        }

        /// <summary>수류탄: 왼손이 들어 올리고, 오른손 검지가 핀 고리를 걸어 뽑고, 뒤로 젖혔다가 던진다. 총은 그동안 내려가 있다.</summary>
        private static HandClip Toss(string name, bool pin)
        {
            var c = new HandClip(name, 1.22f).Prop("Grenade").W(0, 0, 0, 0, stop: true).W(.24f, 8, -32, -8, 36, 10, 18).W(.88f, 8, -32, -8, 36, 10, 18).W(1.12f, -.5f, 1.2f, 0, -3, 0, 0).W(1.22f, 0, 0, 0, stop: true)
                .P("Prop", 0, "Eye", -24, -50, 22, 10, 0, 0).P("Prop", .28f, "Eye", -5, -12, 36, -8, 14, 8, false).P("Prop", .42f, "Eye", -5, -12, 36, -8, 14, 6).P("Prop", .54f, "Eye", -8, -11, 35, -12, 14, 14, false).P("Prop", .72f, "Eye", -27, 3, 16, -62, 8, 12).P("Prop", .80f, "Eye", -20, 9, 34, -20, 6, 8, false).P("Prop", .86f, "Eye", -13, 5, 55, 25, 4, 4, false).P("Prop", .865f, "Eye", -13, 5, 55, 25, 4, 4, show: false)
                .L(0, "Body").L(.86f, "Body").LE(.93f, -6, -9, 56, 38, -8, 40, "Open").LE(1.02f, -4, -26, 42, 50, -10, 40, "Loose").L(1.13f, "Rest", "Open", 5f, false).L(1.20f, "Rest").L(1.22f, "Rest").R(0, "Rest").R(.16f, "Rest").Reach(false, .38f, "Pin", 5f, .10f, "Hook");
            if (pin) c.R(.60f, "Pin").P("Pin", 0).P("Pin", .43f).P("Pin", .52f, "Gun", 5, 1.5f, -1, 0, 30, 0, false).P("Pin", .66f, "Eye", 24, -34, 24, 40, 60, 0, false).P("Pin", .70f, "Eye", 26, -46, 20, 60, 70, 0, show: false).B(.45f, "Pin", .1f, 0, 0, 0, 0, -8);
            else c.R(.44f, "Pin", "Point").R(.54f, "Pin", "Point", 8f, false).B(.44f, "Arm");
            return c.R(.84f, "Rest").R(1.22f, "Rest").B(.86f, "Release", 0, -.10f, .35f, 14, 0, 4);
        }

        private static HandClip Special(string style, string action)
        {
            string id = style + "." + action;
            switch (style)
            {
                case "Bare":
                    if (action == "Primary" || action == "PunchR") return Punch(id, false); if (action == "PunchL") return Punch(id, true);
                    if (action == "Block") return new HandClip(id, .22f).Stay().R(0, "Rest").RE(.16f, 9, -7, 25, -66, -16, 24, "Fist").RE(.22f, 9, -8, 25, -64, -16, 24, "Fist", true).L(0, "Rest").LE(.16f, -9, -6, 29, -66, -16, 24, "Fist").LE(.22f, -9, -7, 29, -64, -16, 24, "Fist", true);
                    if (action == "Heavy") return new HandClip(id, .8f).R(0, "Rest").RE(.26f, 22, -16, 8, -20, -20, 30, "Fist").RE(.38f, 2, -4, 50, 2, -28, 78, "Fist").RE(.44f, -4, -6, 48, 6, -42, 84, "Fist").R(.8f, "Rest").L(0, "Rest").LE(.26f, -9, -9, 30, -60, -16, 24, "Fist").LE(.44f, -13, -14, 22, -56, -16, 24, "Fist").L(.8f, "Rest").B(.37f, "Hit", 0, -.05f, .3f, 12, 0, 0);
                    if (action == "Climb") // 사다리: 두 손이 번갈아 위 단을 잡아 끌어내린다
                        return new HandClip(id, 1.3f).Loop().RE(0, 13, 9, 40, -28, -4, 88, "Rung", true).RE(.56f, 13, -26, 38, 4, -4, 88, "Rung", true).RE(.68f, 14, -18, 30, -20, -4, 86, "Open").RE(1.08f, 13, 14, 36, -46, -4, 88, "Open").RE(1.22f, 13, 9, 40, -28, -4, 88, "Rung", true).RE(1.3f, 13, 9, 40, -28, -4, 88, "Rung", true)
                            .LE(0, -13, -26, 38, 4, -4, 88, "Rung", true).LE(.10f, -14, -18, 30, -20, -4, 86, "Open").LE(.46f, -13, 14, 36, -46, -4, 88, "Open").LE(.57f, -13, 9, 40, -28, -4, 88, "Rung", true).LE(.70f, -13, 9, 40, -28, -4, 88, "Rung", true).LE(1.3f, -13, -26, 38, 4, -4, 88, "Rung", true).B(.57f, "Rung", 0, -.05f, 0, 4, 0, 0).B(1.22f, "Rung", 0, -.05f, 0, 4, 0, 0);
                    break;
                case "Hammer": // 두 손으로 늘 앞으로 눕혀 들므로, 내려칠 때 머리가 화면 안에 남게 덜 숙인다
                    if (action == "Primary") return new HandClip(id, .90f).W(0, 0, 0, 0, stop: true).W(.26f, 2, 8, -6, -40, 8, -10).W(.32f, 2, 8.5f, -6, -42, 8, -10).W(.42f, 8, 7, 10, 8, -4, -14).W(.47f, 7, 4, 13, 26, -6, -12).W(.58f, 7, 3, 12, 28, -6, -12).W(.90f, 0, 0, 0, stop: true).B(.43f, "Hit", 0, -.1f, .15f, -20, 0, 0);
                    if (action == "Heavy" || action == "Strike") return new HandClip(id, 1.35f).W(0, 0, 0, 0, stop: true).W(.12f, -2, -2, 0, 6, 0, 2).W(.46f, -8, 14, -10, -62, 10, -14).W(.54f, -8, 15, -11, -66, 10, -14).W(.66f, -8, 10, 10, 6, 4, -8).W(.71f, -8, 4, 14, 32, 2, -6, true).W(.84f, -8, 4.5f, 13, 28, 2, -5).W(.98f, -5, 2, 5, 10, 0, 0).W(1.35f, 0, 0, 0, stop: true).B(.70f, "Hit", 0, -.35f, -.15f, -60, 0, 8);
                    if (action == "Block") return Guard(id, V(-15, 9, -2), V(-30, 6, 50));
                    break;
                case "Axe": case "Pick":
                    if (action == "Primary") return new HandClip(id, .84f).W(0, 0, 0, 0, stop: true).W(.24f, 7, 13, -12, -62, 20, -26).W(.30f, 7, 13, -11, -64, 20, -26).W(.40f, -7, 3, 10, 34, -14, 24).W(.46f, -14, -3, 11, 64, -34, 40).W(.56f, -17, -8, 7, 72, -44, 46).W(.84f, 0, 0, 0, stop: true).B(.40f, "Hit", 0, 0, .15f, 8, 0, 0);
                    if (action == "Heavy" || action == "Strike") // 두 손으로 머리 위에서 내려찍고, 박힌 날을 빼낸다
                        return new HandClip(id, 1.35f).W(0, 0, 0, 0, stop: true).W(.12f, -3, -3, 0, 10, 0, 4).W(.46f, -14, 21, -18, -78, 0, 0).W(.54f, -14, 22, -19, -84, 0, 0).W(.66f, -14, 6, 10, 20, 0, 0).W(.71f, -14, -5, 12, 62, 0, 0, true).W(.84f, -14, -4, 11, 58, 1, 1).W(.98f, -10, 0, 4, 20, 0, 3).W(1.35f, 0, 0, 0, stop: true)
                            .L(0, "Rest").L(.17f, "Upper", "Open", 5f, false).L(.27f, "Upper").L(1.0f, "Upper").L(1.10f, "Upper", "Open", 5f, false).L(1.35f, "Rest").B(.70f, "Hit", 0, -.35f, -.15f, -60, 0, 8);
                    if (action == "Block") return Guard(id, V(-15, 5, -4), V(-4, 6, 68));
                    break;
                case "Blade": case "Baton":
                    if (action == "Primary") return new HandClip(id, .52f).W(0, 0, 0, 0, stop: true).W(.12f, 8, 8, -9, -36, 34, -34).W(.21f, -2, 4, 14, -4, 4, 50).W(.27f, -14, -3, 13, -6, -18, 92).W(.33f, -16, -8, 10, -10, -20, 100).W(.52f, 0, 0, 0, stop: true).H(0, 0, 0, 0).H(.12f, -.4f, 2.8f, -1.6f).H(.24f, .8f, -2.4f, 1.8f).H(.31f, 1f, -2.8f, 2f).H(.52f, 0, 0, 0).B(.195f, "Hit", 0, 0, .15f, 7, 0, 0);
                    if (action == "Heavy") return new HandClip(id, .72f).W(0, 0, 0, 0, stop: true).W(.24f, -17, 6, -8, -10, -48, 70).W(.36f, -4, 2, 12, 34, 10, -30).W(.43f, 10, -3, 8, 44, 48, -64).W(.72f, 0, 0, 0, stop: true).B(.35f, "Hit", 0, 0, .15f, 6, 0, 0);
                    if (action == "Thrust") return new HandClip(id, .52f).W(0, 0, 0, 0, stop: true).W(.15f, 3, -2, -14, 58, 4, -20).W(.25f, -9, 5, 20, 74, -6, -26).W(.30f, -9, 4, 19, 76, -6, -26).W(.52f, 0, 0, 0, stop: true).B(.24f, "Hit", 0, 0, .25f, 4, 0, 0);
                    if (action == "Block") return Guard(id, V(-13, 5, -3), V(-6, 10, 64));
                    break;
                case "Spear":
                    if (action == "Primary" || action == "Thrust") return new HandClip(id, .66f).W(0, 0, 0, 0, stop: true).W(.18f, 2, -1, -15, 3, 3, 0).W(.29f, -6, 3, 24, -2, -5, 0).W(.35f, -6, 2.6f, 23, -1, -5, 0).W(.66f, 0, 0, 0, stop: true).B(.28f, "Hit", 0, 0, .3f, 4, 0, 0);
                    if (action == "Block") return Guard(id, V(-12, 5, 0), V(-60, -30, 20));
                    break;
                case "Shield":
                    if (action == "Block") return new HandClip(id, .2f).Stay().W(0, 0, 0, 0, stop: true).W(.2f, -10, 12, 4, 0, 0, 0, true);
                    if (action == "Primary") return new HandClip(id, .55f).W(0, 0, 0, 0, stop: true).W(.14f, 2, 0, -9, -6, 0, 0).W(.24f, -8, 8, 22, 4, 0, 0).W(.55f, 0, 0, 0, stop: true).B(.23f, "Hit", 0, 0, .3f, 8, 0, 0);
                    break;
                case "Drill": if (action == "Primary" || action == "Work") return new HandClip(id, 1.2f).Loop().Shake(1f).W(0, -5, 3, 9, 3, -5, 0, true).W(.6f, -5, 2.4f, 11, 4, -5, 1.4f).W(1.2f, -5, 3, 9, 3, -5, 0, true); break;
                case "Cutter": case "Welder": if (action == "Primary" || action == "Work") return new HandClip(id, 1.6f).Loop().Shake(.25f).W(0, -8, 5, 7, -2, -6, 2, true).W(.8f, -5, 4.4f, 8, 0, 3, 0).W(1.6f, -8, 5, 7, -2, -6, 2, true); break;
                case "Scanner": if (action == "Primary" || action == "Look") return new HandClip(id, 2.6f).Loop().W(0, -15, 10, 2, -3, -5, 0, true).W(1.3f, -13, 10.4f, 2, -4, 6, 1).W(2.6f, -15, 10, 2, -3, -5, 0, true); break;
                case "Flashlight":
                    if (action == "Primary") return new HandClip(id, .30f).W(0, 0, 0, 0, stop: true).W(.10f, 0, .8f, 0, -2, 0, 2).W(.30f, 0, 0, 0, stop: true).B(.10f, "Press", 0, -.05f, 0, 5, 0, 0);
                    if (action == "Look") return new HandClip(id, .24f).Stay().W(0, 0, 0, 0, stop: true).W(.24f, -5, 14, 4, 0, -5, 0, true);
                    break;
                case "Injector":
                    if (action == "Primary" || action == "Inject") // 왼팔을 내밀고 아래팔에 대고 누른다
                        return new HandClip(id, 1.9f).W(0, 0, 0, 0, stop: true).W(.30f, -2, 8, -5, -14, -20, 10).W(.62f, -17, 6, 2, 22, -58, 12).W(.80f, -19, 2.2f, 2, 26, -60, 12, true).W(1.25f, -19, 1.8f, 2, 27, -60, 12, true).W(1.42f, -14, 7, 0, 10, -44, 10).W(1.9f, 0, 0, 0, stop: true)
                            .L(0, "Rest").LE(.42f, 2, -16, 40, -4, 58, -80).LE(.62f, 4, -15, 40, -6, 60, -84, "Loose", true).LE(1.30f, 4, -15.6f, 40, -6, 60, -84, "Fist", true).LE(1.50f, 0, -18, 38, -6, 54, -70, "Open").L(1.9f, "Rest").B(.82f, "Inject", 0, -.10f, 0, 8, 0, 0).B(1.28f, "Injected", 0, .06f, 0, -5, 0, 0);
                    break;
            }
            return null;
        }

        /// <summary>막기: 물건을 가로로 들어 두 손으로 버틴다.</summary>
        private static HandClip Guard(string id, Vector3 at, Vector3 turn) => new HandClip(id, .26f).Stay().W(0, 0, 0, 0, stop: true).W(.18f, at.x, at.y + 1.2f, at.z, turn.x, turn.y, turn.z + 4).W(.26f, at.x, at.y, at.z, turn.x, turn.y, turn.z, true).L(0, "Rest").L(.15f, "Upper", "Open", 5f, false).L(.24f, "Upper").L(.26f, "Upper");

        /// <summary>주먹: 어깨가 먼저 빠졌다가 뻗고, 반대 손은 턱 앞을 지킨다.</summary>
        private static HandClip Punch(string id, bool isLeft)
        {
            float s = isLeft ? -1f : 1f; var c = new HandClip(id, .46f).Hand(isLeft, 0, "Rest");
            void H(bool l, float t, float x, float y, float z, float rx, float ry, float rz) => c.Hand(l, t, "Eye", "Fist", 0, false, x, y, z, rx, ry, rz);
            H(isLeft, .11f, 19 * s, -17, 12, -14, -10, 20); H(isLeft, .20f, 4 * s, -5, 52, 0, -9, 84); H(isLeft, .24f, 3 * s, -5.4f, 52, 1, -10, 88); H(isLeft, .34f, 13 * s, -14, 28, -20, -10, 50); c.Hand(isLeft, .46f, "Rest");
            c.Hand(!isLeft, 0, "Rest"); H(!isLeft, .12f, -11 * s, -12, 27, -50, -14, 26); H(!isLeft, .26f, -13 * s, -13, 20, -52, -14, 24); return c.Hand(!isLeft, .46f, "Rest").B(.20f, "Hit", 0, -.03f, .15f, 5, 0, 0);
        }
    }
}
