using System;
using RPG.Core;
using RPG.Interaction;
using RPG.Machines;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>사이오닉이 녹아 있는 샘(IDEA-0061). 추출기로 빨면 수면이 낮아지고 빛이 줄며, 아주 천천히 다시 고인다.</summary>
    public class PsiPool : MonoBehaviour, IInteractable, ISaved
    {
        [Tooltip("가득 찼을 때 빨아들일 수 있는 양")] public float full = 40f;
        [Tooltip("1분에 다시 고이는 양")] public float refill = 1f;
        [Tooltip("낮아지는 수면")] public Transform surface;
        public Renderer water;
        public Light lamp;
        [Tooltip("다 빨았을 때 수면이 낮아지는 깊이(m)")] public float depth = 0.35f;

        public float Left { get; private set; }
        public bool CanInteract => false;
        public string Prompt => HeldTool.InHand != null && HeldTool.InHand.kind == HeldTool.Kind.Extractor ? "사이오닉 샘: 방아쇠를 누르고 있으면 빨아들인다" : "사이오닉 샘: 추출기로 빨아들인다";
        public void Interact(Interactor who) { }

        private static readonly int Emission = Shader.PropertyToID("_EmissionColor");
        private MaterialPropertyBlock block; private Color glow; private float home, bright, shownAt = -1f;

        [Serializable] private struct Kept { public float left; }
        public string Capture() => JsonUtility.ToJson(new Kept { left = Left });
        public void Restore(string state) { Left = Mathf.Clamp(JsonUtility.FromJson<Kept>(state).left, 0f, full); }

        private void Awake()
        {
            Left = full; if (surface != null) home = surface.localPosition.y; if (lamp != null) bright = lamp.intensity;
            if (water != null && water.sharedMaterial != null && water.sharedMaterial.HasProperty(Emission)) glow = water.sharedMaterial.GetColor(Emission);
        }

        public float Draw(float want) { float n = Mathf.Min(want, Left); Left -= n; return n; }

        private void Update()
        {
            if (Left < full) Left = Mathf.Min(full, Left + refill / 60f * Time.deltaTime); float k = Left / full; if (Mathf.Abs(k - shownAt) < 0.004f) return; shownAt = k;
            if (surface != null) { Vector3 p = surface.localPosition; p.y = home - depth * (1f - k) / Mathf.Max(0.01f, transform.lossyScale.y); surface.localPosition = p; }
            if (lamp != null) lamp.intensity = bright * Mathf.Lerp(0.15f, 1f, k); if (water == null) return; block ??= new MaterialPropertyBlock(); block.SetColor(Emission, glow * Mathf.Lerp(0.12f, 1f, k)); water.SetPropertyBlock(block);
        }
    }
}
