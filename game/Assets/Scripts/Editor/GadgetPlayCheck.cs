using System.Collections;
using System.Linq;
using RPG.Creatures;
using RPG.Items;
using RPG.Machines;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검 6: 지도 창, 방패 막기, 승강기(kit_lift), 레이저 울타리, 전송 중계기.</summary>
    public static class GadgetPlayCheck
    {
        private const string DataPath = "Assets/Scenes/_GadgetCheckTerrain.asset";
        [MenuItem("RPG/점검/지도·방패·장치")] public static void Run() => CheckKit.Run("Gadget", () =>
        {
            MakePlayer(new Vector3(0f, .05f, 0f), 0f, PlayerKit.Arms.Owned); string g = WeaponAssembler.Gear; Prop($"{g}/base/laser_fence/machines/laser_fence.prefab", new Vector3(20f, 0f, 0f)).name = "Fence"; Prop($"{g}/base/teleport_relay/machines/teleport_relay.prefab", new Vector3(40f, 0f, 0f)).name = "PadA"; Prop($"{g}/base/teleport_relay/machines/teleport_relay.prefab", new Vector3(80f, 0f, 30f), 90f).name = "PadB"; Prop($"{g}/build/kit_lift/machines/Lift.prefab", new Vector3(-30f, 0f, 0f)).name = "Lift";
            var data = new TerrainData { heightmapResolution = 65, size = new Vector3(400f, 20f, 400f) }; AssetDatabase.CreateAsset(data, DataPath); Terrain.CreateTerrainGameObject(data).transform.position = new Vector3(-200f, -8f, -200f); // 지도에 그릴 땅. 바닥 아래에 둔다
        });

        internal static IEnumerator Script()
        {
            // 지도
            MapWindow map = MapWindow.I; yield return Tap(Key.M); yield return .2f; Report("M으로 지도가 열린다", map != null && map.Open && UiFocus.Busy); yield return Tap(Key.M); yield return .2f; Report("다시 누르면 닫힌다", !map.Open && !UiFocus.Busy); yield return Tap(Key.M); yield return Tap(Key.Escape); yield return .2f; Report("Esc로 닫히고 메뉴는 뜨지 않는다", !map.Open && !UiFocus.Busy); AssetDatabase.DeleteAsset(DataPath);

            // 방패
            var arms = Man.GetComponent<WeaponArsenal>(); PlayerHealth hp = PlayerHealth.I; float Hit(Vector3 way, DamageType type) { float was = hp.Health; hp.TakeDamage(new DamageInfo { amount = 20f, type = type, point = hp.Center, direction = way }); float lost = was - hp.Health; hp.Heal(100f); return lost; }
            Inventory bag = Inventory.I; bag.Store.Add(Of("melee_shield"), 1); if (Of("melee_shield").HeldPrefab != null) bag.Use(bag.Store.stacks.First(s => s.item.id == "melee_shield"));
            else { Debug.Log("[GadgetCheck] 참고: 손에 드는 방패 모델이 아직 없다. 막기는 대역 판으로 본다"); GameObject slab = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.Destroy(slab.GetComponent<Collider>()); slab.name = "Shield Stand-in"; slab.transform.localScale = new Vector3(.5f, .8f, .04f); var stand = new GameObject("Shield"); slab.transform.SetParent(stand.transform, false); stand.AddComponent<Handholds>().style = "Shield"; var held = stand.AddComponent<HeldTool>(); held.kind = HeldTool.Kind.Melee; held.Scripted = true; held.Interact(Man.GetComponent<RPG.Interaction.Interactor>()); }
             yield return 1.6f; Report("방패를 든다", arms.View.Style == "Shield", arms.View.Style); Vector3 ahead = Man.forward; float open = Hit(-ahead, DamageType.Pierce); arms.Scripted = true; arms.ScriptAim = true; yield return .7f; Report("오른쪽 클릭으로 막는다", Guarding.Up(Man.gameObject, out bool shield) && shield, arms.View.Acting);
            float front = Hit(-ahead, DamageType.Pierce), back = Hit(ahead, DamageType.Pierce), poison = Hit(-ahead, DamageType.Poison); Report("앞의 공격은 거의 막는다", open > 10f && front < open * .2f, $"{open:F1} → {front:F1}"); Report("뒤의 공격은 막지 못한다", back > open * .9f, $"{back:F1}"); Report("독은 막지 못한다", poison > 5f, $"{poison:F1}"); arms.ScriptAim = false; yield return .4f; Report("놓으면 자세가 풀린다", !Guarding.Up(Man.gameObject, out _)); arms.Scripted = false; bag.Stow(); yield return .6f;

            // 레이저 울타리
            var fence = GameObject.Find("Fence").GetComponent<Machine>(); var gate = fence.GetComponent<FenceGate>(); Report("울타리 작동이 붙었다", gate != null); if (gate != null) { if (fence.Now == Machine.State.Off) fence.Power(true); yield return Until(() => gate.Live, 5f); Report("켜진다", gate.Live, fence.Now.ToString()); Stand(new Vector3(20f, 0f, -.1f)); float was = hp.Health; yield return .5f; Report("닿으면 다치고 밀려난다", hp.Health < was && Mathf.Abs(Man.position.z) > .3f, $"{was:F0} → {hp.Health:F0}, {Man.position.z:F1}m"); fence.Power(false); yield return Until(() => !gate.Live, 4f); yield return .4f; hp.Heal(200f); Stand(new Vector3(20f, 0f, 0f)); was = hp.Health; yield return .6f; Report("끄면 지나갈 수 있다", hp.Health >= was); }

            // 전송 중계기
            Machine a = GameObject.Find("PadA").GetComponent<Machine>(), b = GameObject.Find("PadB").GetComponent<Machine>(); var pad = a.GetComponent<TeleportPad>(); Report("중계기 작동이 붙었다", pad != null && b.GetComponent<TeleportPad>() != null);
            if (pad != null) { if (a.Now == Machine.State.Off) a.Power(true); yield return Until(() => a.Now == Machine.State.On, 6f); Stand(pad.Stand); a.Work(true); yield return 3f; Report("받는 쪽이 꺼져 있으면 그대로다", (Man.position - pad.Stand).magnitude < 3f); yield return Until(() => a.Now == Machine.State.On, 4f); if (b.Now == Machine.State.Off) b.Power(true); yield return Until(() => b.Now == Machine.State.On, 6f); a.Work(true); yield return 3f; Report("다른 쪽 앞으로 옮겨진다", (Man.position - b.transform.position).magnitude < 3.5f, $"{Man.position}"); yield return Until(() => a.Now == Machine.State.On, 4f); Report("끝나면 대기로 돌아온다", a.Now == Machine.State.On, a.Now.ToString()); }

            // 승강기
            var lift = GameObject.Find("Lift").GetComponentInParent<Machine>(); Transform deck = lift.motion.parts.First(t => t.name == "Lift_Deck"); Bounds plate = deck.GetComponent<Renderer>().bounds; Stand(new Vector3(plate.center.x, plate.min.y + .5f, plate.center.z)); yield return .6f; float low = Man.position.y; Report("승강기를 쓸 수 있다", lift.CanInteract, lift.Prompt); lift.Use(); yield return 5.2f; Report("사람을 태우고 오른다", Man.position.y - low > 2.5f, $"{low:F1} → {Man.position.y:F1}m"); lift.Use(); yield return 5.2f; Report("태우고 내려온다", Mathf.Abs(Man.position.y - low) < .4f, $"{Man.position.y:F1}m");
        }
    }
}
