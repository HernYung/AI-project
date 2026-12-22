using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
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
                player.enabled = false; ship.rig.StartTest(); lift.Toggle(); Next();
            }
            else if (Time.time - mark > 45f) { Report($"{step}단계 제한 시간", false, $"움직임이 끝나지 않음, 자리 {Here}, 승강판 {ship.side.State}"); Finish(); }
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
                bool went = Walk(0, 3.6f) && Walk(0, -7f) && Walk(0, -15f) && Walk(-20f, -15f); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position);
                Report("램프로 배 밑에 내려 밖으로 걸어 나가기", went && Mathf.Abs(gap) < 0.4f, $"땅과의 차이 {gap:F2}m, 자리 {Here}");
                bool back = Walk(0, -15f) && Walk(0, -6f) && Walk(0, 3.6f); Report("램프로 다시 올라오기", back && Mathf.Abs(Here.y - ShipAssembler.LowerFloor) < 0.3f, $"자리 {Here}");
                Report("외부 장비 점검이 끝나 제자리", !ship.rig.Testing && Quaternion.Angle(ship.rig.turrets[0].localRotation, Quaternion.identity) < 0.5f, "");
                Walk(0, -15f); Walk(-20f, -15f); OnGround(module.landPosition); ship.StartDeploy(); Next();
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
            else if (step == 8 && Time.time - mark > 1.2f) { bool deep = WalkTo(module.transform.TransformPoint(new Vector3(0, 0, -3.1f))); Vector3 at = module.transform.InverseTransformPoint(body.transform.position); Report("에어록 안쪽 문을 지나 숙소로", deep && at.y > 2.2f, $"모듈 기준 {at}"); Put(5.2f, 17.2f, ShipAssembler.UpperFloor); ship.side.Pad(); Next(); }
            else if (step == 9 && ship.side.Open && !ship.side.Moving && Time.time - mark > 1.5f)
            {
                bool on = Walk(8.8f, 17.1f) && Mathf.Abs(Here.y - ShipAssembler.UpperFloor) < 0.35f; Report("옆 외판이 펼쳐지고 그 위로 나가기", on, $"자리 {Here}"); ship.side.Ride(); Next();
            }
            else if (step == 10 && !ship.side.Moving && ship.side.Depth > 1f)
            {
                float rode = Here.y; bool down = Walk(11.6f, 17.1f); float gap = body.transform.position.y - Terrain.activeTerrain.SampleHeight(body.transform.position); Report("승강판을 타고 내려가 땅에 내리기", down && Mathf.Abs(gap) < 0.4f, $"{Time.time - mark:F1}초, 판 위 높이 {rode:F2}, 땅과의 차이 {gap:F2}m, 자리 {Here}");
                Report("땅에서 승강판에 다시 오르기", Walk(8.8f, 17.1f) && Mathf.Abs(Here.y - rode) < 0.3f, $"자리 {Here}"); ship.side.Ride(); Next();
            }
            else if (step == 11 && ship.side.AtTop && !ship.side.Moving && Time.time - mark > 2f) { Report("승강판으로 올라와 에어록에 들어가기", Walk(5.2f, 17.2f), $"자리 {Here}"); Near(3.66f, 17.2f).Set(ShipDoor.Mode.Locked); Next(); }
            else if (step == 12 && ship.side.Open && !ship.side.Moving) { if (Time.time - mark > 0.3f) ship.side.Pad(); } // 걸어간 자리가 물리에 반영된 뒤 접는다
            else if (step == 12 && !ship.side.Moving && ship.side.Fold == 0f && Time.time - mark > 1.5f)
            {
                var door = Near(3.66f, 17.2f); Report("잠근 문은 막힌다", !Walk(2.2f, 17.6f, 120), $"자리 {Here}"); door.Set(ShipDoor.Mode.Auto); Next();
            }
            else if (step == 13 && Time.time - mark > 1.2f)
            {
                Report("자동으로 돌리면 다시 지난다", Walk(2.2f, 17.6f), $"자리 {Here}"); if (ship.DoorPhase < 1f && !ship.DoorMoving) ship.ToggleDoor(); Put(-2.15f, 5.5f, ShipAssembler.LowerFloor);
                Aim("rover", new Vector3(0, 5.5f, 7.2f)); Drive("rover", (0, -1), (0, -12), (0, -20), (0, -12), (0, 0), (0, 5.5f), (0, -12), (0, -22), (-9, -28));
            }
            else if (step == 14 && Arrived("탐사차: 램프로 나갔다 올라오고 다시 나가기")) { ship.ToggleDoor(); Next(); }
            else if (step == 15 && ship.DoorPhase == 0f && !ship.DoorMoving) { Put(-1.2f, -6f, ShipAssembler.LowerFloor); Drive("strider", (0, -7.6f), (0, 5.5f)); }
            else if (step == 16 && Arrived("작업차: 닫힌 램프 위를 지나 앞으로", false)) { car.ToggleArms(); Report("차에서 램프 원격", car.RemoteRamp(), ""); Next(); }
            else if (step == 17 && ship.DoorPhase == 1f && !ship.DoorMoving) Drive("strider", (0, -12), (0, -22), (9, -28));
            else if (step == 18 && Arrived("작업차: 램프로 내려가기")) { Put(2.2f, 5.5f, ShipAssembler.LowerFloor); Drive("scout", (0, 5.6f), (0, -12), (0, -22), (0, -32)); }
            else if (step == 19 && Arrived("정찰차: 옆걸음으로 빠져 램프로 내려가기")) { ship.ToggleDoor(); Next(); }
            else if (step >= 20) Bugs();
            else if (step == 7 && module.DoorPhase > 0f && module.RampPhase < 1f) { Report("안전 순서", false, "발판보다 문이 먼저 움직임"); Finish(); }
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
            if (step == 20 && ship.DoorPhase == 0f && !ship.DoorMoving) { OnGround(Out(0, -5f)); ship.ToggleDoor(); Next(); }
            else if (step == 21 && Waited > 7f) { Report("내려오는 램프가 밑에 있는 사람 위에서 멈춘다", ship.DoorMoving && ship.DoorPhase > 0.1f && ship.DoorPhase < 0.95f, $"열림 {ship.DoorPhase:F2}"); OnGround(Out(-20f, -15f)); Next(); }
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
                Vector3 hut = RelayHut(out Vector3 outward); OnGround(hut + outward * 8f); WalkTo(new Vector3(hut.x, body.transform.position.y, hut.z), 200); player.enabled = false; Next(); // 앞으로 걸어 기계실 벽에 막힐 때까지
            }
            else if (step == 35 && Waited < 1f) { Transform eye = player.GetComponentInChildren<Camera>().transform; Vector3 hut = RelayHut(out _); eye.rotation = Quaternion.LookRotation(new Vector3(hut.x, eye.position.y - 0.4f, hut.z) - eye.position); }
            else if (step == 35)
            {
                var link = System.Array.Find(Object.FindObjectsByType<RPG.Story.StoryPoint>(FindObjectsSortMode.None), p => p.raise == "relay.restored"); if (link == null) { Report("중계탑에 다시 연결하는 자리가 있다", false, ""); Finish(); return; } bool faced = Hands.Current as Object == link, shut = !link.CanInteract; RPG.Story.StoryEvents.Raise("comms.repaired"); bool open = link.CanInteract; link.Interact(Hands);
                Report("중계탑에 다가가 바라볼 수 있다", faced, $"기계실 가운데에서 {Vector3.Distance(RelayHut(out _), body.transform.position):F1}m"); Report("중계탑은 통신을 고친 뒤 한 번만 살린다", shut && open && !link.CanInteract && RPG.Story.StoryEvents.Count("relay.restored") == 1, link.Prompt);
                string pink = StoryPlayCheck.Pink(); Report("깨진 재질이 없다", pink.Length == 0, pink); Report("맨손으로 시작한다", arsenal.Index < 0 && arsenal.Current == null, ""); Finish();
            }
        }
        /// <summary>중계탑 옆 기계실의 가운데(탑 축에서 7.5m). 탑은 속이 빈 철골이라 가운데에는 볼 것이 없다.</summary>
        private static Vector3 RelayHut(out Vector3 outward)
        {
            Transform mast = GameObject.Find("RelayTower").transform; foreach (float side in new[] { 7.5f, -7.5f }) { Vector3 at = mast.TransformPoint(side, 0f, 0f); if (Physics.Raycast(at + Vector3.up * 8f, Vector3.down, out RaycastHit hit, 7f) && hit.transform.IsChildOf(mast)) { outward = (at - mast.position).normalized; return at; } }
            throw new System.InvalidOperationException("중계탑 기계실이 없다");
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
        /// <summary>차를 목표점들로 몬다. 다 지나면 결과를 적고 내린다.</summary>
        private static bool Arrived(string what, bool leave = true)
        {
            Vector3 to = ship.transform.TransformPoint(ShipAssembler.Local(goals[goal].x, goals[goal].y, 0)) - car.transform.position; to.y = 0; Vector3 d = car.transform.InverseTransformDirection(to); d.y = 0;
            if (to.magnitude > 0.35f)
            {
                float v = Mathf.Clamp(to.magnitude * 0.8f, 0.6f, 3f); d = d.normalized * v; car.Command = new Vector3(0, d.z / car.topSpeed / (d.z < 0 ? 0.5f : 1f), d.x / car.topSpeed / 0.3f);
                if (Time.time - mark > 30f || car.transform.up.y < 0.6f) { Vector3 p = ship.transform.InverseTransformPoint(car.transform.position); Report(what, false, $"{goal}번 목표에서 멈춤, 차 자리 x {-p.x:F2} y {-p.z:F2} z {p.y:F2}, 바로 선 정도 {car.transform.up.y:F2}, 바퀴 {car.GroundedWheels}"); Finish(); }
                return false;
            }
            mark = Time.time; if (++goal < goals.Length) return false;
            car.Command = Vector3.zero; goal--; bool sane = car.transform.up.y > 0.85f && car.GroundedWheels >= 3; Report(what, sane, $"바로 선 정도 {car.transform.up.y:F2}, 닿은 바퀴 {car.GroundedWheels}");
            if (leave) { bool got = car.Leave(); Vector3 b = body.transform.position; Report("차에서 내리기", got && body.enabled && Mathf.Abs(b.y - Terrain.activeTerrain.SampleHeight(b)) < 0.5f, $"자리 {Here}"); player.enabled = false; }
            return true;
        }

        private static FirstPersonController player; private static CharacterController body; private static ShipLift lift; private static int route;
        /// <summary>돌아볼 길(Blender 좌표 x, y, 바닥 높이). 이름이 빈 곳은 지나는 점.</summary>
        private static readonly (string name, float x, float y, float floor)[] Route =
        {
            ("동면실 앞", 0, 18.3f, 9.2f), ("동면실", 0, 19.9f, 9.2f), ("", 0, 18.4f, 9.2f), ("", 2.2f, 18.2f, 9.2f), ("", 2.2f, 17.3f, 9.2f), ("에어록", 5.2f, 17.2f, 9.2f), ("", 2.2f, 17.3f, 9.2f), ("", 2.2f, 18.2f, 9.2f), ("", 0, 18.4f, 9.2f), ("승강기 바닥을 밟고 지나기", 0, 17f, 9.42f), ("", 0, 15.85f, 9.3f), ("식당·침상", 0, 14.6f, 9.2f), ("", 0, 11.3f, 9.2f), ("격납고 위 통로", 0, 9.8f, 9.2f),
            ("", -3.2f, 9.7f, 9.2f), ("계단 아래", -3.2f, 3.6f, 5.6f), ("탐사차 옆", -2.15f, 3.8f, 5.6f), ("", -2.15f, 8.7f, 5.6f), ("", 0, 8.65f, 5.6f), ("", 0, 9.9f, 5.6f), ("정비소", 0, 12f, 5.6f), ("", 0, 16.2f, 5.6f), ("창고", 0, 18f, 5.6f), ("", 0, 16.2f, 5.6f), ("", 0, 12f, 5.6f), ("", 0, 8.65f, 5.6f), ("", 2.16f, 8.65f, 5.6f), ("", 2.16f, 3.55f, 5.6f),
            ("", 3f, 3.2f, 5.6f), ("오른쪽 길", 2.75f, -5.3f, 5.6f), ("", 2.1f, -6.1f, 5.6f), ("", 0, -6.1f, 5.6f), ("", 0, -8f, 5.6f), ("동력실 계단", 0, -9.8f, 6.25f), ("동력실", 0, -11.6f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 0, -18.8f, 6.8f), ("재생·수경 구역", 0, -20.8f, 6.8f),
            ("", 0, -18.8f, 6.8f), ("", 2.6f, -18f, 6.8f), ("", 2.6f, -12.4f, 6.8f), ("", 0, -11.4f, 6.8f), ("", 0, -8f, 5.6f), ("", 0, -6.1f, 5.6f), ("", 2.1f, -6.1f, 5.6f), ("", 2.75f, -5.3f, 5.6f), ("", 3f, 3.2f, 5.6f), ("격납고 램프 앞", 0, 3.6f, 5.6f),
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
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0);
            else EditorApplication.ExitPlaymode();
        }
    }
}
