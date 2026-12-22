using RPG.Player;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역을 실제 플레이 상태로 돌려 검사한다: 함교에서 시작해 승강기로 내려와 모든 방을 걸어 보고, 하강 램프로 배 밑에 나갔다 돌아올 수 있는가,
    /// 비상 정착 프로토콜로 거주 모듈이 날아가 땅에 앉고, 문이 순서대로 열려 안으로 걸어 들어갈 수 있는가.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.RegionPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class RegionPlayCheck
    {
        private const string Key = "RPG.RegionPlayCheck";
        private static int step;
        private static float mark;
        private static ShipController ship;
        private static HabModule module;

        static RegionPlayCheck()
        {
            if (SessionState.GetBool(Key, false)) EditorApplication.update += Tick;
        }

        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity");
            SessionState.SetBool(Key, true);
            EditorApplication.EnterPlaymode();
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 2f) return;
            if (step == 0)
            {
                player = Object.FindFirstObjectByType<FirstPersonController>(); body = player.GetComponent<CharacterController>(); ship = Object.FindFirstObjectByType<ShipController>(); module = ship.hab; lift = ship.GetComponentInChildren<ShipLift>();
                Vector3 home = Here; Report("함교 바닥에 서 있다", player.IsGrounded && Mathf.Abs(home.y - ShipAssembler.BridgeFloor) < 0.3f, $"우주선 기준 {home}");
                Report("처음 자세: 램프 닫힘, 모듈은 등에", ship.DoorPhase == 0f && module.State == HabModule.Stage.Docked, "");
                player.enabled = false; ship.rig.StartTest(); lift.Toggle(); Next();
            }
            else if (Time.time - mark > 45f) { Report($"{step}단계 제한 시간", false, $"움직임이 끝나지 않음, 자리 {Here}"); Finish(); }
            else if (step == 1 && !lift.Moving && lift.transform.localPosition.y < 12f) // 비어서 내려간 승강기를 다시 부른다
            {
                Report("승강기 난간이 막고 있다", !Walk(0, 17f, 40) , $"자리 {Here}"); Walk(0, 18.7f); lift.Call(false); Next();
            }
            else if (step == 2 && lift.AtTop && Time.time - mark > 1f) { Report("승강기에 타기", Walk(0, 17f), $"자리 {Here}"); lift.Toggle(); Next(); }
            else if (step == 3 && !lift.Moving && lift.transform.localPosition.y < 12f)
            {
                Report("승강기로 위층에 내려오기", Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < 0.5f, $"{Time.time - mark:F1}초, 자리 {Here}"); Report("승강기에서 걸어 나오기", !Walk(2.2f, 17f, 60) && Walk(0, 18.3f), $"자리 {Here}"); route = 0; Next();
            }
            else if (step == 4) // 방을 돌아다니며 자동문을 지난다. 문이 열릴 시간을 주려고 한 구간씩 쉬어 간다
            {
                if (Time.time - mark < 1.2f) return;
                var (name, x, y, floor) = Route[route]; bool ok = Walk(x, y) && Mathf.Abs(Here.y - floor) < 0.35f; if (name.Length > 0 || !ok) Report($"걸어가기: {(name.Length > 0 ? name : route.ToString())}", ok, $"자리 {Here}{(ok ? "" : ", 가까운 문 " + NearDoor())}");
                mark = Time.time; if (!ok) { Finish(); return; }
                if (++route == Route.Length) { ship.ToggleDoor(); Next(); }
            }
            else if (step == 5 && ship.DoorPhase == 1f)
            {
                Report("하강 램프 내리기", true, $"{Time.time - mark:F1}초, 각 {ship.rampAngle:F1}도");
                bool went = Walk(0, 3.6f) && Walk(0, -7f) && Walk(0, -12f) && Walk(-20f, -12f); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position);
                Report("램프로 배 밑에 내려 밖으로 걸어 나가기", went && Mathf.Abs(gap) < 0.4f, $"땅과의 차이 {gap:F2}m, 자리 {Here}");
                bool back = Walk(0, -12f) && Walk(0, -6f) && Walk(0, 4.5f); Report("램프로 다시 올라오기", back && Mathf.Abs(Here.y - ShipAssembler.LowerFloor) < 0.3f, $"자리 {Here}");
                Report("외부 장비 점검이 끝나 제자리", !ship.rig.Testing && Quaternion.Angle(ship.rig.turrets[0].localRotation, Quaternion.identity) < 0.5f, "");
                Walk(0, -12f); Walk(-20f, -12f); ship.StartDeploy(); Next();
            }
            else if (step == 6 && module.State == HabModule.Stage.Landed)
            {
                float worst = 0f; foreach (var a in module.anchors) { Vector3 f = module.transform.TransformPoint(new Vector3(a.localPosition.x, 0, a.localPosition.z)); worst = Mathf.Max(worst, Mathf.Abs(f.y - Terrain.activeTerrain.SampleHeight(f))); }
                Report("비상 정착: 분리 → 비행 → 착지 → 고정", module.AnchorPhase == 1f && worst < 0.25f, $"{Time.time - mark:F1}초, 발과 땅 차이 최대 {worst:F2}m"); module.ToggleDoor(); Next();
            }
            else if (step == 7 && module.DoorPhase == 1f)
            {
                Report("모듈 문 열기(발판 → 문)", module.RampPhase == 1f, $"{Time.time - mark:F1}초"); Transform h = module.transform; Vector3 M(float z) => h.TransformPoint(new Vector3(0, 0, z));
                body.enabled = false; body.transform.position = new Vector3(M(-13f).x, Terrain.activeTerrain.SampleHeight(M(-13f)) + 0.1f, M(-13f).z); body.enabled = true;
                bool inside = WalkTo(M(-5.3f)); float up = h.InverseTransformPoint(body.transform.position).y; Report("발판으로 거주 모듈에 들어가기", inside && up > 2.2f, $"모듈 기준 {h.InverseTransformPoint(body.transform.position)}"); Next();
            }
            else if (step == 8 && Time.time - mark > 1.2f) { bool deep = WalkTo(module.transform.TransformPoint(new Vector3(0, 0, -3.1f))); Vector3 at = module.transform.InverseTransformPoint(body.transform.position); Report("에어록 안쪽 문을 지나 숙소로", deep && at.y > 2.2f, $"모듈 기준 {at}"); Finish(); }
            else if (step == 7 && module.DoorPhase > 0f && module.RampPhase < 1f) { Report("안전 순서", false, "발판보다 문이 먼저 움직임"); Finish(); }
        }

        private static FirstPersonController player; private static CharacterController body; private static ShipLift lift; private static int route;
        /// <summary>돌아볼 길(Blender 좌표 x, y, 바닥 높이). 이름이 빈 곳은 지나는 점.</summary>
        private static readonly (string name, float x, float y, float floor)[] Route =
        {
            ("동면실 앞", 0, 18.3f, 9.2f), ("동면실", 0, 19.9f, 9.2f), ("", 0, 18.4f, 9.2f), ("승강기 바닥을 밟고 지나기", 0, 17f, 9.42f), ("", 0, 15.85f, 9.3f), ("식당·침상", 0, 14.6f, 9.2f), ("", 0, 11.3f, 9.2f), ("격납고 위 통로", 0, 9.8f, 9.2f),
            ("", -3.2f, 9.7f, 9.2f), ("계단 아래", -3.2f, 3.6f, 5.6f), ("", -1.7f, 3.8f, 5.6f), ("", -1.7f, 9.3f, 5.6f), ("", 0, 9.9f, 5.6f), ("정비소", 0, 12f, 5.6f), ("", 0, 16.2f, 5.6f), ("창고", 0, 18f, 5.6f), ("", 0, 16.2f, 5.6f), ("", 0, 12f, 5.6f), ("", 0, 9.8f, 5.6f), ("", 0, 3.55f, 5.6f),
            ("", 2.8f, 3.55f, 5.6f), ("", 2.8f, -3.75f, 5.6f), ("", 0, -3.8f, 5.6f), ("", 0, -8f, 5.6f), ("동력실 계단", 0, -9.8f, 6.25f), ("동력실", 0, -11.6f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 0, -18.8f, 6.8f), ("재생·수경 구역", 0, -20.8f, 6.8f),
            ("", 0, -18.8f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 0, -11.4f, 6.8f), ("", 0, -8f, 5.6f), ("", 0, -3.8f, 5.6f), ("", 2.8f, -3.75f, 5.6f), ("", 2.8f, 3.55f, 5.6f), ("격납고 램프 앞", 0, 3.7f, 5.6f),
        };

        private static bool failed;
        private static string NearDoor() { ShipDoor best = null; foreach (var d in ship.GetComponentsInChildren<ShipDoor>()) if (best == null || (d.transform.position - body.transform.position).sqrMagnitude < (best.transform.position - body.transform.position).sqrMagnitude) best = d; return $"{best.name} 열림 {best.Phase:F2}, 주변 충돌체 {Physics.OverlapSphere(best.transform.position + Vector3.up, best.reach).Length}개"; }
        private static Vector3 Here => ship.transform.InverseTransformPoint(body.transform.position);
        private static bool Walk(float x, float y, int steps = 1200) => WalkTo(ship.transform.TransformPoint(ShipAssembler.Local(x, y, 0)), steps);
        /// <summary>실제 충돌로 한 걸음씩 걸어 본다.</summary>
        private static bool WalkTo(Vector3 goal, int steps = 1200)
        {
            Physics.SyncTransforms();
            for (int i = 0; i < steps; i++) { Vector3 d = goal - body.transform.position; d.y = 0; if (d.magnitude < 0.2f) return true; body.Move(d.normalized * Mathf.Min(0.06f, d.magnitude) + Vector3.down * 0.08f); }
            return false;
        }

        private static void Next() { step++; mark = Time.time; }
        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[PlayCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            EditorApplication.update -= Tick;
            SessionState.SetBool(Key, false);
            if (Application.isBatchMode) EditorApplication.Exit(failed ? 3 : 0);
            else EditorApplication.ExitPlaymode();
        }
    }
}
