using RPG.Creatures;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;

namespace RPG.Player
{
    /// <summary>
    /// 플레이어가 지금 무엇을 할 수 있는지 정하는 한 곳. 걷기, 상호작용, 운전, 손에 든 것이 모두 여기에 묻는다.
    /// 쓰러짐은 PlayerHealth, 열린 창은 UiFocus가 아는 것을 읽기만 한다. 여기에 따로 적어 두는 것은 타고 있는 차뿐이다.
    /// </summary>
    public static class PlayerState
    {
        /// <summary>타고 있는 차. VehicleController가 넣고 뺀다. 차가 없어지면 저절로 null이 된다.</summary>
        public static VehicleController Riding { get; internal set; }
        public static bool Down => PlayerHealth.I != null && PlayerHealth.I.Dead;
        /// <summary>걷기와 둘러보기. 연출(깨어나기) 동안의 빠르기는 PlayerFeel이 정한다.</summary>
        public static bool CanMove => Riding == null && !Down && !UiFocus.Busy;
        /// <summary>상호작용, 손에 든 것 쓰기, 능력. 연출이 걸음을 막는 동안은 안 된다.</summary>
        public static bool CanAct => CanMove && !RPG.Core.PlayerFeel.Locked;
        public static bool CanDrive => !Down && !UiFocus.Busy;

        /// <summary>이보다 낮으면 세상 밖으로 떨어진 것이다. 땅의 가장 낮은 곳은 0.</summary>
        public const float Abyss = -50f;
        /// <summary>세상 밖으로 떨어졌으면 쓰러뜨린다. 그러면 시작 자리에서 다시 깨어난다.</summary>
        public static bool Fell(Vector3 at)
        {
            if (at.y > Abyss) return false;
            if (PlayerHealth.I != null) PlayerHealth.I.TakeDamage(new DamageInfo { amount = 1e6f, type = DamageType.Blast, point = at, direction = Vector3.up });
            return true;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Riding = null;
    }
}
