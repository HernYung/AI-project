using RPG.Core;
using RPG.Items;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 헬멧을 쓰고 벗는다(SYS-0008). 숨 쉴 수 있는 곳에서만 벗고, 벗어야 먹고 마신다. 벗은 채로 밖에 나가면 저절로 쓴다. 산소는 줄지 않는다.
    /// PlayerView가 붙인다. 테두리는 Visor가 Seal을 보고 올리고 내린다. 저장은 WorldState가 맡는다.
    /// </summary>
    public class SuitHelmet : MonoBehaviour
    {
        private const float MoveSeconds = 0.55f, Grace = 0.6f; // 방과 방 사이 판정이 빈틈에서 끊겨도 이만큼은 기다린다
        private static readonly HandClip TakeOff = new HandClip("Helmet.off", 1.15f).W(0, 0, 0, 0, stop: true).W(.30f, -2, -14, -4, 16, 0, 0).W(.80f, -2, -14, -4, 16, 0, 0).W(1.15f, 0, 0, 0, stop: true)
            .LE(0, -26, -50, 18, 0, 0, 40).LE(.32f, -13, -13, 27, -20, -30, 40, "Grab", true).LE(.50f, -13, -12, 27, -20, -30, 40, "Grab", true).LE(.80f, -15, 14, 26, -40, -30, 40, "Grab").LE(1.15f, -30, -48, 20, 0, 0, 40);
        private static readonly HandClip PutOn = new HandClip("Helmet.on", 1.15f).W(0, 0, 0, 0, stop: true).W(.30f, -2, -14, -4, 16, 0, 0).W(.80f, -2, -14, -4, 16, 0, 0).W(1.15f, 0, 0, 0, stop: true)
            .LE(0, -30, -48, 20, 0, 0, 40).LE(.34f, -15, 14, 26, -40, -30, 40, "Grab").LE(.62f, -13, -12, 27, -20, -30, 40, "Grab", true).LE(.80f, -13, -13, 27, -20, -30, 40, "Grab", true).LE(1.15f, -26, -50, 18, 0, 0, 40);

        /// <summary>헬멧을 벗고 있다.</summary>
        public static bool Bare { get; private set; }
        /// <summary>쓴 정도 0~1. Visor가 읽는다.</summary>
        public static float Seal { get; private set; } = 1f;

        private PlayerView view;
        private InputAction key;
        private float outside, wait;
        private bool told;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { Bare = false; Seal = 1f; }
        /// <summary>동작 없이 바로. 불러오기와 검사에서 쓴다.</summary>
        public static void Set(bool bare) { Bare = bare; Seal = bare ? 0f : 1f; }

        public void Setup(PlayerView v) { view = v; Inventory.Stops = Stop; key = GameInput.Make("Helmet"); key.Enable(); }
        private void OnDestroy() { if (Inventory.Stops == Stop) Inventory.Stops = null; key?.Dispose(); Set(false); }

        public bool Here => Air.Breathable(view.Eye.position);

        /// <summary>쓰면 안 되는 까닭. 없으면 null.</summary>
        private string Stop(ItemData item)
        {
            if (item.use != ItemUse.Eat && item.use != ItemUse.Drink || Bare) return null;
            return Here ? $"헬멧을 벗어야 먹을 수 있다 ({GameInput.Label("Helmet")})" : "여기 공기로는 숨 쉴 수 없어 헬멧을 못 벗는다. 우주선이나 거주 모듈 안에서 먹는다";
        }

        /// <summary>쓰거나 벗는다. 못 벗는 곳이면 까닭을 띄우고 false.</summary>
        public bool Toggle()
        {
            if (!BodySuit.Sealed) { Hud.Notice("우주복을 벗어 헬멧이 없다. 탈의실에서 우주복을 입는다", true); RPG.Audio.Sound.Flat("ui/deny"); return false; }
            if (!Bare && !Here) { Hud.Notice("여기 공기로는 숨 쉴 수 없다. 헬멧을 벗지 않는다", true); RPG.Audio.Sound.Flat("ui/deny"); return false; }
            Swap(!Bare); return true;
        }
        private void Swap(bool bare)
        {
            Bare = bare; wait = 0f; WeaponArsenal a = view.Arsenal; if (view.OnFoot && a != null && a.isActiveAndEnabled && a.View.Arms != null && !a.Switching && a.View.Acting == null && (a.Current == null || !a.Current.Reloading) && a.View.Act(bare ? TakeOff : PutOn)) wait = bare ? 0.45f : 0.3f; // 손이 닿을 때 움직인다
            RPG.Audio.Sound.Play(bare ? "machine/latch" : "body/capsule_close", view.Eye.position, 0.5f, 1.2f, view.Eye);
        }

        private void Update()
        {
            if (view == null || view.Eye == null) return; float dt = Time.deltaTime; if (wait > 0f) wait -= dt; else Seal = Mathf.MoveTowards(Seal, Bare ? 0f : 1f, dt / MoveSeconds);
            if (PlayerState.Down || PlayerFeel.Locked) return; bool here = Here;
            if (!BodySuit.Sealed) outside = 0f; else if (Bare) { outside = here ? 0f : outside + dt; if (outside > Grace) { outside = 0f; Swap(false); Hud.Notice("숨 쉴 수 없는 곳이다. 헬멧을 다시 썼다", true); } }
            else if (here && !told && view.OnFoot) { told = true; Hud.Notice($"여기서는 숨 쉴 수 있다. {GameInput.Label("Helmet")} 키로 헬멧을 벗고 쓴다"); }
            if (key.WasPressedThisFrame() && PlayerState.CanAct && view.OnFoot && Cursor.lockState == CursorLockMode.Locked) Toggle();
        }
    }
}
