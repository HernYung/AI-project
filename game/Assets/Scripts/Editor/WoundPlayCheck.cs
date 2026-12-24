using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RPG.Creatures;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검: 총상. 종마다 부위마다 한 발씩 맞혀 무슨 일이 일어나는지 보고, 규칙이 지켜지는지 따진다. 표는 로그의 [WoundTable] 줄이다.</summary>
    public static class WoundPlayCheck
    {
        [MenuItem("RPG/점검/총상")] public static void Run() => CheckKit.Run("Wound", () => MakePlayer(new Vector3(0f, .05f, -380f), 0f, PlayerKit.Arms.Owned));

        private sealed class Case { public string gun, id, spot; public Creature c; public float start, died = -1f, pace = 1f, grip = 1f; public string first; }
        private static readonly (string id, float damage, float speed)[] Guns = { ("pistol", 28, 520), ("rifle", 26, 850), ("marksman", 70, 950), ("rail", 190, 2600), ("pellet", 13, 380) };
        private static readonly string[] Spots = { "머리", "심장", "가슴", "배", "다리", "날개", "정면가슴" };

        /// <summary>그 자리를 맞히는 한 발을 만든다. 없는 자리면 false.</summary>
        private static bool Hit(Creature c, string spot, (string id, float damage, float speed) gun)
        {
            Vector3 way = spot == "정면가슴" ? -c.Mover.Heading : Vector3.Cross(Vector3.up, c.Mover.Heading); Creature.Zone want = spot switch { "머리" => Creature.Zone.Head, "배" => Creature.Zone.Gut, "다리" => Creature.Zone.Leg, "날개" => Creature.Zone.Wing, _ => Creature.Zone.Chest };
            Collider part = c.body.parts.FirstOrDefault(p => c.ZoneAt(p) == want) ?? (want == Creature.Zone.Chest ? c.body.parts.FirstOrDefault(p => c.ZoneAt(p) == Creature.Zone.Gut) : null); if (part == null) return false; Vector3 at = spot == "심장" ? c.body.Chest - way * .2f : spot.Contains("가슴") ? c.body.Chest + Vector3.up * (c.data.radius * .5f) - way * .2f : part.bounds.center;
            c.Shot(new DamageInfo { amount = gun.damage, type = DamageType.Pierce, point = at, direction = way }, part, gun.damage * gun.speed / 500f, true, out _); return true;
        }

        internal static IEnumerator Script()
        {
            var kinds = AssetDatabase.FindAssets("t:CreatureData").Select(g => AssetDatabase.LoadAssetAtPath<CreatureData>(AssetDatabase.GUIDToAssetPath(g))).Where(d => d.prefab != null && d.prefab.GetComponent<HiveStructure>() == null).GroupBy(d => d.id).Select(g => g.First()).OrderBy(d => d.id).ToArray();
            var all = new List<Case>(); Report("생물을 찾았다", kinds.Length >= 15, $"{kinds.Length}종");
            foreach (var gun in Guns)
            {
                var now = new List<Case>(); int n = 0;
                foreach (CreatureData d in kinds) foreach (string spot in Spots) { Vector3 at = new Vector3(-330f + n % 16 * 44f, .05f + (d.flies ? 8f : 0f), 40f + n / 16 * 40f); n++; now.Add(new Case { gun = gun.id, id = d.id, spot = spot, c = CreatureWorld.Spawn(d, at, 180f) }); }
                yield return .3f; for (int i = now.Count - 1; i >= 0; i--) { Case k = now[i]; k.c.Unbury(); if (!Hit(k.c, k.spot, gun)) { Object.Destroy(k.c.gameObject); now.RemoveAt(i); continue; } k.start = Time.time; k.first = k.c.LastWound; k.pace = k.c.Pace; k.grip = k.c.Grip; if (k.c.Dead) k.died = 0f; }
                Time.timeScale = 4f; float end = Time.time + 30f; while (Time.time < end) { foreach (Case k in now) if (k.died < 0f && k.c != null && k.c.Dead) k.died = Time.time - k.start; yield return null; } Time.timeScale = 1f;
                foreach (Case k in now) { Debug.Log($"[WoundTable]|{k.gun}|{k.id}|{k.spot}|{k.first}|{(k.died >= 0f ? k.died.ToString("F1") : "생존")}|{(k.c != null ? k.c.Health / k.c.data.health : 0f):F2}|{k.pace:F2}"); if (k.c != null) Object.Destroy(k.c.gameObject); } all.AddRange(now); yield return .2f;
            }

            Case Of(string gun, string id, string spot) => all.First(k => k.gun == gun && k.id == id && k.spot == spot); string Say(Case k) => $"{k.first}, {(k.died >= 0f ? $"{k.died:F1}초 뒤 죽음" : "살아 있음")}, 걸음 {k.pace:F2}";
            void Must(string what, string gun, string id, string spot, System.Func<Case, bool> ok) { Case k = Of(gun, id, spot); Report(what, ok(k), Say(k)); }
            Must("권총도 추적자 머리는 한 발", "pistol", "wild_stalker", "머리", k => k.died == 0f); Must("소총은 전사체 머리 한 발", "rifle", "hive_warrior", "머리", k => k.died == 0f); Must("추적자 심장은 한 발에 쓰러진다", "rifle", "wild_stalker", "심장", k => k.died == 0f);
            Must("추적자 가슴 한 발은 몇 초 뒤에 죽는다", "rifle", "wild_stalker", "가슴", k => k.died > .3f && k.died < 10f); Must("다리 한 발은 바로 죽지 않고 절뚝인다", "rifle", "wild_stalker", "다리", k => k.died != 0f && k.pace < .8f);
            Must("날개를 맞은 가오리는 떨어진다", "marksman", "wild_skyray", "날개", k => k.died >= 0f || k.pace < .9f); Must("공성체 정면은 소총을 튕긴다", "rifle", "hive_siege", "정면가슴", k => k.first == "튕김" && k.died < 0f); Must("공성체 정면도 레일은 뚫는다", "rail", "hive_siege", "정면가슴", k => k.first != "튕김");
            Must("정글폭군 머리는 권총을 튕긴다", "pistol", "wild_apex", "머리", k => k.first == "튕김"); Must("정글폭군 머리도 지정사수는 한 발", "marksman", "wild_apex", "머리", k => k.died == 0f); Must("지휘체 머리는 권총에 즉사하지 않는다", "pistol", "hive_overseer", "머리", k => k.died != 0f);

            Must("공성체도 옆에서 레일로 심장을 맞히면 한 발", "rail", "hive_siege", "심장", k => k.died == 0f); Case weak = Of("pistol", "wild_stalker", "가슴"), strong = Of("rifle", "wild_stalker", "가슴"); Report("소총 상처가 권총보다 빨리 죽인다", strong.died < weak.died, $"소총 {strong.died:F1}초, 권총 {weak.died:F1}초");

            // 진짜 탄: 발사부터 맞기까지
            if (Ballistics.I == null) Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab)); yield return .2f;
            WeaponData rifle = AssetDatabase.FindAssets("t:WeaponData").Select(g => AssetDatabase.LoadAssetAtPath<WeaponData>(AssetDatabase.GUIDToAssetPath(g))).First(w => w.id == "rifle_gauss"); CreatureData dog = kinds.First(d => d.id == "wild_stalker"); Vector3 spotAt = new Vector3(200f, .05f, -100f);
            Creature one = CreatureWorld.Spawn(dog, spotAt, 90f); yield return .3f; Vector3 head = one.body.parts.First(p => one.ZoneAt(p) == Creature.Zone.Head).bounds.center; Ballistics.I.Fire(rifle, head + Vector3.back * 20f, Vector3.forward, head + Vector3.back * 20f, Man.gameObject); yield return .3f; Report("날아간 소총탄이 머리를 뚫으면 한 발에 죽는다", one.Dead, one.LastWound);
            one = CreatureWorld.Spawn(dog, spotAt + Vector3.right * 30f, 90f); yield return .3f; Collider leg = one.body.parts.Where(p => one.ZoneAt(p) == Creature.Zone.Leg).OrderBy(p => p.bounds.center.y).First(); Vector3 shin = leg.bounds.center; Ballistics.I.Fire(rifle, shin + Vector3.back * 20f, Vector3.forward, shin + Vector3.back * 20f, Man.gameObject); yield return .1f; Report("날아간 탄이 다리 아래쪽에 맞으면 죽지 않고 절뚝인다", one.Pace < .9f && !one.Dead && one.LastWound == "다리", $"{one.LastWound}, 걸음 {one.Pace:F2}, 피 {one.Health / one.data.health:F2}");

            // 플레이어의 부상
            PlayerHealth me = PlayerHealth.I; var feet = me.transform.position; var foe = new GameObject("Shooter"); foe.transform.position = feet + Vector3.forward * 30f; float tall = Man.GetComponent<CharacterController>().height;
            float Strike(float high, float side, float amount) { me.Heal(1e5f); float was = me.Health; me.TakeDamage(new DamageInfo { amount = amount, type = DamageType.Pierce, point = feet + Vector3.up * (high * tall) + Vector3.right * side - Vector3.forward * -.2f, direction = Vector3.back, source = foe }); return was - me.Health; }
            RPG.Growth.StatSheet sheet = RPG.Growth.StatSheet.Player; float head2 = Strike(.95f, 0f, 20f); Report("플레이어: 머리를 맞으면 가장 아프다", me.LastZone == PlayerHealth.Zone.Head && head2 > 30f, $"{me.LastZone}, {head2:F0}"); me.Treat(); me.Treat();
            float leg2 = Strike(.25f, 0f, 26f); Report("플레이어: 다리를 맞으면 느려진다", me.LastZone == PlayerHealth.Zone.Leg && sheet[RPG.Growth.Stat.MoveSpeed] < .9f && leg2 < 20f, $"{me.LastZone}, 걸음 {sheet[RPG.Growth.Stat.MoveSpeed]:F2}, {leg2:F0}");
            Strike(.75f, .28f, 26f); Report("플레이어: 팔을 맞으면 조준이 흔들린다", me.LastZone == PlayerHealth.Zone.Arm && sheet[RPG.Growth.Stat.Sway] > 1.2f, $"{me.LastZone}, 흔들림 {sheet[RPG.Growth.Stat.Sway]:F2}"); string saved = me.Capture(); me.Treat(); me.Treat(); Report("플레이어: 치료하면 부상이 낫는다", !me.Wounded && Mathf.Approximately(sheet[RPG.Growth.Stat.MoveSpeed], 1f), $"피 {me.Bleeding:F2}, 다리 {me.LegHurt:F2}, 팔 {me.ArmHurt:F2}");
            me.Restore(saved); Report("플레이어: 부상도 저장된다", me.LegHurt > .3f && me.ArmHurt > .3f && sheet[RPG.Growth.Stat.MoveSpeed] < .9f, saved); me.Restore("80"); Report("플레이어: 부상이 없던 예전 저장도 열린다", !me.Wounded && Mathf.Approximately(me.Health, 80f), me.Capture());
            Strike(.75f, 0f, 14f); float light = me.Bleeding; yield return 6f; Report("플레이어: 얕은 피는 저절로 멎는다", light > 0f && me.Bleeding <= .2f, $"{light:F2} → {me.Bleeding:F2}");
            Strike(.75f, 0f, 30f); float deep = me.Bleeding, hp0 = me.Health; yield return 6f; Report("플레이어: 깊은 상처는 저절로 멎지 않는다", me.Bleeding > 1f && me.Health < hp0 - 5f, $"{deep:F2} → {me.Bleeding:F2}, 체력 {hp0:F0} → {me.Health:F0}"); me.Treat(); yield return 4f; Report("플레이어: 피가 멎으면 다시 낫는다", me.Health > hp0 - 9f, $"{me.Health:F0}");
            var walk = Man.GetComponent<RPG.Player.FirstPersonController>(); string stand = walk.Capture(); Strike(.75f, 0f, 40f); float open = me.Bleeding; walk.Restore(stand.Replace("\"low\":false", "\"low\":true")); bool low = walk.Crouching; float until = Time.time + 9f; bool pressed = false; while (Time.time < until && me.Bleeding > 0f) { pressed |= me.Pressing; yield return null; }
            Report("플레이어: 웅크려 누르면 깊은 상처도 멎는다", low && pressed && open > 1f && me.Bleeding <= 0f, $"웅크림 {low}, 누름 {pressed}, {open:F2} → {me.Bleeding:F2}, 체력 {me.Health:F0}"); walk.Restore(stand);
            Strike(.95f, 0f, 1f); me.Treat(); me.Treat(); Object.Destroy(foe);
        }
    }
}
