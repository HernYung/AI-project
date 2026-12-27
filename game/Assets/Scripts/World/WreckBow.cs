using UnityEngine;

namespace RPG.World
{
    /// <summary>개척선 앞머리: 찢긴 천장으로 드는 햇빛은 낮에만, 증폭기의 불은 숨 쉬듯 밝아졌다 어두워진다.</summary>
    public class WreckBow : MonoBehaviour
    {
        public Light sun; public Renderer shaft, lamp; [ColorUsage(false, true)] public Color glow = new Color(.0625f, .375f, 1.25f);
        private static readonly int Emission = Shader.PropertyToID("_EmissionColor"); private MaterialPropertyBlock block;

        private void Update()
        {
            float hour = DayCycle.I != null ? DayCycle.I.Hour : 12f; bool day = hour > 7f && hour < 17f; if (sun != null && sun.enabled != day) sun.enabled = day; if (shaft != null && shaft.enabled != day) shaft.enabled = day;
            if (lamp == null || !lamp.gameObject.activeInHierarchy) return; block ??= new MaterialPropertyBlock(); block.SetColor(Emission, glow * Mathf.Lerp(.35f, 1f, .5f + .5f * Mathf.Sin(Time.time * 1.7f))); lamp.SetPropertyBlock(block);
        }
    }
}
