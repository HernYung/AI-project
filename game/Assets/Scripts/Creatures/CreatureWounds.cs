using System;
using System.Collections.Generic;
using RPG.Effects;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 총상. 탄은 체력을 깎지 않는다. 껍질을 뚫는지, 뚫고 어디에 닿았는지가 결과를 정한다.
    /// 머리는 즉사, 심장은 쓰러짐, 가슴은 몇 초 안의 출혈사, 배는 느린 출혈, 목은 빠른 출혈, 다리는 절뚝임, 팔은 약해진 공격, 날개는 추락이다.
    /// Health는 남은 피(와 버티는 힘)로 쓴다. 폭발, 불, 독, 이빨은 전처럼 TakeDamage가 다룬다.
    /// </summary>
    public partial class Creature
    {
        public enum Zone { Head, Neck, Chest, Gut, Arm, Leg, Wing, Shell, Loose }

        private struct Part { public Zone zone; public int limb; }

        private readonly Dictionary<Collider, Part> partOf = new Dictionary<Collider, Part>();
        private float[] limbs = Array.Empty<float>(); // 다리·팔·날개마다 다친 정도. 1이면 못 쓴다
        private Zone[] limbKinds = Array.Empty<Zone>();
        private float bleed, bledAt, dripAt, hide, bulk;
        private bool bledByPlayer, oneTrunk; // oneTrunk = 몸통 뼈가 하나뿐이라 가슴과 배를 맞은 자리로 가른다

        /// <summary>1초에 잃는 피의 비율.</summary>
        public float Bleeding => bleed;
        /// <summary>다리를 다친 만큼 느려진다. 1 = 멀쩡함.</summary>
        public float Pace { get; private set; } = 1f;
        /// <summary>팔을 다친 만큼 공격이 약해진다. 1 = 멀쩡함.</summary>
        public float Grip { get; private set; } = 1f;
        /// <summary>마지막 총알이 한 일(검사와 연출).</summary>
        public string LastWound { get; private set; } = "";

        /// <summary>검사: 땅속에 숨은 것을 꺼내 맞을 수 있게 한다.</summary>
        public void Unbury() { Buried = false; body.Solid(true); }
        /// <summary>둥지, 벽 같은 구조물. 장기가 없어 총도 전처럼 깎는다.</summary>
        public bool Built { get; private set; }
        public Zone ZoneAt(Collider c) => partOf.TryGetValue(c, out Part p) ? p.zone : Zone.Chest;

        /// <summary>같은 몸집보다 껍질이 두꺼운 종.</summary>
        private static float Plate(string id) => id switch { "hive_overseer" => 3.6f, "hive_warrior" => 2.2f, "wild_crystalback" => 1.6f, "wild_apex" => 1.5f, _ => 1f };

        private void MapWounds()
        {
            Built = GetComponent<HiveStructure>() != null; hide = 10f * Mathf.Pow(data.radius, 1.5f) / Mathf.Max(0.2f, data.pierce) * Plate(data.id); bulk = 60f * Mathf.Pow(data.radius / 0.45f, 1.5f); if (TryGetComponent(out Boss _)) { hide = 24f; bulk = data.health * 0.5f; } // 우두머리는 몸집이 아니라 체력으로 잰다
            var names = new List<string>(); var kinds = new List<Zone>(); bool plain = true; foreach (Collider c in body.parts) if (c != null && c.name.StartsWith("Spine", StringComparison.Ordinal)) plain = false;
            foreach (Collider c in body.parts)
            {
                if (c == null) continue; string n = c.name; Zone z = ZoneOf(n, plain); int limb = -1;
                if (z == Zone.Arm || z == Zone.Leg || z == Zone.Wing)
                {
                    int end = n.LastIndexOf('_'); string key = z == Zone.Wing ? n.Contains("_L") ? "Wing_L" : "Wing_R" : end > 0 && char.IsDigit(n[n.Length - 1]) ? n.Substring(0, end) : n; // 한 다리의 마디들은 하나로 센다
                    limb = names.IndexOf(key); if (limb < 0) { limb = names.Count; names.Add(key); kinds.Add(z); }
                }
                partOf[c] = new Part { zone = z, limb = limb };
            }
            oneTrunk = true; foreach (Part p in partOf.Values) if (p.zone == Zone.Chest) oneTrunk = false;
            limbs = new float[names.Count]; limbKinds = kinds.ToArray();
        }

        private static Zone ZoneOf(string n, bool plain)
        {
            bool Is(string s) => n.StartsWith(s, StringComparison.Ordinal);
            if (Is("Head") || Is("Eye") || Is("Pitch")) return Zone.Head; if (Is("Neck") || Is("Jaw") || Is("Stalk")) return Zone.Neck; if (Is("Leg")) return Zone.Leg; if (Is("Arm") || Is("Weapon")) return Zone.Arm; if (Is("Wing")) return Zone.Wing;
            if (Is("Shell") || Is("Guard")) return Zone.Shell; if (Is("Tail") || Is("Tent") || Is("Crest") || Is("Frill") || Is("Leaf") || Is("Feel")) return Zone.Loose; if (Is("Spine_01") || Is("Sac") || Is("Hips") && !plain) return Zone.Gut; return Zone.Chest;
        }

        /// <summary>이 자리를 뚫는 데 드는 힘. 탄의 힘은 피해 × 탄속/500이다.</summary>
        private float Thickness(Zone z, bool front)
        {
            float t = hide * z switch { Zone.Head => 1.5f, Zone.Neck => 0.8f, Zone.Chest => 1.2f, Zone.Gut => 0.9f, Zone.Arm => 0.6f, Zone.Leg => 0.7f, Zone.Wing => 0.25f, Zone.Shell => 5f, _ => 0.3f };
            return front && z != Zone.Loose && z != Zone.Wing ? t / Mathf.Max(0.05f, 1f - data.frontArmor) : t;
        }

        /// <summary>총알이 몸의 한 자리에 맞았다. power = 뚫는 힘. fresh = 이 탄이 이 부위에 처음 닿았다. 돌려주는 값은 뚫고 나간 뒤 남은 힘의 비율(0이면 박히거나 튕겼다).</summary>
        public float Shot(in DamageInfo hit, Collider part, float power, bool fresh, out Zone zone)
        {
            zone = Zone.Chest; if (partOf.TryGetValue(part, out Part p)) zone = p.zone; else p.limb = -1; if (Dead || Buried) return 1f; if (Immortal || power <= 0f) return 0f;
            Vector3 way = hit.direction.normalized; if (oneTrunk && zone == Zone.Gut && Vector3.Cross(way, body.Chest - hit.point).magnitude < data.radius * 0.6f) zone = Zone.Chest; Vector3 from = new Vector3(-way.x, 0f, -way.z); bool front = Armored(from); float thick = Thickness(zone, front) / Bare, through = power / Mathf.Max(0.01f, thick), left = Mathf.Clamp01(1f - 0.7f / Mathf.Max(0.01f, through)); if (!fresh) return left;
            bool mine = PlayerHealth.Of(hit.source) != null; Color blood = ((Color)data.blood).linear;
            if (through < 0.5f) // 튕겼다. 아프지는 않지만 어디서 쏘는지는 안다
            {
                LastWound = "튕김"; if (WeaponFx.I != null) WeaponFx.I.Sparks(hit.point, Vector3.Reflect(way, from.sqrMagnitude > 0.01f ? from.normalized : Vector3.up) * 2f, 9, 7f, WeaponFx.Hot);
                Fx.Wound(hit.point, -way, true, 0.5f, blood); body.Flinch(way, 0.06f); if (Own(hit)) HitFeedback.Tell(HitKind.Bounce); Provoke(mine, Time.time); return 0f;
            }
            float deep = Mathf.SmoothStep(0.15f, 1f, Mathf.InverseLerp(0.5f, 1f, through)), w = Mathf.Sqrt(hit.amount * power) / bulk * deep, loss, flow; bool kill = false; if (mine) bledByPlayer = true;
            switch (zone)
            {
                case Zone.Head: kill = through >= 1f && w >= 0.1f; loss = w * 1.6f; flow = w * 0.4f; LastWound = kill ? "머리 관통" : "머리"; if (mine && through >= 1f) CreatureCodex.Add(data, CreatureCodex.Note.WeakHead); break;
                case Zone.Neck: loss = w * 0.7f; flow = w * 0.35f; LastWound = "목"; break;
                case Zone.Chest:
                    float miss = Vector3.Cross(way, body.Chest - hit.point).magnitude; bool heart = through >= 1f && miss < data.radius * 0.28f; // 탄이 지나는 선이 심장 가까이를 지난다
                    kill = heart && w >= 0.25f; loss = w * (heart ? 1.8f : 0.9f); flow = w * (heart ? 0.7f : 0.25f); LastWound = heart ? "심장" : "가슴"; break;
                case Zone.Gut: loss = w * 0.45f; flow = w * 0.09f; LastWound = "배"; break;
                case Zone.Leg: case Zone.Arm: loss = w * 0.12f; flow = w * 0.04f; LastWound = zone == Zone.Leg ? "다리" : "팔"; Maim(p.limb, w * 3f, way); break;
                case Zone.Wing: loss = w * 0.1f; flow = w * 0.03f; LastWound = "날개"; Maim(p.limb, w * 2f, way); kill = data.flies && p.limb >= 0 && limbs[p.limb] >= 1f; if (kill) LastWound = "날개 꺾임"; break;
                case Zone.Shell: loss = w * 0.2f; flow = 0f; LastWound = "등딱지"; break;
                default: loss = w * 0.06f; flow = w * 0.02f; LastWound = "꼬리·장식"; break;
            }
            if (Boss != null) { kill = false; flow = 0f; } bleed = Mathf.Min(bleed + flow, 0.6f); if (kill) loss = 10f; hurtAtTime = Time.time; float n = Mathf.Min(loss * (kill ? 1f : Bare), 1f) * data.health; if (Boss != null) n = Mathf.Clamp(Health - Boss.Floor, 0f, n);
            if (ShowNumbers) { if (hurt > 0f && hurtType != hit.type) ShowHurt(); hurt += n; hurtType = hit.type; hurtAt = hit.point; }
            Fx.Wound(hit.point, -way, through < 1f || data.faction == Faction.Hive, Mathf.Clamp(0.6f + w, 0.6f, 1.8f), blood); if (left > 0.3f) Fx.Wound(hit.point + way * Mathf.Min(data.radius, 0.8f), way, false, Mathf.Clamp(0.5f + w, 0.5f, 1.6f), blood); // 뚫고 나간 쪽
            Health -= n; if (Health <= 0f) { if (mine) CreatureCodex.Add(data, CreatureCodex.Note.Killed); if (Own(hit)) HitFeedback.Tell(HitKind.Kill, data.radius); Die(way); return left; }
            if (Own(hit)) HitFeedback.Tell(zone == Zone.Head || zone == Zone.Neck || zone == Zone.Chest && through >= 1f ? HitKind.Vital : HitKind.Flesh);
            Molt(Time.time);

            float now = Time.time; body.Flinch(way, Mathf.Clamp(w * 1.5f, 0.1f, 1f));
            if (w > 0.22f && data.radius < 1.1f && now >= nextStagger && !Mover.Airborne && body.Has(CreatureClip.Hit)) { nextStagger = now + 1.2f; if (Now == State.Attack) { attacker.Cancel(); Fight(); } pauseUntil = now + Mathf.Min(body.Play(CreatureClip.Hit, 0.06f), 0.8f); }
            Provoke(mine, now); return left;
        }

        /// <summary>팔다리와 날개. 못 쓰게 된 다리가 늘수록 느려지고, 절반을 넘으면 기어 다닌다.</summary>
        private void Maim(int limb, float by, Vector3 way)
        {
            if (limb < 0) return; float was = limbs[limb]; limbs[limb] = Mathf.Min(1f, was + by); float legs = 0f, lame = 0f, arms = 0f, weak = 0f;
            for (int i = 0; i < limbs.Length; i++) { if (limbKinds[i] == Zone.Leg) { legs++; lame += limbs[i]; } else if (limbKinds[i] == Zone.Arm) { arms++; weak += limbs[i]; } else if (limbKinds[i] == Zone.Wing && data.flies) { legs++; lame += limbs[i] * 0.7f; } }
            Pace = legs > 0f ? Mathf.Max(0.12f, 1f - 1.5f * lame / legs) : 1f; Grip = arms > 0f ? Mathf.Max(0.3f, 1f - 0.9f * weak / arms) : 1f; Mover.Pace = Pace;
            if (was < 1f && limbs[limb] >= 1f && limbKinds[limb] == Zone.Leg) { nextStagger = 0f; if (Now == State.Attack) { attacker.Cancel(); Fight(); } pauseUntil = Time.time + 0.9f; body.Flinch(way, 1f); } // 다리가 꺾이며 주저앉는다
        }

        /// <summary>상처에서 피가 흐른다. 얕은 상처는 저절로 멎고, 몸이 크면 더 빨리 멎는다.</summary>
        private void Bleed(float now)
        {
            if (bleed <= 0f || Dead) { bledAt = now; return; } float dt = Mathf.Min(now - bledAt, 1.5f); bledAt = now; if (dt <= 0f) return;
            Health -= bleed * data.health * dt; hurtAtTime = now; bleed *= Mathf.Exp(-0.05f * (1f + data.radius * data.radius) * dt); if (bleed < 0.002f) bleed = 0f;
            if (now >= dripAt && bleed > 0.01f) { dripAt = now + Mathf.Lerp(1.4f, 0.35f, bleed * 5f); if (CreatureWorld.Ground(transform.position, 0.5f, 6f, out RaycastHit g)) Fx.BloodPool(g.point, Mathf.Clamp(0.08f + bleed * 0.6f, 0.08f, 0.35f) * Mathf.Clamp(data.radius * 2f, 0.6f, 2f), ((Color)data.blood).linear); } // 핏자국을 따라갈 수 있다
            if (Health <= 0f) { LastWound = "출혈"; if (bledByPlayer) { CreatureCodex.Add(data, CreatureCodex.Note.Killed); if (PlayerHealth.Nearest(transform.position) == PlayerHealth.I) HitFeedback.Tell(HitKind.Kill, data.radius); } Die(Mover.Heading); }
        }
    }
}
