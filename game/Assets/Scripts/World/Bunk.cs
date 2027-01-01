using System.Collections;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.World
{
    /// <summary>배와 거주 모듈의 침대. 누우면 다음 아침까지 시간이 간다. 몸은 낫지만 개척지의 전쟁도 그만큼 나아간다. 장면의 침대 충돌체(Col.bunk…)에 저절로 붙는다.</summary>
    public class Bunk : MonoBehaviour, IInteractable
    {
        private const float Morning = 6.5f; public const string Rested = "rested";
        private static bool resting;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => resting = false;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { SceneManager.sceneLoaded -= Fit; SceneManager.sceneLoaded += Fit; StoryEvents.Raised -= Woke; StoryEvents.Raised += Woke; }
        /// <summary>방장이 시간을 넘기면 곁에 있던 사람도 함께 낫는다.</summary>
        private static void Woke(string id, int n) { if (id != Rested || !RPG.Coop.Party.Guest || PlayerHealth.I == null || PlayerHealth.I.Dead) return; PlayerHealth.I.Heal(PlayerHealth.I.maxHealth); PlayerHealth.I.Mend(); Hud.Notice("아침까지 함께 쉬었다", false, 5f); }
        private static void Fit(Scene s, LoadSceneMode m) { resting = false; foreach (GameObject g in s.GetRootGameObjects()) foreach (Collider c in g.GetComponentsInChildren<Collider>(true)) if (c.name.StartsWith("Col.bunk") && !c.TryGetComponent(out Bunk _)) c.gameObject.AddComponent<Bunk>(); }

        /// <summary>아침까지 남은 시간.</summary>
        public static float Hours => DayCycle.I == null ? 0f : Mathf.Repeat(Morning - DayCycle.I.Hour, 24f);
        /// <summary>지금 누울 수 없는 까닭. 누울 수 있으면 빈 글.</summary>
        public static string Why
        {
            get
            {
                if (RPG.Coop.Party.Guest) return "시간은 방장이 넘긴다"; if (Resonance.Swarming) return "지금은 쉴 수 없다"; foreach (Creature c in CreatureWorld.All) if (c != null && !c.Dead && c.Engaged && PlayerHealth.I != null && Vector3.Distance(c.transform.position, PlayerHealth.I.transform.position) < 60f) return "지금은 쉴 수 없다";
                foreach (PlayerHealth p in PlayerHealth.All) if (p != null && (p.Dead || Vector3.Distance(p.transform.position, PlayerHealth.I.transform.position) > 40f)) return "모두 곁에 모여야 쉴 수 있다"; return "";
            }
        }
        private bool Ready => StoryEvents.Has("opening.done") && DayCycle.I != null && PlayerHealth.I != null && !resting;
        public string Prompt => !Ready ? "" : Why.Length > 0 ? Why : "침대: 아침까지 쉰다";
        public bool CanInteract => Ready && Why.Length == 0;
        public void Interact(Interactor who)
        {
            if (!CanInteract) return; string war = WarClock.Line; GameMenu.Ask((war.Length > 0 ? war + "\n" : "") + $"아침까지 {Mathf.CeilToInt(Hours)}시간을 쉰다. 쉬는 동안에도 전쟁은 나아간다.", "눕는다", () => { if (this != null && CanInteract) StartCoroutine(Rest()); });
        }

        private IEnumerator Rest()
        {
            resting = true; PlayerHealth me = PlayerHealth.I; bool was = me.Invulnerable; me.Invulnerable = true; Save.Hold(this); UiFocus.Push(); var go = new GameObject("RestShade"); VisualElement shade = Ui.Box(Ui.Root(go, 25), "full ending"); shade.style.opacity = 0f;
            for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / 1.2f) { shade.style.opacity = t; yield return null; } shade.style.opacity = 1f; DayCycle.I.Skip(Hours); if (RPG.Coop.CoopSession.I != null) RPG.Coop.CoopSession.I.SendClock(); me.Heal(me.maxHealth); me.Mend(); StoryEvents.Raise(Rested); yield return new WaitForSecondsRealtime(1.2f);
            for (float t = 1f; t > 0f; t -= Time.unscaledDeltaTime / 1.6f) { shade.style.opacity = t; yield return null; } Destroy(go); UiFocus.Pop(); Save.Release(this); me.Invulnerable = was; resting = false; if (DayCycle.I != null) Hud.Notice($"{DayCycle.I.Day}일째 아침", false, 5f);
        }
    }

    /// <summary>개척지에서 일하는 사람. 말을 걸면 그날의 처지에 맞는 한마디를 한다.</summary>
    public class ColonyFolk : MonoBehaviour, IInteractable
    {
        [TextArea] public string line = ""; private float quiet;
        public string Prompt => StoryEvents.Has(Road.Reached) && Time.time > quiet ? "말을 건다" : ""; public bool CanInteract => StoryEvents.Has(Road.Reached) && Time.time > quiet;
        public void Interact(Interactor who) { if (!CanInteract) return; quiet = Time.time + 6f; Hud.Say("개척민", line); }
    }
}
