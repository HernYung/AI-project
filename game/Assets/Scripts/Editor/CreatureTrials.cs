using System;
using System.Collections.Generic;
using System.Linq;
using RPG.Creatures;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 생물끼리와 무리의 행동을 하나씩 세워 본다: 길찾기(ㄷ자 벽, 문, 부서지는 벽, 깊은 물), 사냥과 싸움, 시체, 밤낮, 배고픔, 전사체의 엄폐와 측면, 지휘체, 매복 신호, 관찰 기록.
    /// CreaturePlayCheck가 플레이 중에 Tick을 부른다. Region은 플레이 전에 첫 지역의 배치를 본다(저장하지 않는다).
    /// </summary>
    public static class CreatureTrials
    {
        private class Trial { public string name; public float limit; public Action start; public Func<float, bool> watch; }

        private static readonly Vector3 P = new Vector3(0f, .05f, -165f);
        private static readonly List<Object> made = new List<Object>();
        private static readonly List<(float at, Creature who, CreatureWorld.Sign sign)> signs = new List<(float, Creature, CreatureWorld.Sign)>();
        private static readonly List<string> noted = new List<string>();
        private static Action<string, bool, string> report;
        private static Action<Vector3> stand;
        private static int index, times;
        private static float mark, a, b, c;
        private static Creature one, two;
        private static List<Creature> group;
        private static CreatureHabitat home;
        private static bool saw, saw2;
        private static PlayerHealth Player => PlayerHealth.I;

        // ---------- 세우기 ----------
        private static Creature Put(string id, float x, float z, float yaw = 180f, int pack = 0)
        {
            CreatureData d = CreatureAssembler.Load(id); if (d == null || d.prefab == null) throw new InvalidOperationException($"{id} 프리팹이 없다"); Creature k = CreatureWorld.Spawn(d, P + new Vector3(x, 0f, z), yaw, pack); k.Starve(.4f); group.Add(k); return k;
        }

        private static GameObject Box(float x, float z, float wide, float deep, float high = 3f, bool breaks = false)
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.transform.position = P + new Vector3(x, high * .5f - .05f, z); g.transform.localScale = new Vector3(wide, high, deep); if (breaks) g.AddComponent<RangeTarget>(); made.Add(g); return g;
        }

        private static void Hunt(Creature k) { if (k != null && !k.Dead && !k.Engaged) k.Rally(Player.transform.position); }
        private static bool Fired(CreatureWorld.Sign s) => signs.Any(x => x.sign == s);
        private static bool Say(string what, bool ok, string note) { report(what, ok, note); return true; }

        private static readonly Trial[] all =
        {
            new Trial { name = "ㄷ자 벽", limit = 30f, start = () => { Box(0, 10, 14, .6f); Box(-7, 15, .6f, 10); Box(7, 15, .6f, 10); one = Put("hive_runner", 0, 12.5f); two = Put("hive_spitter", 2, 15); two.enabled = false; b = 0f; }, watch = t =>
                { Hunt(one); if (one.PlayerGap > 2f && t < 30f) return false; if (one.PlayerGap <= 2f && b == 0f) b = t; return Say("ㄷ자 벽에서 빠져나와 플레이어에게 온다", b > 0f, $"{t:F1}초, 남은 거리 {one.PlayerGap:F1}m, 자리 {one.transform.position - P:F1}"); } },

            new Trial { name = "문", limit = 32f, start = () => { Box(0, 4, 8.6f, .6f); Box(-4, 0, .6f, 8); Box(4, 0, .6f, 8); Box(-2.75f, -4, 3.1f, .6f); Box(2.75f, -4, 3.1f, .6f); one = Put("hive_runner", 0, 12); door = Box(0, -4, 2.4f, .4f); a = 1e9f; saw = false; }, watch = t =>
                { Hunt(one); if (t < 9f) { if (t > 1f) a = Mathf.Min(a, one.PlayerGap); return false; } if (!saw) { saw = true; door.SetActive(false); CreaturePaths.Touch(door.transform.position, 2f); } if (one.PlayerGap > 1.5f && t < 32f) return false; return Say("닫힌 방에는 못 들어오고, 문이 열리면 돌아서 들어온다", a > 1.8f && one.PlayerGap <= 1.5f, $"닫힌 동안 가장 가까이 {a:F1}m, 연 뒤 {t - 9f:F1}초에 {one.PlayerGap:F1}m"); } },

            new Trial { name = "공성체", limit = 45f, start = () => { Box(0, 7, 15, .8f, 3, true); Box(0, -7, 15, .8f, 3, true); Box(-7, 0, .8f, 13, 3, true); Box(7, 0, .8f, 13, 3, true); one = Put("hive_siege", 0, 24); a = 0f; }, watch = t =>
                { Hunt(one); foreach (Object o in made) if (o is GameObject g && g != null && g.activeSelf && g.TryGetComponent(out RangeTarget r)) { a = Mathf.Max(a, r.Taken); if (r.Taken > 500f) { b++; g.SetActive(false); CreaturePaths.Touch(g.transform.position, 8f); } } if ((b < 1f || one.PlayerGap > 3f) && t < 45f) return false; return Say("공성체가 벽을 부수고 들어온다", b >= 1f && one.PlayerGap <= 3f && b <= 2f, $"{t:F1}초, 부순 벽 {b}, 벽이 받은 피해 {a:F0}, 남은 거리 {one.PlayerGap:F1}m, 신호 {Fired(CreatureWorld.Sign.Breach)}"); } },

            new Trial { name = "깊은 물", limit = 30f, start = () => { var land = new GameObject("Land").AddComponent<CreatureLand>(); made.Add(land.gameObject); land.cell = 1f; land.size = 80; land.corner = new Vector2(P.x - 40f, P.z - 40f); land.deep = new byte[800]; land.safe = Vector3.one * 1e4f; for (int x = 15; x < 62; x++) for (int z = 48; z < 53; z++) if (x < 54 || x > 57) land.SetDeep(x, z); one = Put("hive_runner", 0, 20); a = 0f; }, watch = t =>
                { Hunt(one); if (CreatureLand.Deep(one.transform.position)) a++; if (one.PlayerGap > 2f && t < 30f) return false; return Say("깊은 물에 들어가지 않고 여울로 건너온다", a == 0f && one.PlayerGap <= 2f, $"{t:F1}초, 물속 {a}프레임, 남은 거리 {one.PlayerGap:F1}m"); } },

            new Trial { name = "사냥", limit = 40f, start = () => { one = Put("wild_stalker", 0, 80, 0); one.Starve(.9f); two = Put("wild_scuttler", 0, 96, 0); }, watch = t =>
                { saw |= one.Rival == two; saw2 |= two != null && two.Now == Creature.State.Retreat; if (two != null && two.Dead && one.Now == Creature.State.Feed) c = Mathf.Max(c, .9f - one.Hunger + 1e-3f); if (c < .12f && t < 40f) return false; return Say("굶주린 추적자가 청소벌레를 사냥해 먹는다", saw && saw2 && c >= .12f, $"{t:F1}초, 노림 {saw}, 벌레가 달아남 {saw2}, 죽음 {two == null || two.Dead}, 채운 배 {c:F2}, 상태 {one.Now}"); } },

            new Trial { name = "다친 동물", limit = 20f, start = () => { one = Put("wild_stalker", 0, 80, 0); one.Starve(.9f); two = Put("wild_crystalback", 0, 96, 0); two.Immortal = false; }, watch = t =>
                { if (t < 5f) { saw |= one.Rival == two; return false; } if (!saw2) { saw2 = true; two.Weaken(two.data.health * .3f); } if (one.Rival != two && t < 20f) return false; return Say("추적자는 성한 결정게는 두고 다친 결정게를 노린다", !saw && one.Rival == two, $"성할 때 노림 {saw}, 다친 뒤 {t - 5f:F1}초"); } },

            new Trial { name = "군체와 야생", limit = 25f, start = () => { for (int i = 0; i < 4; i++) Put("hive_runner", i * 2 - 3, 80, 0, 71); for (int i = 0; i < 3; i++) Put("wild_stalker", i * 2 - 2, 100, 180, 72); }, watch = t =>
                { float Lost(Faction f) => group.Where(k => k != null && k.data.faction == f).Sum(k => k.data.health - k.Health) + group.Count(k => k == null) * 0f; a = Mathf.Max(a, Lost(Faction.Hive)); b = Mathf.Max(b, Lost(Faction.Wild)); if ((a < 20f || b < 20f) && t < 25f) return false; return Say("군체와 야생이 만나면 서로 싸운다", a >= 20f && b >= 20f, $"{t:F1}초, 군체가 잃은 체력 {a:F0}, 야생 {b:F0}"); } },

            new Trial { name = "시체", limit = 35f, start = () => { one = Put("wild_hulkback", 0, 90); one.TakeDamage(new DamageInfo { amount = 1e6f, type = default(DamageType), point = one.Center, direction = Vector3.forward }); two = Put("wild_skyray", 25, 105); two.Starve(.9f); for (int i = 0; i < 3; i++) Put("wild_scuttler", -14 - i, 100, 0, 73).Starve(.9f); }, watch = t =>
                { bool Near(Creature k) => k != null && k.Now == Creature.State.Feed && (k.transform.position - one.transform.position).magnitude < one.data.radius + 3.5f; saw |= Near(two); a = Mathf.Max(a, group.Count(k => k.data.id == "wild_scuttler" && Near(k))); if ((!saw || a < 2f) && t < 35f) return false; return Say("시체에 청소벌레와 가오리가 모인다", saw && a >= 2f, $"{t:F1}초, 가오리 {saw}, 청소벌레 {a}마리, 남은 고기 {one.Meat:F0}, 가오리 상태 {two.Now} 노림 {(two.Rival != null ? two.Rival.name : "없음")} 배 {two.Hunger:F2}"); } },

            new Trial { name = "밤낮", limit = 30f, start = () => { CreatureWorld.Night = false; home = new GameObject("Habitat").AddComponent<CreatureHabitat>(); made.Add(home.gameObject); home.transform.position = P + new Vector3(0, 0, 130); home.radius = 12f; home.minPlayerDistance = 100f; home.entries = new[] { new CreatureHabitat.Entry { data = CreatureAssembler.Load("wild_skyray"), count = 2 }, new CreatureHabitat.Entry { data = CreatureAssembler.Load("wild_brachiator"), count = 2 } }; }, watch = t =>
                { int Count(string id) => CreatureWorld.All.Count(k => k.data.id == id); if (t < 5f) return false; if (!CreatureWorld.Night) { a = Count("wild_skyray"); b = Count("wild_brachiator"); CreatureWorld.Night = true; return false; } if ((Count("wild_skyray") > 0 || Count("wild_brachiator") < 2) && t < 30f) return false; bool ok = a == 2 && b == 0 && Count("wild_skyray") == 0 && Count("wild_brachiator") == 2; string note = $"낮: 가오리 {a}, 습격자 {b} / 밤: 가오리 {Count("wild_skyray")}, 습격자 {Count("wild_brachiator")}, {t:F1}초"; CreatureWorld.Night = false; return Say("낮과 밤에 나오는 종이 다르다", ok, note); } },

            new Trial { name = "배고픔", limit = 14f, start = () => { one = Put("wild_stalker", 0, 18); one.Starve(0f); }, watch = t =>
                { if (t < 6f) { saw |= one.Engaged; one.Starve(0f); return false; } if (!saw2) { saw2 = true; group.Remove(one); Object.Destroy(one.gameObject); one = Put("wild_stalker", 0, 18); one.Starve(1f); return false; } /* 배부른 동안 돌아다니다 등질 수 있다. 같은 자리, 같은 쪽을 보고 배만 다른 녀석으로 견준다 */ if (!one.Engaged && t < 14f) return false; return Say("배부르면 지나치고 굶주리면 덤빈다", !saw && one.Engaged, $"배부를 때 덤빔 {saw}, 굶주린 뒤 {t - 6f:F1}초, 상태 {one.Now}, 거리 {one.PlayerGap:F0}m, 플레이어 쪽에서 {Vector3.Angle(one.transform.forward, PlayerHealth.I.transform.position - one.transform.position):F0}도 돌아섬(시야 {one.data.sightAngle:F0}도)"); } },

            new Trial { name = "전사체", limit = 45f, start = () => { for (int i = 0; i < 5; i++) Box(-12 + i * 6, 14 + i % 2 * 3, 2.4f, 1.2f, 2.8f); for (int i = 0; i < 4; i++) Put("hive_warrior", i * 5 - 7.5f, 24, 180, 74); a = b = 0f; }, watch = t =>
                { foreach (Creature k in group) { Hunt(k); if (k.InCover && !k.FireTurn) saw = true; if (k.Now == Creature.State.Attack && !k.FireTurn && k.PlayerGap > 5f && k.Rival == null) b += Time.deltaTime; if (k.Now == Creature.State.Attack) a += Time.deltaTime; if (k.Flanking) saw2 = true; } if ((!saw || !saw2 || a < 3f) && t < 45f) return false; return Say("전사체가 숨고, 번갈아 쏘고, 신호를 낸 뒤 옆으로 돈다", saw && saw2 && a >= 3f && Fired(CreatureWorld.Sign.Flank) && b < a * .6f, $"{t:F1}초, 엄폐 {saw}, 측면 {saw2}, 쏜 시간 {a:F1}초(차례 밖 {b:F1}초), 신호 {signs.Count(x => x.sign == CreatureWorld.Sign.Flank)}번"); } },

            new Trial { name = "지휘체", limit = 45f, start = () => { one = Put("hive_overseer", 0, 34); one.Immortal = true; for (int i = 0; i < 6; i++) Put("hive_runner", i * 3 - 7.5f, 24, 180, 75); for (int i = 0; i < 2; i++) Put("hive_warrior", i * 8 - 4, 27, 180, 75); a = b = 0f; }, watch = t =>
                {
                    if (one != null && !one.Dead) { foreach (Creature k in group) Hunt(k); int rush = group.Count(k => k.data.id == "hive_runner" && (k.Now == Creature.State.Chase || k.Now == Creature.State.Attack)); foreach (var s in signs) if (s.sign == CreatureWorld.Sign.Order && Time.time - s.at is > 1f and < 3.5f) a = Mathf.Max(a, rush); if (t > 5f && (a >= 5f && Fired(CreatureWorld.Sign.Flank) || t > 25f)) { saw = group.Any(k => k.Commander == one); one.Immortal = false; one.TakeDamage(new DamageInfo { amount = 1e6f, type = default(DamageType), point = one.Center, direction = Vector3.forward }); c = t; } return false; }
                    if (t < c + 1f) return false; int live = group.Count(k => k != null && k != one && !k.Dead), shaken = group.Count(k => k != null && k != one && !k.Dead && k.Shaken && !k.Flanking); if (t < c + 15f) { b = Mathf.Max(b, live > 0 ? shaken / (float)live : 0f); return false; } bool over = group.All(k => k == null || k == one || k.Dead || !k.Shaken);
                    return Say("지휘체가 명령하면 한꺼번에 덮치고, 죽으면 모두 흔들렸다가 가라앉는다", saw && a >= 4f && b >= 1f && over && Fired(CreatureWorld.Sign.Shaken), $"명령 {signs.Count(x => x.sign == CreatureWorld.Sign.Order)}번, 함께 덮친 돌격체 {a}, 흔들린 비율 {b:P0}, 가라앉음 {over}");
                } },

            new Trial { name = "침투체", limit = 40f, start = () => { one = Put("hive_mimic", 0, 14); a = -1f; }, watch = t =>
                { if (one.Now == Creature.State.Hidden || one.Now == Creature.State.Stalk) { saw |= one.body.Visible && t > 1f; } if (one.body.Visible && one.Engaged && one.Now != Creature.State.Stalk && Fired(CreatureWorld.Sign.Ambush)) { if (a < 0f) a = Time.time - signs.First(x => x.sign == CreatureWorld.Sign.Ambush).at; } if (a < 0f && t < 40f) return false; return Say("침투체가 숨어 다가와 신호를 내고 덮친다", a > .4f && a < 1.5f, $"{t:F1}초, 신호에서 나타나기까지 {a:F2}초"); } },

            new Trial { name = "외팔이", limit = 12f, start = () => { one = Put("hive_onearm", 0, 20, 0); one.enabled = false; }, watch = t =>
                {
                    if (t < .3f) return false; float Hit(float side) { float was = one.Health; one.TakeDamage(new DamageInfo { amount = 100f, type = DamageType.Blast, point = one.Center, direction = -(Quaternion.Euler(0f, side, 0f) * one.Mover.Heading) }); return was - one.Health; }
                    a = Hit(-60f); b = Hit(80f); return Say("외팔이의 큰 팔 쪽은 단단하고 오른쪽은 무르다", b > a * 2.5f && a > 0f, $"왼쪽에서 {a:F0}, 오른쪽에서 {b:F0}");
                } },

            new Trial { name = "허물벗이", limit = 20f, start = () => { one = Put("hive_molter", 0, 16); a = b = 0f; }, watch = t =>
                {
                    Hunt(one); if (t < 1.4f) return false; if (!saw) { saw = true; one.Weaken(one.data.health * .52f); one.TakeDamage(new DamageInfo { amount = one.data.health * .1f, type = DamageType.Fire, point = one.Center, direction = Vector3.up }); saw2 = one.Shed && Object.FindFirstObjectByType<Husk>() != null; c = one.body.skins.Length; }
                    b = Mathf.Max(b, one.Mover.Speed); if (t < 9f) return false; return Say("허물벗이가 많이 다치면 껍질을 두고 빠르게 뛰쳐나온다", saw2 && c > 0f && b > one.data.runSpeed * 1.05f, $"껍질 남음 {saw2}, 남은 겉 {c}, 가장 빠르게 {b:F1}m/s (달리기 {one.data.runSpeed:F1})");
                } },

            new Trial { name = "배열림뱀", limit = 25f, start = () => { one = Put("hive_gullet", 0, 14); one.Immortal = false; a = b = 0f; }, watch = t =>
                {
                    Hunt(one); float Hit() { float was = one.Health; one.TakeDamage(new DamageInfo { amount = 20f, type = DamageType.Blast, point = one.Center, direction = -one.Mover.Heading }); return was - one.Health; }
                    if (a <= 0f && !one.Open && t > .5f) a = Hit(); if (b <= 0f && one.Open) b = Hit(); if ((a <= 0f || b <= 0f) && t < 25f) return false; return Say("배열림뱀은 배를 열었을 때만 크게 다친다", a > 0f && b > a * 4f, $"{t:F1}초, 닫혔을 때 {a:F1}, 열었을 때 {b:F1}");
                } },

            new Trial { name = "껍질지기", limit = 20f, start = () => { for (int i = 0; i < 4; i++) Put("wild_sheller", i * 3 - 4.5f, 12, 180, 76); a = 0f; }, watch = t =>
                { if (t > 2f && !saw) { saw = true; group[0].TakeDamage(new DamageInfo { amount = 5f, type = DamageType.Blast, point = group[0].Center, direction = Vector3.forward, source = Player.gameObject }); } a = Mathf.Max(a, group.Count(k => k.Engaged)); if (a < 4f && t < 20f) return false; return Say("껍질지기는 하나를 건드리면 무리가 함께 맞선다", a >= 4f, $"{t:F1}초, 맞선 수 {a}"); } },

            new Trial { name = "죽음 낙하", limit = 6f, start = () => { one = Put("hive_watcher", 0, 14); var d = Object.Instantiate(one.data); made.Add(d); d.deathLie = .8f; d.deathFall = .9f; one.data = d; a = b = -1f; }, watch = t =>
                {
                    if (t < .5f) return false; if (a < 0f) { a = Time.time; one.TakeDamage(new DamageInfo { amount = 1e6f, point = one.Center, direction = Vector3.forward }); c = one.transform.position.y; return false; }
                    if (one.Mover.Airborne && t < 5f) return false; b = Time.time - a; bool ground = CreatureWorld.Ground(one.transform.position, .2f, 3f, out RaycastHit g); float up = ground ? g.distance - .2f : -1f;
                    return Say("날던 것이 죽으면 Death에 맞춰 바닥에 닿는다", one.Dead && Mathf.Abs(b - .9f) < .12f && Mathf.Abs(up - .8f) < .1f, $"{b:F2}초에 닿음, {c - one.transform.position.y:F1}m 떨어짐, 원점이 뜬 높이 {up:F2}m");
                } },

            new Trial { name = "관찰 기록", limit = 6f, start = () => { CreatureCodex.Load(null); noted.Clear(); one = Put("wild_scuttler", 0, 9, 0); two = Put("wild_hulkback", -14, 3); }, watch = t =>
                {
                    if (t < 3f) return false; DamageType weak = default(DamageType); foreach (DamageType x in Enum.GetValues(typeof(DamageType))) if (one.data.Against(x) > one.data.Against(weak)) weak = x; void Shoot(float n) => one.TakeDamage(new DamageInfo { amount = n, type = weak, point = one.Center, direction = Vector3.forward, source = Player.gameObject });
                    Shoot(1f); Shoot(1f); Shoot(1e6f); two.TakeDamage(new DamageInfo { amount = 1f, type = default, point = two.body.head.position, direction = Vector3.forward, source = Player.gameObject }); string[] saved = CreatureCodex.Save(); string want = "Seen Weakness Killed WeakHead", got = string.Join(" ", noted); CreatureCodex.Load(null); bool empty = !CreatureCodex.Has(one.data, CreatureCodex.Note.Killed); CreatureCodex.Load(saved); return Say("처음 봄·약점·처음 잡음·급소를 한 번씩 알리고 저장된다", got == want && empty && CreatureCodex.Has(one.data, CreatureCodex.Note.Killed), $"[{got}] 바라는 것 [{want}], 저장 {saved.Length}줄");
                } },
        };
        private static GameObject door;

        // ---------- 돌리기 ----------
        public static void Begin(Action<string, bool, string> say, Action<Vector3> put)
        {
            report = say; stand = put; index = -1; int.TryParse(Environment.GetEnvironmentVariable("RPG_TIMES"), out times); Creature.CorpseSeconds = 40f; CreatureWorld.Signed += Hear; CreatureCodex.Noted += Write; Next();
        }

        /// <summary>한 프레임. 모두 끝나면 true. RPG_TRIAL로 이름에 그 글이 든 것만, RPG_TIMES로 여러 번 돌린다.</summary>
        public static bool Tick()
        {
            if (index >= all.Length) return true; float t = Time.time - mark; bool done; try { done = all[index].watch(t); } catch (Exception e) { report(all[index].name, false, e.Message + e.StackTrace); done = true; }
            if (!done && t > all[index].limit + 12f) { report(all[index].name, false, "끝나지 않는다"); done = true; } if (done) Next(); return index >= all.Length;
        }

        private static void Hear(Creature k, CreatureWorld.Sign s) => signs.Add((Time.time, k, s));
        private static void Write(CreatureData d, CreatureCodex.Note n, DamageType t) { noted.Add(n.ToString()); }

        private static void Next()
        {
            foreach (Object o in made) if (o != null) Object.DestroyImmediate(o); made.Clear(); foreach (Creature k in Object.FindObjectsByType<Creature>(FindObjectsSortMode.None)) Object.DestroyImmediate(k.gameObject);
            string only = Environment.GetEnvironmentVariable("RPG_TRIAL") ?? ""; do { index++; if (index >= all.Length && --times > 0) index = 0; } while (index < all.Length && only != "" && !only.Split(',').Any(all[index].name.Contains)); if (index >= all.Length) { CreatureWorld.Signed -= Hear; CreatureCodex.Noted -= Write; Creature.CorpseSeconds = 1f; return; }
            signs.Clear(); group = new List<Creature>(); one = two = null; saw = saw2 = false; a = b = c = 0f; Player.maxHealth = 1e6f; Player.Heal(1e6f); Player.Invulnerable = true; if (Player.TryGetComponent(out StatusEffects s)) s.Clear(); stand(P); mark = Time.time;
            try { all[index].start(); Physics.SyncTransforms(); } catch (Exception e) { report(all[index].name, false, e.Message); Next(); }
        }

        // ---------- 첫 지역 ----------
        /// <summary>첫 지역 장면에 배치해 보고 어긋난 것을 돌려준다. 장면은 저장하지 않는다.</summary>
        public static string Region()
        {
            const string path = "Assets/Scenes/Region01.unity"; if (!System.IO.File.Exists(path)) return "첫 지역 장면이 없다"; EditorSceneManager.OpenScene(path); CreaturePlacer.Place(); var wrong = new List<string>(); var land = Object.FindFirstObjectByType<CreatureLand>(); var homes = Object.FindObjectsByType<CreatureHabitat>(FindObjectsSortMode.None); int most = 0;
            bool Wet(Vector3 p) { int x = Mathf.FloorToInt((p.x - land.corner.x) / land.cell), z = Mathf.FloorToInt((p.z - land.corner.y) / land.cell), i = z * land.size + x; return x < 0 || z < 0 || x >= land.size || z >= land.size || (land.deep[i >> 3] & 1 << (i & 7)) != 0; }
            foreach (CreatureHabitat h in homes)
            {
                Vector3 at = h.transform.position, off = at - land.safe; off.y = 0f; if (off.magnitude < CreaturePlacer.SafeRadius + h.radius * .5f) wrong.Add($"{h.name}: 안전한 둘레와 겹친다"); int dry = 0; for (int i = 0; i < 60; i++) { Vector2 r = UnityEngine.Random.insideUnitCircle * h.radius; Vector3 p = at + new Vector3(r.x, 0, r.y); if (!Wet(p) && CreatureWorld.Ground(p, 60f, 200f, out RaycastHit g) && g.normal.y > .8f) dry++; }
                if (dry < 12) wrong.Add($"{h.name}: 나올 자리가 적다({dry}/60)"); most = Mathf.Max(most, homes.Where(o => (o.transform.position - at).magnitude - o.radius < o.maxPlayerDistance).Sum(o => o.entries.Sum(e => e.count)));
            }
            Creature[] built = Object.FindObjectsByType<Creature>(FindObjectsSortMode.None); foreach (Creature k in built) if (Wet(k.transform.position)) wrong.Add($"{k.name}: 물속"); int ford = 0; for (int x = 1000; x < 1064; x++) for (int z = 920; z < 980; z++) if (!Wet(new Vector3(x, 0, z))) ford++;
            Debug.Log($"[CreatureCheck] 지역: 서식지 {homes.Length}, 구조물 {built.Length}, 한자리에서 깨어 있을 수 있는 최대 {most}마리, 길목 마른 칸 {ford}"); if (homes.Length < 17) wrong.Add($"서식지가 {homes.Length}곳뿐이다"); if (built.Length < 20) wrong.Add($"구조물이 {built.Length}개뿐이다"); return string.Join(" / ", wrong);
        }
    }
}
