using System;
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

        /// <summary>움직이는 부품 하나의 제자리.</summary>
        private struct Part
        {
            public Transform t; private Vector3 pos; private Quaternion rot; private Matrix4x4 toParent; private Vector3 axisX, axisZ;
            public Part(Transform t, Transform root)
            {
                this.t = t; pos = Vector3.zero; rot = Quaternion.identity; toParent = Matrix4x4.identity; axisX = Vector3.right; axisZ = Vector3.forward; if (t == null) return;
                pos = t.localPosition; rot = t.localRotation; toParent = t.parent.worldToLocalMatrix * root.localToWorldMatrix;
                axisX = t.parent.InverseTransformDirection(root.right); axisZ = t.parent.InverseTransformDirection(root.forward);
            }
            public void Move(Vector3 offset) { if (t != null) t.localPosition = pos + toParent.MultiplyVector(offset); }
            public void Pitch(float degrees) { if (t != null) t.localRotation = Quaternion.AngleAxis(degrees, axisX) * rot; }
            public void Roll(float degrees) { if (t != null) t.localRotation = Quaternion.AngleAxis(degrees, axisZ) * rot; }
        }

        private Part triggerPart, magPart, boltPart, pumpPart, cylinderPart;
        private MaterialPropertyBlock block;
        private Color coilColor;
        private bool ready, coilLit, empty;
        private float boltAt = 10f, pumpAt = 10f, boltSeconds = 0.1f, pulse, triggerPull, roll, rollTo;
        private static readonly int EmissionId = Shader.PropertyToID("_EmissionColor");

        /// <summary>탄창의 지금 자리(뿌리 기준).</summary>
        public Vector3 MagazineOffset { get; private set; }

        private void Awake() => Prepare();

        /// <summary>제자리를 기억한다. 편집기에서 사진을 찍을 때는 직접 부른다.</summary>
        public void Prepare()
        {
            if (ready) return; ready = true; Transform root = transform;
            triggerPart = new Part(trigger, root); magPart = new Part(magazine, root); boltPart = new Part(bolt, root); pumpPart = new Part(pump, root); cylinderPart = new Part(cylinder, root);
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
        /// <summary>장전 끝에 노리쇠를 한 번 당긴다.</summary>
        public void Rack() { boltAt = 0f; boltSeconds = 0.28f; }

        /// <summary>프레임마다 한 번. charge는 충전 정도(코일이 서서히 밝아진다).</summary>
        public void Tick(float dt, bool pulling, float charge)
        {
            triggerPull = Mathf.MoveTowards(triggerPull, pulling ? 1f : 0f, dt * 14f); triggerPart.Pitch(triggerPull * 16f);
            if (boltAt < boltSeconds) { boltAt += dt; float t = Mathf.Clamp01(boltAt / boltSeconds); boltPart.Move(Vector3.back * (boltTravel * (t < 0.3f ? t / 0.3f : 1f - (t - 0.3f) / 0.7f))); }
            if (pumpAt < 0.6f) { pumpAt += dt; float t = Mathf.Clamp01((pumpAt - 0.15f) / 0.42f); pumpPart.Move(Vector3.back * (pumpTravel * Mathf.Sin(t * Mathf.PI))); }
            if (roll != rollTo) { roll = Mathf.MoveTowards(roll, rollTo, dt * 420f); if (roll == rollTo) roll = rollTo %= 360f; cylinderPart.Roll(roll); }
            pulse = Mathf.MoveTowards(pulse, 0f, dt * 9f); float glow = Mathf.Max(pulse, charge);
            if (glow <= 0f && !coilLit) return; coilLit = glow > 0f; block.SetColor(EmissionId, coilColor * (1f + 4f * glow));
            for (int i = 0; i < coils.Length; i++) coils[i].SetPropertyBlock(coilLit ? block : null, coilSlots[i]);
        }

        /// <summary>장전 0~1: 탄창이 빠져 떨어지고(0.1~0.4), 새 탄창이 들어온다(0.55~0.8).</summary>
        public void SetReload(float t)
        {
            if (magazine == null) return; float outward = t < 0.4f ? Mathf.SmoothStep(0, 1, (t - 0.1f) / 0.2f) : 1f - Mathf.SmoothStep(0, 1, (t - 0.55f) / 0.25f), drop = t < 0.4f ? Mathf.Clamp01((t - 0.28f) / 0.12f) : 0f;
            MagazineOffset = magOut * outward + Vector3.down * (0.25f * drop * drop); magPart.Move(MagazineOffset); ShowMagazine(magazineIsRound && empty ? t >= 0.55f : t <= 0.4f || t >= 0.55f);
        }

        private void ShowMagazine(bool on) { if (magazine != null && magazine.gameObject.activeSelf != on) magazine.gameObject.SetActive(on); }
    }
}
