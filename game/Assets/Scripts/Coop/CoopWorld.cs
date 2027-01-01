using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using RPG.Core;
using RPG.Interaction;
using RPG.Items;
using RPG.Player;
using RPG.Story;
using RPG.World;
using UnityEngine;

namespace RPG.Coop
{
    /// <summary>
    /// 문, 상자, 기계, 떨어진 물건, 차를 서로 맞춘다. 저장 체계가 적는 상태를 조금씩 돌아가며 살펴 바뀐 것만 보낸다. 나중에 바꾼 쪽이 이긴다.
    /// 저절로 바뀌는 것(시계가 도는 기계)은 방장 것이 기준이고, 들어온 사람은 무엇을 눌렀을 때 잠깐만 보낸다.
    /// </summary>
    internal sealed class CoopWorld : IDisposable
    {
        private static readonly HashSet<string> own = new HashSet<string> { "PlayerHealth", "FirstPersonController", "WorldState", "Objectives", "Journal", "Comms", "Dialogue", "CoopSession" };
        private static readonly HashSet<string> running = new HashSet<string> { "Machine", "ShipController", "ShipLift", "ShipReactor", "AirMaker", "HabModule", "MassConverter", "PsiTank", "PsiPool", "ShipSideHatch", "ShipAirlock", "CraftRig", "CryoPod", "HeldTool" };
        private static readonly Regex tail = new Regex(@"(\d\.\d\d)\d+(E-?\d+)?", RegexOptions.Compiled);
        private const float Mine = 4f, Settle = 2f;

        private sealed class Thing { public SaveId id; public string key, type; public ISaved part; public string raw, plain; }
        private sealed class Drop { public Pickup item; public int count; public float settleAt; }
        private sealed class Car { public VehicleController car; public Rigidbody body; public string key; public bool led; public int by = -1; public Vector3 at, speed; public Quaternion turn; public float heard; }

        private readonly CoopSession s; private readonly List<Thing> things = new List<Thing>(); private readonly Dictionary<string, Thing> byKey = new Dictionary<string, Thing>(); private readonly Dictionary<string, Drop> drops = new Dictionary<string, Drop>(); private readonly Dictionary<string, Car> cars = new Dictionary<string, Car>();
        private readonly HashSet<string> lost = new HashSet<string>(), taken = new HashSet<string>(); private readonly List<string> gone = new List<string>(); private Dictionary<string, string> marked; private MassConverter[] makers;
        private int next, serial, known = -1; private float usedAt = -99f, nextDrops, nextCars, nextAll;

        public CoopWorld(CoopSession session)
        {
            s = session; Gather(); foreach (Thing t in things) Keep(t); Interactor.Used += Used; Save.Vanished += Vanished; StoryEvents.Raised += Raised; TagAll(); foreach (Pickup p in Pickup.Loose) if (p.Tag.Length > 0) drops[p.Tag] = new Drop { item = p, count = p.Stack.count, settleAt = float.PositiveInfinity };
        }
        public void Dispose() { Interactor.Used -= Used; Save.Vanished -= Vanished; StoryEvents.Raised -= Raised; foreach (Car c in cars.Values) if (c.car != null && c.by >= 0) c.car.Borrow(false); }

        private void Gather()
        {
            known = Save.Things.Count; makers = UnityEngine.Object.FindObjectsByType<MassConverter>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            foreach (SaveId o in Save.Things)
            {
                if (o == null) continue; foreach (ISaved p in o.GetComponents<ISaved>())
                {
                    string type = p.GetType().Name, key = Save.NameOf(o, p); if (own.Contains(type) || byKey.ContainsKey(key) || cars.ContainsKey(key)) continue;
                    if (p is VehicleController v) { cars[key] = new Car { car = v, body = v.GetComponent<Rigidbody>(), key = key }; continue; }
                    var t = new Thing { id = o, key = key, type = type, part = p }; things.Add(t); byKey[key] = t;
                }
            }
        }
        private static string Plain(string raw) => tail.Replace(raw ?? "", "$1");
        private static void Keep(Thing t) { t.raw = t.part.Capture(); t.plain = Plain(t.raw); }

        // ---------- 살피기 ----------
        private void Used(IInteractable what) => usedAt = Time.unscaledTime;

        internal void Tick()
        {
            float now = Time.unscaledTime; if (Save.Things.Count > known) { int was = things.Count; Gather(); for (int i = was; i < things.Count; i++) Keep(things[i]); } known = Mathf.Min(known, Save.Things.Count);
            bool all = now - usedAt < Mine && now >= nextAll; int n = all ? things.Count : Mathf.Max(1, Mathf.CeilToInt(things.Count * Time.unscaledDeltaTime)); if (all) nextAll = now + 0.2f; // 한 바퀴에 1초. 무엇을 누른 뒤에는 0.2초마다 모두
            for (int i = 0; i < n && things.Count > 0; i++) { next = (next + 1) % things.Count; Look(things[next], now); } if (now >= nextDrops) { nextDrops = now + 0.15f; Drops(now); } Cars(now);
        }

        private void Look(Thing t, float now)
        {
            if (t.id == null) return; if (Party.Guest && running.Contains(t.type) && now - usedAt > Mine) return; string raw = t.part.Capture(); if (raw == t.raw) return; t.raw = raw; string plain = Plain(raw); if (plain == t.plain) return; t.plain = plain; s.All(new Pack(Msg.State).S(t.key).S(raw));
        }

        private void Vanished(SaveId o) { if (CoopSession.Quiet || o.GetComponent<RPG.Creatures.Creature>() != null || !o.gameObject.scene.isLoaded) return; if (lost.Add(o.id)) s.All(new Pack(Msg.Lost).S(o.id)); }

        // ---------- 떨어진 물건 ----------
        private bool Made(Pickup p) { foreach (MassConverter m in makers) if (m != null && m.Holds(p)) return true; return false; }
        internal void TagAll() { foreach (Pickup p in Pickup.Loose) if (p.Tag.Length == 0 && p.Stack != null && !Made(p)) p.Tag = $"{s.Number}-{Guid.NewGuid():N}".Substring(0, 14); }

        private void Drops(float now)
        {
            TagAll(); foreach (Pickup p in Pickup.Loose)
            {
                if (p.Tag.Length == 0 || p.Stack == null) continue; if (!drops.TryGetValue(p.Tag, out Drop d)) { drops[p.Tag] = new Drop { item = p, count = p.Stack.count, settleAt = now + Settle }; SendDrop(p); }
                else if (d.count != p.Stack.count) { d.count = p.Stack.count; s.All(new Pack(Msg.Taken).S(p.Tag).I(d.count)); } else if (now >= d.settleAt) { d.settleAt = float.PositiveInfinity; SendDrop(p); }
            }
            gone.Clear(); foreach (var d in drops) if (d.Value.item == null || d.Value.item.Stack == null) gone.Add(d.Key); foreach (string tag in gone) { drops.Remove(tag); if (taken.Add(tag)) s.All(new Pack(Msg.Taken).S(tag).I(0)); }
        }
        private void SendDrop(Pickup p) => s.All(new Pack(Msg.Loose).S(JsonUtility.ToJson(p.State())));

        private void HearDrop(string json)
        {
            var d = JsonUtility.FromJson<Pickup.Saved>(json); if (string.IsNullOrEmpty(d.tag) || taken.Contains(d.tag)) return; if (drops.TryGetValue(d.tag, out Drop had)) { if (had.item != null) had.item.Place(d); return; }
            Stack k = d.stack.Back(); if (k == null) return; Pickup p = Pickup.Spawn(k, d.at, d.turn, Vector3.zero); if (p == null) return; p.Place(d); drops[d.tag] = new Drop { item = p, count = k.count, settleAt = float.PositiveInfinity };
        }
        private void HearTaken(string tag, int left)
        {
            if (left <= 0) taken.Add(tag); if (!drops.TryGetValue(tag, out Drop d)) return; if (left <= 0) { drops.Remove(tag); if (d.item != null) UnityEngine.Object.Destroy(d.item.gameObject); } else if (d.item != null && d.item.Stack != null) { d.item.Stack.count = d.count = left; d.item.Set(d.item.Stack); }
        }

        // ---------- 차 ----------
        private void Cars(float now)
        {
            bool send = now >= nextCars; if (send) nextCars = now + 0.1f;
            foreach (Car c in cars.Values)
            {
                if (c.car == null) continue; if (c.car.Driven) { c.led = true; if (send) SendCar(c, true); continue; } if (c.led) { c.led = false; SendCar(c, false); continue; } if (c.by < 0) continue;
                float k = 1f - Mathf.Exp(-12f * Time.deltaTime); Vector3 to = c.at + c.speed * Mathf.Min(now - c.heard, 0.25f); Transform t = c.car.transform; if ((to - t.position).sqrMagnitude > 400f) k = 1f; t.SetPositionAndRotation(Vector3.Lerp(t.position, to, k), Quaternion.Slerp(t.rotation, c.turn, k));
            }
        }
        private void SendCar(Car c, bool driven) => s.All(new Pack(Msg.Car).S(c.key).B(driven).V(c.car.transform.position).Small(c.body.isKinematic ? Vector3.zero : c.body.linearVelocity).Q(c.car.transform.rotation).I(s.Number), !driven);
        private void HearCar(Read r, int number)
        {
            string key = r.S(); bool driven = r.Yes(); Vector3 at = r.V(), v = r.Small(); Quaternion turn = r.Q(); int by = r.I(); if (Party.Hosting) by = number; if (!cars.TryGetValue(key, out Car c) || c.car == null || c.car.Driven) return; c.at = at; c.speed = v; c.turn = turn; c.heard = Time.unscaledTime;
            if (driven) { c.by = by; c.car.Borrow(true); } else if (c.by >= 0) { c.car.transform.SetPositionAndRotation(at, turn); c.by = -1; c.car.Borrow(false); }
        }
        internal void Release(int number) { foreach (Car c in cars.Values) if (c.by == number && c.car != null) { c.by = -1; c.car.Borrow(false); } }

        // ---------- 받기 ----------
        internal void Hear(Msg kind, int from, int number, Read r, byte[] data)
        {
            switch (kind)
            {
                case Msg.State:
                    string key = r.S(), state = r.S(); if (!byKey.TryGetValue(key, out Thing t) || t.id == null) return; if (Party.Guest && Time.unscaledTime - usedAt < 0.6f && running.Contains(t.type)) return; // 방금 내가 누른 것이 되돌아가지 않게
                    CoopSession.Quietly(() => { if (t.part is OpenPart door) door.Swing(state == "1"); else t.part.Restore(state); }); Keep(t); break;
                case Msg.Lost: string id = r.S(); lost.Add(id); CoopSession.Quietly(() => Save.Take(id)); break;
                case Msg.Loose: HearDrop(r.S()); break;
                case Msg.Taken: HearTaken(r.S(), r.I()); break;
                case Msg.Car: HearCar(r, number); break;
            }
            if (Party.Hosting) s.Relay(data, from, kind != Msg.Car);
        }

        // ---------- 이야기 ----------
        private static bool Adds(string id) => id == "ore.mined" || id.StartsWith("got.") || id.StartsWith("craft.") || id.StartsWith("resonance.") || id.StartsWith("war.") || id == "column.broken" || id == "boss.killed" || id == "herd.ended" || id == Bunk.Rested; // 공명은 몇 번이고 다시 터진다
        private readonly Dictionary<string, int> sent = new Dictionary<string, int>();
        private void Raised(string id, int count)
        {
            sent.TryGetValue(id, out int was); sent[id] = count; if (CoopSession.Quiet || id.StartsWith("crew.") || !Adds(id) && count > 1) return; /* 깨어난 승무원은 저마다 동면 장치를 보고 센다 */ int n = Adds(id) ? Mathf.Max(1, was > 0 ? count - was : 1) : 1; Later(id, n); s.All(new Pack(Msg.Event).S(id).I(n));
        }
        private readonly List<(string id, int n)> late = new List<(string, int)>(); private readonly Dictionary<int, int> lateFrom = new Dictionary<int, int>();
        /// <summary>세상을 받아 여는 중인 사람에게는 지금 보낼 수 없다. 적어 두었다가 들어오면 준다.</summary>
        private void Later(string id, int n) { if (Party.Hosting && s.Pending) late.Add((id, n)); }
        internal void HearEvent(Read r, int from)
        {
            string id = r.S(); int n = Mathf.Clamp(r.I(), 1, 999); if (Party.Hosting && (Adds(id) || !StoryEvents.Has(id))) Later(id, n); if (Party.Hosting) s.All(new Pack(Msg.Event).S(id).I(n), true, from); if (!Adds(id) && StoryEvents.Has(id)) return;
            CoopSession.Quietly(() => { if (id.StartsWith("log.") && id != "log.found" && Journal.I != null) Journal.Add(id.Substring(4)); if (Adds(id) || !StoryEvents.Has(id)) StoryEvents.Raise(id, n); });
        }

        // ---------- 늦게 온 사람 ----------
        /// <summary>세상을 떠 준 때를 적어 둔다. 그 사람이 여는 동안 바뀐 것을 나중에 보낸다.</summary>
        internal void Mark(int number) { if (marked == null) { late.Clear(); lateFrom.Clear(); } lateFrom[number] = late.Count; if (marked != null) return; marked = new Dictionary<string, string>(); foreach (Thing t in things) if (t.id != null) marked[t.key] = Plain(t.part.Capture()); }
        internal void SendAllTo(int number)
        {
            foreach (Thing t in things) { if (t.id == null) continue; string raw = t.part.Capture(); if (marked == null || !marked.TryGetValue(t.key, out string was) || was != Plain(raw)) s.To(number, new Pack(Msg.State).S(t.key).S(raw)); }
            foreach (string id in lost) s.To(number, new Pack(Msg.Lost).S(id)); foreach (string tag in taken) s.To(number, new Pack(Msg.Taken).S(tag).I(0)); foreach (Pickup p in Pickup.Loose) if (p.Tag.Length > 0 && p.Stack != null) s.To(number, new Pack(Msg.Loose).S(JsonUtility.ToJson(p.State())));
            foreach (Car c in cars.Values) if (c.car != null) s.To(number, new Pack(Msg.Car).S(c.key).B(true).V(c.car.transform.position).Small(Vector3.zero).Q(c.car.transform.rotation).I(Mathf.Max(0, c.by))); foreach (Car c in cars.Values) if (c.car != null && !c.car.Driven && c.by < 0) s.To(number, new Pack(Msg.Car).S(c.key).B(false).V(c.car.transform.position).Small(Vector3.zero).Q(c.car.transform.rotation).I(0));
            if (lateFrom.TryGetValue(number, out int first)) { for (int k = first; k < late.Count; k++) s.To(number, new Pack(Msg.Event).S(late[k].id).I(late[k].n)); lateFrom.Remove(number); }
            if (!s.Pending) { marked = null; late.Clear(); }
        }
    }
}
