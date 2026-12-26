using RPG.Interaction;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>이야기 조작 지점(바라보고 E): 조건이 차면 정한 일을 일으킨다. 통신 어레이 수리, 교신 시도 같은 곳에 쓴다.</summary>
    public class StoryPoint : MonoBehaviour, IInteractable
    {
        public string prompt = "살펴보기";
        [Tooltip("조건이 안 찼을 때")] public string lockedPrompt = "";
        public string[] needs; public string raise;
        [Tooltip("한 번 하고 나면 이 지점이 이어받는다(수리한 뒤의 교신 시도). 비우면 여러 번 된다")] public StoryPoint then;
        [Tooltip("다시 쓸 때까지(초)")] public float rest = 1f;
        [Tooltip("적으면 한 번만 되고, 그 뒤에는 이 글만 보인다")] public string donePrompt = "";
        [Tooltip("했을 때 나는 소리")] public string sound = "";
        [Tooltip("하기 전에만 보이는 것(떼어 낼 물건)과 한 뒤에만 보이는 것(빈자리)")] public GameObject before, after;
        private Condition[] met; private float ready; private int shown = -1;
        private void Update() { if (before == null && after == null) return; int now = StoryEvents.Has(raise) ? 1 : 0; if (now == shown) return; shown = now; if (before != null) before.SetActive(now == 0); if (after != null) after.SetActive(now == 1); }

        private bool Passed => then != null && StoryEvents.Has(raise);
        private bool Finished => donePrompt.Length > 0 && StoryEvents.Has(raise);
        private bool Open => Condition.All(met ??= Condition.Parse(needs));
        public string Prompt => Passed ? then.Prompt : Finished ? donePrompt : Open ? prompt : lockedPrompt;
        public bool CanInteract => Passed ? then.CanInteract : !Finished && Open && Time.time >= ready;
        public void Interact(Interactor interactor) { if (Passed) { then.Interact(interactor); return; } if (!CanInteract) return; ready = Time.time + rest; if (sound.Length > 0) RPG.Audio.Sound.Play(sound, transform.position + Vector3.up); StoryEvents.Raise(raise); }
    }
}
