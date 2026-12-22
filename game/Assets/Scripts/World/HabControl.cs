using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>거주 모듈 문 옆 조작반. 바라보고 E를 누르면 경사로와 문이 움직인다. 앵커로 고정된 뒤에만 쓸 수 있다.</summary>
    public class HabControl : MonoBehaviour, IInteractable
    {
        public HabModule module;

        public string Prompt => module.State != HabModule.Stage.Landed ? "거주 모듈: 고정 전"
            : module.Moving ? "거주 모듈: 움직이는 중"
            : module.WantOpen ? "출입문: 닫기" : "출입문: 열기";

        public bool CanInteract => module.State == HabModule.Stage.Landed && !module.Moving;

        public void Interact(Interactor interactor) => module.ToggleDoor();
    }
}
