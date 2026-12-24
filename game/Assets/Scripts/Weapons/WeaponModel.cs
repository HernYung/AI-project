using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 무기 모형의 움직이는 부품과 기준점. WeaponAssembler가 채운다. 뿌리는 앞 +Z, 위 +Y, 원점 = 손잡이 윗면 가운데.
    /// 부품의 부모 축이 어떻든 상관없게, 움직임은 모두 뿌리 기준으로 정하고 부모 기준으로 바꿔 넣는다.
    /// </summary>
    public class WeaponModel : MonoBehaviour
    {
        [Header("부품(없으면 비움)")]
        public Transform trigger;
        public Transform magazine, bolt, pump, cylinder;
        [Tooltip("조준경 안쪽(통 벽과 렌즈). 눈을 대는 동안 숨겨 앞이 보이게 한다.")] public Transform sightBore;
        [Tooltip("조준경 구멍으로 비치는 총 앞부분. 제 조준경으로 눈을 댈 때만 숨긴다.")] public Transform sightFront;
        public Renderer[] pips;
        public Material pipOn, pipOff;
        public SegmentDisplay display;
        [Tooltip("EmitCoil 재질이 있는 렌더러. 쏠 때 밝아진다.")]
        public Renderer[] coils;
        public int[] coilSlots;

        [Header("기준점(뿌리의 자식)")]
        public Transform muzzle;
        public Transform breech, sight, eject, handL;
        [Tooltip("화염 방사기 점화 불꽃, 로켓 뒤 분사구")] public Transform pilot, exhaust;

        [Header("움직이는 거리(뿌리 기준, m)")]
        [Tooltip("탄창이 빠지는 방향과 길이")]
        public Vector3 magOut;
        [Tooltip("탄창 한가운데. 장전할 때 왼손이 간다.")]
        public Vector3 magCenter;
        [Tooltip("탄창이 곧 탄이다(로켓). 쏘면 사라지고 장전하면 새로 들어온다.")] public bool magazineIsRound;
        public float boltTravel = 0.04f, pumpTravel = 0.08f;
        public int chambers = 6;
        [Tooltip("회전 약실이 옆으로 열리는 방향과 거리")] public Vector3 cylinderOut = new Vector3(-0.135f, -0.012f, 0f);

        /// <summary>
        /// 움직이는 부품 하나. 쏠 때의 움직임(shot, spin)과 손동작이 정한 움직임(move, turn)을 더해 놓는다. 모두 뿌리 축이고, 회전은 center 둘레로 돈다.
        /// </summary>
        public sealed class Part
        {
            public readonly Transform t;
            /// <summary>도는 가운데(뿌리 기준).</summary>
            public Vector3 center;
            /// <summary>빠지거나 열리는 방향과 거리.</summary>
            public Vector3 outward;
            public Vector3 shot, move; public float spin; public Quaternion turn = Quaternion.identity;
            private readonly Vector3 pos; private readonly Quaternion rot, turnIn; private readonly Matrix4x4 toParent;

            public Part(Transform t, Transform root)
            {
                this.t = t; pos = center = root.InverseTransformPoint(t.position); rot = Quaternion.Inverse(root.rotation) * t.rotation; toParent = t.parent.worldToLocalMatrix * root.localToWorldMatrix; turnIn = Quaternion.Inverse(t.parent.rotation) * root.rotation;
            }
            public Quaternion Turn => turn * Quaternion.AngleAxis(spin, Vector3.forward);
            /// <summary>제자리에 있을 때의 점이 지금 있는 곳(뿌리 기준).</summary>
            public Vector3 Point(Vector3 rest) => center + move + shot + Turn * (rest - center);
            public void Apply() { t.localPosition = toParent.MultiplyPoint3x4(Point(pos)); t.localRotation = turnIn * Turn * rot; }
        }

        private Part triggerPart, magPart, boltPart, pumpPart, cylinderPart;
        private readonly Dictionary<string, Part> parts = new Dictionary<string, Part>();
        private MaterialPropertyBlock block;
        private Color coilColor;
        private bool ready, coilLit, empty;
        private float boltAt = 10f, pumpAt = 10f, boltSeconds = 0.1f, pulse, triggerPull, roll, rollTo;
        private static readonly int EmissionId = Shader.PropertyToID("_EmissionColor");

        /// <summary>탄창의 지금 자리(뿌리 기준).</summary>
        public Vector3 MagazineOffset => magPart != null ? magPart.move : Vector3.zero;
        /// <summary>쏠 때 방아쇠가 당겨진 정도 0~1(검지가 따라간다).</summary>
        public float TriggerPull => triggerPull;

        private void Awake() => Prepare();

        /// <summary>제자리를 기억한다. 편집기에서 사진을 찍을 때는 직접 부른다.</summary>
        public void Prepare()
        {
            if (ready) return; ready = true; Transform root = transform;
            Part Add(string n, Transform t) { if (t == null) return null; var p = new Part(t, root); parts[n] = p; return p; }
            triggerPart = Add("Trigger", trigger); magPart = Add("Magazine", magazine); boltPart = Add("Bolt", bolt); pumpPart = Add("Pump", pump); cylinderPart = Add("Cylinder", cylinder);
            if (magPart != null) { magPart.center = magCenter; magPart.outward = magOut; } if (boltPart != null) boltPart.outward = Vector3.back * boltTravel; if (pumpPart != null) pumpPart.outward = Vector3.back * pumpTravel; if (cylinderPart != null) cylinderPart.outward = cylinderOut;
            block = new MaterialPropertyBlock(); if (coils.Length > 0) coilColor = coils[0].sharedMaterials[coilSlots[0]].GetColor(EmissionId);
        }

        public void SetAmmo(int rounds, int magazineSize)
        {
            int lit = rounds <= 0 ? 0 : Mathf.Clamp(Mathf.CeilToInt(pips.Length * rounds / (float)magazineSize), 1, pips.Length);
            for (int i = 0; i < pips.Length; i++) { Material m = i < lit ? pipOn : pipOff; if (pips[i].sharedMaterial != m) pips[i].sharedMaterial = m; }
            empty = rounds <= 0; if (magazineIsRound) ShowMagazine(!empty);
            if (display != null) display.Show(rounds, magazineSize > 99 ? 3 : 2);
        }

        public void Shot(float interval) { boltAt = 0f; pumpAt = 0f; boltSeconds = Mathf.Clamp(interval * 0.7f, 0.05f, 0.14f); pulse = 1f; rollTo += 360f / Mathf.Max(1, chambers); }
        /// <summary>약실을 한 칸 돌린다(탄을 넣을 때).</summary>
        public void Index() => rollTo += 360f / Mathf.Max(1, chambers);

        /// <summary>이름으로 부품을 찾는다. 없으면 null.</summary>
        public Part Find(string part) => part != null && parts.TryGetValue(part, out Part p) ? p : null;

        /// <summary>손동작이 옮긴 부품을 모두 제자리로.</summary>
        public void RestParts()
        {
            foreach (Part p in parts.Values) if (p.move != Vector3.zero || p.turn != Quaternion.identity) { p.move = Vector3.zero; p.turn = Quaternion.identity; p.Apply(); }
            ShowMagazine(!(magazineIsRound && empty));
        }

        /// <summary>프레임마다 한 번. charge는 충전 정도(코일이 서서히 밝아진다).</summary>
        public void Tick(float dt, bool pulling, float charge)
        {
            triggerPull = Mathf.MoveTowards(triggerPull, pulling ? 1f : 0f, dt * 14f); if (triggerPart != null) { triggerPart.turn = Quaternion.AngleAxis(triggerPull * 16f, Vector3.right); triggerPart.Apply(); }
            if (boltPart != null && boltAt < boltSeconds) { boltAt += dt; float t = Mathf.Clamp01(boltAt / boltSeconds); boltPart.shot = Vector3.back * (boltTravel * (t < 0.3f ? t / 0.3f : 1f - (t - 0.3f) / 0.7f)); boltPart.Apply(); }
            if (pumpPart != null && pumpAt < 0.6f) { pumpAt += dt; float t = Mathf.Clamp01((pumpAt - 0.15f) / 0.42f); pumpPart.shot = Vector3.back * (pumpTravel * Mathf.Sin(t * Mathf.PI)); pumpPart.Apply(); }
            if (cylinderPart != null && roll != rollTo) { roll = Mathf.MoveTowards(roll, rollTo, dt * 420f); if (roll == rollTo) roll = rollTo %= 360f; cylinderPart.spin = roll; cylinderPart.Apply(); }
            pulse = Mathf.MoveTowards(pulse, 0f, dt * 9f); float glow = Mathf.Max(pulse, charge);
            if (glow <= 0f && !coilLit) return; coilLit = glow > 0f; block.SetColor(EmissionId, coilColor * (1f + 4f * glow));
            for (int i = 0; i < coils.Length; i++) coils[i].SetPropertyBlock(coilLit ? block : null, coilSlots[i]);
        }

        public void LookThrough(bool on)
        {
            if (sightBore != null && sightBore.gameObject.activeSelf == on) sightBore.gameObject.SetActive(!on); if (sightFront == null || sightBore == null) return;
            bool hide = on && sightBore.parent.gameObject.activeInHierarchy; if (sightFront.gameObject.activeSelf == hide) sightFront.gameObject.SetActive(!hide);
        }
        public void ShowMagazine(bool on) { if (magazine != null && magazine.gameObject.activeSelf != on) magazine.gameObject.SetActive(on); }
    }
}
