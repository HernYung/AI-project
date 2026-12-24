using System.Collections;
using System.Linq;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>체험 장면을 처음부터 걸어 본다: 모든 방, 승강기와 함교, 옆문, 사격장, 격납고 옆문, 땅의 끝. 실제 충돌로 한 걸음씩 걷고 자리를 옮기지 않는다. 명령줄: -executeMethod RPG.EditorTools.ShowcasePlayCheck.Run</summary>
    public static class ShowcasePlayCheck
    {
        public static void Run() => RunIn("Showcase", ShowcaseBuilder.ScenePath);
        private static ShipController ship; private static CharacterController body; private static bool arrived;
        private static Vector3 Here => ship.transform.InverseTransformPoint(body.transform.position);
        private static string At => $"배 기준 x {-Here.x:F1}, y {-Here.z:F1}, 높이 {Here.y:F1}";

        private static bool Step(Vector3 goal, float far) { Physics.SyncTransforms(); for (int i = 0; i < (int)(far / .06f) + 200; i++) { Vector3 d = goal - body.transform.position; d.y = 0f; if (d.magnitude < .2f) return true; body.Move(d.normalized * Mathf.Min(.06f, d.magnitude) + Vector3.down * .08f); } return false; }
        /// <summary>배 좌표의 점들을 차례로 걷는다. 문이 열릴 시간을 주며, 한 번 막히면 잠깐 기다렸다가 다시 걷는다.</summary>
        private static IEnumerator Go(params (float x, float y)[] way) { arrived = true; foreach (var (x, y) in way) { Vector3 to = ShowcaseBuilder.S(ship.transform, x, y, Here.y); /* 배가 기울어 있어 발 높이에서 잰다 */ bool ok = Step(to, 30f); if (!ok) { yield return 1.3f; ok = Step(to, 30f); } yield return .15f; if (!ok) { arrived = false; yield break; } } }

        internal static IEnumerator Script()
        {
            ship = Object.FindFirstObjectByType<ShipController>(); var player = Object.FindFirstObjectByType<FirstPersonController>(); body = player.GetComponent<CharacterController>(); var arsenal = player.GetComponent<WeaponArsenal>(); var lift = ship.GetComponentInChildren<ShipLift>(); yield return 1f;
            Report("식당 바닥에 서 있다", player.IsGrounded && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .4f, At); Report("배 안에서 헬멧을 벗고 있다", RPG.FirstPerson.SuitHelmet.Bare); Report("총 두 자루를 바로 들고 있다", arsenal.WeaponCount == 2 && arsenal.Current != null, arsenal.Current != null ? arsenal.Current.data.displayName : "맨손");
            var slots = Enumerable.Range(1, 5).Select(i => GameObject.Find(ShowcaseBuilder.SlotName + i)).ToArray(); Report("캐릭터 자리 다섯", slots.All(s => s != null), string.Join(" ", slots.Where(s => s != null).Select(s => s.transform.childCount > 2 ? "있음" : "빔")));
            player.enabled = false; arsenal.Scripted = true; yield return Until(() => !lift.Moving, 20f); Report("승강기가 아래층에서 기다린다", !lift.AtTop && !lift.Moving); yield return Go((0f, 15.85f));
            foreach (var (name, x, y, floor) in RegionPlayCheck.Route) { yield return Go((x, y)); bool ok = arrived && Mathf.Abs(Here.y - floor) < .35f; if (name.Length > 0 || !ok) Report($"걸어가기: {(name.Length > 0 ? name : $"{x}, {y}")}", ok, At); if (!ok) yield break; }
            foreach (var (s, i) in slots.Select((s, i) => (s, i))) { yield return Go((2.4f, 6.6f - 2f * i)); Report($"{i + 1}번 자리 앞에 선다", arrived && Vector3.Distance(body.transform.position, s.transform.position) < 3f, At); }
            yield return Go((2.4f, 3.55f), (-2.15f, 3.55f), (-3.2f, 3.6f), (-3.2f, 9.7f), (0f, 9.8f), (0f, 11.3f), (0f, 14.6f), (0f, 15.85f), (0f, 17f)); Report("계단으로 위층에 돌아와 승강기에 탄다", arrived, At); if (!arrived) yield break;
            lift.Toggle(); yield return .5f; yield return Until(() => !lift.Moving, 20f); yield return 1f; yield return Go((0f, 18.7f)); Report("승강기로 함교에 오른다", arrived && Mathf.Abs(Here.y - ShipAssembler.BridgeFloor) < .35f, At); yield return Go((0f, 17f)); lift.Toggle(); yield return .5f; yield return Until(() => !lift.Moving, 20f); yield return 1f;
            yield return Go((0f, 18.3f), (2.2f, 18.2f), (2.2f, 17.3f), (5.2f, 17.2f)); Report("내려와 에어록에 선다", arrived && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .35f, At); if (!arrived) yield break;
            ship.side.Pad(); yield return .5f; yield return Until(() => ship.side.Open && !ship.side.Moving, 20f); yield return .3f; yield return Go((8.8f, 17.1f), (13f, 17.1f), (18f, 17.1f)); Report("옆문 경사판으로 땅에 내려선다", arrived && Mathf.Abs(body.transform.position.y) < .4f, $"{At}, 땅에서 {body.transform.position.y:F2}m, 문 {ship.side.State}"); if (!arrived) yield break;

            // ---------- 사격장 ----------
            Vector3 line = ShowcaseBuilder.Line; bool there = Step(line, 60f); Report("사격장 사선까지 걷는다", there, $"{body.transform.position}"); var target = Object.FindObjectsByType<RangeTarget>(FindObjectsSortMode.None).Where(t => t.name == "Target_10m").OrderBy(t => t.transform.position.z).First();
            for (int i = 0; i < 2; i++)
            {
                arsenal.Equip(i); yield return .3f; yield return Until(() => !arsenal.Switching, 5f); yield return .8f; float was = target.Taken; int shots = arsenal.Current.ShotsFired; for (int k = 0; k < 14; k++) { arsenal.View.Eye.rotation = Quaternion.LookRotation(target.transform.position + Vector3.up * 1.15f - arsenal.View.Eye.position); arsenal.ScriptFire = k % 2 == 0; yield return .12f; } arsenal.ScriptFire = false; yield return .5f;
                Report($"{arsenal.Current.data.displayName}: 10m 과녁에 맞는다", target.Taken > was, $"{arsenal.Current.ShotsFired - shots}발, 피해 {target.Taken - was:F0}"); int left = arsenal.Ammo(arsenal.Current.data.ammo); arsenal.Reload(); yield return 4.5f; Report($"{arsenal.Current.data.displayName}: 장전해도 예비 탄이 모자라지 않는다", arsenal.Current.Rounds > 0 && arsenal.Ammo(arsenal.Current.data.ammo) >= 200, $"탄창 {arsenal.Current.Rounds}, 예비 {left} → {arsenal.Ammo(arsenal.Current.data.ammo)}");
            }
            for (int k = 0; k < 160 && arsenal.Current.Rounds > 0; k++) { arsenal.ScriptFire = k % 2 == 0; yield return .1f; } arsenal.ScriptFire = false; yield return .5f; int dry = arsenal.Current.Rounds; bool idle = !arsenal.Current.Reloading; arsenal.ScriptFire = true; yield return .15f; arsenal.ScriptFire = false; bool loads = arsenal.Current.Reloading; yield return 4.5f;
            Report("탄창이 빈 채로 방아쇠를 다시 당기면 장전한다", dry == 0 && idle && loads && arsenal.Current.Rounds > 0, $"남은 탄 {dry}, 당기기 전 장전 안 함 {idle}, 당긴 뒤 장전 {loads}, 끝난 뒤 {arsenal.Current.Rounds}발");
            Report("과녁이 거리마다 있다", Object.FindObjectsByType<RangeTarget>(FindObjectsSortMode.None).Length >= 10, $"{Object.FindObjectsByType<RangeTarget>(FindObjectsSortMode.None).Length}개");

            // ---------- 땅의 끝: 여덟 쪽으로 끝까지 걸어도 떨어지거나 나가지 않는다 ----------
            float low = 9f, far = 0f; for (int i = 0; i < 8; i++) { Vector3 way = Quaternion.Euler(0f, i * 45f + 11f, 0f) * Vector3.forward; for (int k = 0; k < 9; k++) { Step(body.transform.position + way * 30f, 30f); low = Mathf.Min(low, body.transform.position.y); far = Mathf.Max(far, Mathf.Max(Mathf.Abs(body.transform.position.x), Mathf.Abs(body.transform.position.z))); yield return null; } }
            Report("여덟 쪽으로 끝까지 걸어도 떨어지거나 밖으로 나가지 않는다", low > -1f && far < 226f, $"가장 낮은 높이 {low:F1}m, 가장 먼 곳 {far:F0}m");

            // ---------- 되돌아오기와 메뉴 ----------
            Stand(new Vector3(-24f, 0f, -17f)); yield return .3f; yield return Go((18f, 17.1f), (13f, 17.1f), (8.8f, 17.1f), (5.2f, 17.2f), (2.2f, 17.3f)); Report("옆문으로 다시 배에 들어온다", arrived && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .35f, At);
            ship.ToggleDoor(); yield return .5f; yield return Until(() => !ship.DoorMoving, 20f); Stand(ShowcaseBuilder.S(ship.transform, -24f, -3f, 6.2f)); yield return .5f; yield return Go((-18f, -3f), (-7f, -3f), (-2f, -3f)); Report("격납고 옆문으로 걸어 들어온다", arrived && Mathf.Abs(Here.y - ShipAssembler.LowerFloor) < .35f, $"{At}, 경사판 {ship.rampAngle:F0}도"); yield return Go((-7f, -3f), (-18f, -3f)); Report("격납고 옆문으로 걸어 나간다", arrived, At);
            Vector3 home = body.transform.position; Stand(new Vector3(0f, -60f, 0f)); yield return 1f; Report("땅 밑으로 빠지면 처음 자리로 돌아온다", Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .5f, At);
            GameMenu.Pause(); yield return null; Report("메뉴가 열리고 커서가 풀린다", GameMenu.Open && UiFocus.Busy && Cursor.lockState == CursorLockMode.None && GameMenu.Items.Count == 0); GameMenu.Resume(); yield return null; Report("메뉴가 닫힌다", !GameMenu.Open);

            // ---------- 일어서기: 코에서 떨어진 파편은 땅에 남는다 ----------
            Stand(new Vector3(-24f, 0f, -17f)); if (ship.WantOpen) ship.ToggleDoor(); yield return .5f; yield return Until(() => !ship.DoorMoving && ship.DoorPhase <= 0f, 30f); ship.Repair("Pod");
            var bits = Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(r => r.name.StartsWith("Dmg_Debris")).ToArray(); var at = bits.Select(r => r.bounds.center).ToArray(); Vector3 nose = ShowcaseBuilder.S(ship.transform, 0f, 26f, 9f); bool rises = ship.ToggleGear(); yield return .5f; yield return Until(() => !ship.GearMoving && ship.Gear >= 1f, 120f);
            float up = ShowcaseBuilder.S(ship.transform, 0f, 26f, 9f).y - nose.y, moved = bits.Length == 0 ? 99f : bits.Select((r, i) => Vector3.Distance(r.bounds.center, at[i])).Max();
            Report("배가 다리로 일어선다", rises && ship.Gear >= 1f && up > 1f, $"코가 {up:F1}m 올라감"); Report("일어선 뒤에도 파편은 땅에 남는다", bits.Length >= 2 && bits.All(r => r.gameObject.activeInHierarchy) && moved < .02f, $"{bits.Length}개, 움직인 거리 {moved:F2}m");
        }
    }
}
