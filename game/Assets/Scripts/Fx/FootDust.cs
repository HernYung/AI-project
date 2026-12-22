using RPG.Creatures;
using UnityEngine;

namespace RPG.Effects
{
    /// <summary>걸은 거리만큼 발자국 먼지를 낸다. 사람이든 생물이든 붙이기만 하면 된다(움직인 만큼 센다). 멀거나 떠 있으면 하지 않는다. 높이 떨어지면 크게 난다.</summary>
    public class FootDust : MonoBehaviour
    {
        [Tooltip("발 사이 거리(m)")] public float stride = 0.8f;
        [Tooltip("두 발 사이 폭의 절반(m)")] public float half = 0.11f;
        [Tooltip("무게. 사람 1, 큰 생물 3")] public float weight = 1f;

        private Vector3 last;
        private float walked, fell, speed;
        private bool left;

        public static void On(GameObject who, float stride, float half, float weight) { if (who.TryGetComponent(out FootDust _)) return; FootDust d = who.AddComponent<FootDust>(); d.stride = stride; d.half = half; d.weight = weight; }

        private void OnEnable() => last = transform.position;

        private void LateUpdate()
        {
            Vector3 now = transform.position, move = now - last; last = now; float dt = Time.deltaTime; if (dt <= 0f) return; if (move.sqrMagnitude > 9f) { walked = fell = 0f; return; } // 순간 이동
            float drop = move.y; move.y = 0f; float step = move.magnitude; speed = Mathf.Lerp(speed, step / dt, 1f - Mathf.Exp(-10f * dt)); if (drop < -4f * dt) fell -= drop; else if (fell > 0f) { if (fell > 0.8f) Put(now, Vector3.zero, Mathf.Min(3f, 1f + fell * 0.3f) * weight, 6f); fell = 0f; }
            walked += step; if (walked < stride) return; walked = 0f; left = !left; Vector3 ahead = step > 0f ? move / step : transform.forward; Put(now + Vector3.Cross(Vector3.up, ahead) * (left ? -half : half), ahead, weight, speed);
        }

        private static void Put(Vector3 at, Vector3 ahead, float weight, float speed)
        {
            FxCore c = FxCore.I; if (c == null || c.Detail(at) < 0.45f || !CreatureWorld.Ground(at, 0.4f, 0.4f, out RaycastHit h)) return; Fx.Step(h.point, h.normal, Surfaces.Of(h.collider), speed, weight, ahead);
        }
    }
}
