using System.Collections;
using System.Collections.Generic;
using System.Linq;
using RPG.Items;
using RPG.Story;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검 1과 3(무기고, 동면 승무원): 그냥 얻는 총은 둘뿐, 동력로를 고쳐야 장치가 살아나고 한 명마다 광석이 든다.</summary>
    public static class ShipUsePlayCheck
    {
        [MenuItem("RPG/점검/무기고와 동면 장치")] public static void Run() => CheckKit.Run("ShipUse", () =>
        {
            GameObject go = Prop($"{ShipAssembler.Dir}/Ship.prefab", Vector3.zero); var ship = go.GetComponent<ShipController>(); MakePlayer(go.transform.TransformPoint(ShipAssembler.Local(0f, 16f, ShipAssembler.LowerFloor + .08f)), 0f, PlayerKit.Arms.Owned);
            GameObject mast = Box("Relay", new Vector3(150f, 1f, 150f), Vector3.one, new Color32(120, 120, 120, 255)); mast.name = WreckPlacer.NearName; StorySetup.Place(ship, new Vector3(150f, 0f, 150f), new Vector3(0f, 25f, -290f)); SkySetup.Rooms(ship); /* 실내 상자는 하늘을 놓을 때 붙는다 */
            List<string> extra = UseSetup.Audit(); foreach (string id in UseSetup.FreeGuns) if (!UseSetup.Has(id)) extra.Add(id + " 없음"); SessionState.SetString("RPG.ShipUse.Guns", string.Join(", ", extra)); SaveSetup.Bake(go.scene);
        });

        internal static IEnumerator Script()
        {
            Inventory bag = Inventory.I; string guns = SessionState.GetString("RPG.ShipUse.Guns", "?"); Report("그냥 얻는 총은 권총과 소총 하나씩뿐", guns == "", guns); Report("맨몸으로 시작한다", !bag.Store.stacks.Any(s => s.item.kind == ItemKind.Weapon));
            var box = Object.FindObjectsByType<Storage>(FindObjectsSortMode.None).FirstOrDefault(s => s.name == "Personal Box"); Report("개인 상자에 가우스 소총", box != null && box.Store.Count(Of("rifle_gauss")) == 1);
            Pickup gun = Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).FirstOrDefault(p => p.Stack != null && p.Stack.item.id == "pistol_gauss"); Report("무기고에 가우스 권총", gun != null); if (gun != null) { Vector3 at = gun.transform.position; yield return .5f; Report("권총이 받침대 위에 머문다", gun != null && (gun.transform.position - at).magnitude < .1f); gun.Interact(bag.GetComponent<RPG.Interaction.Interactor>()); yield return .2f; Report("권총을 집는다", bag.Store.stacks.Any(s => s.item.id == "pistol_gauss")); }
            Report("배에 제작기가 있다", Object.FindFirstObjectByType<MassConverter>() != null); Report("배 안은 숨 쉴 수 있다", Air.At(Man.position + Vector3.up * 1.6f) == Air.Kind.Ship);

            ShipReactor r = ShipReactor.I; CryoPod[] pods = Object.FindObjectsByType<CryoPod>(FindObjectsSortMode.None); Report("동력로와 동면 장치", r != null && pods.Length > 1, $"{pods.Length}개, 경고 {pods.Count(p => p.warning)}개"); if (r == null || pods.Length == 0) yield break;
            bag.Store.Add(Of("ore_crystal"), 10); /* 30개는 54kg이라 들 수 없다 */ yield return .2f; Report("동력로를 고치기 전에는 깨울 수 없다", pods.All(p => !p.CanInteract)); Report("부품 없이는 고칠 수 없다", !r.CanInteract, r.Prompt);
            foreach (ShipReactor.Part p in r.needs) bag.Store.Add(Of(p.item), p.count); yield return .6f; Report("부품이 있으면 고칠 수 있다", r.CanInteract, r.Prompt); r.Interact(null); yield return r.seconds + .6f; Report("고치면 동력이 돌아온다", r.Repaired && StoryEvents.Has("reactor.repaired")); yield return .7f;
            Report("경고 장치는 그대로 막힌다", pods.Where(p => p.warning).All(p => !p.CanInteract)); CryoPod pod = pods.FirstOrDefault(p => !p.warning && p.awake != null) ?? pods.First(p => !p.warning); int ore = bag.Store.Count(Of("ore_crystal")); pod.Interact(null); yield return .3f; Report("한 명을 깨우면 광석이 든다", ore - bag.Store.Count(Of("ore_crystal")) == pod.cost, $"{ore} → {bag.Store.Count(Of("ore_crystal"))}"); Report("다른 장치는 그대로 잔다", pods.Count(p => p.Now != CryoPod.State.Asleep) == 1);
            yield return 5f; Stand(new Vector3(60f, 0f, 60f)); yield return Until(() => pod.Now == CryoPod.State.Awake, 20f); Report("깨어난다", pod.Now == CryoPod.State.Awake && StoryEvents.Has("crew." + pod.crew), $"{pod.crew} {pod.Now}"); Report("깨어난 사람이 배 안에 서 있다", pod.awake != null && pod.awake.activeInHierarchy); string kept = pod.Capture(); pod.Restore(kept); Report("저장하고 되돌려도 깨어 있다", pod.Now == CryoPod.State.Awake);
        }
    }
}
