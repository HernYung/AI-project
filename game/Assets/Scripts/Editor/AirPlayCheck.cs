using System.Collections;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Items;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검 2(생존): 헬멧 벗고 쓰기, 숨 쉴 수 있는 곳, 벗었을 때만 먹기, 공기 만드는 기계의 충전.</summary>
    public static class AirPlayCheck
    {
        [MenuItem("RPG/점검/헬멧과 공기")] public static void Run() => CheckKit.Run("Air", () =>
        {
            MakePlayer(new Vector3(0f, .05f, 0f), 0f, PlayerKit.Arms.Owned); GameObject m = Box("Air Maker", new Vector3(60f, .6f, 0f), new Vector3(1f, 1.2f, 1f), new Color32(90, 110, 120, 255)); m.AddComponent<AirMaker>();
        });

        /// <summary>N을 누른다. 창 없는 실행에서는 커서를 잠글 수 없어 키가 막히므로, 그때는 키가 부르는 것을 바로 부른다.</summary>
        private static IEnumerator Swap(SuitHelmet suit) { if (Cursor.lockState == CursorLockMode.Locked) yield return Tap(Key.N); else { Debug.Log("[AirCheck] 참고: 커서를 잠글 수 없어 N 키 대신 Toggle()로 본다"); suit.Toggle(); yield return .2f; } }

        internal static IEnumerator Script()
        {
            var suit = Man.GetComponent<SuitHelmet>(); Inventory bag = Inventory.I; Report("헬멧 부품이 붙어 있다", suit != null && bag != null); if (suit == null || bag == null) yield break; ItemData food = Of("ration"); bag.Store.Add(food, 3); bag.Store.Add(Of("oxygen"), 1); RPG.Items.Stack meal = bag.Store.stacks.Find(s => s.item == food);
            void Hurt() => PlayerHealth.I.TakeDamage(new DamageInfo { amount = 30f, type = DamageType.Blast, point = PlayerHealth.I.Center, direction = Vector3.forward });

            Report("밖에서는 숨 쉴 수 없다", !Air.Breathable(Man.position + Vector3.up * 1.6f)); yield return Swap(suit); yield return 1f; Report("밖에서는 헬멧이 벗겨지지 않는다", !SuitHelmet.Bare);
            Hurt(); int had = bag.Store.Count(food); bag.Use(meal); yield return .2f; Report("헬멧을 쓰고는 먹을 수 없다", bag.Store.Count(food) == had);
            Air.Force = Air.Kind.Module; yield return Swap(suit); yield return 1.2f; Report("안에서 벗는다", SuitHelmet.Bare && SuitHelmet.Seal < .05f, $"가려짐 {SuitHelmet.Seal:F2}, 커서 {Cursor.lockState}, 할 수 있다 {RPG.Player.PlayerState.CanAct}, 서 있다 {Man.GetComponent<PlayerView>().OnFoot}"); bag.Use(meal); yield return .3f; Report("벗으면 먹는다", bag.Store.Count(food) == had - 1);
            Air.Force = null; yield return 2f; Report("밖에 나가면 저절로 쓴다", !SuitHelmet.Bare && SuitHelmet.Seal > .95f); float hp = PlayerHealth.I.Health; yield return 3f; Report("밖에 오래 있어도 산소로 다치지 않는다", PlayerHealth.I.Health >= hp);

            var maker = Object.FindFirstObjectByType<AirMaker>(); Stand(new Vector3(60f, 0f, -2f)); yield return .3f; Report("빈 기계 둘레는 숨 쉴 수 없다", !maker.Running && Air.At(Man.position) == Air.Kind.None); Report("산소통이 충전재다", maker.CanInteract, maker.Prompt); maker.Interact(null); yield return .2f;
            Report("채우면 둘레에서 숨 쉴 수 있다", maker.Running && Air.At(Man.position) == Air.Kind.Maker && bag.Store.Count(Of("oxygen")) == 0, $"{maker.Left:F0}분"); string kept = maker.Capture(); maker.Restore("{\"left\":0}"); Report("남은 시간이 0이면 멎는다", !maker.Running); maker.Restore(kept); Report("저장한 시간이 돌아온다", maker.Running);
            yield return Swap(suit); yield return 1f; Report("기계 옆에서 벗는다", SuitHelmet.Bare); Stand(new Vector3(20f, 0f, 0f)); yield return 2f; Report("벗어나면 쓴다", !SuitHelmet.Bare);
        }
    }
}
