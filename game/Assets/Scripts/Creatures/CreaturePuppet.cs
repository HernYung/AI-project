using System;
using RPG.Effects;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>함께 하기에서 들어온 사람의 화면에 보이는 생물. 생각하지 않고 방장이 알려 준 자리와 동작을 따라간다. 맞으면 방장에게 알린다.</summary>
    public partial class Creature
    {
        /// <summary>방장이 붙인 번호. 방장 쪽에서는 제 번호와 같다.</summary>
        public int Tag => Puppet ? tag : serial;
        public bool Puppet { get; private set; }
        /// <summary>꼭두각시가 맞았다. 방장에게 보낸다.</summary>
        public static event Action<Creature, DamageInfo> PuppetHit;
        private int tag; private Vector3 heardAt, heardSpeed; private Quaternion heardTurn; private float heard, pace; private bool dive;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearPuppets() => PuppetHit = null;

        internal static Creature MakePuppet(CreatureData data, int tag, Vector3 at, Quaternion turn)
        {
            CreatureWorld.Mirroring = true; Creature c; try { c = Instantiate(data.prefab, at, turn).GetComponent<Creature>(); } finally { CreatureWorld.Mirroring = false; }
            c.name = data.id; c.Puppet = true; c.tag = tag; c.heardAt = at; c.heardTurn = turn; c.heard = Time.time; c.body.Show(true); c.body.Solid(true); c.Buried = false; return c;
        }

        /// <summary>마지막으로 소식을 들은 때.</summary>
        internal float HeardAt => heard;

        internal void Hear(Vector3 at, Quaternion turn, float speed, bool diving, bool visible, bool veiled, bool buried)
        {
            float dt = Mathf.Max(0.02f, Time.time - heard); Vector3 v = (at - heardAt) / dt; if ((at - heardAt).sqrMagnitude > 64f) { transform.SetPositionAndRotation(at, turn); v = Vector3.zero; } // 멀리 뛰면 그 자리로 옮긴다
            heardSpeed = Vector3.ClampMagnitude(v, 30f); heardAt = at; heardTurn = turn; heard = Time.time; pace = speed; dive = diving; body.Show(visible, veiled); if (buried != Buried) { Buried = buried; body.Solid(!buried); }
        }

        /// <summary>들은 자리로 매끄럽게 간다. 다음 소식까지는 가던 쪽으로 조금 더 간다.</summary>
        private void Follow(float now, float dt)
        {
            Vector3 to = heardAt + heardSpeed * Mathf.Min(now - heard, 0.2f); float k = 1f - Mathf.Exp(-14f * dt); transform.SetPositionAndRotation(Vector3.Lerp(transform.position, to, k), Quaternion.Slerp(transform.rotation, heardTurn, k)); body.Move(pace, dive);
            PlayerHealth me = PlayerHealth.I; if (me == null) return; PlayerGap = Mover.Gap(me.transform.position); Prey = me; if (PlayerGap < 60f && now >= nextThink) { nextThink = now + 0.4f; if (!CreatureCodex.Has(data, CreatureCodex.Note.Seen) && body.Visible && !Buried && Vector3.Dot(me.Looking, (body.Chest - me.Eye).normalized) > 0.85f && Sees(me.Eye)) CreatureCodex.Add(data, CreatureCodex.Note.Seen); }
        }

        internal void PuppetAct(CreatureClip clip, bool hold) { if (!Dead) body.Play(clip, 0.1f, hold); }
        internal void PuppetDie(Vector3 direction) { if (!Dead) { Buried = false; Die(direction); } }

        /// <summary>피와 움찔은 바로 보여 주고, 얼마나 다쳤는지는 방장이 정한다.</summary>
        private void Forward(in DamageInfo hit)
        {
            if (PlayerHealth.I == null || hit.source != PlayerHealth.I.gameObject) return; bool direct = new Vector2(hit.direction.x, hit.direction.z).sqrMagnitude > 0.1f;
            if (direct) { HitFeedback.Tell(HitKind.Flesh); body.Flinch(hit.direction, 0.4f); if (hit.type == DamageType.Pierce || hit.type == DamageType.Blast) Fx.Wound(hit.point, -hit.direction.normalized, data.faction == Faction.Hive, 1f, ((Color)data.blood).linear); } PuppetHit?.Invoke(this, hit);
        }
    }
}
