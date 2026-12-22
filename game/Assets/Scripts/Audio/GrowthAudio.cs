using RPG.Growth;
using RPG.Items;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>시술 캡슐, 능력, 먹고 마시고 치료하는 소리. 그쪽은 신호만 내고 여기서 소리를 고른다.</summary>
    public class GrowthAudio : MonoBehaviour
    {
        private void OnEnable() { GrowthCapsule.Cued += Capsule; AbilityUser.Used += Ability; Inventory.Used += Used; }
        private void OnDisable() { GrowthCapsule.Cued -= Capsule; AbilityUser.Used -= Ability; Inventory.Used -= Used; }

        private static void Capsule(GrowthCapsule.Cue cue, Vector3 at, float power)
        {
            switch (cue)
            {
                case GrowthCapsule.Cue.Enter: Sound.Play("body/capsule_close", at + Vector3.up); break;
                case GrowthCapsule.Cue.Leave: Sound.Play("body/capsule_open", at + Vector3.up); break;
                case GrowthCapsule.Cue.SurgeryStart: Sound.Play("body/surgery", at); break;
                case GrowthCapsule.Cue.SurgeryEnd: Sound.Play("body/breath", at); break;
                case GrowthCapsule.Cue.HeartBeat: Sound.Flat("body/heart", power); break;
            }
        }

        private static void Ability(AbilityDef a, Vector3 at)
        {
            switch (a.Kind)
            {
                case AbilityKind.Push: Sound.Play("ability/push", at); break;
                case AbilityKind.Slam: Sound.Play("ability/slam", at); break;
                case AbilityKind.Dash: Sound.Play("ability/dash", at); break;
                case AbilityKind.Buff: Sound.Play("ability/skin", at); break;
                case AbilityKind.Seize: Sound.Play("ability/seize", at); break;
                case AbilityKind.Turret: Sound.Play("tool/drop", at); break; // 펴지는 소리는 WorldAudio가 낸다
            }
        }

        private static void Used(ItemData item)
        {
            string key = item.use switch { ItemUse.Eat => "body/eat", ItemUse.Drink => "body/drink", ItemUse.Heal => "tool/inject", _ => null }; if (key != null) Sound.Flat(key);
        }
    }
}
