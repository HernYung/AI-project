using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.Story;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Key = UnityEngine.InputSystem.Key;
using Object = UnityEngine.Object;
using Stack = RPG.Items.Stack;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫날을 플레이어처럼 처음부터 끝까지 따라간다: 깨어남 → 권총 → 소총 → 채광기로 광맥 → 제작기 → 동력로 → 크루 깨우기 → 새 차량.
    /// 물건은 장면에 놓인 것만 쓰고, 언제나 둘레에 설 자리를 찾아 바라보고 E를 누른다. 아무것도 거저 넣지 않으므로 중간이 막히면 그 뒤도 실패한다.
    /// 자리 사이는 걷지 않고 옮긴다(배 안팎의 길은 RegionPlayCheck가 걷는다).
    /// </summary>
    public static class FirstDayPlayCheck
    {
        [MenuItem("RPG/점검/첫날 따라가기")] public static void Run() => RunIn("FirstDay", "Assets/Scenes/Region01.unity");

        private static Transform eye; private static Interactor hands; private static Inventory bag;
        private static ItemStore Store => bag.Store;
        private static void LookAt(Vector3 at) => eye.rotation = Quaternion.LookRotation(at - eye.position);

        /// <summary>둘레에서 설 수 있고 손이 닿는 자리를 찾아 서서 바라본다.</summary>
        private static bool Face(Component thing, int skip = 0)
        {
            Physics.SyncTransforms(); float tall = eye.localPosition.y;
            foreach (Collider c in thing.GetComponentsInChildren<Collider>().Where(c => c.enabled && !c.isTrigger)) foreach (float part in new[] { .5f, .8f, .25f }) for (float far = .7f; far < 4.5f; far += .3f) for (int a = 0; a < 360; a += 20)
            {
                Vector3 aim = new Vector3(c.bounds.center.x, Mathf.Lerp(c.bounds.min.y, c.bounds.max.y, part), c.bounds.center.z), side = aim + Quaternion.Euler(0f, a, 0f) * Vector3.forward * far;
                if (!Physics.Raycast(side + Vector3.up * .7f, Vector3.down, out RaycastHit floor, 3.2f, ~0, QueryTriggerInteraction.Ignore) || floor.normal.y < .75f || floor.collider.transform.IsChildOf(thing.transform)) continue;
                Vector3 at = floor.point, look = at + Vector3.up * (tall + .05f); if (Physics.CheckCapsule(at + Vector3.up * .45f, at + Vector3.up * 1.5f, .34f, ~0, QueryTriggerInteraction.Ignore) && !Mine(at)) continue;
                if (!Physics.Raycast(look, aim - look, out RaycastHit hit, 2.3f, ~0, QueryTriggerInteraction.Ignore) || !Owns(thing, hit.collider)) continue; if (skip-- > 0) continue; Stand(at); LookAt(aim); return true;
            }
            return false;
        }
        private static bool Owns(Component thing, Collider c) => c.GetComponentInParent<IInteractable>() is Component i ? i == thing : c.transform.IsChildOf(thing.transform);
        private static bool Mine(Vector3 at) => Physics.OverlapCapsule(at + Vector3.up * .45f, at + Vector3.up * 1.5f, .34f, ~0, QueryTriggerInteraction.Ignore).All(c => c.transform.IsChildOf(Man));

        private static bool used; private static string said;
        /// <summary>다가가 바라보고 E. used에 눌렀는지, said에 안내 글을 남긴다.</summary>
        private static IEnumerator Use(Component thing)
        {
            used = false; said = "물건이 없다"; if (thing == null) yield break;
            for (int i = 0; i < 6 && !used; i++) // 조금씩 다른 자리에서 다시 겨눈다
            {
                if (!Face(thing, i * 5)) { if (i == 0) said = "설 자리나 보이는 각도가 없다"; yield break; }
                yield return .25f; IInteractable now = hands.Current; said = now == null ? "아무것도 바라보지 않는다" : now.Prompt; if (!(now is Component c) || c != thing || !now.CanInteract) continue; yield return Tap(Key.E); used = true; yield return .3f;
            }
        }

        // 소리가 적힌 대사가 나올 때 그 소리 파일이 정말 울리는지 듣는다
        private static readonly List<string> heard = new List<string>(), mute = new List<string>();
        private static void Listen(Spoken s)
        {
            string want = StoryData.Talks.SelectMany(t => t.lines).Where(l => l.text == s.text && !string.IsNullOrEmpty(l.sound)).Select(l => l.sound).FirstOrDefault(); if (want == null) return;
            bool on = Dialogue.I != null && Dialogue.I.GetComponents<AudioSource>().Any(a => a.isPlaying && a.clip != null && a.clip.name == want && a.clip.length > .5f); (on ? heard : mute).Add(want);
        }

        internal static IEnumerator Script()
        {
            string dir = Path.Combine(Path.GetTempPath(), "RPG_FirstDayCheck"); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = dir; heard.Clear(); mute.Clear(); Dialogue.Said -= Listen; Dialogue.Said += Listen; // 진짜 저장을 건드리지 않는다
            bag = Inventory.I; eye = Man.GetComponentInChildren<Camera>().transform; hands = Man.GetComponent<Interactor>(); var screens = Object.FindFirstObjectByType<ItemScreens>(); var ship = Object.FindFirstObjectByType<ShipController>();

            // ---------- 1 깨어남 ----------
            yield return Until(() => Object.FindFirstObjectByType<Opening>().Now == Opening.Stage.Done, 60f); yield return .5f; Report("깨어나 움직일 수 있다", StoryEvents.Has("opening.awake") && PlayerFeel.Move == 1f && PlayerState.CanAct, $"{Object.FindFirstObjectByType<Opening>()?.Now}, 걸음 {PlayerFeel.Move:F2}, 창 {RPG.UI.UiFocus.Busy}, {Time.timeSinceLevelLoad:F0}초"); Report("빈손으로 시작한다", !Store.stacks.Any(s => s.item.kind == ItemKind.Weapon)); Man.GetComponent<FirstPersonController>().enabled = false;

            // ---------- 2 권총, 3 소총 ----------
            Pickup Lying(string id) => Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).FirstOrDefault(p => p.Stack != null && p.Stack.item.id == id);
            Pickup lies = Lying("pistol_gauss"); Transform cart = GameObject.Find("Armory Cart")?.transform; if (lies != null && cart != null)
            {
                float top = cart.GetComponent<MeshFilter>().sharedMesh.bounds.max.y, gap = lies.GetComponentsInChildren<MeshFilter>().Where(f => f.sharedMesh != null && f.GetComponent<Renderer>() is Renderer r && r.enabled).SelectMany(f => f.sharedMesh.vertices.Select(v => (cart.InverseTransformPoint(f.transform.TransformPoint(v)).y - top) * cart.lossyScale.y)).Min();
                Report("권총이 수레 상판에 닿아 있다", gap > -.004f && gap < .004f, $"틈 {gap * 1000f:F1}mm"); Vector3 mid = WeaponAssembler.BoundsOf(lies.transform, null).center, front = cart.forward; RegionPlayCheck.Photos(("n1_play", mid + front * .62f + Vector3.up * .5f, mid), ("n1_low", mid + front * .5f + cart.right * .25f + Vector3.up * .07f, mid));
            }
            yield return Use(Lying("pistol_gauss")); Report("배 무기고에서 권총을 집는다", Store.Count(Of("pistol_gauss")) == 1, said);
            var box = Object.FindObjectsByType<Storage>(FindObjectsSortMode.None).FirstOrDefault(s => s.name == "Personal Box"); yield return Use(box); Report("개인 상자를 연다", used && (!screens.Usable || screens.Open == ItemScreens.Page.Box), said);
            if (box != null && used) foreach (Stack s in box.Store.stacks.ToArray()) bag.TakeFrom(box.Store, s, s.count); if (screens.Usable) screens.Close(); yield return .3f; Report("소총과 먹을 것을 꺼낸다", Store.Count(Of("rifle_gauss")) == 1 && Store.Count(Of("ration")) > 0, $"짐 {bag.Load:F1}kg");

            // ---------- 우주복 ----------
            Vector3 In(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z)); var thin = new List<string>(); int trod = 0; // 우주복 없이 다닐 자리마다 공기가 있는지 본다
            foreach (float deck in new[] { ShipAssembler.LowerFloor, ShipAssembler.UpperFloor, ShipAssembler.BridgeFloor }) for (float x = -3f; x <= 3f; x += .5f) for (float y = -9.5f; y <= 20.5f; y += .5f)
            {
                Vector3 top = In(x, y, deck + 1f); if (!Physics.Raycast(top, Vector3.down, out RaycastHit floor, 1.4f, ~0, QueryTriggerInteraction.Ignore) || Mathf.Abs(floor.distance - 1f) > .15f || !floor.collider.transform.IsChildOf(ship.transform) || floor.collider.GetComponentInParent<HabModule>() != null /* 매달린 거주 모듈의 가구 위 */ || !Physics.Raycast(top, Vector3.up, out RaycastHit roof, 9f, ~0, QueryTriggerInteraction.Ignore) || !roof.collider.transform.IsChildOf(ship.transform)) continue;
                trod++; if (!Air.Breathable(top + Vector3.up * .65f)) thin.Add($"({x:F1},{y:F1},{deck:F0})");
            }
            Transform lifter = ship.GetComponentInChildren<ShipLift>().transform; Vector3 shaft = ship.transform.InverseTransformPoint(lifter.position); for (float z = ShipAssembler.LowerFloor; z <= ShipAssembler.BridgeFloor; z += .5f) if (!Air.Breathable(ship.transform.TransformPoint(new Vector3(shaft.x, z + 1.65f, shaft.z)))) thin.Add($"승강기 {z:F1}");
            Report("배 안 어디서나 우주복 없이 숨 쉰다", trod > 60 && thin.Count == 0, $"{trod}자리 중 막힌 곳 {thin.Count}: {string.Join(" ", thin.Take(40))}"); Report("깨어난 뒤 다친 데가 없다", PlayerHealth.I.Health >= 99f, $"{PlayerHealth.I.Health:F0}");
            var bay = Object.FindObjectsByType<SuitBay>(FindObjectsSortMode.None).FirstOrDefault(b => b.Mine); Report("점프슈트 차림이고 우주복은 걸려 있다", !RPG.FirstPerson.BodySuit.Worn && bay != null && bay.suit != null && bay.suit.activeSelf); Report("우주복을 입으라고 안내한다", Objectives.I.Current?.step.id == "suit" || !StoryEvents.Has("opening.panels"), Objectives.I.Current?.step.id);
            yield return Use(bay); yield return Until(() => RPG.FirstPerson.BodySuit.Worn && !RPG.FirstPerson.BodySuit.Changing, 8f); Report("탈의실에서 우주복을 입는다", RPG.FirstPerson.BodySuit.Worn, said); if (!RPG.FirstPerson.BodySuit.Worn) RPG.FirstPerson.BodySuit.Set(true);

            // ---------- 4 채광기와 광맥 ----------
            ItemData miner = Of("tool_miner"), ore = Of("ore_crystal"); yield return Use(Lying("tool_miner")); Report("광석을 캘 도구를 얻는다", Store.Count(miner) == 1, said); if (Store.Count(miner) == 0) yield break;
            OreVein[] veins = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item == ore).OrderBy(v => (v.transform.position - ship.transform.position).sqrMagnitude).ToArray(); Report("배 가까이에 결정 광맥이 있다", veins.Length > 1 && (veins[1].transform.position - ship.transform.position).magnitude < 160f, veins.Length > 1 ? $"{veins.Length}곳, 가까운 둘 {(veins[0].transform.position - ship.transform.position).magnitude:F0}m, {(veins[1].transform.position - ship.transform.position).magnitude:F0}m" : $"{veins.Length}곳");
            OreVein[] field = veins.Take(1).Concat(veins.Skip(1).OrderBy(v => (v.transform.position - veins[0].transform.position).sqrMagnitude)).ToArray(); for (int i = 0; i < 10 && i < field.Length && Store.Count(ore) < 5 + 3; i++) yield return Dig(field[i], miner, ore); // 한 밭에서 필요한 만큼 캔다
            int need = 5 + 3; Report("고치고 깨울 만큼 광석을 모은다", Store.Count(ore) >= need, $"{Store.Count(ore)}/{need}개, 짐 {bag.Load:F1}kg"); Report("광석이 이야기에 세어진다", StoryEvents.Count("ore.mined") >= Store.Count(ore), $"{StoryEvents.Count("ore.mined")}"); if (Store.Count(ore) < need) yield break;

            // ---------- 5 제작기 ----------
            var maker = Object.FindFirstObjectByType<MassConverter>(); yield return Use(maker); Report("제작기를 연다", used && (!screens.Usable || screens.Open == ItemScreens.Page.Converter), said); if (!used) yield break; int fed = maker.Feed(Store, ore, 3); if (screens.Usable) screens.Close(); Report("광석을 에너지로 바꾼다", fed == 3, $"에너지 {maker.Energy:F0}");
            foreach (ShipReactor.Part p in ShipReactor.I.needs) for (int i = 0; i < p.count; i++)
            {
                Recipe r = RecipeTable.For(Of(p.item)); string why = maker.Why(r, Store); bool made = maker.Make(r, Store); yield return Until(() => maker.Ready || maker.PlateBusy && maker.Now == MassConverter.State.Idle, r.seconds + 4f); yield return .6f; int had = Store.Count(r.item);
                Pickup done = Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).FirstOrDefault(q => maker.Holds(q)); yield return Use(done); Report($"{r.item.displayName}을(를) 만들어 집는다", made && Store.Count(r.item) == had + 1, why ?? said);
            }

            // ---------- 6 동력로, 7 크루 ----------
            yield return Use(ShipReactor.I); Report("동력로에 부품을 끼운다", used && ShipReactor.I.Working, said); yield return Until(() => ShipReactor.I.Repaired, 10f); Report("동력로가 돌아온다", ShipReactor.I.Repaired && StoryEvents.Has("reactor.repaired")); if (!ShipReactor.I.Repaired) yield break; yield return 1f;
            CryoPod[] pods = Object.FindObjectsByType<CryoPod>(FindObjectsSortMode.None).Where(p => !p.warning).ToArray(); CryoPod pod = null; foreach (CryoPod p in pods) { yield return Use(p); if (used) { pod = p; break; } } Report("크루 한 명을 깨운다", pod != null && pod.Now != CryoPod.State.Asleep, $"{said}, 장치 {pods.Length}개"); if (pod == null) yield break;
            yield return Until(() => StoryEvents.Has("crew.awake"), 12f); OnGround(ship.transform.position + ship.transform.right * 60f); yield return Until(() => pod.Now == CryoPod.State.Awake, 10f); Report("깨어난 사람이 배 안에 선다", pod.Now == CryoPod.State.Awake && pod.awake != null && pod.awake.activeInHierarchy, $"{pod.crew} {pod.Now}");

            // ---------- 8 새 차량 ----------
            var drop = Object.FindFirstObjectByType<CargoDrop>(); eye.rotation = Quaternion.LookRotation(Vector3.up); yield return Until(() => drop != null && drop.Done, 8f); Report("새 차량이 배 옆에 나타난다", drop != null && drop.Done && drop.items.Length > 0 && drop.items.All(g => g.activeInHierarchy), drop != null ? $"{drop.items.Length}대" : ""); if (drop == null || !drop.Done) yield break; yield return 1f;
            VehicleController ride = null; foreach (GameObject g in drop.items) { var car = g.GetComponent<VehicleController>(); bool can = Face(car); if (can) { yield return .25f; can = ReferenceEquals(hands.Current, car) && hands.Current.CanInteract; } Report($"{car.displayName}: 다가가면 탈 수 있다", can, hands.Current?.Prompt); if (can && (ride == null || g.name.EndsWith("hauler"))) ride = car; } if (ride == null) yield break;
            yield return Use(ride); yield return 1.2f; Report($"{ride.displayName}에 탄다", ride.Driven && ReferenceEquals(PlayerState.Riding, ride), said); if (!ride.Driven) yield break; Vector3 from = ride.transform.position; ride.Command = new Vector3(0f, 1f, 0f); yield return 4f; Report("몰고 나간다", (ride.transform.position - from).magnitude > 4f, $"{(ride.transform.position - from).magnitude:F1}m"); ride.Command = Vector3.zero; yield return Until(() => Mathf.Abs(ride.Speed) < .4f, 8f); yield return .4f; Report("내린다", ride.Leave());
            string[] day = { "ship_day_repaired", "ship_day_creature", "ship_day_night", "ship_day_cryo", "ship_day_reactor" }; Report("함선 음성이 대사와 함께 울린다", heard.Count > 0 && mute.Count == 0, $"울림 {string.Join(", ", heard.Distinct())} / 소리 없음 {string.Join(", ", mute.Distinct())} / 이번 첫날에 나오지 않은 대사 {string.Join(", ", day.Except(heard).Except(mute))}");
            Report("첫날을 살아서 마친다", !PlayerState.Down, $"체력 {PlayerHealth.I.Health:F0}/{PlayerHealth.I.maxHealth:F0}");
        }

        private static void OnGround(Vector3 at) { Terrain t = Terrain.activeTerrain; at.y = t.SampleHeight(at) + t.transform.position.y; Stand(at); }

        private static IEnumerator Dig(OreVein v, ItemData miner, ItemData ore)
        { int chunks = v.chunks;
            string name = v.name; if (!Face(v)) { Report($"{name}: 광맥 앞에 선다", false); yield break; } bag.Use(Store.Find(miner)); yield return 2f; HeldTool t = HeldTool.InHand; Report($"{name}: 채광기를 든다", t != null); if (t == null) yield break;
            t.Scripted = true; t.ScriptUse = true; float end = Time.time + 25f; while (v != null && v.Left > 0 && Time.time < end) { Collider c = v.GetComponentInChildren<Collider>(); if (c != null) LookAt(new Vector3(c.bounds.center.x, Mathf.Lerp(c.bounds.min.y, c.bounds.max.y, .45f), c.bounds.center.z)); yield return null; }
            t.ScriptUse = false; bool broke = v == null || v.Left <= 0; Collider hull = broke ? null : v.GetComponentInChildren<Collider>(); string stuck = broke ? "다 캠" : $"남은 {v.Left}, 눈에서 광맥까지 {Vector3.Distance(eye.position, hull.ClosestPoint(eye.position)):F2}m, 앞에 맞는 것 {(RPG.Weapons.Area.Ray(eye.position, eye.forward, out RaycastHit front, 6f, Man.gameObject) ? $"{front.collider.name} {front.distance:F2}m" : "없음")}, 닿는 거리 {t.reach}"; yield return 1.5f; bag.Stow(); yield return 1f; int had = Store.Count(ore), lying = 0; Terrain land = Terrain.activeTerrain; Vector3 here = Man.position; string spots = string.Join(" ", Pickup.Loose.Where(p => p != null && p.Stack != null && p.Stack.item == ore).Select(p => $"[{(p.transform.position - here).magnitude:F1}m, 땅에서 {p.transform.position.y - land.SampleHeight(p.transform.position) - land.transform.position.y:F1}m, {p.GetComponent<Rigidbody>().linearVelocity.magnitude:F1}m/s]"));
            foreach (Pickup p in Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Where(p => p.Stack != null && p.Stack.item == ore && (p.transform.position - Man.position).magnitude < 12f).ToArray()) { lying++; if (p != null) yield return Use(p); }
            Report($"{name}: 캐서 덩이를 줍는다", broke && (Store.Count(ore) - had >= chunks || said != null && said.Contains("무거워") && lying >= chunks && Store.Count(ore) >= 5 + 3), /* 짐이 꽉 차면 남기는 것이 맞다 */ $"나온 것 {lying}, 주운 것 {Store.Count(ore) - had}, 마지막 {said}, 덩이 자리 {spots}, {stuck}");
        }
    }
}
