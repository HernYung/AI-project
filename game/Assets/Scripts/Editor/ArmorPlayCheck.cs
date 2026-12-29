using System.Collections;
using System.Linq;
using RPG.Coop;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Items;
using RPG.Player;
using RPG.Story;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>강화복(SYS-0014): 광석으로 깨우고, 입고, 걸어 나와 배 안을 지나고, 총을 쥐고, 밖에서 숨 쉬고, 정비대에서만 벗는다. RPG_PHOTOS=1이면 사진을 남긴다.</summary>
    public static class ArmorPlayCheck
    {
        private static ShipController ship; private const float FL = ShipAssembler.LowerFloor, FU = ShipAssembler.UpperFloor;
        [MenuItem("RPG/점검/강화복")] public static void Run() => CheckKit.Run("Armor", () =>
        {
            GameObject go = Prop($"{ShipAssembler.Dir}/Ship.prefab", Vector3.zero); ship = go.GetComponent<ShipController>(); MakePlayer(go.transform.TransformPoint(ShipAssembler.Local(1.4f, -2.35f, FL + .08f)), 0f, PlayerKit.Arms.Owned);
            GameObject mast = Box("Relay", new Vector3(150f, 1f, 150f), Vector3.one, new Color32(120, 120, 120, 255)); mast.name = WreckPlacer.NearName; VehicleAssembler.Park(ship); StorySetup.Place(ship, new Vector3(150f, 0f, 150f), new Vector3(0f, 25f, -290f)); SkySetup.Rooms(ship); SaveSetup.Bake(go.scene);
        });
        private static Vector3 At(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
        private static float Yaw(float dx, float dy) { Vector3 v = ship.transform.TransformDirection(UseSetup.Way(dx, dy)); return Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg; }
        private static Vector3 Blend(Vector3 p) { Vector3 q = ship.transform.InverseTransformPoint(p); return new Vector3(-q.x, -q.z, q.y); }

        /// <summary>몸통 충돌체를 밀어 길을 따라간다. 막힌 자리를 돌려준다.</summary>
        private static IEnumerator Walk(string what, params (float x, float y, float z)[] way)
        {
            var c = Man.GetComponent<CharacterController>(); string stuck = null;
            foreach (var p in way)
            {
                Vector3 to = At(p.x, p.y, p.z); float end = Time.time + 9f; bool there = false;
                while (Time.time < end) { Vector3 d = to - Man.position; d.y = 0f; if (d.magnitude < .15f) { there = true; break; } c.Move(Vector3.ClampMagnitude(d, 3f * Time.deltaTime) + Vector3.down * 2f * Time.deltaTime); yield return null; }
                if (!there) { stuck = $"({p.x}, {p.y})로 가다 {Blend(Man.position)}에서 막힘: " + string.Join(", ", Physics.OverlapCapsule(Man.position + Vector3.up * .7f, Man.position + Vector3.up * 1.6f, c.radius + .12f, ~0, QueryTriggerInteraction.Ignore).Where(o => !o.transform.IsChildOf(Man)).Select(o => o.name).Take(5)); break; }
            }
            Report(what, stuck == null, stuck ?? "");
        }
        private static void Look(float pitch) { Transform e = Camera.main.transform; Man.GetComponent<FirstPersonController>().enabled = false; e.localRotation = Quaternion.Euler(pitch, 0f, 0f); }
        private static void Free() => Man.GetComponent<FirstPersonController>().enabled = true;

        internal static IEnumerator Script()
        {
            var film = Object.FindFirstObjectByType<Opening>(); if (film != null) { film.Skip(); yield return .6f; } ship = Object.FindFirstObjectByType<ShipController>(); ArmorDock dock = Object.FindFirstObjectByType<ArmorDock>(); WeaponArsenal arms = Man.GetComponent<WeaponArsenal>(); var c = Man.GetComponent<CharacterController>(); var legs = Man.GetComponent<FirstPersonController>();
            Report("정비대에 강화복이 꺼진 채 서 있다", dock != null && dock.Now == ArmorDock.State.Cold && dock.suit.activeSelf && !PowerSuit.Worn && !dock.lights.enabled); if (dock == null) yield break; BodySuit.Set(false); Inventory bag = Inventory.I; ItemData ore = Of("ore_crystal"); bag.Store.Remove(ore, bag.Store.Count(ore));
            Vector3 view = At(1.5f, -4.0f, FL + 1.75f), body = At(4.5f, -2.35f, FL + 1.3f); Stand(At(1.0f, .6f, FL + .05f), Yaw(1f, -1f)); yield return .6f; Report("광석이 없으면 깨우지 못한다", !dock.CanInteract, dock.Prompt); yield return LockPlayCheck.Shot("armor_cold", view, body, 58f); yield return LockPlayCheck.Shot("armor_bay", At(-3.4f, -3.0f, FL + 1.8f), At(4.4f, -2.3f, FL + 1.4f), 70f);
            bag.Store.Add(ore, dock.cost + 2); yield return .2f; int had = bag.Store.Count(ore); Report("광석이 있으면 깨울 수 있다", dock.CanInteract, dock.Prompt); dock.Interact(null); yield return 1.2f; Report("서랍이 나와 광석을 받는다", dock.ore.activeSelf && bag.Store.Count(ore) == had - dock.cost); yield return LockPlayCheck.Shot("armor_feed", At(2.9f, -3.9f, FL + 1.6f), At(4.55f, -3.25f, FL + 1.05f), 44f);
            yield return Until(() => dock.Now == ArmorDock.State.Ready, 9f); yield return .5f; Report("깨어나 불이 켜진다", dock.Now == ArmorDock.State.Ready && dock.lights.enabled && StoryEvents.Has("armor.awake")); yield return LockPlayCheck.Shot("armor_awake", view, body, 58f);

            // ---------- 입기 ----------
            float tall = c.height, eye = Camera.main.transform.localPosition.y; Stand(At(3.1f, -2.35f, FL + .05f), Yaw(1f, 0f)); yield return .3f; Report("입기 전 안내", dock.CanInteract, dock.Prompt); dock.Interact(null); yield return Until(() => !dock.Changing, 9f); yield return .3f;
            Report("입으면 정비대가 비고 키가 커진다", PowerSuit.Worn && dock.Away && !dock.suit.activeSelf && c.height > tall + .25f && Camera.main.transform.localPosition.y > eye + .25f, $"키 {c.height:F2}, 눈 {Camera.main.transform.localPosition.y:F2}, 반폭 {c.radius:F2}"); Report("점프슈트 위에 입어 우주복은 그대로 걸려 있다", !BodySuit.Worn && BodySuit.Sealed);
            Report("몸과 팔이 강화복이다", Man.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(r => r.enabled && r.gameObject.activeInHierarchy && r.sharedMesh.name.StartsWith("Suit_Body")) && Man.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(r => r.enabled && r.gameObject.activeInHierarchy && r.sharedMaterial.name.StartsWith("M_Suit_Arms"))); yield return LockPlayCheck.Shot("armor_first");
            yield return Walk("정비대에서 걸어 나온다", (1.6f, -2.35f, FL)); yield return LockPlayCheck.Shot("armor_empty", view, body, 58f); Stand(At(-1.0f, -3.0f, FL + .05f), Yaw(0f, 1f)); yield return .8f; yield return LockPlayCheck.Shot("armor_look"); foreach (float p in new[] { 35f, 60f, 82f }) { Look(p); yield return .4f; yield return LockPlayCheck.Shot("armor_down" + p); } Look(0f); Free();

            // ---------- 쥐기 ----------
            arms.Allowed = null; for (int i = 0; i < arms.WeaponCount; i++)
            {
                string id = arms.WeaponAt(i).id; if (!new[] { "pistol_gauss", "rifle_gauss", "shotgun_breach", "sniper_rail" }.Contains(id)) continue; int k = i; arms.Equip(k); arms.SetRounds(k, arms.WeaponAt(k).magazine); yield return Until(() => arms.Index == k && !arms.Switching, 4f); yield return .6f; yield return LockPlayCheck.Shot("armor_gun_" + id); arms.Scripted = true; arms.ScriptAim = true; yield return 1.2f; yield return LockPlayCheck.Shot("armor_aim_" + id); arms.ScriptAim = false; arms.Scripted = false;
                Report("무거운 총도 받쳐 준다: " + id, BodySuit.Burden(arms.WeaponAt(k)) == 0f && StatSheet.Player[Stat.Recoil] < .8f);
            }
            arms.EquipBare(); yield return .8f; WristTerminal wrist = Man.GetComponent<WristTerminal>(); yield return Tap(UnityEngine.InputSystem.Key.Tab); yield return .9f; Report("손목 단말기를 든다", wrist.Raised); yield return LockPlayCheck.Shot("armor_wrist"); yield return Tap(UnityEngine.InputSystem.Key.Tab); yield return 1.2f;

            // ---------- 달리는 박자 ----------
            var gait = Man.GetComponentInChildren<PlayerBody>(); foreach (var (what, pace, slow, quick) in new[] { ("걷기", 3.6f, 1.9f, 2.5f), ("달리기", 5.28f, 2.3f, 2.9f) }) { float beat = gait.Beat(pace); Report($"{what} 박자가 무겁다", beat > slow && beat < quick, $"{pace:F2}m/s에 1초 {beat:F2}걸음, 한 걸음 {pace / beat:F2}m"); }
            legs.enabled = true; Stand(At(0f, -9.2f, FL + .05f), Yaw(0f, 1f)); yield return .3f; Transform[] foot = Man.GetComponentsInChildren<SkinnedMeshRenderer>(true).First(r => r.sharedMesh != null && r.sharedMesh.name.StartsWith("Suit_Body")).bones.Where(b => b != null && b.name.StartsWith("Foot_")).Take(2).ToArray();
            float went = 0f, slid = 0f, held = 0f; if (foot.Length == 2)
            {
                Press(UnityEngine.InputSystem.Key.W, UnityEngine.InputSystem.Key.LeftShift); yield return .6f; Vector3[] was = foot.Select(t => t.position).ToArray(); Vector3 m = Man.position; var steps = new System.Collections.Generic.List<(float y, float v)>(); for (float end = Time.time + .7f; Time.time < end;) { yield return null; for (int k = 0; k < 2; k++) { Vector3 d = foot[k].position - was[k]; d.y = 0f; steps.Add((foot[k].position.y, d.magnitude / Mathf.Max(Time.deltaTime, 1e-4f))); was[k] = foot[k].position; } held += Time.deltaTime; went = (Man.position - m).magnitude; } float ground = steps.Min(q => q.y) + .035f; slid = steps.Where(q => q.y < ground).Average(q => q.v);
                Debug.Log($"[Armor] 달리기 {went / held:F2}m/s, 땅을 디딘 발이 끌린 빠르기 {slid:F2}m/s"); Press(); yield return .5f; Stand(At(0f, -9.2f, FL + .05f), Yaw(0f, 1f)); yield return .3f; Press(UnityEngine.InputSystem.Key.W, UnityEngine.InputSystem.Key.LeftShift); yield return .55f; Time.timeScale = .06f;
                for (int k = 0; k < 8; k++) { Vector3 p = Man.position; yield return LockPlayCheck.Shot($"armor_run{k}", p + ship.transform.TransformVector(ShipAssembler.Local(-3.6f, .4f, 1.25f)), p + Vector3.up * 1.1f, 46f); for (float w = Time.time + .06f; Time.time < w;) yield return null; } Time.timeScale = 1f; Press(); yield return .4f;
            }
            Report("달려 본다", went > 2.5f, $"{went:F1}m, 발 뼈 {foot.Length}");

            // ---------- 막히는 것과 되는 것 ----------
            var rover = Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None).First(v => v.name.Contains("rover")); rover.Board(legs, Man.GetComponent<RPG.Interaction.Interactor>()); yield return .3f; Report("차에는 타지 못한다", PlayerState.Riding == null); var rack = Object.FindObjectsByType<SuitBay>(FindObjectsSortMode.None).First(b => b.Mine); Report("우주복 걸이는 쓰지 못한다", !rack.CanInteract && rack.suit.activeSelf, rack.Prompt); Report("시술 캡슐에 알린다", GrowthCapsule.Suit != null && GrowthCapsule.Suit.On);
            yield return Walk("격납고를 지나 정비소로 들어간다(차 왼쪽)", (-2.2f, 1.5f, FL), (-2.2f, 8.75f, FL), (0f, 8.9f, FL), (0f, 9.6f, FL), (0f, 12.5f, FL), (0f, 15f, FL)); Stand(At(1.4f, 1.0f, FL + .05f), Yaw(0f, 1f)); yield return .3f; yield return Walk("차 오른쪽으로도 지나간다", (2.22f, 3.0f, FL), (2.22f, 8.6f, FL), (.4f, 8.8f, FL));
            foreach (var (x, y, z, n) in new[] { (0f, 12.5f, FL, "정비소"), (0f, 15.6f, FU, "위층 복도"), (0f, 18.8f, 18.9f, "함교") }) { Stand(At(x, y, z + .05f)); yield return .3f; Report("설 수 있다: " + n, !Physics.CheckCapsule(Man.position + Vector3.up * (c.radius + .12f), Man.position + Vector3.up * (c.height - c.radius), c.radius * .95f, ~(1 << Man.gameObject.layer), QueryTriggerInteraction.Ignore) || Physics.OverlapCapsule(Man.position + Vector3.up * (c.radius + .12f), Man.position + Vector3.up * (c.height - c.radius), c.radius * .95f, ~0, QueryTriggerInteraction.Ignore).All(o => o.transform.IsChildOf(Man)), string.Join(", ", Physics.OverlapCapsule(Man.position + Vector3.up * (c.radius + .12f), Man.position + Vector3.up * (c.height - c.radius), c.radius * .95f, ~0, QueryTriggerInteraction.Ignore).Where(o => !o.transform.IsChildOf(Man)).Select(o => o.name).Take(4))); }

            // ---------- 밖 ----------
            Stand(At(2.6f, -2.35f, FL + .05f), Yaw(1f, 0f)); yield return .3f; ship.ToggleDoor(); yield return Until(() => ship.DoorPhase >= 1f, 45f); Report("입은 채 감압하고 나간다", ship.cargo.Vented && ship.DoorPhase >= 1f); yield return Walk("정비대 앞에서 옆문 경사판으로 걸어 나간다", (0f, -2.9f, FL), (-3.0f, -3.9f, FL), (-6.4f, -3.9f, FL)); Stand(At(2.6f, -2.35f, FL + .05f), Yaw(1f, 0f)); float life = PlayerHealth.I.Health; yield return 5f; Report("공기가 없어도 숨 쉰다", PlayerHealth.I.Health >= life - .01f && !PlayerState.Down, $"{life:F0}→{PlayerHealth.I.Health:F0}"); dock.Interact(null); yield return .5f; Report("공기 없는 곳에서는 벗지 않는다", PowerSuit.Worn && !dock.Changing);
            // 떠나 있는 동안의 저장
            string state = dock.Capture(); dock.Restore("{\"awake\":true,\"away\":false}"); yield return .2f; bool off = !PowerSuit.Worn && dock.suit.activeSelf; dock.Restore(state); yield return .2f; Report("입은 채 저장하고 불러온다", off && PowerSuit.Worn && !dock.suit.activeSelf); ship.ToggleDoor(); yield return Until(() => ship.cargo.Ready, 45f); yield return .5f;

            // ---------- 함께 하는 사람이 보는 모습 ----------
            CoopMan mate = CoopMan.Pose(At(0f, -5.4f, FL + .03f), Yaw(-1f, 0f), true); yield return .6f; Report("남의 눈에도 강화복이다", mate.GetComponentsInChildren<SkinnedMeshRenderer>().Any(r => r.sharedMesh.name.StartsWith("Suit_Body")));
            Vector3 m0 = At(0f, -5.4f, FL + 1.15f); yield return LockPlayCheck.Shot("armor_mate", At(-3.0f, -4.4f, FL + 1.6f), m0, 48f); mate.Pose(true, Enumerable.Range(0, arms.WeaponCount).First(i => arms.WeaponAt(i).id == "rifle_gauss"), true); yield return .8f; yield return LockPlayCheck.Shot("armor_mate_rifle", At(-2.4f, -3.6f, FL + 1.7f), m0 + Vector3.up * .3f, 44f); Object.Destroy(mate.gameObject);

            // ---------- 벗기 ----------
            Stand(At(3.0f, -2.35f, FL + .05f), Yaw(1f, 0f)); yield return .3f; Report("정비대에서 벗을 수 있다", dock.CanInteract, dock.Prompt); dock.Interact(null); yield return Until(() => !dock.Changing, 9f); yield return 1.4f; Report("벗으면 점프슈트로 돌아오고 강화복이 선다", !PowerSuit.Worn && !BodySuit.Worn && dock.suit.activeSelf && Mathf.Abs(c.height - tall) < .01f && Mathf.Abs(Camera.main.transform.localPosition.y - eye) < .02f && Mathf.Approximately(StatSheet.Player[Stat.MoveSpeed], 1f)); yield return LockPlayCheck.Shot("armor_back");
            dock.Interact(null); yield return Until(() => !dock.Changing, 9f); Report("다시 입을 때는 광석이 들지 않는다", PowerSuit.Worn && bag.Store.Count(ore) == had - dock.cost);
        }
    }
}
