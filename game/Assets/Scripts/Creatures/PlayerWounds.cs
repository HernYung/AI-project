using RPG.Growth;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 플레이어의 부위별 부상. 총알, 가시, 이빨처럼 꿰뚫는 것에 맞으면 맞은 자리가 결과를 정한다(SYS-0009).
    /// 머리는 크게 다치고, 가슴과 배는 피가 흐르고, 다리를 다치면 느려지고, 팔을 다치면 조준이 흔들린다.
    /// 얕은 피는 저절로 멎는다. 깊은 상처는 치료 도구를 쓰거나, 웅크리고 가만히 눌러야 멎는다. 피가 흐르는 동안은 낫지 않는다.
    /// 누가 쏘았는지 모르는 피해, 폭발, 불, 독, 전기는 부상을 남기지 않는다.
    /// </summary>
    public partial class PlayerHealth
    {
        public enum Zone { Head, Chest, Gut, Arm, Leg }

        /// <summary>이만큼(초당) 넘게 흐르면 저절로 멎지 않는다. 가장 많이 흐르는 양. 웅크려 누르는 데 걸리는 시간(초).</summary>
        public const float Deep = 1f, MostBleed = 4f, PressSeconds = 2.5f;

        private float pressing, healSlow;
        private int shownLegs = -1, shownArms = -1;
        private bool toldLeg, toldArm, toldBleed;
        private readonly StatMod[] mods = { new StatMod { key = Stat.MoveSpeed }, new StatMod { key = Stat.SprintSpeed }, new StatMod { key = Stat.JumpHeight }, new StatMod { key = Stat.Sway }, new StatMod { key = Stat.Recoil }, new StatMod { key = Stat.MeleeDamage } };

        /// <summary>초당 흐르는 피.</summary>
        public float Bleeding { get; private set; }
        /// <summary>다리와 팔을 다친 정도 0~1.</summary>
        public float LegHurt { get; private set; }
        public float ArmHurt { get; private set; }
        public Zone LastZone { get; private set; }
        public bool Wounded => Bleeding > 0f || LegHurt > 0.05f || ArmHurt > 0.05f;
        /// <summary>웅크리고 가만히 상처를 누르는 중.</summary>
        public bool Pressing => pressing > 0f && Bleeding > 0f;

        /// <summary>맞은 자리. 물거나 할퀸 것은 때린 생물의 가슴 높이로 본다: 작은 것은 다리를, 큰 것은 가슴과 머리를 문다.</summary>
        public Zone ZoneAt(in DamageInfo hit)
        {
            float tall = Mathf.Max(0.5f, controller.height), y = (hit.point.y - transform.position.y) / tall; Vector3 off = hit.point - transform.position; off.y = 0f; Vector3 way = hit.direction; way.y = 0f;
            if (hit.source != null && hit.source.TryGetComponent(out Creature c) && c.PlayerGap < 4f) y = (c.body.Chest.y - transform.position.y) / tall + Random.Range(-0.18f, 0.18f);
            if (y > 0.87f) return Zone.Head; if (y < 0.47f) return Zone.Leg;
            float side = way.sqrMagnitude > 0.01f ? Mathf.Abs(Vector3.Dot(off, Vector3.Cross(Vector3.up, way.normalized))) : 0f; if (side > controller.radius * 0.6f) return Zone.Arm;
            return y > 0.6f ? Zone.Chest : Zone.Gut;
        }

        /// <summary>부상을 남기고, 잃을 체력에 곱할 값을 돌려준다.</summary>
        private float Wound(in DamageInfo hit, float amount)
        {
            if (hit.type != DamageType.Pierce || hit.source == null || hit.source == gameObject) return 1f; Zone z = LastZone = ZoneAt(hit); float flow, factor;
            switch (z)
            {
                case Zone.Head: factor = 1.8f; flow = 0.03f; break;
                case Zone.Chest: factor = 1.2f; flow = 0.055f; break;
                case Zone.Gut: factor = 0.9f; flow = 0.075f; break;
                case Zone.Leg: factor = 0.6f; flow = 0.03f; LegHurt = Mathf.Clamp01(LegHurt + amount / 60f); break;
                default: factor = 0.6f; flow = 0.03f; ArmHurt = Mathf.Clamp01(ArmHurt + amount / 60f); break;
            }
            Bleeding = Mathf.Min(MostBleed, Bleeding + amount * flow); pressing = 0f; Show(); return factor;
        }

        /// <summary>치료: 피를 멎게 하고 팔다리를 낫게 한다. power 1이면 거의 다 낫는다.</summary>
        public void Treat(float power = 1f)
        {
            if (Dead) return; Bleeding = power >= 0.5f ? 0f : Bleeding * (1f - power); LegHurt = Mathf.Max(0f, LegHurt - 0.8f * power); ArmHurt = Mathf.Max(0f, ArmHurt - 0.8f * power); Show();
        }

        private void ClearWounds() { Bleeding = LegHurt = ArmHurt = pressing = 0f; toldLeg = toldArm = toldBleed = false; Show(); }

        private void Bleed(float dt)
        {
            if (LegHurt > 0f || ArmHurt > 0f) { LegHurt = Mathf.Max(0f, LegHurt - dt / 240f); ArmHurt = Mathf.Max(0f, ArmHurt - dt / 240f); healSlow += dt; if (healSlow > 1f) { healSlow = 0f; shownLegs = -1; Show(); } } // 성장 불러오기가 능력치를 비워도 다시 붙는다
            if (Bleeding <= 0f) { pressing = 0f; return; }
            bool still = look != null && look.Crouching && controller.velocity.sqrMagnitude < 0.04f; pressing = still ? pressing + dt : 0f;
            Health -= Bleeding * dt; hurtAt = Mathf.Max(hurtAt, Time.time - Mathf.Max(0f, regenDelay - 1.5f)); Bleeding *= Mathf.Exp(-(pressing > PressSeconds ? 1.2f : Bleeding < Deep ? 0.3f : 0.02f) * dt); if (Bleeding < 0.08f) { Bleeding = 0f; toldBleed = false; }
            if (Health <= 0f) Fall();
        }

        /// <summary>능력치와 알림. 20단계로 끊어, 바뀔 때만 다시 셈한다.</summary>
        private void Show()
        {
            int l = Mathf.CeilToInt(LegHurt * 20f), a = Mathf.CeilToInt(ArmHurt * 20f);
            if (l != shownLegs || a != shownArms)
            {
                shownLegs = l; shownArms = a; float leg = l / 20f, arm = a / 20f; mods[0].mul = 1f - 0.4f * leg; mods[1].mul = 1f - 0.35f * leg; mods[2].mul = 1f - 0.4f * leg; mods[3].mul = 1f + 1.6f * arm; mods[4].mul = 1f + 0.8f * arm; mods[5].mul = 1f - 0.4f * arm;
                if (l == 0 && a == 0) StatSheet.Player.Remove("wound"); else StatSheet.Player.Set("wound", mods);
            }
            if (LegHurt > 0.3f != toldLeg) { toldLeg = !toldLeg; if (toldLeg) Hud.Notice("다리를 다쳐 걸음이 느려졌다", true); }
            if (ArmHurt > 0.3f != toldArm) { toldArm = !toldArm; if (toldArm) Hud.Notice("팔을 다쳐 조준이 흔들린다", true); }
            if (Bleeding > Deep && !toldBleed) { toldBleed = true; Hud.Notice("피가 멎지 않는다. 치료 도구를 쓰거나 웅크려 상처를 누른다", true, 6f); }
        }
    }
}
