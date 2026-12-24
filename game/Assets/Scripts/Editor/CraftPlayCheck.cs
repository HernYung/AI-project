using System.Collections;
using System.Linq;
using RPG.Interaction;
using RPG.Player;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검 4(새 차량): 다섯 대를 타고, 몰고, 내린다. 땅 차량은 바퀴가 닿고, 바이크는 낮게 뜨고, 강하선은 수직으로 뜨고 내려앉는다.</summary>
    public static class CraftPlayCheck
    {
        [MenuItem("RPG/점검/새 차량")] public static void Run() => CheckKit.Run("Craft", () =>
        {
            MakePlayer(new Vector3(0f, .05f, -30f), 0f, PlayerKit.Arms.Owned); float x = -60f; foreach (CraftAssembler.Spec s in CraftAssembler.Specs) { GameObject p = CraftAssembler.Build(s.key); if (p != null) { var go = (GameObject)PrefabUtility.InstantiatePrefab(p); go.name = "Craft_" + s.key; go.transform.position = new Vector3(x, .03f, 0f); } x += 30f; }
        });

        internal static IEnumerator Script()
        {
            var who = Man.GetComponent<FirstPersonController>(); var hands = Man.GetComponent<Interactor>();
            foreach (CraftAssembler.Spec s in CraftAssembler.Specs)
            {
                GameObject go = GameObject.Find("Craft_" + s.key); Report($"{s.title}: 프리팹", go != null); if (go == null) continue; var car = go.GetComponent<VehicleController>(); LODGroup lod = go.GetComponent<LODGroup>(); Report($"{s.title}: 먼 거리 모형", lod != null && lod.lodCount == 2 && lod.GetLODs()[1].renderers.Length > 0, lod != null ? $"{lod.GetLODs()[0].renderers.Length} → {lod.GetLODs().Last().renderers.Length}" : "");
                Vector3 home = go.transform.position; car.Board(who, hands); yield return s.fly ? 3.2f : 1.2f; Report($"{s.title}: 탄다", car.Driven && ReferenceEquals(PlayerState.Riding, car)); if (car.rig.cabin.Length > 0) Report($"{s.title}: 실내등이 켜진다", car.rig.cabin.All(l => l.enabled)); if (!car.Driven) continue;
                if (car.flight == null) { Report($"{s.title}: 바퀴가 땅에 닿는다", car.GroundedWheels >= car.wheels.Length - 1, $"{car.GroundedWheels}/{car.wheels.Length}, 높이 {go.transform.position.y - home.y:F2}m"); yield return Drive(car, s, home); }
                else if (car.flight.kind == CraftFlight.Kind.Hover) { Report($"{s.title}: 낮게 떠 있다", car.flight.Height > .1f && car.flight.Height < .6f, $"{car.flight.Height:F2}m"); yield return Drive(car, s, home); Report($"{s.title}: 달린 뒤에도 낮다", car.flight.Height < 1f, $"{car.flight.Height:F2}m"); }
                else yield return Fly(car, s);
                car.Command = Vector3.zero; car.Lift = null; yield return Until(() => Mathf.Abs(car.Speed) < .4f, 8f); yield return .4f; bool left = car.Leave(); Report($"{s.title}: 내린다", left && !car.Driven && PlayerState.Riding == null); if (!left) car.Leave(true); yield return Until(() => car.Parked, 8f); Report($"{s.title}: 내리면 선다", car.Parked && Vector3.Angle(go.transform.up, Vector3.up) < 6f, $"기울기 {Vector3.Angle(go.transform.up, Vector3.up):F1}도");
                string kept = car.Capture(); Vector3 at = go.transform.position; go.transform.position += Vector3.right * 5f; car.Restore(kept); Report($"{s.title}: 자리가 저장된다", (go.transform.position - at).magnitude < .1f);
                if (car.rig.door) { car.rig.ToggleDoor(); yield return .3f; Report($"{s.title}: 문이 열리고 등이 켜진다", car.rig.DoorOpen && car.rig.LightsOn); car.rig.ToggleDoor(); yield return .2f; }
            }
            // 이동 기지: 펴 놓으면 달리지 못한다
            var home2 = GameObject.Find("Craft_crawler_base").GetComponent<VehicleController>(); home2.Board(who, hands); yield return .8f; home2.ToggleArms(); yield return 9f; Vector3 was = home2.transform.position; home2.Command = new Vector3(0f, 1f, 0f); yield return 2f; Report("이동 기지: 펴 놓으면 달리지 않는다", home2.rig.Unfolded && (home2.transform.position - was).magnitude < .3f); home2.ToggleArms(); yield return 9f; home2.Command = new Vector3(0f, 1f, 0f); yield return 3f; Report("이동 기지: 접으면 다시 달린다", (home2.transform.position - was).magnitude > 1f); home2.Leave(true); yield return .3f;
        }

        private static IEnumerator Drive(VehicleController car, CraftAssembler.Spec s, Vector3 home)
        {
            car.Command = new Vector3(0f, 1f, 0f); yield return 5f; Report($"{s.title}: 앞으로 달린다", car.Speed > s.top * .5f, $"{car.Speed:F1}/{s.top}m/s"); float yaw = car.transform.eulerAngles.y; car.Command = new Vector3(1f, .5f, 0f); yield return 2f; Report($"{s.title}: 오른쪽으로 돈다", Mathf.DeltaAngle(yaw, car.transform.eulerAngles.y) > 8f, $"{Mathf.DeltaAngle(yaw, car.transform.eulerAngles.y):F0}도"); Report($"{s.title}: 넘어지지 않는다", Vector3.Angle(car.transform.up, Vector3.up) < 30f);
        }

        private static IEnumerator Fly(VehicleController car, CraftAssembler.Spec s)
        {
            CraftFlight f = car.flight; Report($"{s.title}: 타도 가만히 앉아 있다", f.Landed && f.Height < .4f, $"{f.Height:F2}m"); car.Command = Vector3.zero; car.Lift = 1f; yield return 5f; float h = f.Height; Report($"{s.title}: 수직으로 뜬다", h > 12f && Mathf.Abs(car.Speed) < 2f, $"{h:F0}m"); Report($"{s.title}: 다리를 접는다", !f.LegsOut); Report($"{s.title}: 떠서는 내리지 않는다", !car.Leave());
            car.Lift = 0f; yield return 2f; h = f.Height; yield return 2f; Report($"{s.title}: 그 높이에 머문다", Mathf.Abs(f.Height - h) < 1.5f, $"{h:F1} → {f.Height:F1}m"); car.Command = new Vector3(0f, 1f, 0f); yield return 4f; Report($"{s.title}: 추진기를 눕혀 앞으로 난다", car.Speed > 12f && f.Tilt > .3f, $"{car.Speed:F0}m/s, 기울기 {f.Tilt:F2}"); float yaw = car.transform.eulerAngles.y; car.Command = new Vector3(1f, .3f, 0f); yield return 2f; Report($"{s.title}: 돈다", Mathf.DeltaAngle(yaw, car.transform.eulerAngles.y) > 20f);
            car.Command = Vector3.zero; car.Lift = -1f; yield return Until(() => f.Landed, 25f); Report($"{s.title}: 내려앉는다", f.Landed && f.LegsOut, $"{f.Height:F2}m");
        }
    }
}
