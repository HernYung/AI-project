using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Creatures;
using RPG.Items;
using RPG.World;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>
    /// 이미 있는 체계를 지켜보다가 이야기에 알린다(0.2초마다). 지켜보는 쪽만 알면 되므로 배나 생물 코드는 이야기를 모른다.
    /// - 배: ship.left, ship.entered, ship.testing, ship.tested, ship.ramp / 모듈: hab.deploying, hab.landed, hab.entered
    /// - 생물: creature.near, creature.observed(가까이서 바라봄), creature.killed, creature.avoided / 시간: night.began, day.began(CreatureWorld.Night)
    /// - 자리(places): 가까이 가거나(angle 0) 잠시 바라보면(angle > 0) 그 이름
    /// 다른 체계가 직접 알릴 것: ore.mined, craft.made, relay.restored
    /// </summary>
    public class StoryWatch : MonoBehaviour
    {
        [Serializable]
        public class Place
        {
            public string name; public Vector3 at; [Tooltip("이 물체 기준 좌표. 비우면 세계 좌표")] public Transform on;
            [Tooltip("이 거리 안. 0이면 거리를 보지 않는다")] public float radius = 5f;
            [Tooltip("0보다 크면 이 각(도) 안으로 바라봐야 한다")] public float angle; public float seconds;
            [Tooltip("이 일이 있은 뒤에만")] public string after;
            [NonSerialized] public float held; [NonSerialized] public bool inside;
            public Vector3 Point => on != null ? on.TransformPoint(at) : at;
        }

        public ShipController ship;
        public Transform player, eye;
        public Place[] places = Array.Empty<Place>();
        [Tooltip("배 안으로 치는 가장 낮은 높이(배 기준). 격납고 바닥보다 조금 아래")] public float deckHeight = 4.7f;
        [Tooltip("눈으로 보면 이만큼 멀어도 만난 것이다")] public float seeCreature = 65f; public float nearCreature = 35f, farCreature = 55f, avoidSeconds = 8f; [Tooltip("이 거리 안에서 이만큼 바라보면 살펴본 것이다")] public float watchCreature = 45f, watchSeconds = 3f;
        private const float Every = 0.2f;

        private float next, away; private bool known, inShip, testing, ramp, inHab, night, near;
        private HabModule.Stage hab;
        private readonly List<Creature> seen = new List<Creature>();

        /// <summary>목표가 가리키는 자리(화면 표시용).</summary>
        public bool Find(string name, out Vector3 at) 
        {
            foreach (Place p in places) if (p.name == name) { at = p.Point; return true; } at = default;
            if (RPG.World.Road.Find(name, out at)) return true;
            if (name == "lair") return RPG.World.Bosses.Closest(player != null ? player.position : transform.position, out at);
            if (name.StartsWith("lair.")) return RPG.World.Bosses.Find(name.Substring(5), out at);
            if (name == "hab" && ship != null && ship.hab != null) { at = ship.hab.transform.position + Vector3.up * 2f; return true; }
            if (name == "capsule") { var c = FindFirstObjectByType<RPG.Growth.GrowthCapsule>(); if (c == null) return false; at = c.transform.position + Vector3.up; return true; }
            if (name == "maker") { var m = FindFirstObjectByType<MassConverter>(); if (m == null) return false; at = m.transform.position + Vector3.up; return true; }
            if (name == "nest" || name == "spire")
            {
                bool found = false; at = default; float least = float.MaxValue; Vector3 me = player != null ? player.position : transform.position; foreach (HiveStructure s in HiveStructure.Standing) { float d = (s.transform.position - me).sqrMagnitude; if (s.work != (name == "nest" ? HiveStructure.Work.Nest : HiveStructure.Work.Spire) || d >= least) continue; least = d; at = s.transform.position + Vector3.up * 2f; found = true; }
                return found;
            }
            if (name != "ore") return false; float best = float.MaxValue; Vector3 from = player != null ? player.position : transform.position; // 사람에게 가장 가까운, 아직 남은 결정 광맥
            foreach (OreVein v in FindObjectsByType<OreVein>(FindObjectsSortMode.None)) { if (v.item == null || v.item.id != "ore_crystal" || v.Left <= 0) continue; float d = (v.transform.position - from).sqrMagnitude; if (d < best) { best = d; at = v.transform.position + Vector3.up; } }
            return best < float.MaxValue;
        }

        private void OnEnable() => Save.Loaded += Forget;
        private void OnDisable() { Save.Loaded -= Forget; foreach (Creature c in seen) if (c != null) c.Died -= Killed; seen.Clear(); }
        private void Forget() => known = false; // 불러온 상태는 새로 일어난 일이 아니다

        private void Update()
        {
            if (Time.time < next || Save.Restoring || player == null) return; next = Time.time + Every;
            bool first = !known; known = true; if (ship != null) LookShip(first); LookPlaces(); LookCreatures();
            Turn(ref night, CreatureWorld.Night, first, "night.began", "day.began");
        }

        private static void Turn(ref bool was, bool now, bool first, string on, string off = null) { if (was != now && !first) StoryEvents.Raise(now ? on : off); was = now; }

        private void LookShip(bool first)
        {
            Vector3 p = ship.transform.InverseTransformPoint(player.position);
            bool within = p.y > (inShip ? deckHeight : deckHeight + 0.6f) && Mathf.Abs(p.x) < 7.6f && Mathf.Abs(p.z) < 32f; // 램프와 승강판을 오르내릴 때 깜빡이지 않게 두 높이를 쓴다
            Turn(ref inShip, within, first, "ship.entered", "ship.left"); Turn(ref testing, ship.rig != null && ship.rig.Testing, first, "ship.testing", "ship.tested"); Turn(ref ramp, ship.WantOpen, first, "ship.ramp");
            HabModule h = ship.hab; if (h == null) return;
            if (h.State != hab && !first) StoryEvents.Raise(h.State == HabModule.Stage.Flying ? "hab.deploying" : "hab.landed"); hab = h.State;
            Vector3 q = h.transform.InverseTransformPoint(player.position); Turn(ref inHab, hab == HabModule.Stage.Landed && q.y > 2f && q.y < 6f && Mathf.Abs(q.x) < 3.2f && Mathf.Abs(q.z) < 5.2f, first, "hab.entered");
        }

        private void LookPlaces()
        {
            foreach (Place p in places)
            {
                if (!string.IsNullOrEmpty(p.after) && !StoryEvents.Has(p.after)) continue;
                Vector3 to = p.Point - (eye != null ? eye.position : player.position); bool hit = (p.radius <= 0f || to.sqrMagnitude < p.radius * p.radius) && (p.angle <= 0f || eye != null && !PlayerFeel.Locked && Vector3.Angle(eye.forward, to) < p.angle);
                p.held = hit ? p.held + Every : 0f; bool now = hit && p.held > p.seconds; if (now && !p.inside) StoryEvents.Raise(p.name); p.inside = now;
            }
        }

        private Creature met; private float metAt, watched;
        /// <summary>멀어도 눈으로 본 것인가: 보는 쪽에 있고 가리는 것이 없다.</summary>
        private bool Spotted(Creature c, float sqr)
        {
            if (eye == null || sqr > seeCreature * seeCreature || PlayerFeel.Locked) return false; Vector3 to = c.transform.position + Vector3.up * (c.data.height * 0.6f) - eye.position; float far = to.magnitude; if (Vector3.Angle(eye.forward, to) > 18f) return false;
            return !Physics.Raycast(eye.position, to / far, Mathf.Max(0f, far - c.data.radius - 1.5f), CreatureWorld.Solid, QueryTriggerInteraction.Ignore);
        }

        private void LookCreatures()
        {
            float best = float.MaxValue; bool look = false, learn = near && !StoryEvents.Has("creature.observed");
            for (int i = 0; i < CreatureWorld.All.Count; i++)
            {
                Creature c = CreatureWorld.All[i]; if (c == null || c.Dead) continue; float d = (c.transform.position - player.position).sqrMagnitude; if (c.Now != Creature.State.Hidden && d < best) { best = d; if (!near && Spotted(c, d)) met = c; } // 숨은 것은 드러난 뒤에 안다
                if (learn && !look && c.Now != Creature.State.Hidden && d < watchCreature * watchCreature) look = Spotted(c, d);
                if (d < farCreature * farCreature && !seen.Contains(c)) { seen.Add(c); c.Died += Killed; }
            }
            if (learn) { watched = look ? watched + Every : Mathf.Max(0f, watched - Every * 0.5f); if (watched >= watchSeconds) StoryEvents.Raise("creature.observed"); }
            for (int i = seen.Count - 1; i >= 0; i--) if (seen[i] == null) seen.RemoveAt(i);
            if (!near && (best < nearCreature * nearCreature || met != null)) { near = true; metAt = Mathf.Sqrt(best); met = null; away = 0f; StoryEvents.Raise("creature.near"); }
            else if (near) { away = best > Mathf.Max(farCreature * farCreature, (metAt + 15f) * (metAt + 15f)) ? away + Every : 0f; if (away > avoidSeconds) { near = false; StoryEvents.Raise("creature.avoided"); } }
        }

        private void Killed(Creature c) { seen.Remove(c); c.Died -= Killed; StoryEvents.Raise("creature.killed"); }
    }
}
