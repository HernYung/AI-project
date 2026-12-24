using RPG.Audio;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 막기. 오른쪽 클릭으로 막는 자세(Block)를 하는 동안 앞에서 온 피해를 줄인다. PlayerHealth가 피해를 받기 직전에 묻는다.
    /// 방패는 거의 다 막고, 근접 무기와 맨손은 조금 덜어 준다. 독은 막지 못한다. 줄이는 양은 임시 값이다.
    /// </summary>
    public static class Guarding
    {
        /// <summary>방패가 막는 앞쪽 각(가운데에서 한쪽, 도)과 맨손·무기의 각.</summary>
        public const float ShieldAngle = 70f, BareAngle = 45f;

        public static bool Up(GameObject who, out bool shield)
        {
            shield = false; if (who == null || !who.TryGetComponent(out WeaponArsenal arms) || arms.View == null || arms.View.ActingKind != "Block") return false; shield = arms.View.Style == "Shield"; return true;
        }

        /// <summary>막고 난 뒤 남는 비율 0~1. 막은 순간의 소리와 불꽃도 낸다.</summary>
        public static float Pass(GameObject who, in DamageInfo hit)
        {
            if (hit.type == DamageType.Poison || !Up(who, out bool shield)) return 1f; Transform eye = who.GetComponent<WeaponArsenal>().View.Eye;
            Vector3 to = hit.source != null && hit.source != who ? hit.source.transform.position - eye.position : -hit.direction, look = eye.forward; to.y = look.y = 0f; if (to.sqrMagnitude < 0.0001f || Vector3.Angle(look, to) > (shield ? ShieldAngle : BareAngle)) return 1f;
            Vector3 at = eye.position + to.normalized * 0.55f - Vector3.up * 0.25f; if (shield) { if (WeaponFx.I != null) WeaponFx.I.Sparks(at, to.normalized, 8, 4f, WeaponFx.Hot); Sound.Play("machine/latch", at); }
            return shield ? hit.type == DamageType.Blast ? 0.35f : hit.type == DamageType.Pierce ? 0.08f : 0.25f : hit.type == DamageType.Pierce ? 0.65f : 1f;
        }
    }
}
