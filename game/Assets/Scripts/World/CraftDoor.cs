using RPG.Interaction;
using RPG.Machines;
using UnityEngine;

namespace RPG.World
{
    /// <summary>차 옆의 문이나 뒤 경사로. 움직이는 부품에 붙어 있고, 바라보고 E로 여닫는다. 차 타기와 따로다.</summary>
    public class CraftDoor : MonoBehaviour, IInteractable
    {
        public CraftRig rig; public string label = "문";
        public string Prompt => $"{label}: {(rig.DoorOpen ? "닫기" : "열기")}";
        public bool CanInteract => !rig.car.Driven && !rig.motion.Busy(PartMotion.Action);
        public void Interact(Interactor who) { if (CanInteract) rig.ToggleDoor(); }
    }
}
