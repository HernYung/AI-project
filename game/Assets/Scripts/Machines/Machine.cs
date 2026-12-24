using System;
using RPG.Core;
using RPG.Interaction;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>
    /// 놓아 두고 쓰는 물건. 가진 동작을 보고 스스로 쓰임을 정한다: Open이 있으면 열고 닫기(문, 상자, 침대), Start의 끝 자세가 쉬는 자세와 다르면 보내고 되돌리기(승강기, 두 겹 문), Work·Start가 있으면 켜기 → 일하기 → 끄기, Deploy만 있으면 펴고 접기, Use만 있으면 한 번 쓰기.
    /// 바라보고 E로 쓴다. 닫히다 사람이 끼면 PartMotion이 멈추고, 잠시 뒤 여기서 다시 연다. 부서지면(Break) 연기를 내고, 용접기로 고친다.
    /// </summary>
    [RequireComponent(typeof(PartMotion))]
    public class Machine : MonoBehaviour, IInteractable, IDamageable, ISaved
    {
        public enum State { Off, Starting, On, Working, Stopping, Broken }

        public string title = "기계";
        public PartMotion motion;
        [Tooltip("0이면 부서지지 않는다")] public float maxHealth;
        public bool startsOn, startsOpen, startsFolded;
        [Tooltip("늘 돌아가는 건물: E는 문만 여닫는다")] public bool runs;
        [Tooltip("꺼지면 어두워지는 발광 재질 자리")] public Renderer[] glows = Array.Empty<Renderer>();
        public int[] glowSlots = Array.Empty<int>();

        public State Now { get; private set; }
        public bool Opened { get; private set; }
        public bool Folded { get; private set; }
        public float Health { get; private set; }
        /// <summary>상태가 바뀔 때.</summary>
        public event Action<Machine, State> Changed;

        private const float SqueezeSeconds = 0.4f;
        private static readonly int EmissionId = Shader.PropertyToID("_EmissionColor"), BaseId = Shader.PropertyToID("_BaseColor");
        private static MaterialPropertyBlock dark;
        private bool opens, folds, works, powered, uses, ready;
        private float squeezed, nextSmoke;
        private string openClip = "Open";
        private string say, sayMoving, sayOpen, sayClose, sayOn, sayWork, sayOff, sayFold, sayUnfold, sayUse, sayBroken;

        private void Awake() => Prepare();

        private void Prepare()
        {
            if (ready) return; ready = true; motion.Prepare(); if (Stays("Start") && (runs || !motion.Has("Idle") || !motion.Has("Work")) && (motion.Has("Stop") || !motion.Has("Open") && !motion.Has("Idle"))) openClip = "Start"; // 승강기, 두 겹 문. 쉬기와 일하기가 다 있으면 켜고 끄는 탈것이다(부양 바이크)
            opens = motion.Has(openClip); folds = motion.Has("Deploy"); works = motion.Has("Work"); uses = motion.Has("Use"); powered = !runs && openClip == "Open" && (works || motion.Has("Start") || motion.Has("Idle") && !opens && !folds);
            sayMoving = title + ": 움직이는 중"; bool lift = openClip == "Start"; sayOpen = title + (lift ? ": 보내기" : ": 열기"); sayClose = title + (lift ? ": 되돌리기" : ": 닫기"); sayOn = title + ": 켜기"; sayWork = title + ": 작동시키기"; sayOff = title + ": 끄기"; sayFold = title + ": 접기"; sayUnfold = title + ": 펼치기"; sayUse = title + ": 쓰기"; sayBroken = title + ": 부서짐"; say = title; Health = maxHealth;
        }

        /// <summary>끝 자세가 쉬는 자세와 다른가.</summary>
        private bool Stays(string clip)
        {
            int c = motion.data.Find(clip); if (c < 0) return false; foreach (MotionTrack t in motion.data.clips[c].tracks) if (t.pos.Length > 0 && t.pos[t.pos.Length - 1].magnitude > 0.05f) return true; return false;
        }

        private void Start()
        {
            RPG.Audio.WorldAudio.Track(this); RPG.World.Gadgets.Dress(this);
            if (startsOpen && opens) { Opened = true; motion.Snap(openClip, PartMotion.Hold, 1f); }
            if (startsFolded && folds) { Folded = true; motion.Snap("Deploy", PartMotion.Hold, 0f); }
            if (powered && !startsOn) motion.Snap("Stop", PartMotion.Action, 1f); // 꺼진 모습
            if (runs && works) motion.Play("Work", PartMotion.Base); else if (!powered) motion.Play("Idle", PartMotion.Base); // 켤 것이 없는 물건은 작은 움직임을 늘 한다
            else if (startsOn && !Folded) { Now = State.On; motion.Play("Idle", PartMotion.Base); }
            Glow(!powered || Now == State.On);
        }

        // ---------- 쓰기 ----------
        /// <summary>일할 수 있는 상태인가(포탑이 묻는다). 켜는 것이 아니면 펴져 있으면 된다.</summary>
        public bool Active => Now == State.On || Now == State.Working || !powered && Now == State.Off && !Folded && !motion.Busy(PartMotion.Hold);
        public bool Folds => folds;
        public bool Moving => Now == State.Starting || Now == State.Stopping || motion.Busy(PartMotion.Hold) || motion.Busy(PartMotion.Action);
        public bool CanInteract => Now != State.Broken && !Moving && (opens || folds && !runs || powered || uses && !runs);
        public string Prompt
        {
            get
            {
                if (Now == State.Broken) return sayBroken; if (Moving) return sayMoving; if (Folded) return sayUnfold;
                if (opens && !powered) return Opened ? sayClose : sayOpen;
                if (powered) return Now == State.Off ? opens && !Opened && works ? sayOpen : sayOn : Now == State.On && works ? sayWork : sayOff;
                return folds ? sayFold : uses ? sayUse : say;
            }
        }

        public void Interact(Interactor interactor) => Use();

        /// <summary>다음 일을 한다. 여는 뚜껑과 일하기가 다 있으면 열기 → 닫고 켜기 → 일하기 → 끄기.</summary>
        public void Use()
        {
            if (!CanInteract) return;
            if (Folded) { Fold(false); return; }
            if (opens && !powered) { Open(!Opened); return; }
            if (powered)
            {
                if (Now == State.Off && opens && works && !Opened) Open(true); else if (Now == State.Off) { if (Opened) Open(false); Power(true); }
                else if (Now == State.On && works) Work(true); else Power(false); return;
            }
            if (folds) Fold(true); else motion.Play("Use", PartMotion.Action);
        }

        public void Open(bool on)
        {
            if (!opens || Opened == on || Now == State.Broken) return; Opened = on; squeezed = 0f; motion.Play(openClip, PartMotion.Hold, on ? 1f : -1f, on);
        }

        public void Fold(bool on)
        {
            if (!folds || Folded == on || Now == State.Broken) return; if (on) Power(false); Folded = on; motion.Play("Deploy", PartMotion.Hold, on ? -1f : 1f, on);
        }

        public void Power(bool on)
        {
            if (!powered || Now == State.Broken || on == (Now == State.On || Now == State.Working || Now == State.Starting)) return;
            if (on) { Glow(true); if (motion.Play("Start", PartMotion.Action)) Go(State.Starting); else { motion.Stop(PartMotion.Action); Run(); } }
            else { motion.Stop(PartMotion.Base, 0.6f); if (motion.Play("Stop", PartMotion.Action, 1f, true)) Go(State.Stopping); else Rest(); }
        }

        public void Work(bool on)
        {
            if (!works || Now != (on ? State.On : State.Working)) return; Go(on ? State.Working : State.On); if (on) motion.Play("Work", PartMotion.Base, 1f, false, 0.5f); else if (!motion.Play("Idle", PartMotion.Base, 1f, false, 0.5f)) motion.Stop(PartMotion.Base, 0.5f);
        }

        private void Run() { Go(State.On); motion.Play("Idle", PartMotion.Base, 1f, false, 0.4f); }
        private void Rest() { Go(State.Off); Glow(false); }
        private void Go(State next) { Now = next; Changed?.Invoke(this, next); }

        private void Update()
        {
            if (Now == State.Starting && !motion.Playing(PartMotion.Action, "Start")) Run();
            else if (Now == State.Stopping && !motion.Busy(PartMotion.Action)) Rest();
            else if (Now == State.Broken && Time.time >= nextSmoke) { nextSmoke = Time.time + 0.25f; if (WeaponFx.I != null) WeaponFx.I.Puff(Spot, Vector3.up * 0.9f, 0.5f, 1.8f, WeaponFx.Soot); }
            if (!opens) return; squeezed = motion.Blocked && motion.Busy(PartMotion.Hold) ? squeezed + Time.deltaTime : 0f; // 사람이 끼었다: 온 길로 되돌린다
            if (squeezed > SqueezeSeconds) { squeezed = 0f; Opened = !Opened; motion.Play(openClip, PartMotion.Hold, Opened ? 1f : -1f, Opened); }
        }

        private Vector3 Spot => motion.points.Length > 0 ? motion.points[0].position : transform.position + transform.up * 0.5f;

        // ---------- 저장 ----------
        [Serializable] private struct Saved { public State now; public bool opened, folded; public float health; }
        /// <summary>켜지거나 꺼지는 도중이면 끝난 상태로 적는다.</summary>
        public string Capture() => JsonUtility.ToJson(new Saved { now = Now == State.Starting ? State.On : Now == State.Stopping ? State.Off : Now, opened = Opened, folded = Folded, health = Health });
        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); Prepare(); Health = Mathf.Min(s.health, maxHealth); Now = s.now; Opened = opens && s.opened; Folded = folds && s.folded; squeezed = 0f; for (int i = PartMotion.Base; i <= PartMotion.Last; i++) motion.Stop(i, 0f);
            if (Opened) motion.Snap(openClip, PartMotion.Hold, 1f); else if (Folded) motion.Snap("Deploy", PartMotion.Hold, 0f); if (Now == State.Broken) { motion.Snap("Break", PartMotion.Last, 1f); Glow(false); return; }
            if (powered && Now == State.Off) { motion.Snap("Stop", PartMotion.Action, 1f); Glow(false); return; } motion.Play(Now == State.Working || runs && works ? "Work" : "Idle", PartMotion.Base); Glow(true);
        }

        // ---------- 부서지기 ----------
        public void TakeDamage(in DamageInfo hit)
        {
            if (maxHealth <= 0f || Now == State.Broken || hit.amount <= 0f || hit.source == gameObject || hit.type == DamageType.Poison) return; Health -= hit.amount; if (Health > 0f) return;
            Health = 0f; Go(State.Broken); motion.Stop(PartMotion.Base, 0.5f); motion.Stop(PartMotion.Action, 0.2f); motion.Play("Break", PartMotion.Last, 1f, true); Glow(false); PartMotion.Show(FxCue.Spark, Spot, transform.up); PartMotion.Show(FxCue.Flash, Spot, transform.up);
        }

        /// <summary>고친다. 다 차면 다시 쓸 수 있다.</summary>
        public void Repair(float amount)
        {
            if (maxHealth <= 0f) return; Health = Mathf.Min(maxHealth, Health + amount); if (Now != State.Broken || Health < maxHealth) return;
            motion.Play("Break", PartMotion.Last, -1f); Rest(); if (!powered) Glow(true); if (!powered) motion.Play("Idle", PartMotion.Base); else if (startsOn) Power(true);
        }

        private void Glow(bool on)
        {
            if (dark == null) { dark = new MaterialPropertyBlock(); dark.SetColor(EmissionId, Color.black); dark.SetColor(BaseId, new Color(0.05f, 0.07f, 0.08f)); }
            for (int i = 0; i < glows.Length; i++) glows[i].SetPropertyBlock(on ? null : dark, glowSlots[i]);
        }
    }
}
