using RPG.Weapons;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>
    /// 군체의 전술. 전사체: 숨을 곳에서 번갈아 쏘고, 하나씩 옆으로 돈다(돌기 전에 울고 눈이 밝아진다).
    /// 지휘체가 살아 있으면 명령에 맞춰 한꺼번에 덮치고 둘이 함께 돈다. 지휘체가 죽으면 모두 휘청이고, 한동안 숨지도 번갈아 쏘지도 않고 제멋대로 덤빈다.
    /// 침투체: 플레이어가 보고 있으면 멈추고, 덮치기 직전에 빛이 새어 나온다.
    /// </summary>
    public partial class Creature
    {
        private const float TurnSeconds = 2.8f, OrderSeconds = 7f, ShakenSeconds = 12f, TellSeconds = 0.6f, CommandRange = 60f;
        private static readonly Color32 Signal = new Color32(110, 235, 215, 255), Rage = new Color32(200, 90, 255, 255);
        private Creature commander;
        private Vector3 cover;
        private bool hasCover;
        private float nextCover, orderAt = float.NegativeInfinity, nextOrder, shakenUntil, flankUntil, flankSide = 1f, nextFlank, springAt, watched;

        public Creature Commander => commander != null && !commander.Dead ? commander : null;
        /// <summary>지휘체를 잃고 흔들리는 중.</summary>
        public bool Shaken => Time.time < shakenUntil;
        public bool Flanking => Time.time < flankUntil;
        public bool InCover => hasCover && (transform.position - cover).sqrMagnitude < 2.5f;
        /// <summary>이번이 쏠 차례인가. 짝수와 홀수가 번갈아 쏜다. 혼자면 쏘고 숨기를 되풀이한다.</summary>
        public bool FireTurn => Shaken || ((Mathf.FloorToInt(Time.time / TurnSeconds) + order) & 1) == 0;

        /// <summary>싸울 때마다: 지휘, 엄폐, 돌기를 정한다.</summary>
        private void Plan(float now)
        {
            if (data.commands && now >= nextOrder) Order(now); if (!data.covers || Rival != null || Shaken) return;
            if (nextFlank <= 0f) nextFlank = now + Random.Range(5f, 9f); if (orderOf > 1 && Commander == null && order == 1 && now >= nextFlank) Flank(now);
            if (!Flanking && now >= nextCover) { nextCover = now + Random.Range(2.5f, 3.5f); hasCover = FindCover(); }
        }

        /// <summary>지휘: 둘레 군체가 빛나고, 1초 뒤 한꺼번에 움직인다.</summary>
        private void Order(float now)
        {
            nextOrder = now + OrderSeconds; Vector3 at = transform.position; var all = CreatureWorld.All; int flankers = 0; CreatureWorld.Tell(this, CreatureWorld.Sign.Order); Shine(1.2f, 9f, Rage);
            for (int i = 0; i < all.Count; i++)
            {
                Creature c = all[i]; if (c == this || c.data.faction != data.faction || c.data.Rooted || !c.Engaged || (c.transform.position - at).sqrMagnitude > CommandRange * CommandRange) continue; c.commander = this; c.orderAt = now + 1f; c.Shine(0.5f, 3f, Rage);
                if (c.data.covers && c.Rival == null && flankers < 2 && !c.Flanking && now >= c.nextFlank) { c.Flank(now); c.flankSide = flankers++ == 0 ? 1f : -1f; }
            }
        }

        private void Flank(float now)
        {
            flankUntil = now + 9f; nextFlank = now + Random.Range(14f, 20f); flankSide = Random.value < 0.5f ? 1f : -1f; hasCover = false; Shine(0.8f, 5f, Signal); CreatureWorld.Tell(this, CreatureWorld.Sign.Flank);
            if (body.Has(CreatureClip.Roar) && Now != State.Attack) pauseUntil = now + Mathf.Min(body.Play(CreatureClip.Roar), 1f) * 0.8f;
        }

        private void Shine(float size, float range, Color32 c) { if (WeaponFx.I == null) return; WeaponFx.I.Flash(body.Eye, size, 0.5f, c); WeaponFx.I.Glow(body.Eye, range, 3f, 0.7f, c); }

        /// <summary>지휘체가 죽었다. 둘레의 군체가 흔들린다.</summary>
        private void LoseCommand()
        {
            var all = CreatureWorld.All; Vector3 at = transform.position; CreatureWorld.Tell(this, CreatureWorld.Sign.Shaken);
            for (int i = 0; i < all.Count; i++) { Creature c = all[i]; if (c.data.faction == data.faction && !c.data.Rooted && !c.data.commands && !c.Buried && (c.transform.position - at).sqrMagnitude < CommandRange * CommandRange) c.Shake(Time.time); }
        }

        private void Shake(float now)
        {
            shakenUntil = now + ShakenSeconds; commander = null; orderAt = float.NegativeInfinity; hasCover = false; flankUntil = 0f; if (Now == State.Attack) { attacker.Cancel(); body.Release(); Fight(); }
            pauseUntil = now + (body.Has(CreatureClip.Roar) ? Mathf.Clamp(body.Play(CreatureClip.Roar), 0.8f, 1.8f) : 1.2f); if (WeaponFx.I != null) WeaponFx.I.Sparks(body.Eye, Vector3.up, 6, 2f, Rage);
        }

        /// <summary>덤빌 차례에 지휘를 반영한다: 명령을 기다렸다가 함께 덤비고, 흔들리면 아무나 덤빈다.</summary>
        private bool Commanded(float now, bool turn)
        {
            if (Shaken) return true; if (data.covers || data.commands || data.attackers <= 0 || Rival != null || Commander == null || !Commander.Engaged) return turn;
            return now >= orderAt && now < orderAt + 3.2f || now > orderAt + OrderSeconds + 2f && turn;
        }

        /// <summary>전사체의 자리 잡기. 처리했으면 true.</summary>
        private bool Skirmish(float dt, Vector3 target, Vector3 face, bool cheap)
        {
            PlayerHealth p = PlayerHealth.I; if (p == null || Rival != null || Shaken) return false;
            if (Flanking) // 플레이어의 옆구리로
            {
                Vector3 from = new Vector3(-face.x, 0f, -face.z), side = Quaternion.Euler(0f, 100f * flankSide, 0f) * p.transform.forward; if (Vector3.Angle(from, side) < 15f) { flankUntil = 0f; return false; }
                Vector3 to = target + Vector3.RotateTowards(from.normalized, side, 0.6f, 0f) * (data.ring * 0.8f) - transform.position; to.y = 0f; Mover.Walk(dt, to.normalized * data.runSpeed, to, cheap); return true;
            }
            if (FireTurn || !hasCover || PlayerGap < 5f) return false; Vector3 v = cover - transform.position; v.y = 0f; float d = v.magnitude;
            if (d < 0.7f) Stay(dt, face, cheap); else Mover.Walk(dt, v / d * (data.runSpeed * Mathf.Clamp(d / 1.5f, 0.35f, 1f)), v, cheap); return true;
        }

        /// <summary>플레이어 눈에서 내 쪽으로 다섯 줄을 쏘아, 가린 물건의 뒤를 찾는다.</summary>
        private bool FindCover()
        {
            PlayerHealth p = PlayerHealth.I; if (p == null) return false; Vector3 eye = p.Eye, here = transform.position, to = here - eye; to.y = 0f; float far = to.magnitude, best = 14f; bool found = false; if (far < 6f) return false; to /= far; Vector3 low = new Vector3(eye.x, p.transform.position.y + 1.2f, eye.z);
            for (int i = -2; i <= 2; i++)
            {
                Vector3 dir = Quaternion.Euler(0f, i * 11f, 0f) * to; if (!Physics.Raycast(low + dir * 0.5f, dir, out RaycastHit hit, data.ring * 1.7f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || hit.distance < 5f || hit.normal.y > 0.6f) continue;
                for (int k = 0; k < 2; k++)
                {
                    Vector3 at = hit.point + dir * (data.radius + 0.9f + k * 1.6f); if (!CreatureWorld.Ground(at, 1.5f, 4f, out RaycastHit g) || g.normal.y < 0.75f || CreatureLand.Deep(at)) continue; float d = Vector3.Distance(g.point, here); if (d >= best) continue;
                    if (Physics.CheckSphere(g.point + Vector3.up * 1.1f, data.radius * 0.8f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || !Physics.Linecast(eye + dir * 0.5f, g.point + Vector3.up * (data.height * 0.55f), CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) continue; best = d; cover = g.point; found = true; break;
                }
            }
            return found;
        }

        // ---------- 침투체 ----------
        /// <summary>투명한 채 다가간다. 덮치기 직전 잠깐 멈춰 빛난다.</summary>
        private void ThinkAmbush(float now)
        {
            if (springAt > 0f) { if (now >= springAt) { springAt = 0f; Surface(now); } return; } if (PlayerGap >= 2.4f) return;
            springAt = now + TellSeconds; CreatureWorld.Tell(this, CreatureWorld.Sign.Ambush); if (WeaponFx.I != null) { WeaponFx.I.Glow(body.Chest, 6f, 3f, TellSeconds, Rage); WeaponFx.I.Flash(body.Eye, 0.5f, TellSeconds, Rage); }
        }

        /// <summary>플레이어가 보고 있으면 멈춘다(모두 합쳐 5초까지).</summary>
        private bool Frozen(float dt, PlayerHealth p, Vector3 face)
        {
            if (springAt > 0f) return true; if (p == null || !seen || PlayerGap > 25f || PlayerGap < 4f || watched > 5f || Vector3.Dot(p.transform.forward, -face.normalized) < 0.9f) return false; watched += dt; return true;
        }
    }
}
