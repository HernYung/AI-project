using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역을 실제 플레이 상태로 돌려 검사한다: 함교에서 시작해 승강기로 내려와 모든 방을 걸어 보고, 하강 램프로 배 밑에 나갔다 돌아올 수 있는가,
    /// 비상 정착 프로토콜로 거주 모듈이 날아가 땅에 앉고, 문이 순서대로 열려 안으로 걸어 들어갈 수 있는가,
    /// 옆 에어록 승강판으로 땅에 내렸다 올라올 수 있는가, 차 세 대를 격납고에서 램프로 몰고 나갈 수 있는가.
    /// 끝으로 고친 버그를 되짚는다: 방 비침, 램프와 모듈 밑의 사람, 움직이는 승강기에서 뛰기, 점프 높이, 열린 창, 차에서 쓰러지기, 지도 끝.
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
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); foreach (var o in Object.FindObjectsByType<RPG.Story.Opening>(FindObjectsSortMode.None)) o.play = false; // 오프닝은 StoryPlayCheck가 본다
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
                var probes = ship.GetComponentsInChildren<ReflectionProbe>(true); int baked = System.Array.FindAll(probes, p => p.customBakedTexture != null).Length; Report("방마다 구운 비침이 장면에 남아 있다", probes.Length > 0 && baked == probes.Length, $"{baked}/{probes.Length}");
                DryFloors(); var moving = Object.FindObjectsByType<RPG.Machines.PartMotion>(FindObjectsInactive.Include, FindObjectsSortMode.None); var lost = System.Array.FindAll(moving, m => m.Unlinked() != null); Report("장면의 움직이는 부품이 모두 이어져 있다", moving.Length > 0 && lost.Length == 0, $"{moving.Length}개 확인. {string.Join(", ", System.Array.ConvertAll(lost, m => m.name + " " + m.Unlinked()))}"); player.enabled = false; ship.rig.StartTest(); lift.Toggle(); Next();
            }
            else if (Time.time - mark > 45f) { Report($"{step}단계 제한 시간", false, $"움직임이 끝나지 않음, 자리 {Here}, 승강판 {ship.side.State}"); if (++late > 5 || step >= 42) Finish(); else Next(); }
            else if (step == 1 && !lift.Moving && lift.transform.localPosition.y < 12f) // 비어서 내려간 승강기를 다시 부른다
            {
                Report("승강기 난간이 막고 있다", !Walk(0, 17f, 40) , $"자리 {Here}"); Walk(0, 18.7f); lift.Call(false); Next();
            }
            else if (step == 2 && lift.AtTop && Time.time - mark > 1f) { bool on = Walk(0, 17f); Report("승강기에 타기", on, $"자리 {Here}{(on ? "" : ", 막은 것 " + Blockers())}"); lift.Toggle(); Next(); }
            else if (step == 3 && !lift.Moving && lift.transform.localPosition.y < 12f)
            {
                Report("승강기로 위층에 내려오기", Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < 0.5f, $"{Time.time - mark:F1}초, 자리 {Here}"); Report("승강기에서 걸어 나오기", !Walk(2.2f, 17f, 60) && Walk(0, 18.3f), $"자리 {Here}"); route = 0; Next();
            }
            else if (step == 4) // 방을 돌아다니며 자동문을 지난다. 문이 열릴 시간을 주려고 한 구간씩 쉬어 간다
            {
                if (Time.time - mark < 1.2f) return;
                var (name, x, y, floor) = Route[route]; bool ok = Walk(x, y) && Mathf.Abs(Here.y - floor) < 0.35f; if (name.Length > 0 || !ok) Report($"걸어가기: {(name.Length > 0 ? name : route.ToString())}", ok, $"자리 {Here}{(ok ? "" : ", 막은 것 " + Blockers() + ", 가까운 문 " + NearDoor())}");
                mark = Time.time; if (!ok) Put(x, y, floor); // 막혔다고 적고 그 자리로 옮겨 나머지를 계속 본다
                if (++route == Route.Length) { Walk(-0.2f, -1.5f); ship.ToggleDoor(); Next(); } // 격벽 아래를 비우고 감압실에 들어가 연다
            }
            else if (step == 5 && ship.DoorPhase == 1f)
            {
                Report("하강 램프 내리기", true, $"{Time.time - mark:F1}초, 각 {ship.rampAngle:F1}도");
                bool went = Walk(0, -1.5f) && Walk(-2f, -3f) && Walk(-5.5f, -3f) && Walk(-20f, -3f); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position);
                Report("격납고 옆문 경사판으로 밖에 걸어 나가기", went && Mathf.Abs(gap) < 0.4f, $"땅과의 차이 {gap:F2}m, 자리 {Here}");
                bool back = Walk(-5.5f, -3f) && Walk(-2f, -3f) && Walk(0, -1.5f); Report("경사판으로 다시 올라오기", back && Mathf.Abs(Here.y - ShipAssembler.LowerFloor) < 0.3f, $"자리 {Here}");
                Report("외부 장비 점검이 끝나 제자리", !ship.rig.Testing && Quaternion.Angle(ship.rig.turrets[0].localRotation, Quaternion.identity) < 0.5f, "");
                Walk(-2f, -3f); Walk(-5.5f, -3f); Walk(-20f, -3f); OnGround(module.landPosition); ship.StartDeploy(); Next();
            }
            else if (step == 6 && !cleared)
            {
                if (Time.time - mark < 14f) return;
                Report("착륙 자리에 사람이 있으면 모듈이 떠서 기다린다", module.Waiting && module.transform.position.y - module.landPosition.y > 5f, $"높이 {module.transform.position.y - module.landPosition.y:F1}m"); OnGround(module.landPosition + module.landRotation * Vector3.back * 13f); cleared = true;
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
            else if (step == 8 && Time.time - mark > 1.2f) { bool deep = WalkTo(module.transform.TransformPoint(new Vector3(0, 0, -3.1f))); Vector3 at = module.transform.InverseTransformPoint(body.transform.position); Report("에어록 안쪽 문을 지나 숙소로", deep && at.y > 2.2f, $"모듈 기준 {at}"); Put(7.2f, 17.1f, ShipAssembler.UpperFloor); ship.side.needsPower = false; /* 동력로는 StoryPlayCheck가 본다 */ ship.side.Pad(); Next(); }
            else if (step == 9 && ship.side.Open && !ship.side.Moving && Time.time - mark > 1.5f)
            {
                // 배를 깔고 있을 때는 경사판이다. 걸어서 땅까지 내려갔다가 걸어서 돌아온다
                bool ramp = ship.side.IsRamp, down = Walk(8.8f, 17.1f) && Walk(13f, 17.1f) && Walk(18f, 17.1f); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position); Report("옆문 경사판으로 땅에 걸어 내려가기", ramp && down && Mathf.Abs(gap) < .4f, $"땅과의 차이 {gap:F2}m, 자리 {Here}, 각 {ship.side.slope:F0}도");
                bool back = Walk(13f, 17.1f) && Walk(8.8f, 17.1f) && Walk(7.2f, 17.1f); Report("바깥이 열린 동안 안쪽 문은 잠겨 있다", !Walk(5.2f, 17.2f, 120), $"자리 {Here}"); Walk(7.2f, 17.1f); Report("경사판을 걸어 올라 에어록에 들어가기", back && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .35f, $"자리 {Here}"); Near(3.66f, 17.2f).Set(ShipDoor.Mode.Locked); step = 11; Next();
            }
            else if (step == 12 && ship.side.Open && !ship.side.Moving) { if (Time.time - mark > 0.3f) ship.side.Pad(); } // 걸어간 자리가 물리에 반영된 뒤 접는다
            else if (step == 12 && !ship.side.Moving && ship.side.Fold == 0f && ship.side.chamber.Ready && System.Array.Exists(ship.side.chamber.inner, d => d.Phase >= 1f) && Time.time - mark > 1.5f)
            {
                bool inside = Walk(5.2f, 17.2f); Report("공기가 차면 안쪽 문으로 배에 들어간다", inside, $"자리 {Here}"); if (!inside) Put(5.2f, 17.2f, ShipAssembler.UpperFloor); var door = Near(3.66f, 17.2f); Report("잠근 문은 막힌다", !Walk(2.2f, 17.6f, 120), $"자리 {Here}"); door.Set(ShipDoor.Mode.Auto); Next();
            }
            else if (step == 13 && Time.time - mark > 1.2f)
            {
                Report("자동으로 돌리면 다시 지난다", Walk(2.2f, 17.6f), $"자리 {Here}"); if (ship.WantOpen) ship.ToggleDoor(); lap = 0; Next();
            }
            // 차는 격벽이 올라간 동안 뒤쪽 감압실에 들어가고, 그 안에서 연다
            else if (step == 14 && lap == 0) { if (ship.cargo.Ready) { Put(-2.15f, 5.5f, ShipAssembler.LowerFloor); Aim("rover", new Vector3(0, 5.5f, 7.2f)); Drive("rover", (0, -3)); step = 14; lap = 1; } }
            else if (step == 14 && lap == 1 && Arrived("탐사차: 감압실로 들어가기", false)) { Report("차에서 감압실을 연다", car.RemoteRamp(), ""); lap = 2; mark = Time.time; }
            else if (step == 14 && lap == 2 && ship.DoorPhase == 1f && !ship.DoorMoving) { Drive("rover", (-7, -3), (-18, -3), (-7, -3), (0, -3)); step = 14; lap = 3; }
            else if (step == 14 && lap == 3 && Arrived("탐사차: 램프로 나갔다 올라오기", false)) { lap = 4; mark = Time.time; }
            else if (step == 14 && lap == 4 && (ship.cargo.Ready || Time.time - mark > 40f)) { Report("들어와 서면 저절로 닫고 공기를 채운다", ship.cargo.Ready, ""); car.RemoteRamp(); lap = 5; mark = Time.time; }
            else if (step == 14 && lap == 5 && ship.DoorPhase == 1f && !ship.DoorMoving) { Drive("rover", (-7, -3), (-18, -3), (-26, -3)); step = 14; lap = 6; }
            else if (step == 14 && lap == 6 && Arrived("탐사차: 다시 나가기")) { ship.ToggleDoor(); Next(); }
            else if (step == 15 && ship.cargo.Ready) { Put(-1.2f, -6f, ShipAssembler.LowerFloor); Drive("strider", (0, -7.6f), (0, 5.5f), (0, -3)); }
            else if (step == 16 && Arrived("작업차: 닫힌 램프 위를 지나 앞으로", false)) { car.ToggleArms(); Report("차에서 램프 원격", car.RemoteRamp(), ""); Next(); }
            else if (step == 17 && ship.DoorPhase == 1f && !ship.DoorMoving) Drive("strider", (0, -3), (-7, -3), (-18, -3), (-24, 4));
            else if (step == 18 && lap == 6 && Arrived("작업차: 램프로 내려가기")) { ship.ToggleDoor(); step = 18; lap = 7; }
            else if (step == 18 && lap == 7 && ship.cargo.Ready) { Put(2.2f, 5.5f, ShipAssembler.LowerFloor); Drive("scout", (0, 5.6f), (0, -3)); step = 18; lap = 8; }
            else if (step == 18 && lap == 8 && Arrived("정찰차: 옆걸음으로 빠져 감압실로", false)) { car.RemoteRamp(); lap = 9; mark = Time.time; }
            else if (step == 18 && lap == 9 && ship.DoorPhase == 1f && !ship.DoorMoving) Drive("scout", (-7, -3), (-18, -3), (-24, -10));
            else if (step == 19 && Arrived("정찰차: 램프로 내려가기")) { ship.ToggleDoor(); Next(); }
            else if (step >= 20) Bugs();
            else if (step == 7 && module.DoorPhase > 0f && module.RampPhase < 1f) { if (!unsafeOrder) Report("안전 순서", false, "발판보다 문이 먼저 움직임"); unsafeOrder = true; }
        }

        // ---------- 고친 버그 되짚기 ----------
        private static bool cleared, leapt; private static int frames, onFloor; private static float worstFall, top; private static WeaponArsenal arsenal;
        private static Interactor Hands => player.GetComponent<Interactor>();
        private static float Waited => Time.time - mark;
        private static void Set(Vector3 at) { body.enabled = false; body.transform.SetParent(null); body.transform.position = at; body.enabled = true; Physics.SyncTransforms(); }
        private static void OnGround(Vector3 at) => Set(new Vector3(at.x, Terrain.activeTerrain.SampleHeight(at) + 0.1f, at.z));
        private static Vector3 Out(float x, float y) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, 0));
        /// <summary>점프 키를 방금 누른 것으로 만든다.</summary>
        private static void Jump() => typeof(FirstPersonController).GetField("lastJumpPressedTime", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).SetValue(player, Time.time);
        private static void Watch() { frames++; if (player.IsGrounded) onFloor++; worstFall = Mathf.Min(worstFall, player.Velocity.y); }
        private static void StartWatch() { frames = onFloor = 0; worstFall = 0f; leapt = false; }

        private static void Bugs()
        {
            if (step == 20 && ship.DoorPhase == 0f && !ship.DoorMoving) { OnGround(Out(-11f, -3f)); ship.ToggleDoor(); Next(); }
            else if (step == 21 && Waited > 17f) { Report("내려오는 램프가 밑에 있는 사람 위에서 멈춘다", ship.DoorMoving && ship.DoorPhase > 0.1f && ship.DoorPhase < 0.95f, $"열림 {ship.DoorPhase:F2}"); OnGround(Out(-20f, -15f)); Next(); }
            else if (step == 22 && ship.DoorPhase == 1f) { Report("비키면 램프가 마저 내려간다", true, ""); Put(0, 17f, 9.42f); player.enabled = true; Next(); }
            else if (step == 23 && Waited > 0.5f) { StartWatch(); lift.Call(false); Next(); }
            else if (step == 24)
            {
                if (Waited > 0.1f && Waited < 2f) Watch(); else if (Waited >= 2f && !leapt) { leapt = true; top = 0f; Jump(); } else if (leapt) top = Mathf.Max(top, player.Velocity.y);
                if (Waited < 3f || lift.Moving) return;
                Report("올라가는 승강기에서 바닥에 서 있다", onFloor > frames * 0.9f && worstFall > -4f, $"{onFloor}/{frames}프레임, 가장 빠른 낙하 {worstFall:F1}m/s"); Report("올라가는 승강기에서 뛸 수 있다", top > 5f && Mathf.Abs(Here.y - ShipAssembler.BridgeFloor) < 0.4f, $"뛰는 속도 {top:F1}m/s, 자리 {Here}"); StartWatch(); lift.Call(true); Next();
            }
            else if (step == 25)
            {
                if (Waited > 0.1f && lift.Moving) Watch(); if (Waited < 3f || lift.Moving) return;
                Report("내려가는 승강기에서 바닥에 서 있다", onFloor > frames * 0.9f && worstFall > -4f, $"{onFloor}/{frames}프레임, 가장 빠른 낙하 {worstFall:F1}m/s"); OnGround(Out(-20f, -15f)); Time.captureFramerate = 30; Next();
            }
            else if (step == 26 && Waited > 1f) { top = 0f; rise = body.transform.position.y; Jump(); Next(); }
            else if (step == 27)
            {
                top = Mathf.Max(top, body.transform.position.y - rise); if (Waited < 1.5f) return;
                Time.captureFramerate = 0; Report("초당 30프레임에서도 점프 높이가 1.2m", Mathf.Abs(top - 1.2f) < 0.04f, $"{top:F3}m");
                car = Car("rover"); Vector3 side = -car.transform.right; OnGround(car.transform.position + side * (car.halfWidth + 0.6f)); side.y = 0f; body.transform.rotation = Quaternion.LookRotation(-side); Next();
            }
            else if (step == 28 && Waited > 0.5f) { Report("차를 바라보고 있다", Hands.Current as Object == car, ""); UiFocus.Push(); Jump(); StartWatch(); top = 0f; Next(); }
            else if (step == 29)
            {
                top = Mathf.Max(top, player.Velocity.y); if (Waited < 0.4f) return;
                Report("창이 열려 있으면 뛰지도 누르지도 못한다", !PlayerState.CanAct && !PlayerState.CanDrive && Hands.Current == null && top <= 0f, ""); UiFocus.Pop(); arsenal = player.GetComponent<WeaponArsenal>(); Next();
            }
            else if (step == 30 && Waited > 0.3f)
            {
                Report("창을 닫으면 다시 할 수 있다", PlayerState.CanAct && Hands.Current as Object == car, ""); car.Board(player, Hands); Vector3 seat = car.seat.position - car.transform.up * 1.65f;
                Report("차에 타면 몸이 운전석에 앉는다", car.Driven && (body.transform.position - seat).magnitude < 0.05f, ""); Report("차에 타면 무기를 넣는다", !arsenal.enabled && !arsenal.View.Mount.gameObject.activeSelf && !PlayerState.CanAct, "");
                PlayerHealth.I.TakeDamage(new DamageInfo { amount = 1000f, type = DamageType.Blast, point = seat, direction = Vector3.up }); Next();
            }
            else if (step == 31 && Waited > 0.5f)
            {
                Report("차에서 쓰러지면 차에서 내려진다", PlayerState.Down && !car.Driven && PlayerState.Riding == null && body.transform.parent == null, ""); car.Board(player, Hands); Report("쓰러진 채로는 차에 타지 못한다", !car.Driven && Hands.Current == null, ""); Next();
            }
            else if (step == 32 && !PlayerState.Down && Waited > 0.5f)
            {
                Report("깨어나면 함교에서 다시 걷는다", AtStart() && player.enabled && body.enabled && Hands.enabled && arsenal.enabled && PlayerState.CanAct, $"자리 {Here}"); player.enabled = false;
                Vector3 size = Terrain.activeTerrain.terrainData.size; bool kept = true; string where = "";
                foreach (var (x, z, dx, dz) in new[] { (4f, size.z / 2, -1f, 0f), (size.x - 4f, size.z / 2, 1f, 0f), (size.x / 2, 4f, 0f, -1f), (size.x / 2, size.z - 4f, 0f, 1f) })
                { OnGround(new Vector3(x, 0, z)); WalkTo(body.transform.position + new Vector3(dx, 0, dz) * 12f, 300); Vector3 p = body.transform.position; kept &= p.x > 0f && p.z > 0f && p.x < size.x && p.z < size.z; where += $" ({p.x:F1}, {p.z:F1})"; }
                Report("지도 네 끝에서 밖으로 나가지 못한다", kept, where); car.transform.position = new Vector3(100f, -60f, 100f); Set(new Vector3(110f, -60f, 100f)); player.enabled = true; Next();
            }
            else if (step == 33 && PlayerState.Down) Next();
            else if (step == 34 && !PlayerState.Down && Waited > 0.5f)
            {
                Report("세상 밖으로 떨어지면 함교에서 깨어난다", AtStart() && PlayerState.CanAct, $"자리 {Here}"); Report("떨어진 차는 처음 자리로 돌아온다", car.Parked && (car.transform.position - ship.transform.position).magnitude < 15f, $"자리 {ship.transform.InverseTransformPoint(car.transform.position)}");
                Vector3 mast = Relay(out float reach), away = ship.transform.position - mast; away.y = 0f; OnGround(mast + away.normalized * (reach + 6f)); WalkTo(new Vector3(mast.x, body.transform.position.y, mast.z), 200 + (int)(reach / 0.06f)); if (GameObject.Find(Amplifier.Name) is GameObject amp) { OnGround(amp.transform.position + amp.transform.forward * 3f); WalkTo(amp.transform.position + amp.transform.forward * 1.1f, 60); } player.enabled = false; Next(); // 배 쪽에서 걸어가 잔해에 막힐 때까지
            }
            else if (step == 35 && Waited < 1f) { Transform eye = player.GetComponentInChildren<Camera>().transform; GameObject amp = GameObject.Find(Amplifier.Name); Transform core = GameObject.Find("P_WreckBow_Amp")?.transform; Vector3 mast = core != null ? core.position : amp != null ? amp.transform.position : Relay(out _); aimed = "";
                if (core != null && Waited < .3f) // 새 앞머리: 증폭기는 방 안에 있다. 문에서 걸어 들어가는 길은 FirstHour.RunRelay가 본다
                {
                    Vector3 at = mast + Vector3.ProjectOnPlane(GameObject.Find("P_WreckBow_Entry").transform.position - mast, Vector3.up).normalized * .9f; /* FirstHour.RunRelay가 걸어가 떼어 낸 자리 */ if (Physics.Raycast(at, Vector3.down, out RaycastHit low, 4f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) at = low.point; var cc = player.GetComponent<CharacterController>(); cc.enabled = false; player.transform.position = at + Vector3.up * .05f; cc.enabled = true; Physics.SyncTransforms(); return;
                }
                // 잔해는 높이가 들쭉날쭉하니, 사람처럼 앞을 보며 고개를 숙여 닿는 곳을 찾는다
                for (float down = 0f; down <= 60f; down += 5f) foreach (float side in new[] { 0f, -15f, 15f, -30f, 30f })
                {
                    Quaternion look = Quaternion.LookRotation(new Vector3(mast.x - eye.position.x, 0f, mast.z - eye.position.z)) * Quaternion.Euler(down, side, 0f); if (!RPG.Weapons.Area.Ray(eye.position, look * Vector3.forward, out RaycastHit hit, 2.5f, player.gameObject)) continue;
                    if (hit.collider.GetComponentInParent<RPG.Story.StoryPoint>() is RPG.Story.StoryPoint p && p.raise == "relay.restored") { eye.rotation = look; return; } aimed = hit.collider.name;
                }
            }
            else if (step == 35)
            {
                var link = System.Array.Find(Object.FindObjectsByType<RPG.Story.StoryPoint>(FindObjectsSortMode.None), p => p.raise == "relay.restored"); if (link == null) { Report("개척선 조각에 신호 증폭기가 있다", false, ""); Next(); return; } bool faced = Hands.Current as Object == link, shut = !link.CanInteract; RPG.Story.StoryEvents.Raise("comms.repaired"); bool open = link.CanInteract; link.Interact(Hands);
                Report("개척선 조각에 다가가 바라볼 수 있다", faced, $"잔해 가운데에서 {Vector3.Distance(Relay(out float reach), body.transform.position):F1}m, 반지름 {reach:F1}m, 앞을 막는 것 {aimed}"); string[] towers = Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None).Where(t => new[] { "RelayTower", "relay_tower", "CommWreck", "CommMast", "comm_dish" }.Any(w => t.name.IndexOf(w, System.StringComparison.OrdinalIgnoreCase) >= 0)).Select(t => t.name).Distinct().ToArray(); Report("통신 탑 모형이 하나도 없다", towers.Length == 0, string.Join(", ", towers));
                Report("교신 목표가 조각에 붙어 있다", link.name == Amplifier.Name && link.before != null && link.after != null && link.transform.parent != null && link.transform.parent.name == WreckPlacer.NearName && link.GetComponentInChildren<Collider>() != null, $"{link.transform.parent?.name}/{link.name}"); Report("신호 증폭기는 통신을 고친 뒤 한 번만 뗀다", shut && open && !link.CanInteract && RPG.Story.StoryEvents.Count("relay.restored") == 1, link.Prompt);
                System.Collections.Generic.List<string> afloat = WreckPlacer.Afloat(); Report("개척선 조각이 모두 땅에 닿아 있다", afloat.Count == 0, string.Join(" / ", afloat)); string pink = StoryPlayCheck.Pink(); Report("깨진 재질이 없다", pink.Length == 0, pink); Report("맨손으로 시작한다", arsenal.Index < 0 && arsenal.Current == null, ""); Next();
            }
            // ---------- 추진기를 고치고 일어선 배: 네 발과 승강판 ----------
            else if (step == 36 && !ship.DoorMoving && !ship.side.Moving)
            {
                if (ship.WantOpen) { ship.ToggleDoor(); return; } if (ship.DoorPhase > 0f || !ship.side.Shut) return;
                Put(7.2f, 17.1f, ShipAssembler.UpperFloor); ship.Repair("Pod"); Report("추진기를 고치면 일어서기를 받는다", ship.ToggleGear(), ""); Next();
            }
            else if (step == 37 && ship.Gear >= 1f && !ship.GearMoving) { Report("탄 사람이 배와 함께 올라간다", Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < .35f, $"자리 {Here}"); Footing(); Slope(); Snaps(); ship.side.Pad(); Next(); }
            else if (step == 38 && ship.side.Open && !ship.side.Moving && Waited > 1.5f)
            {
                bool on = !ship.side.IsRamp && Walk(8.8f, 17.1f) && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < 0.35f; Report("옆 외판이 펼쳐지고 그 위로 나가기", on, $"자리 {Here}"); ship.side.Ride(); Next();
            }
            else if (step == 39 && !ship.side.Moving && ship.side.Depth > 1f)
            {
                float rode = Here.y; Physics.SyncTransforms(); Vector3 mid = body.transform.TransformPoint(body.center); float half = Mathf.Max(0f, body.height * .5f - body.radius); string held = $"발 {Here}, 판 {ship.side.State}, 몸 {body.radius:F2}x{body.height:F2} 켜짐 {body.enabled}: " + string.Join(", ", Physics.OverlapCapsule(mid + Vector3.up * half, mid - Vector3.up * half, body.radius + .12f, ~0, QueryTriggerInteraction.Ignore).Where(c => c != body).Select(c => $"{c.transform.root.name}/{c.name} {ship.transform.InverseTransformPoint(c.bounds.center):F1} 크기 {c.bounds.size:F1}")); string under = ""; foreach (RaycastHit h in Physics.RaycastAll(body.transform.position + Vector3.up, Vector3.down, 12f, ~0, QueryTriggerInteraction.Ignore).OrderBy(h => h.distance)) under += $" {h.collider.transform.root.name}/{h.collider.name} {h.distance - 1f:F1}"; bool down = Walk(11.6f, 17.1f); foreach (RaycastHit h in Physics.RaycastAll(body.transform.position + Vector3.up, Vector3.down, 12f, ~0, QueryTriggerInteraction.Ignore).OrderBy(h => h.distance)) under += $" | {h.collider.transform.root.name}/{h.collider.name} {h.distance - 1f:F1}"; if (rode > 2f) Debug.Log("[PlayCheck] 승강판 밑에 있는 것:" + under + " || 멈춘 자리에서 닿은 것: " + held); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position); Report("승강판을 타고 내려가 땅에 내리기", down && Mathf.Abs(gap) < 0.4f, $"{Time.time - mark:F1}초, 판 위 높이 {rode:F2}, 땅과의 차이 {gap:F2}m, 자리 {Here}");
                Report("땅에서 승강판에 다시 오르기", Walk(8.8f, 17.1f) && Mathf.Abs(Here.y - rode) < 0.3f, $"자리 {Here}"); ship.side.Ride(); Next();
            }
            else if (step == 40 && ship.side.AtTop && !ship.side.Moving && Waited > 2f) { Report("승강판으로 올라와 에어록에 들어가기", Walk(7.2f, 17.1f), $"자리 {Here}"); Next(); }
            else if (step == 41) // 배 밑 눌린 자국의 가장 깊은 쪽에 차를 두고 몰고 나온다
            {
                car = Car("rover"); Vector3 at = ship.transform.TransformPoint(ShipAssembler.Local(0f, 12f, 0f)); at.y = Terrain.activeTerrain.SampleHeight(at) + .25f; Quaternion turn = Quaternion.LookRotation(Vector3.ProjectOnPlane(ship.transform.forward, Vector3.up)); if (car.TryGetComponent(out Rigidbody rb)) { rb.position = at; rb.rotation = turn; } car.transform.SetPositionAndRotation(at, turn); Physics.SyncTransforms();
                Drive("rover", (0, 6), (0, 0), (-12, 0), (-18, 0));
            }
            else if (step == 42 && Arrived("일어선 배 밑의 자국에서 차로 빠져나오기")) Finish();
        }
        private static string aimed = "";
        /// <summary>신호 증폭기가 달린 개척선 조각에서 가장 큰 충돌체의 가운데와 옆으로 퍼진 반지름. 둘레에 흩어진 작은 파편은 보지 않는다.</summary>
        private static Vector3 Relay(out float reach)
        {
            var link = System.Array.Find(Object.FindObjectsByType<RPG.Story.StoryPoint>(FindObjectsSortMode.None), p => p.raise == "relay.restored"); Collider big = null; float most = 0f; Transform main = link != null ? link.transform.parent?.Find(WreckPlacer.NearMain) : null;
            if (main != null) foreach (Collider c in main.GetComponentsInChildren<Collider>()) { Vector3 e = c.bounds.size; if (!c.isTrigger && e.x * e.y * e.z > most) { most = e.x * e.y * e.z; big = c; } }
            if (big == null) throw new System.InvalidOperationException("개척선 조각에 다가가 막힐 충돌체가 없다");
            reach = new Vector2(big.bounds.extents.x, big.bounds.extents.z).magnitude; return big.bounds.center;
        }

        private static float rise;
        private static bool AtStart() => Mathf.Abs(Here.y - ShipAssembler.BridgeFloor) < 0.3f && new Vector2(Here.x, Here.z + 18.68f).magnitude < 0.5f;

        // ---------- 운전 ----------
        private static VehicleController car; private static (float x, float y)[] goals; private static int goal;
        private static VehicleController Car(string key) => System.Array.Find(Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None), v => v.name.EndsWith(key));
        private static ShipDoor Near(float x, float y) { Vector3 p = ShipAssembler.Local(x, y, ShipAssembler.UpperFloor); return System.Array.Find(ship.GetComponentsInChildren<ShipDoor>(), d => (d.transform.localPosition - p).magnitude < 0.3f); }
        private static void Put(float x, float y, float floor) { body.enabled = false; body.transform.SetParent(null); body.transform.position = ship.transform.TransformPoint(ShipAssembler.Local(x, y, floor + 0.08f)); body.enabled = true; Physics.SyncTransforms(); }
        /// <summary>눈높이에서 바라봐 차에 닿는지(E로 탈 수 있는지) 본다.</summary>
        private static void Aim(string key, Vector3 at)
        {
            Vector3 eye = body.transform.position + Vector3.up * 1.6f, to = ship.transform.TransformPoint(ShipAssembler.Local(at.x, at.y, at.z)); bool hit = Physics.Raycast(eye, to - eye, out var h, 2.5f, ~0, QueryTriggerInteraction.Ignore);
            Report("바라보면 탈 수 있다", hit && h.collider.GetComponentInParent<RPG.Interaction.IInteractable>() as Object == Car(key), hit ? h.collider.name : "닿지 않음");
        }
        private static void Drive(string key, params (float, float)[] way) { car = Car(key); if (!car.Driven) car.Board(player, player.GetComponent<RPG.Interaction.Interactor>()); goals = way; goal = 0; Next(); }
        /// <summary>차의 충돌체와 겹치거나 맞닿은 물체.</summary>
        private static string Touching()
        {
            var names = new System.Collections.Generic.HashSet<string>(); foreach (Collider mine in car.GetComponentsInChildren<Collider>()) if (mine.enabled && !mine.isTrigger) foreach (Collider c in Physics.OverlapBox(mine.bounds.center, mine.bounds.extents + Vector3.one * .05f, Quaternion.identity, ~0, QueryTriggerInteraction.Ignore))
                if (!c.transform.IsChildOf(car.transform) && c != body && Physics.ComputePenetration(mine, mine.transform.position + Vector3.up * .06f, mine.transform.rotation, c, c.transform.position, c.transform.rotation, out _, out float deep)) names.Add($"{mine.name}-{(c.transform.parent != null ? c.transform.parent.name + "/" : "")}{c.name}");
            return string.Join(" | ", names);
        }
        private static int late, lap; private static bool unsafeOrder;
        /// <summary>막힌 차를 다음 차의 길에서 비켜난 평평한 자리(배 안에서 몰던 차는 목표 자리)로 옮기고, 나머지 점검을 계속한다.</summary>
        private static bool Aside(bool leave)
        {
            var (x, y) = goals[^1]; Vector3 at = ship.transform.TransformPoint(ShipAssembler.Local(x, y, ShipAssembler.LowerFloor + .3f)); Quaternion turn = Quaternion.LookRotation(Vector3.ProjectOnPlane(ship.transform.forward, Vector3.up)); Terrain land = Terrain.activeTerrain; bool found = Mathf.Abs(x) < 8f;
            for (float far = 8f; far < 60f && !found; far += 4f) for (int a = 0; a < 360 && !found; a += 20)
            {
                Vector3 p = Out(-18f, -3f) + Quaternion.Euler(0f, a, 0f) * Vector3.forward * far, l = ship.transform.InverseTransformPoint(p); if (Mathf.Abs(l.x) < 14f || Mathf.Abs(-l.z + 3f) < 6f && l.x > 0f) continue; Vector3 q = p - land.transform.position; if (land.terrainData.GetSteepness(q.x / land.terrainData.size.x, q.z / land.terrainData.size.z) > 8f) continue;
                p.y = land.SampleHeight(p) + land.transform.position.y; if (Physics.OverlapBox(p + Vector3.up * 2.6f, new Vector3(3.5f, 2f, 3.5f), Quaternion.identity, ~0, QueryTriggerInteraction.Ignore).Any(c => !(c is TerrainCollider) && !c.transform.IsChildOf(car.transform))) continue; at = p + Vector3.up * .3f; found = true;
            }
            car.Command = Vector3.zero; if (car.TryGetComponent(out Rigidbody rb)) { rb.linearVelocity = rb.angularVelocity = Vector3.zero; rb.position = at; rb.rotation = turn; } car.transform.SetPositionAndRotation(at, turn); Physics.SyncTransforms(); Debug.Log($"[PlayCheck] 옮김: {car.name} → {at:F1} (빈자리 {found}). 나머지를 계속한다"); mark = Time.time; if (leave) { car.Leave(); player.enabled = false; } return true;
        }

        /// <summary>차를 목표점들로 몬다. 다 지나면 결과를 적고 내린다.</summary>
        private static bool Arrived(string what, bool leave = true)
        {
            if (ship.DoorMoving && Time.time - mark < 20f) { car.Command = Vector3.zero; return false; } // 사람처럼 문이 다 열릴 때까지 기다린다. 움직이는 외판 밑으로 들어가면 문이 멈춘다
            Vector3 to = ship.transform.TransformPoint(ShipAssembler.Local(goals[goal].x, goals[goal].y, 0)) - car.transform.position; to.y = 0; Vector3 d = car.transform.InverseTransformDirection(to); d.y = 0;
            if (to.magnitude > 0.35f)
            {
                float v = Mathf.Clamp(to.magnitude * 0.8f, 0.6f, 3f), off = Vector3.SignedAngle(Vector3.forward, d, Vector3.up); if (Mathf.Abs(off) > 90f) off -= Mathf.Sign(off) * 180f; // 문이 배 옆에 있으니 사람처럼 차를 돌려 앞이나 뒤로 지난다
                bool swing = to.magnitude > 1.5f && Mathf.Abs(off) > 12f; d = swing ? Vector3.zero : d.normalized * v; car.Command = new Vector3(to.magnitude > 1.5f ? Mathf.Clamp(off / 25f, -1f, 1f) * (d.z < 0f ? -1f : 1f) : 0f, d.z / car.topSpeed / (d.z < 0 ? 0.5f : 1f), d.x / car.topSpeed / 0.3f);
                if (Time.time - mark > 30f || car.transform.up.y < 0.6f) { Vector3 p = ship.transform.InverseTransformPoint(car.transform.position); Report(what, false, $"{goal}번 목표에서 멈춤, 차 자리 x {-p.x:F2} y {-p.z:F2} z {p.y:F2}, 바로 선 정도 {car.transform.up.y:F2}, 바퀴 {car.GroundedWheels}, 차가 향한 쪽 {ship.transform.InverseTransformDirection(car.transform.forward):F1}, 문 열림 {ship.DoorPhase:F2} 움직임 {ship.DoorMoving}, 닿은 것 {Touching()}"); return Aside(leave); }
                return false;
            }
            mark = Time.time; if (++goal < goals.Length) return false;
            car.Command = Vector3.zero; goal--; bool sane = car.transform.up.y > 0.85f && car.GroundedWheels >= 3; Report(what, sane, $"바로 선 정도 {car.transform.up.y:F2}, 닿은 바퀴 {car.GroundedWheels}");
            if (leave) { bool got = car.Leave(); Vector3 b = body.transform.position; Report("차에서 내리기", got && body.enabled && Mathf.Abs(b.y - Terrain.activeTerrain.SampleHeight(b)) < 0.5f, $"자리 {Here}"); player.enabled = false; }
            return true;
        }

        private static FirstPersonController player; private static CharacterController body; private static ShipLift lift; private static int route;
        /// <summary>돌아볼 길(Blender 좌표 x, y, 바닥 높이). 이름이 빈 곳은 지나는 점.</summary>
        internal static readonly (string name, float x, float y, float floor)[] Route =
        {
            ("동면실 앞", 0, 18.3f, 9.2f), ("동면실", 0, 19.9f, 9.2f), ("", 0, 18.4f, 9.2f), ("", 2.2f, 18.2f, 9.2f), ("", 2.2f, 17.3f, 9.2f), ("에어록", 5.2f, 17.2f, 9.2f), ("", 2.2f, 17.3f, 9.2f), ("", 2.2f, 18.2f, 9.2f), ("", 0, 18.4f, 9.2f), ("승강기 바닥을 밟고 지나기", 0, 17f, 9.42f), ("", 0, 15.85f, 9.3f), ("식당·침상", 0, 14.6f, 9.2f), ("", 0, 11.3f, 9.2f), ("격납고 위 통로", 0, 9.8f, 9.2f),
            ("", -3.2f, 9.7f, 9.2f), ("계단 아래", -3.2f, 3.6f, 5.6f), ("탐사차 옆", -2.15f, 3.8f, 5.6f), ("", -2.15f, 8.7f, 5.6f), ("", 0, 8.65f, 5.6f), ("", 0, 9.9f, 5.6f), ("정비소", 0, 12f, 5.6f), ("", 0, 16.2f, 5.6f), ("창고", 0, 18f, 5.6f), ("", 0, 16.2f, 5.6f), ("", 0, 12f, 5.6f), ("", 0, 8.65f, 5.6f), ("", 2.16f, 8.65f, 5.6f), ("", 2.16f, 3.55f, 5.6f),
            ("", 3f, 3.2f, 5.6f), ("오른쪽 길", 2.75f, -5.3f, 5.6f), ("", 2.1f, -6.1f, 5.6f), ("", 0, -6.1f, 5.6f), ("", 0, -8f, 5.6f), ("동력실 계단", 0, -9.8f, 6.25f), ("동력실", 0, -11.6f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 0, -18.8f, 6.8f), ("재생·수경 구역", 0, -20.8f, 6.8f),
            ("", 0, -18.8f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 0, -11.4f, 6.8f), ("", 0, -8f, 5.6f), ("", 0, -6.1f, 5.6f), ("", 2.1f, -6.1f, 5.6f), ("", 2.75f, -5.3f, 5.6f), ("", 3f, 3.2f, 5.6f), ("격납고 램프 앞", 0, 3.6f, 5.6f),
        };

        private static bool failed;
        private static string NearDoor() { ShipDoor best = null; foreach (var d in ship.GetComponentsInChildren<ShipDoor>()) if (best == null || (d.transform.position - body.transform.position).sqrMagnitude < (best.transform.position - body.transform.position).sqrMagnitude) best = d; return $"{best.name} 열림 {best.Phase:F2}, 주변 충돌체 {Physics.OverlapSphere(best.transform.position + Vector3.up, best.reach).Length}개"; }
        /// <summary>몸에 닿는 충돌체의 이름과 크기. 막혔을 때 무엇이 막았는지 적는다.</summary>
        private static string Blockers() => string.Join(" | ", System.Array.ConvertAll(System.Array.FindAll(Physics.OverlapCapsule(body.transform.position + Vector3.up * .35f, body.transform.position + Vector3.up * 1.45f, .5f, ~0, QueryTriggerInteraction.Ignore), c => c != body), c => $"{c.transform.root.name}/{(c.transform.parent != null ? c.transform.parent.name : "")}/{c.name} {c.GetType().Name} {c.bounds.min:F1}~{c.bounds.max:F1}"));
        private static Vector3 Here => ship.transform.InverseTransformPoint(body.transform.position);
        private static bool Walk(float x, float y, int steps = 1200) => WalkTo(ship.transform.TransformPoint(ShipAssembler.Local(x, y, Here.y)), steps); // 추락한 배는 기울어 있어 서 있는 높이에서 자리를 잡는다
        /// <summary>실제 충돌로 한 걸음씩 걸어 본다.</summary>
        private static bool WalkTo(Vector3 goal, int steps = 1200)
        {
            Physics.SyncTransforms();
            for (int i = 0; i < steps; i++) { Vector3 d = goal - body.transform.position; d.y = 0; if (d.magnitude < 0.2f) return true; body.Move(d.normalized * Mathf.Min(0.06f, d.magnitude) + Vector3.down * 0.08f); }
            return false;
        }

        /// <summary>배 안 바닥을 0.25m마다 재어 그 위로 땅이 솟은 곳을 찾는다. 바닥은 배의 충돌체, 땅은 지형 높이.</summary>
        private static void DryFloors()
        {
            Physics.SyncTransforms(); Terrain land = Terrain.activeTerrain; Transform inside = ship.interior.transform, t = ship.transform; int floors = 0, wet = 0; float near = float.MaxValue; string worst = "";
            for (float x = -5.5f; x <= 5.5f; x += .25f) for (float z = -25f; z <= 25f; z += .25f) foreach (float floor in new[] { ShipAssembler.LowerFloor, ShipAssembler.SternFloor })
            {
                float best = 9f; Vector3 at = default; foreach (RaycastHit q in Physics.RaycastAll(t.TransformPoint(new Vector3(x, floor + 1f, z)), -t.up, 1.4f, ~0, QueryTriggerInteraction.Ignore)) if (q.distance < best && q.collider.transform.IsChildOf(inside)) { best = q.distance; at = q.point; }
                if (best > 8f) continue; floors++; float room = at.y - land.SampleHeight(at) - land.transform.position.y; if (room < near) { near = room; worst = $"({-x:F1}, {-z:F1})"; } if (room < .02f) wet++;
            }
            Report("배 안 바닥 위로 땅이 솟지 않는다", floors > 1500 && wet == 0, $"잰 곳 {floors}, 솟은 곳 {wet}, 가장 가까운 땅 {near:F2}m 아래, 배 좌표 {worst}");
        }

        /// <summary>배가 일어선 뒤 드러난 자국이 걸어 나올 수 있을 만큼 완만한지 0.5m마다 잰다.</summary>
        private static void Slope()
        {
            Terrain land = Terrain.activeTerrain; float High(float x, float y) => land.SampleHeight(ship.transform.TransformPoint(ShipAssembler.Local(x, y, 0f))); float most = 0f; string where = "";
            for (float x = -10f; x <= 10f; x += .5f) for (float y = -26f; y <= 26f; y += .5f) { float a = High(x + .5f, y) - High(x - .5f, y), b = High(x, y + .5f) - High(x, y - .5f), deg = Mathf.Atan(Mathf.Sqrt(a * a + b * b)) * Mathf.Rad2Deg; if (deg > most) { most = deg; where = $"({x:F1}, {y:F1})"; } }
            Report("땅은 사본만 고친다(원본 에셋은 그대로)", !UnityEditor.AssetDatabase.Contains(Terrain.activeTerrain.terrainData) && Terrain.activeTerrain.GetComponent<TerrainCollider>().terrainData == Terrain.activeTerrain.terrainData, Terrain.activeTerrain.terrainData.name);
            Report("배가 눌린 자국의 비탈이 35도를 넘지 않는다", most <= 35f, $"가장 가파른 곳 {most:F0}도, 배 좌표 {where}");
        }

        /// <summary>RPG_SHOTS가 있으면 일어선 배를 실행 중에 찍는다.</summary>
        private static void Snaps()
        {
            Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z)); Vector3 Eye(float x, float y) { Vector3 p = S(x, y, 0f); p.y = Terrain.activeTerrain.SampleHeight(p) + 1.65f; return p; }
            Photos(("st1_stand", Eye(-30f, 34f), S(0f, 4f, 7f)), ("st2_print", Eye(-12f, 15f), S(1f, 8f, 0f)), ("st3_bow", Eye(-3f, 31f), S(0f, 8f, 1f)), ("st4_trail", Eye(5f, -62f) + Vector3.up * 3f, S(0f, -20f, 3f)));
        }

        /// <summary>실행 중인 장면을 여러 자리에서 찍는다(RPG_SHOTS 폴더).</summary>
        internal static void Photos(params (string name, Vector3 from, Vector3 look)[] shots)
        {
            string dir = System.Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) return; System.IO.Directory.CreateDirectory(dir); var cam = new GameObject("Snap").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam);
            var hdr = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(1600, 900, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr;
            foreach (var (name, from, look) in shots)
            {
                cam.transform.position = from; cam.transform.LookAt(look); for (int i = 0; i < 4; i++) cam.Render(); Graphics.Blit(hdr, rt); var old = RenderTexture.active; RenderTexture.active = rt; var t = new Texture2D(1600, 900, TextureFormat.RGB24, false); t.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0); RenderTexture.active = old; System.IO.File.WriteAllBytes($"{dir}/{name}.jpg", t.EncodeToJPG(90)); Object.Destroy(t);
            }
            Object.Destroy(cam.gameObject); hdr.Release(); rt.Release();
        }

        /// <summary>일어선 배의 네 발바닥을 49곳씩 재어 땅에 놓였는지 본다. 고르지 않은 땅에서는 낮은 곳에 맞추므로 높은 쪽이 조금 박힌다.</summary>
        private static void Footing()
        {
            Terrain land = Terrain.activeTerrain; bool ok = ship.rig.legs.Length == 4; string each = "";
            foreach (var leg in ship.rig.legs)
            {
                Bounds b = leg.foot.GetComponent<MeshFilter>().sharedMesh.bounds; int on = 0; var sunk = new System.Collections.Generic.List<float>();
                for (int x = -3; x <= 3; x++) for (int z = -3; z <= 3; z++) { Vector3 p = leg.foot.TransformPoint(new Vector3(b.center.x + x * b.extents.x / 3f, b.min.y, b.center.z + z * b.extents.z / 3f)); float d = p.y - land.SampleHeight(p) - land.transform.position.y; if (d < .05f) on++; sunk.Add(-d); }
                sunk.Sort(); ok &= on >= 40 && sunk[24] < .45f; each += $" [{on}/49, 가운데 값 {sunk[24]:F2}m, 가장 깊이 {sunk[48]:F2}m]";
            }
            Report("일어서면 네 발이 모두 땅에 놓인다", ok, $"닿은 곳과 박힌 깊이{each}, 배의 기울기 {Vector3.Angle(ship.transform.up, Vector3.up):F1}도");
        }

        private static void Next() { step++; mark = Time.time; }
        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[PlayCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            EditorApplication.update -= Tick;
            SessionState.SetBool(Key, false);
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0);
            else EditorApplication.ExitPlaymode();
        }
    }
}
