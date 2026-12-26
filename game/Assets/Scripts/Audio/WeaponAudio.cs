using RPG.Weapons;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>WeaponSounds.Played를 듣고 총·장전·수류탄·폭발 소리를 낸다. 화염방사기는 0.1초마다 오는 Shot을 하나로 이어진 소리로 바꾼다.</summary>
    public class WeaponAudio : MonoBehaviour
    {
        private const float FlameHold = 0.22f;

        /// <summary>불·가스 구역이 남아 있는 동안 이어지는 소리.</summary>
        private struct Zone { public string key; public Vector3 at; public float until; public int owner; }
        private readonly Zone[] zones = new Zone[8];
        private float flameUntil; private Vector3 flameAt; private bool flaming;
        private int serial = 1;

        private void OnEnable() => WeaponSounds.Played += Heard;
        private void OnDisable() => WeaponSounds.Played -= Heard;

        private void Heard(SoundCue cue, Vector3 at, float loudness, ScriptableObject from)
        {
            var gun = from as WeaponData; var bomb = from as GrenadeData;
            switch (cue)
            {
                case SoundCue.Shot:
                    if (gun != null && gun.mode == FireMode.Spray) { if (!flaming) Sound.Play("weapon/flame_start", at); flaming = true; flameAt = at; flameUntil = Time.time + FlameHold; break; }
                    Sound.Play(Shot(gun), at); break;
                case SoundCue.Charge: Sound.Play(gun == null ? "machine/power_on" : gun.id == "cannon_arc" ? "weapon/arc_charge" : "weapon/rail_charge", at); break;
                case SoundCue.Empty: Sound.Play("reload/empty", at); break;
                case SoundCue.MagOut: Sound.Play(Family(gun)[0], at); break;
                case SoundCue.MagIn: Sound.Play(Family(gun)[1], at); break;
                case SoundCue.Bolt: if (gun != null) Sound.Play(Family(gun)[2], at); else Sound.Play("ui/click", at); break; // 손전등 단추
                case SoundCue.Slap: Sound.Play("grenade/bounce", at, 0.55f, 1.12f); break; // 손바닥으로 탄창 밑을 친다: 짧고 둔한 소리
                case SoundCue.Equip: Sound.Play(gun != null && Heavy(gun.id) ? "reload/equip_heavy" : "reload/equip_light", at); break;
                case SoundCue.Throw: Sound.Play("grenade/throw", at); break;
                case SoundCue.Bounce: if (bomb != null) Sound.Play("grenade/bounce", at); else Sound.Play(loudness < 0.1f ? "ship/clunk" : "impact/rock", at, 0.6f); break; // 기계의 쿵, 곡괭이질
                case SoundCue.MineArmed: Sound.Play(bomb != null ? "grenade/armed" : "tool/scan", at); break;
                case SoundCue.Zap: Sound.Play(bomb != null ? "explosion/shock" : "machine/spark", at); break;
                case SoundCue.Hiss:
                    if (bomb == null) { Sound.Play(loudness < 0.1f ? "tool/inject" : "machine/steam", at); break; }
                    Sound.Play(bomb.payload == Payload.Gas ? "explosion/gas" : "explosion/smoke", at); Linger(bomb, "explosion/gas_loop", at); break;
                case SoundCue.Ignite: Sound.Play("explosion/fire", at); Linger(bomb, "explosion/fire_loop", at); break;
                case SoundCue.Explosion: Sound.Play(Blast(bomb), at); break;
            }
        }

        private static string Shot(WeaponData gun)
        {
            if (gun == null) return "weapon/rifle_shot"; if (gun.loudness < 0.25f) return "weapon/silent_shot";
            switch (gun.id)
            {
                case "pistol_gauss": return "weapon/pistol_shot"; case "smg_gauss": return "weapon/smg_shot"; case "shotgun_breach": return "weapon/shotgun_shot"; case "rifle_gauss": return "weapon/rifle_shot"; case "carbine_scout": return "weapon/carbine_shot"; case "lmg_support": return "weapon/lmg_shot";
                case "sniper_marksman": return "weapon/marksman_shot"; case "sniper_rail": return "weapon/rail_shot"; case "launcher_grenade": return "weapon/grenade40_shot"; case "launcher_rocket": return "weapon/rocket_shot"; case "cannon_arc": return "weapon/arc_shot";
            }
            if (gun.damageType == DamageType.Shock) return "weapon/arc_shot"; return gun.damage < 15f ? "weapon/smg_shot" : gun.damage < 60f ? "weapon/lmg_shot" : "weapon/marksman_shot"; // 표에 없는 것(포탑, 로봇)은 센 정도로 고른다
        }

        // 탄창 빼기, 넣기, 노리쇠
        private static string[] Set(string name) => new[] { $"reload/{name}_mag_out", $"reload/{name}_mag_in", $"reload/{name}_bolt" };
        private static readonly string[] small = Set("light"), rifle = Set("rifle"), heavy = Set("heavy"), tube = Set("tube"), canister = Set("canister");

        private static string[] Family(WeaponData gun)
        {
            switch (gun != null ? gun.id : "")
            {
                case "pistol_gauss": case "smg_gauss": case "sniper_silent": return small;
                case "lmg_support": case "sniper_rail": return heavy;
                case "shotgun_breach": case "launcher_grenade": case "launcher_rocket": return tube;
                case "flamethrower": case "cannon_arc": return canister;
                default: return rifle;
            }
        }
        private static bool Heavy(string id) => id == "lmg_support" || id == "sniper_rail" || id == "launcher_rocket" || id == "launcher_grenade" || id == "flamethrower" || id == "cannon_arc";

        private static string Blast(GrenadeData g)
        {
            switch (g != null ? g.id : "") { case "frag": return "explosion/frag"; case "sticky": return "explosion/sticky"; case "mine": return "explosion/mine"; case "G_round_40": case "round_40": return "explosion/round_40"; case "G_rocket": case "rocket": return "explosion/rocket"; default: return "explosion/blast"; }
        }

        private void Linger(GrenadeData g, string key, Vector3 at)
        {
            if (g == null || g.zoneSeconds <= 0f) return; int pick = 0; for (int k = 1; k < zones.Length; k++) if (zones[k].until < zones[pick].until) pick = k;
            zones[pick] = new Zone { key = key, at = at, until = Time.time + g.zoneSeconds, owner = ++serial };
        }

        private void Update()
        {
            float now = Time.time; for (int k = 0; k < zones.Length; k++) if (zones[k].until > now) Sound.Keep(zones[k].owner, zones[k].key, zones[k].at, Mathf.Clamp01((zones[k].until - now) * 0.7f));
            if (!flaming) return; if (now <= flameUntil) { Sound.Keep(1, "weapon/flame_loop", flameAt); return; }
            flaming = false; Sound.Play("weapon/flame_stop", flameAt);
        }
    }
}
