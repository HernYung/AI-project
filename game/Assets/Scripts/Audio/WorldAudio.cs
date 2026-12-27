using System;
using System.Collections.Generic;
using RPG.Machines;
using RPG.World;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace RPG.Audio
{
    /// <summary>
    /// 기계, 로봇, 손 도구, 차, 배(문·승강기·램프·거주 모듈)의 소리. 장면이 열릴 때 한 번 모으고, 뒤에 생긴 것은 Track으로 알린다.
    /// 0.1초마다 움직임을 읽어 이어지는 소리를 붙들고, 바뀐 순간에 한 번 나는 소리를 낸다. 멀리 있는 것은 Sound가 알아서 뺀다.
    /// </summary>
    public class WorldAudio : MonoBehaviour
    {
        private class Item { public Component of; public int id, was; public string loop, voice; public float mark; public bool on; }

        private static WorldAudio i;
        private readonly List<Item> machines = new List<Item>(64), robots = new List<Item>(8), cars = new List<Item>(4), doors = new List<Item>(16), lifts = new List<Item>(4), hatches = new List<Item>(2), ships = new List<Item>(2), habs = new List<Item>(2);
        private Action<Machine, Machine.State> changed;
        private float next;
        private bool scan;
        private HeldTool tool;
        private int uses;
        private float working;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => i = null;

        private void Awake() { i = this; changed = Changed; SceneManager.sceneLoaded += Loaded; scan = true; }
        private void OnDestroy() => SceneManager.sceneLoaded -= Loaded;
        private void Loaded(Scene s, LoadSceneMode m) => scan = true;

        /// <summary>플레이 중에 새로 놓인 기계나 로봇을 알린다. 두 번 불러도 된다.</summary>
        public static void Track(Component c) { if (i == null || c == null) return; if (c is Machine m) i.Add(m); else if (c is Robot r) i.Add(i.robots, r); else if (c is VehicleController v) i.Add(i.cars, v); }

        private void Scan()
        {
            scan = false; foreach (List<Item> l in new[] { machines, robots, cars, doors, lifts, hatches, ships, habs }) l.RemoveAll(x => x.of == null);
            foreach (Machine m in FindObjectsByType<Machine>(FindObjectsSortMode.None)) Add(m); foreach (Robot r in FindObjectsByType<Robot>(FindObjectsSortMode.None)) Add(robots, r); foreach (VehicleController v in FindObjectsByType<VehicleController>(FindObjectsSortMode.None)) Add(cars, v);
            foreach (ShipDoor d in FindObjectsByType<ShipDoor>(FindObjectsInactive.Include, FindObjectsSortMode.None)) { Item t = Add(doors, d); t.mark = d.Phase; t.was = (int)d.State; }
            foreach (ShipLift l in FindObjectsByType<ShipLift>(FindObjectsInactive.Include, FindObjectsSortMode.None)) Add(lifts, l); foreach (ShipSideHatch h in FindObjectsByType<ShipSideHatch>(FindObjectsSortMode.None)) Add(hatches, h);
            foreach (ShipController s in FindObjectsByType<ShipController>(FindObjectsSortMode.None)) Add(ships, s); foreach (HabModule h in FindObjectsByType<HabModule>(FindObjectsSortMode.None)) Add(habs, h).was = (int)h.State;
        }

        private Item Add(List<Item> list, Component c) { foreach (Item x in list) if (x.of == c) return x; var t = new Item { of = c, id = c.GetInstanceID() }; list.Add(t); return t; }

        private void Add(Machine m)
        {
            foreach (Item x in machines) if (x.of == m) return; Item t = Add(machines, m); t.loop = LoopOf(m.name.ToLowerInvariant()); m.Changed += changed;
        }

        /// <summary>기계 이름에서 도는 소리를 고른다. 모르는 것은 전기 웅웅거림.</summary>
        private static string LoopOf(string n)
        {
            foreach ((string word, string key) in loops) if (n.Contains(word)) return key; return "machine/electric_loop";
        }

        private static readonly (string word, string key)[] loops =
        {
            ("drill", "machine/drill_loop"), ("crusher", "machine/crusher_loop"), ("recycler", "machine/crusher_loop"), ("conveyor", "machine/conveyor_loop"), ("generator_core", "machine/generator_loop"), ("command", "machine/generator_loop"), ("fuel", "machine/pump_loop"), ("refinery", "machine/pump_loop"), ("condenser", "machine/pump_loop"), ("chem", "machine/pump_loop"), ("silo", "machine/pump_loop"),
            ("dish", "machine/dish_loop"), ("comm", "machine/dish_loop"), ("arm", "machine/servo_loop"), ("fabricator", "machine/servo_loop"), ("repair", "machine/servo_loop"), ("bench", "machine/servo_loop"), ("greenhouse", "machine/fan_loop"), ("airlock", "machine/fan_loop"), ("living", "machine/fan_loop"),
        };

        private static void Changed(Machine m, Machine.State s)
        {
            Vector3 at = m.transform.position; switch (s) { case Machine.State.Starting: Sound.Play("machine/power_on", at); break; case Machine.State.Stopping: Sound.Play("machine/power_off", at); break; case Machine.State.Broken: Sound.Play("machine/break", at); break; }
        }

        private void Update()
        {
            if (scan) Scan(); Tool(); if (Time.time < next || !Sound.Ready) return; next = Time.time + 0.1f; Vector3 ear = Sound.Ear;

            for (int k = machines.Count - 1; k >= 0; k--)
            {
                Item t = machines[k]; var m = t.of as Machine; if (m == null) { machines.RemoveAt(k); continue; } if ((m.transform.position - ear).sqrMagnitude > 3600f) continue;
                bool hold = m.motion.Busy(PartMotion.Hold); if (hold != t.on) { t.on = hold; Sound.Play("machine/latch", m.transform.position); } if (hold) Sound.Keep(t.id, "machine/servo_loop", m.transform, 0.8f); // 문이나 접힌 다리가 움직이는 동안
                bool work = m.Now == Machine.State.Working; if (work || m.Now == Machine.State.On || m.runs) Sound.Keep(t.id, t.loop, m.transform, work ? 1f : 0.55f, work ? 1f : 0.9f);
            }

            for (int k = robots.Count - 1; k >= 0; k--)
            {
                Item t = robots[k]; var r = t.of as Robot; if (r == null) { robots.RemoveAt(k); continue; } if (r.flies) { Sound.Keep(t.id, "robot/hover_loop", r.transform, 1f, 1f + 0.04f * r.Speed); continue; }
                t.mark += r.Speed * 0.1f; if (t.mark > Mathf.Max(0.35f, r.length * 0.45f)) { t.mark = 0f; Sound.Play("robot/step", r.transform.position, 1f, Mathf.Lerp(1.15f, 0.7f, Mathf.InverseLerp(0.6f, 3f, r.height)), r.transform); }
            }

            foreach (Item t in cars)
            {
                var v = t.of as VehicleController; if (v == null) continue; if (v.Driven != t.on) { t.on = v.Driven; Sound.Play("vehicle/board", v.transform.position, 1f, 1f, v.transform); } float speed = v.Parked ? 0f : Mathf.Abs(v.Speed), k = Mathf.Clamp01(speed / Mathf.Max(1f, v.topSpeed));
                if (v.Driven || speed > 0.5f) { Sound.Keep(t.id, "vehicle/idle_loop", v.transform, 1f - 0.5f * k, 1f + 0.25f * k); if (k > 0.04f) Sound.Keep(t.id, "vehicle/drive_loop", v.transform, Mathf.Sqrt(k), 0.6f + 0.6f * k); }
                if (v.GroundedWheels > 0 && speed > 0.5f) Sound.Keep(t.id, "vehicle/roll_loop", v.transform, k, 0.8f + 0.3f * k);
            }

            foreach (Item t in doors)
            {
                var d = t.of as ShipDoor; if (d == null) continue; if ((int)d.State != t.was) { t.was = (int)d.State; Sound.Play("ship/door_mode", d.transform.position); }
                int way = d.Phase > t.mark + 0.001f ? 1 : d.Phase < t.mark - 0.001f ? -1 : 0; t.mark = d.Phase; if (way == 0) { t.on = false; t.voice = null; continue; } string key = way > 0 ? "ship/door_open" : "ship/door_close"; if (t.voice != key) { t.voice = key; Sound.Play(key, d.transform.position + Vector3.up); }
            }

            foreach (Item t in lifts) { var l = t.of as ShipLift; if (l != null) Move(t, l.Moving, "ship/lift_loop", l.transform); }
            foreach (Item t in hatches) { var h = t.of as ShipSideHatch; if (h != null) Move(t, h.Moving, "ship/winch_loop", h.plate != null ? h.plate : h.transform); }
            foreach (Item t in ships) { var s = t.of as ShipController; if (s == null) continue; Move(t, s.DoorMoving, "ship/ramp_loop", s.ramp); if (s.rig != null && s.rig.Testing) Sound.Keep(t.id, "machine/servo_loop", s.rig.transform, 1f, 0.7f); }
            foreach (Item t in habs) { var h = t.of as HabModule; if (h != null) Hab(t, h); }
        }

        /// <summary>움직이는 동안 이어지고, 움직이기 시작할 때와 멈출 때 쿵 한다.</summary>
        private static void Move(Item t, bool moving, string loop, Transform at) { if (moving != t.on) { t.on = moving; Sound.Play("ship/clunk", at.position, moving ? 0.6f : 1f); } if (moving) Sound.Keep(t.id, loop, at); }

        private static void Hab(Item t, HabModule h)
        {
            bool jets = h.jets.Length > 0 && h.jets[0] != null && h.jets[0].activeSelf; if (h.State == HabModule.Stage.Flying && t.was == (int)HabModule.Stage.Docked) { Sound.Play("ship/clunk", h.transform.position); Sound.Play("ship/thruster_start", h.transform.position); }
            if (jets) Sound.Keep(t.id, "ship/thruster_loop", h.transform); if (t.on && !jets) Sound.Play("ship/hab_land", h.transform.position); t.on = jets; t.was = (int)h.State; if (h.State == HabModule.Stage.Docked || jets) return;
            if (h.State == HabModule.Stage.Flying && h.AnchorPhase > 0f) Sound.Keep(t.id, "ship/anchor_loop", h.transform); else if (h.State == HabModule.Stage.Landed && h.Moving) Sound.Keep(t.id, "ship/ramp_loop", h.door != null ? h.door : h.transform, 0.8f, 1.15f);
        }

        // ---------- 손 도구 ----------
        private void Tool()
        {
            HeldTool h = HeldTool.InHand; if (h != tool) { if (Sound.Ready) Sound.Play(h != null ? "tool/take" : "tool/drop", h != null ? h.transform.position : Sound.Ear + Vector3.down); tool = h; uses = h != null ? h.Uses : 0; working = 0f; } if (h == null) return;
            if (h.Uses != uses) { uses = h.Uses; working = Time.time + 0.25f; if (h.kind == HeldTool.Kind.Melee) Sound.Play("tool/swing", h.transform.position); }
            if (Time.time > working) return; string key = h.kind switch { HeldTool.Kind.Miner => "tool/miner_loop", HeldTool.Kind.Welder => "tool/welder_loop", HeldTool.Kind.Extinguisher => "tool/foam_loop", HeldTool.Kind.Hacker => "machine/electric_loop", HeldTool.Kind.Extractor => "machine/pump_loop", _ => null }; if (key != null) Sound.Keep(2, key, h.tip != null ? h.tip : h.transform);
        }
    }
}
