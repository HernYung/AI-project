using RPG.Effects;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>탄이나 무기가 맞은 소리. 재질은 효과와 같은 판정(Surfaces)을 쓴다.</summary>
    public static class Impacts
    {
        public static void Hit(in RaycastHit hit, float damage) => Hit(hit.point, Surfaces.Of(hit.collider), damage);

        public static void Hit(Vector3 at, SurfaceKind kind, float damage)
        {
            float k = Mathf.Clamp(0.55f + damage / 80f, 0.5f, 1.3f), low = 1.12f - 0.2f * Mathf.InverseLerp(10f, 120f, damage); // 센 탄은 크고 조금 낮다
            Sound.Play(kind switch { SurfaceKind.Rock => "impact/rock", SurfaceKind.Metal => "impact/metal", SurfaceKind.Flesh => "impact/flesh", SurfaceKind.Shell => "impact/shell", SurfaceKind.Wood => "impact/shell", _ => "impact/dirt" }, at, k, kind == SurfaceKind.Wood ? low * 0.8f : low);
        }
    }
}
