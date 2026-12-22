using RPG.Interaction;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>사격장 진열대: 바라보고 E를 누르면 그 무기를 들거나, 탄약을 다시 채운다.</summary>
    public class RangeStation : MonoBehaviour, IInteractable
    {
        [Tooltip("비우면 탄약 상자")] public WeaponData weapon;
        public string Prompt => weapon != null ? $"{weapon.displayName} 들기" : "탄약·수류탄 채우기";
        public bool CanInteract => true;

        public void Interact(Interactor interactor)
        {
            var arsenal = interactor.GetComponent<WeaponArsenal>(); if (arsenal == null) return;
            if (weapon != null) arsenal.Equip(weapon); else arsenal.Refill();
        }
    }
}
