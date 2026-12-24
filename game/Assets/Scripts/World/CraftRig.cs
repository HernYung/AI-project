using System;
using RPG.Audio;
using RPG.Core;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 새 차량의 움직이는 부품. VehicleController의 속도와 바퀴 자리를 읽어 동작을 틀고, 접고 펴기·굴착·짐 붓기·문·실내등을 맡는다.
    /// 층: Base = Idle/Drive, Hold = Deploy(접힘 또는 착륙 다리), Action = 문·작업·켜고 끄기.
    /// </summary>
    [DefaultExecutionOrder(60)] // PartMotion이 부품을 놓은 뒤에 흔들림을 얹는다
    public class CraftRig : MonoBehaviour, ISaved
    {
        /// <summary>R 키가 하는 일: 없음, 기지 펼치기, 굴착, 짐 붓기.</summary>
        public enum Tool { None, Base, Dig, Dump }

        public PartMotion motion;
        public VehicleController car;
        public Tool tool;
        [Tooltip("Drive 동작이 제 빠르기로 돌 때의 속도(m/s)")] public float driveSpeed = 1f;
        [Tooltip("car.wheels와 같은 순서. 땅의 높낮이를 따라 오르내린다")] public Transform[] wheels = Array.Empty<Transform>();
        [Tooltip("앞바퀴를 꺾는 부품")] public string[] steers = Array.Empty<string>();
        [Tooltip("조종간")] public string yoke = "";
        [Tooltip("사람이 드나드는 문이 있다(Open)")] public bool door;
        public Light[] cabin = Array.Empty<Light>();
        [Tooltip("굴착기 날이 닿는 자리")] public Transform bite;
        [Tooltip("굴착기가 초마다 캐는 양. 손에 드는 채광기는 20(임시 값)")] public float dig = 60f;

        public bool Unfolded { get; private set; }
        public bool DoorOpen { get; private set; }
        public bool Working { get; private set; }
        /// <summary>펴 놓았거나 일하는 중이라 달리면 안 된다.</summary>
        public bool Holds => tool == Tool.Base && (Unfolded || motion.Busy(PartMotion.Hold)) || Working || tool == Tool.Dig && motion.Busy(PartMotion.Hold);
        public bool LightsOn { get; private set; }

        private struct Shake { public Vector3 wrote, rest; }
        private Shake[] shakes; private int[] steerParts; private int yokePart = -1; private Rigidbody body; private float still, until, nextBite; private bool folds, wasDriven; private readonly Collider[] near = new Collider[24];

        private void Awake()
        {
            motion.Prepare(); body = GetComponent<Rigidbody>(); shakes = new Shake[wheels.Length]; steerParts = Array.ConvertAll(steers, s => motion.data.Part(s)); if (yoke.Length > 0) yokePart = motion.data.Part(yoke); folds = (tool == Tool.Base || tool == Tool.Dig) && motion.Has("Deploy");
            foreach (Light l in cabin) if (l != null) l.enabled = false;
        }
        private void Start()
        {
            if (folds) motion.Snap("Deploy", PartMotion.Hold, Unfolded ? 1f : 0f); if (DoorOpen) motion.Snap("Open", PartMotion.Action, 1f);
        }

        [Serializable] private struct Saved { public bool unfolded, door; }
        public string Capture() => JsonUtility.ToJson(new Saved { unfolded = Unfolded && tool == Tool.Base, door = DoorOpen });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); Unfolded = s.unfolded; DoorOpen = s.door; }

        // ---------- 작업 ----------
        public string ToolName => tool == Tool.Base ? "기지 펴고 접기" : tool == Tool.Dig ? "굴착" : tool == Tool.Dump ? "짐칸 기울이기" : "";

        /// <summary>작업 키(R). 멈춰 선 뒤에만 된다.</summary>
        public void Toggle()
        {
            if (tool == Tool.None) return; if (!Working && car.Speed * car.Speed > 0.25f) { Hud.Notice("멈춘 뒤에 할 수 있다", true, 2f); return; }
            if (tool == Tool.Base) { if (motion.Busy(PartMotion.Hold)) return; Unfolded = !Unfolded; motion.Play("Deploy", PartMotion.Hold, Unfolded ? 1f : -1f, true); Hud.Notice(Unfolded ? "이동 기지를 편다" : "이동 기지를 접는다"); return; }
            if (Working) { if (tool == Tool.Dig) StopWork(); return; } if (DoorOpen) ToggleDoor();
            Working = true; if (tool == Tool.Dump) until = Time.time + motion.Length("Work"); else { Unfolded = true; motion.Play("Deploy", PartMotion.Hold, 1f, true); }
            if (tool == Tool.Dump) motion.Play("Work", PartMotion.Action, 1f, false, 0.3f, true);
        }
        private void StopWork() { Working = false; motion.Stop(PartMotion.Action, 0.5f); if (tool == Tool.Dig) { Unfolded = false; motion.Play("Deploy", PartMotion.Hold, -1f, true); } }

        private void Work()
        {
            if (!Working) return; if (tool == Tool.Dump) { if (Time.time >= until) StopWork(); return; } if (!car.Driven) { StopWork(); return; }
            if (motion.Busy(PartMotion.Hold)) return; if (!motion.Playing(PartMotion.Action, "Work")) motion.Play("Work", PartMotion.Action, 1f, false, 0.4f); if (Time.time < nextBite || bite == null) return; nextBite = Time.time + 0.5f;
            int n = Physics.OverlapSphereNonAlloc(bite.position, 1.9f, near, ~0, QueryTriggerInteraction.Ignore); OreVein hit = null; for (int i = 0; i < n && hit == null; i++) hit = near[i].GetComponentInParent<OreVein>(); if (hit != null) hit.Hit(dig * 0.5f, bite.position);
        }

        // ---------- 문 ----------
        public void ToggleDoor()
        {
            if (!door || !DoorOpen && (car.Driven || Working)) return; DoorOpen = !DoorOpen; motion.Play("Open", PartMotion.Action, DoorOpen ? 1f : -1f, DoorOpen); Sound.Play("machine/latch", transform.position + Vector3.up);
        }

        private void Update()
        {
            if (car.Driven && !wasDriven && DoorOpen) ToggleDoor(); wasDriven = car.Driven; Work();
            bool lit = car.Driven || DoorOpen || Unfolded && tool == Tool.Base; if (lit != LightsOn) { LightsOn = lit; foreach (Light l in cabin) if (l != null) l.enabled = lit; }
            if (car.flight != null) return; float v = body.isKinematic ? 0f : car.Speed; still = Mathf.Abs(v) < 0.08f && Mathf.Abs(body.angularVelocity.y) < 0.05f ? still + Time.deltaTime : 0f;
            if (still <= 0f) { float turn = Mathf.Abs(body.angularVelocity.y) * car.halfWidth; if (Mathf.Abs(v) < turn) v = turn; if (motion.Playing(PartMotion.Base, "Drive")) motion.SetSpeed(PartMotion.Base, v / driveSpeed); else motion.Play("Drive", PartMotion.Base, v / driveSpeed, false, 0.3f); }
            else if (still > 0.6f) { if (car.Driven) { if (!motion.Playing(PartMotion.Base, "Idle")) motion.Play("Idle", PartMotion.Base); } else if (motion.Playing(PartMotion.Base)) motion.Stop(PartMotion.Base); } else if (motion.Playing(PartMotion.Base, "Drive")) motion.SetSpeed(PartMotion.Base, 0f);
            for (int i = 0; i < steerParts.Length; i++) if (steerParts[i] >= 0) { float a = car.wheels[Mathf.Min(i, car.wheels.Length - 1)].steer; motion.Drive(steerParts[i], new Vector3(0f, 0f, -Mathf.Clamp(a, -32f, 32f))); } // Blender는 왼쪽이 양수다
            Yoke();
        }
        internal void Yoke() { if (yokePart >= 0) motion.Drive(yokePart, new Vector3(car.Wish.x * 14f, car.Wish.y * 8f, 0f)); }

        private void LateUpdate()
        {
            for (int i = 0; i < wheels.Length && i < car.wheels.Length; i++)
            {
                Transform t = wheels[i]; if (t == null) continue; if (t.localPosition != shakes[i].wrote) shakes[i].rest = t.localPosition; // PartMotion이 새로 놓았다
                t.localPosition = shakes[i].wrote = shakes[i].rest + t.parent.InverseTransformVector(transform.up * car.wheels[i].lift);
            }
        }
    }
}
