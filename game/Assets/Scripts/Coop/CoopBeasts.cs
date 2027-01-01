using System;
using System.Collections.Generic;
using RPG.Creatures;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Coop
{
    /// <summary>생물 맞추기. 방장은 다른 사람 둘레의 생물 자리와 동작을 보내고, 들어온 사람은 그대로 보여 주며 맞힌 것을 방장에게 알린다.</summary>
    internal sealed class CoopBeasts : IDisposable
    {
        private const float Range = 170f, FarRange = 700f, Forget = 2.5f, Every = 0.1f;
        private const int PerPacket = 34;
        private sealed class Watch { public Creature c; public Action<CreatureClip, bool> acted; public Action<Creature> died; }
        private readonly CoopSession s; private readonly Dictionary<int, Watch> watched = new Dictionary<int, Watch>(); private readonly Dictionary<int, Creature> puppets = new Dictionary<int, Creature>(); private readonly Dictionary<string, CreatureData> kinds = new Dictionary<string, CreatureData>(); private readonly List<Creature> near = new List<Creature>(); private readonly List<int> old = new List<int>(); private float nextSend;

        public CoopBeasts(CoopSession session)
        {
            s = session; if (CoopBank.I != null) foreach (CreatureData d in CoopBank.I.creatures) if (d != null) kinds[d.id] = d; if (Party.Hosting) CreatureShots.Fired += Shot; else Creature.PuppetHit += Hit;
        }
        public void Dispose() { CreatureShots.Fired -= Shot; Creature.PuppetHit -= Hit; foreach (Watch w in watched.Values) Leave(w); watched.Clear(); foreach (Creature c in puppets.Values) if (c != null) UnityEngine.Object.Destroy(c.gameObject); puppets.Clear(); }
        private static void Leave(Watch w) { if (w.c == null) return; w.c.body.Acted -= w.acted; w.c.Died -= w.died; }

        /// <summary>들어온 사람의 장면에 원래 놓여 있던 생물을 치운다. 방장이 알려 주는 것만 남긴다.</summary>
        internal void Clear() => CoopSession.Quietly(() => { foreach (Creature c in UnityEngine.Object.FindObjectsByType<Creature>(FindObjectsInactive.Include, FindObjectsSortMode.None)) if (!c.Puppet) UnityEngine.Object.DestroyImmediate(c.gameObject); });

        internal GameObject Thing(int tag) => puppets.TryGetValue(tag, out Creature c) && c != null ? c.gameObject : null;
        internal int Count => puppets.Count;

        internal void Tick()
        {
            float now = Time.time; if (Party.Guest) { old.Clear(); foreach (var p in puppets) if (p.Value == null || !p.Value.Dead && now - p.Value.HeardAt > Forget) old.Add(p.Key); foreach (int k in old) { if (puppets[k] != null) UnityEngine.Object.Destroy(puppets[k].gameObject); puppets.Remove(k); } return; }
            if (now < nextSend) return; nextSend = now + Every; near.Clear(); foreach (Creature c in CreatureWorld.All) if (c != null && !c.Dead && Seen(c)) { near.Add(c); Follow(c); }
            for (int i = 0; i < near.Count; i += PerPacket)
            {
                int n = Mathf.Min(PerPacket, near.Count - i); var p = new Pack(Msg.Beasts).B((byte)n); for (int k = i; k < i + n; k++) { Creature c = near[k]; CreatureBody b = c.body; p.I(c.Tag).B(Kind(c.data)).V(c.transform.position).Q(c.transform.rotation).H(b.Pace).B((byte)((b.Diving ? 1 : 0) | (b.Visible ? 2 : 0) | (b.Veiled ? 4 : 0) | (c.Buried ? 8 : 0))); if (c.Boss != null) p.B((byte)Mathf.CeilToInt(c.Boss.Left * 255f)).B(c.Boss.Open); } s.All(p, false);
            }
            old.Clear(); foreach (var w in watched) if (w.Value.c == null) old.Add(w.Key); foreach (int k in old) watched.Remove(k);
        }
        private bool Seen(Creature c) { float r = c.data.radius > 2f ? FarRange : Range; foreach (CoopMan m in s.Others) if (m != null && (m.transform.position - c.transform.position).sqrMagnitude < r * r) return true; return false; }
        private static byte Kind(CreatureData d) => (byte)Mathf.Max(0, Array.IndexOf(CoopBank.I.creatures, d));

        private void Follow(Creature c)
        {
            if (watched.ContainsKey(c.Tag)) return; int tag = c.Tag; var w = new Watch { c = c }; w.acted = (clip, hold) => { if (!c.Dead) s.All(new Pack(Msg.BeastAct).I(tag).B((byte)clip).B(hold)); }; w.died = _ => { s.All(new Pack(Msg.BeastDie).I(tag).Small(c.Fell)); Leave(w); watched.Remove(tag); }; c.body.Acted += w.acted; c.Died += w.died; watched[tag] = w;
        }

        private void Shot(CreatureAttack a, Vector3 from, Vector3 v, GameObject by) { if (by == null || !by.TryGetComponent(out Creature c) || !watched.ContainsKey(c.Tag)) return; int k = Array.IndexOf(c.data.attacks, a); if (k >= 0) s.All(new Pack(Msg.Shot).I(c.Tag).B((byte)k).V(from).V(v)); }
        private void Hit(Creature c, DamageInfo d) => s.Send(new Pack(Msg.BeastHit).I(c.Tag).Hit(d));

        internal void Hear(Msg kind, Read r, CoopMan shooter)
        {
            if (kind == Msg.Beasts) { int n = r.B(); for (int i = 0; i < n; i++) One(r); return; } int tag = r.I();
            if (kind == Msg.BeastHit) { DamageInfo d = r.Hit(); d.source = shooter.gameObject; if (watched.TryGetValue(tag, out Watch w) && w.c != null && !w.c.Dead) w.c.TakeDamage(d); return; }
            if (!puppets.TryGetValue(tag, out Creature c) || c == null) return;
            if (kind == Msg.BeastAct) { var clip = (CreatureClip)r.B(); c.PuppetAct(clip, r.Yes()); } else if (kind == Msg.BeastDie) c.PuppetDie(r.Small()); else if (kind == Msg.Shot) { int k = r.B(); Vector3 from = r.V(), v = r.V(); if (k < c.data.attacks.Length) CreatureShots.Fire(c.data.attacks[k], from, v, c.gameObject); }
        }
        private void One(Read r)
        {
            int tag = r.I(), kind = r.B(); Vector3 at = r.V(); Quaternion turn = r.Q(); float pace = r.H(); byte f = r.B(); CreatureData[] all = CoopBank.I.creatures; bool chief = kind < all.Length && all[kind] != null && all[kind].id.StartsWith("boss_"); float left = 1f; bool open = false; if (chief) { left = r.B() / 255f; open = r.Yes(); } if (kind >= all.Length || all[kind] == null || all[kind].prefab == null) return;
            if (!puppets.TryGetValue(tag, out Creature c) || c == null) puppets[tag] = c = Creature.MakePuppet(all[kind], tag, at, turn); if (!c.Dead) c.Hear(at, turn, pace, (f & 1) != 0, (f & 2) != 0, (f & 4) != 0, (f & 8) != 0); if (chief && c.Boss != null) c.Boss.Mirror(left, open);
        }
    }
}
