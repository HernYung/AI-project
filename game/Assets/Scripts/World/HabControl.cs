using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>거주 모듈 조작 단추. 바라보고 E를 누르면 문이나 다리를 움직인다.</summary>
    public class HabControl : MonoBehaviour, IInteractable
    {
        public enum Kind { Door, Legs }
        public HabModule module;
        public Kind kind;

        public string Prompt => module.Moving ? "거주 모듈: 움직이는 중"
            : kind == Kind.Door ? (module.WantOpen ? "출입문: 닫기" : "출입문: 열기")
            : module.WantLegs ? "착륙 다리: 접기" : "착륙 다리: 펴기";

        public bool CanInteract => !module.Moving;

        public void Interact(Interactor interactor)
        {
            if (kind == Kind.Door) module.ToggleDoor();
            else module.ToggleLegs();
        }
    }
}
