using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>주인공의 목소리: 맞으면 신음하고 가끔 욕한다. 오래 달리면 헐떡이고 멈추면 숨을 고른다. 혼잣말은 아주 가끔, 함선이 말하는 동안에는 하지 않는다.</summary>
    public class PlayerVoice : MonoBehaviour
    {
        private const float RunSpeed = 6f, HeavyFall = 8f;

        private FirstPersonController body;
        private PlayerHealth life;
        private float health = -1f, leg, tired, fall, nextFind, busy, nextHurt, nextCurse, nextLow, nextLeg, nextBreath, nextRest, nextEmpty, nextReload, nextOver, hurtAt = -99f, killedAt = -1f, whatAt = -1f, brokeAt = -99f;
        private bool dead, talking, grounded = true, met, panting;
        /// <summary>마지막에 낸 목소리(검사용).</summary>
        public static string Last { get; private set; } = "";

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => Last = "";
        private void OnEnable() { WeaponSounds.Played += Cue; StoryEvents.Raised += Story; Dialogue.Said += Said; Dialogue.Quiet += Hush; }
        private void OnDisable() { WeaponSounds.Played -= Cue; StoryEvents.Raised -= Story; Dialogue.Said -= Said; Dialogue.Quiet -= Hush; }
        private void Said(Spoken s) => talking = true;
        private void Hush() => talking = false;
        private void Story(string id, int count) { if (id == "creature.killed") killedAt = Time.time; else if (id == "creature.near" && !met) { met = true; whatAt = Time.time + 1.5f; } }

        /// <summary>long 초 동안 다른 말을 막는다. over면 하던 숨소리나 말을 덮는다.</summary>
        private bool Say(string key, float length, bool over = false, float gain = 1f)
        {
            if (!over && Time.time < busy || !Sound.Flat("hero/" + key, gain)) return false; busy = Time.time + length; Last = key; return true;
        }

        private void Cue(SoundCue cue, Vector3 at, float loud, ScriptableObject from)
        {
            if (life == null || life.Dead || talking || (at - life.Center).sqrMagnitude > 9f) return; bool fight = Time.time - hurtAt < 8f; // 남의 총소리에는 말하지 않는다
            if (cue == SoundCue.Empty && Time.time > nextEmpty && Say("empty", 1.2f)) nextEmpty = Time.time + 40f;
            else if (cue == SoundCue.MagOut && fight && Time.time > nextReload && Say("reload", 0.8f)) nextReload = Time.time + 45f;
        }

        private void Update()
        {
            float now = Time.time, dt = Time.deltaTime;
            if (body == null || life == null) { if (now < nextFind) return; nextFind = now + 1f; body = FindFirstObjectByType<FirstPersonController>(); life = PlayerHealth.I; health = -1f; return; }
            if (health < 0f) { health = life.Health; leg = life.LegHurt; dead = life.Dead; return; }
            if (life.Dead) { if (!dead) { dead = true; Say("death", 2.8f, true); tired = 0f; } health = life.Health; return; }
            if (dead) { dead = false; health = life.Health; leg = life.LegHurt; return; }
            Wounds(now); Breath(now, dt); if (talking || now < busy || now - hurtAt < 2f) return;
            if (whatAt > 0f && now > whatAt) { whatAt = -1f; Say("what", 1f); }
            else if (life.Health < life.maxHealth * 0.25f && now > nextLow && now - hurtAt < 20f) { if (Say("low", 1.8f)) nextLow = now + 150f; }
            else if (killedAt > 0f && now - killedAt > 3f) { killedAt = -1f; if (now > nextOver && now - hurtAt < 40f && Calm() && Say("over", 1.8f)) nextOver = now + 150f; }
        }

        private void Wounds(float now)
        {
            float lost = health - life.Health; health = life.Health; float legs = life.LegHurt - leg; leg = life.LegHurt; if (lost < 1.5f) return; hurtAt = now; if (now < nextHurt) return; nextHurt = now + 0.9f; // 피 흘리는 몫은 조금씩 빠져 여기 걸리지 않는다
            if (legs > 0.25f && now > nextLeg && !talking && Say("leg", 2.2f, true)) { nextLeg = now + 120f; nextHurt = now + 2.4f; return; }
            if (lost > 14f && now > nextCurse && Random.value < 0.6f && Say("curse", 1.4f, true)) { nextCurse = now + 14f; nextHurt = now + 1.6f; return; }
            Say(lost > 20f ? "hurt_hard" : "hurt", 0.7f, true, Mathf.Clamp(0.65f + lost / 50f, 0.65f, 1f));
        }

        private void Breath(float now, float dt)
        {
            if (!body.isActiveAndEnabled) { tired = Mathf.MoveTowards(tired, 0f, dt * 0.1f); fall = 0f; grounded = true; return; }
            Vector3 v = body.Velocity; if (!body.IsGrounded) { fall = Mathf.Max(fall, -v.y); grounded = false; } else if (!grounded) { grounded = true; if (fall > HeavyFall && now - hurtAt > 0.3f) Say("land", 0.7f); fall = 0f; }
            v.y = 0f; bool run = v.sqrMagnitude > RunSpeed * RunSpeed; tired = Mathf.Clamp01(tired + dt * (run ? 0.11f : -0.12f)); if (run) brokeAt = now;
            if (run && tired > 0.75f && now > nextBreath && now > busy) { if (Say("pant", 0f, false, Mathf.Lerp(0.55f, 1f, (tired - 0.75f) * 4f))) { nextBreath = now + 3.7f; panting = true; } }
            else if (!run && panting && now - brokeAt > 0.4f && now > nextBreath)
            {
                panting = false; if (!talking && now > nextRest && now - hurtAt > 15f && Random.value < 0.35f) { if (Say("rest", 2.2f)) nextRest = now + 240f; } else Say("recover", 0f);
            }
        }

        private bool Calm() { foreach (Creature c in CreatureWorld.All) if (c != null && c.Engaged && (c.transform.position - life.transform.position).sqrMagnitude < 2500f) return false; return true; }
    }
}
