using System;
using UnityEngine;

namespace RPG.Weapons
{
    public enum SoundCue { Shot, Empty, Charge, MagOut, MagIn, Bolt, Equip, Throw, Bounce, MineArmed, Explosion, Zap, Ignite, Hiss, Slap, Strike }

    /// <summary>소리 자리. 아직 소리는 없고, 소리나 적의 귀가 여기에 붙는다. loudness 1 = 보통 총소리.</summary>
    public static class WeaponSounds
    {
        public static event Action<SoundCue, Vector3, float, ScriptableObject> Played;
        public static void Play(SoundCue cue, Vector3 at, float loudness = 1f, ScriptableObject from = null) => Played?.Invoke(cue, at, loudness, from);

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Played = null;
    }
}
