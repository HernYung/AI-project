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
        private Condition[] met; private float ready;

        private bool Passed => then != null && StoryEvents.Has(raise);
        private bool Open => Condition.All(met ??= Condition.Parse(needs));
        public string Prompt => Passed ? then.Prompt : Open ? prompt : lockedPrompt;
        public bool CanInteract => Passed ? then.CanInteract : Open && Time.time >= ready;
        public void Interact(Interactor interactor) { if (Passed) { then.Interact(interactor); return; } ready = Time.time + rest; StoryEvents.Raise(raise); }
    }
}
