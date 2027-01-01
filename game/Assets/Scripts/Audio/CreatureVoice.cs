using System;
using System.Collections.Generic;
using RPG.Creatures;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>생물의 목소리. CreatureWorld.All을 0.1초마다 훑어 상태가 바뀌거나 다친 것을 알아챈다: 쉴 때 이따금, 경계·추격을 시작할 때 위협, 공격, 맞을 때, 죽을 때.</summary>
    public class CreatureVoice : MonoBehaviour
    {
        private const int Idle = 0, Threat = 1, Attack = 2, Hurt = 3, Death = 4;
        private const float Range = 200f;
        private static readonly string[] states = { "_idle", "_threat", "_attack", "_hurt", "_death" };

        private class Track { public string[] keys; public Creature.State state; public float health, pitch, nextIdle, nextShout, nextHurt; public int stamp; }
        private readonly Dictionary<Creature, Track> tracks = new Dictionary<Creature, Track>(128);
        private readonly Dictionary<CreatureData, string[]> names = new Dictionary<CreatureData, string[]>();
        private readonly List<Creature> gone = new List<Creature>(16);
        private Action<Creature> died;
        private float next;
        private int stamp;

        private void Awake() => died = Died;

        private void Update()
        {
            float now = Time.time; if (now < next || !Sound.Ready) return; next = now + 0.1f; stamp++; Vector3 ear = Sound.Ear; List<Creature> all = CreatureWorld.All;
            for (int k = 0; k < all.Count; k++)
            {
                Creature c = all[k]; if (c == null || c.data == null || c.Dead) continue; if (!tracks.TryGetValue(c, out Track t)) t = Add(c); t.stamp = stamp; if (t.keys.Length == 0) continue;
                float health = c.Health; bool hurt = health < t.health - c.data.health * 0.02f; t.health = health; Creature.State was = t.state; t.state = c.Now; if ((c.transform.position - ear).sqrMagnitude > Range * Range) continue;
                if (hurt && now >= t.nextHurt) { t.nextHurt = now + UnityEngine.Random.Range(0.5f, 1.1f); Say(c, t, Hurt, 1f); continue; }
                bool attack = t.state == Creature.State.Attack, alarmed = t.state == Creature.State.Warn || t.state == Creature.State.Chase || t.state == Creature.State.Circle, fresh = was != t.state && was != Creature.State.Attack;
                if (now >= t.nextShout && (attack || alarmed && fresh)) { t.nextShout = now + UnityEngine.Random.Range(1.6f, 3.2f); t.nextIdle = now + UnityEngine.Random.Range(4f, 8f); Say(c, t, attack ? Attack : Threat, 1f); continue; }
                if (now < t.nextIdle || attack || t.state == Creature.State.Stalk || t.state == Creature.State.Hidden) continue; // 숨어서 다가올 때는 조용하다
                t.nextIdle = now + UnityEngine.Random.Range(6f, 18f); Say(c, t, alarmed ? Threat : Idle, c.Buried ? 0.4f : alarmed ? 0.7f : 1f);
            }
            if (stamp % 20 != 0) return; gone.Clear(); foreach (KeyValuePair<Creature, Track> p in tracks) if (p.Value.stamp < stamp - 5) gone.Add(p.Key);
            foreach (Creature c in gone) { if (!ReferenceEquals(c, null)) c.Died -= died; tracks.Remove(c); }
        }

        private Track Add(Creature c)
        {
            if (!names.TryGetValue(c.data, out string[] keys)) names[c.data] = keys = Keys(c.data); c.Died += died; // 한 마리는 늘 제 목소리(음높이)를 지닌다
            return tracks[c] = new Track { keys = keys, state = c.Now, health = c.Health, nextIdle = Time.time + UnityEngine.Random.Range(1f, 14f), pitch = UnityEngine.Random.Range(0.94f, 1.06f) };
        }

        /// <summary>제 소리가 없는 종은 조용하다. 산포체만 뱉는 종의 소리를 빌린다.</summary>
        private static string[] Keys(CreatureData d)
        {
            string id = "creature/" + (!string.IsNullOrEmpty(d.voice) ? d.voice : d.id == "hive_turret" ? "hive_spitter" : d.id); return Sound.Bank.Find(id + "_idle") == null ? Array.Empty<string>() : Array.ConvertAll(states, s => id + s);
        }

        private void Died(Creature c) { c.Died -= died; if (tracks.TryGetValue(c, out Track t) && t.keys.Length > 0) Say(c, t, Death, 1f); }

        private static void Say(Creature c, Track t, int what, float gain) => Sound.Play(t.keys[what], c.body != null ? c.body.Chest : c.transform.position + Vector3.up, gain, t.pitch, c.transform);
    }
}
