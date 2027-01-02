using System.Collections.Generic;
using RPG.Effects;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 우두머리. 닫힌 몸은 거의 튕겨 내고, 저마다 정해진 순간에만 몸이 열려 급소가 드러난다. 체력 2/3과 1/3에서 둘레를 부르고, 마지막 1/3은 더 빠르다. 한 방에 죽지 않고 피를 흘려 죽지도 않는다.
    /// 어미 = 땅에서 솟은 뒤. 주인 = 들이받은 뒤. 문턱 = 돌진이 끝난 뒤. 합창체 = 곁의 감시체를 모두 떨어뜨린 뒤.
    /// 판단은 방장이 한다. 들어온 사람의 화면에는 체력과 열림만 온다(CoopBeasts).
    /// </summary>
    [RequireComponent(typeof(Creature))]
    public class Boss : MonoBehaviour
    {
        public enum Way { Emerge, Charge, Choir }
        public const string Killed = "boss.killed", Seen = "boss.seen";
        [Tooltip("이야기에 적는 이름")] public string id; public Way way;
        [Tooltip("몸이 열려 있는 시간(초)과 그동안 비틀거리는 시간")] public float open = 5f, daze = 3f;
        [Tooltip("닫혔을 때와 열렸을 때 받는 피해 배율")] public float shut = 0.4f, bared = 2f;
        [Tooltip("부르는 종, 한 번에 부르는 수")] public CreatureData brood; public int calls = 3;
        [Tooltip("쓰러뜨리면 얻는 에너지")] public int worth = 300;

        public static readonly List<Boss> All = new List<Boss>();
        public Creature Body { get; private set; }
        public bool Open { get; private set; }
        public float Left { get; private set; } = 1f;
        public float Bare => Open ? bared : shut;
        /// <summary>이번 단계에서 더 깎이지 않는 체력. 한 번 열린 사이에 세 단계를 다 건너뛰지 못하게 한다.</summary>
        public float Floor => Body.FullHealth * (phase == 0 ? 0.665f : phase == 1 ? 0.335f : 0f);
        public float Haste => Left < 0.34f ? 1.25f : 1f;
        private readonly List<Creature> singers = new List<Creature>(); private float openUntil, nextGlow, nextCall, nextCheck; private int phase, swings; private bool met, singing; private Creature.State was;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => All.Clear();
        private void Awake() { Body = GetComponent<Creature>(); Body.Boss = this; }
        private void OnEnable() { All.Add(this); Body.Died += Fell; Body.body.Acted += Acted; }
        private void OnDisable() { All.Remove(this); Body.Died -= Fell; Body.body.Acted -= Acted; }

        private void Acted(CreatureClip clip, bool hold) { if (way == Way.Emerge && clip == CreatureClip.Emerge && !Body.Puppet) Bare_(open + 1.5f, daze + 1.5f); }
        private void Bare_(float seconds, float stun) { if (!Open) RPG.Audio.Sound.Play("impact/shell", Body.body.Chest, 1f, 0.6f); openUntil = Time.time + seconds; Open = true; if (stun > 0f) Body.Stagger(stun); }
        /// <summary>방장이 알려 준 값.</summary>
        internal void Mirror(float left, bool opened) { Left = left; Open = opened; openUntil = float.PositiveInfinity; }

        private void Update()
        {
            if (Body.Dead) return; float now = Time.time; PlayerHealth me = PlayerHealth.I; float gap = me != null ? Body.Mover.Gap(me.transform.position) : 999f;
            if (!Body.Puppet) Lead(now); if (gap < 2.5f && !Body.Buried && Body.body.Visible && !me.Dead) Shove(me);
            if (Open && now >= nextGlow && Body.body.Visible) { nextGlow = now + 0.3f; Fx.Shine(Body.body.Chest, Body.data.radius * 5f + 3f, 5f, 0.45f, new Color(1f, 0.42f, 0.16f)); }
            if (gap < 130f && (Body.Engaged || Body.Puppet || Left < 1f)) { if (!met && gap < 90f) { met = true; if (!StoryEvents.Has($"boss.{id}.seen")) { StoryEvents.Raise($"boss.{id}.seen"); StoryEvents.Raise(Seen); } } Hud.Boss(Body.data.displayName, Left, Open); }
        }

        /// <summary>몸이 커서 머리가 사람을 덮는다. 몸통과 머리 자리에서 바깥으로 밀어, 입속이나 살 속에서 보지 않게 한다.</summary>
        private void Shove(PlayerHealth me)
        {
            Vector3 feet = me.transform.position, ahead = Body.Mover.Heading; float r = Body.data.radius; for (int k = 0; k < 2; k++)
            {
                Vector3 off = feet - (transform.position + ahead * (k == 0 ? 0f : r * 1.3f)); off.y = 0f; float deep = r * (k == 0 ? 1f : 0.9f) + 0.8f - off.magnitude; if (deep <= 0f) continue;
                me.Push((off.sqrMagnitude > 0.04f ? off.normalized : ahead) * ((18f + 20f * deep) * Time.deltaTime)); return;
            }
        }

        private void Lead(float now)
        {
            Left = Mathf.Clamp01(Body.Health / Body.FullHealth); if (Open && now >= openUntil) Open = false;
            if (way == Way.Charge && was == Creature.State.Attack && Body.Now != Creature.State.Attack && Body.LastAttack != null && (Body.LastAttack.kind == AttackKind.Charge || ++swings >= 3)) { swings = 0; Bare_(open, daze); } /* 붙어서 싸우면 들이받지 않는다. 세 번 휘두르면 지쳐서 열린다 */ was = Body.Now;
            if (!Body.Engaged || now < nextCheck) return; nextCheck = now + 0.25f;
            if (way == Way.Choir)
            {
                singers.RemoveAll(c => c == null || c.Dead); if (singing && singers.Count == 0) { singing = false; nextCall = now + open + 6f; Bare_(open, daze); } else if (!singing && !Open && now >= nextCall) { Call(calls + phase); singing = singers.Count > 0; if (!singing) nextCall = now + 3f; }
            }
            int p = Left < 0.34f ? 2 : Left < 0.67f ? 1 : 0; if (p <= phase) return; phase = Mathf.Min(p, phase + 1); p = phase; Open = false; swings = 0; Body.body.Play(CreatureClip.Roar); Body.Stagger(1.6f); PlayerHealth me = PlayerHealth.I; if (me != null) RPG.Core.Feel.Shake(Mathf.Lerp(0.7f, 0.1f, Vector3.Distance(me.transform.position, transform.position) / 80f), 1f); if (way != Way.Choir) Call(calls + p - 1);
        }

        private void Call(int n)
        {
            if (brood == null) return; PlayerHealth p = Body.Prey; n = RPG.Coop.Party.Many(n); for (int k = 0, had = 0; k < n * 6 && had < n; k++)
            {
                Vector3 off = Quaternion.Euler(0f, Random.Range(0f, 360f), 0f) * Vector3.forward * (Body.data.radius + Random.Range(5f, 11f)); if (!CreatureWorld.Ground(transform.position + off, 15f, 40f, out RaycastHit g) || g.normal.y < 0.7f || CreatureLand.Deep(g.point)) continue;
                Creature c = CreatureWorld.Spawn(brood, g.point, Random.Range(0f, 360f), Body.Pack); if (c == null) return; had++; if (way == Way.Choir) singers.Add(c); Fx.Slam(g.point, 1f); if (p != null && !p.Dead) c.Rally(p.transform.position);
            }
        }

        private void Fell(Creature c)
        {
            Open = false; Left = 0f; RPG.Core.Feel.Shake(0.8f, 1f); if (RPG.Coop.Party.Guest) return; foreach (Creature s in singers) if (s != null && !s.Dead) StatusEffects.Apply(s, StatusKind.Stunned, 8f, 0f, null); if (StoryEvents.Has($"boss.{id}.killed")) return; StoryEvents.Raise($"boss.{id}.killed"); StoryEvents.Raise(Killed);
        }
    }
}
