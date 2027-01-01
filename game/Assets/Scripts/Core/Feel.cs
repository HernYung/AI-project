using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Core
{
    /// <summary>
    /// 손맛: 시점 떨림, 한 번 툭 치는 충격, 순간 시야각, 패드 진동. 쏘기·캐기·때리기가 부르고 ViewModel이 눈에 얹는다.
    /// 시점은 잠깐 밀렸다 반드시 제자리로 돌아온다. 떨림은 설정의 "화면 흔들림"을 따르고, 시간은 멈추지 않는다(함께 하기에서 남까지 멈추면 안 된다).
    /// </summary>
    public class Feel : MonoBehaviour
    {
        private const float MaxShake = 1.7f; // 가장 셀 때의 각(도)
        private static float trauma, hum, fov, clock, low, high, rumbleEnd;
        private static Vector3 bump, speed;
        private static bool buzzing;
        private static Feel i;

        /// <summary>조준 배율에 더할 시야각(도).</summary>
        public static float Fov => fov * PlayerFeel.Shake;
        /// <summary>지금 떨림 0~1(검사용).</summary>
        public static float Trauma => trauma;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { trauma = hum = fov = clock = low = high = rumbleEnd = 0f; bump = speed = Vector3.zero; buzzing = false; i = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Make() { if (i != null) return; var go = new GameObject("Feel"); DontDestroyOnLoad(go); i = go.AddComponent<Feel>(); }

        /// <summary>떨림을 더한다(0~1). 제곱으로 느껴져서 작은 것은 거의 안 보인다.</summary>
        public static void Shake(float amount, float most = 1f) { if (trauma < most) trauma = Mathf.Min(most, trauma + amount); }
        /// <summary>하는 동안 이어지는 잔떨림. 부르기를 멈추면 곧 잦아든다.</summary>
        public static void Hum(float amount) => hum = Mathf.Max(hum, amount);
        /// <summary>시점을 한 번 툭 친다(도/초. x 위아래, y 좌우, z 기울기).</summary>
        public static void Thump(Vector3 turn) => speed += turn;
        /// <summary>시야각을 잠깐 바꾼다. 음수면 좁아진다.</summary>
        public static void Punch(float degrees) => fov = Mathf.Clamp(fov + degrees, -4f, 4f);
        /// <summary>패드 진동. low 묵직함, high 잔떨림.</summary>
        public static void Rumble(float lowMotor, float highMotor, float seconds)
        {
            if (!GameInput.Pad || Gamepad.current == null) return; low = Mathf.Max(low, lowMotor); high = Mathf.Max(high, highMotor); rumbleEnd = Mathf.Max(rumbleEnd, Time.unscaledTime + seconds);
        }

        /// <summary>이번 프레임에 눈에 얹을 회전. 한 프레임에 한 번만 부른다.</summary>
        public static Quaternion Step(float dt)
        {
            clock += dt; trauma = Mathf.MoveTowards(trauma, 0f, dt * 2.2f); hum = Mathf.MoveTowards(hum, 0f, dt * 4f); fov = Mathf.Lerp(fov, 0f, 1f - Mathf.Exp(-16f * dt));
            for (float left = Mathf.Min(dt, 0.1f); left > 0f; left -= 0.008f) { float h = Mathf.Min(left, 0.008f); speed += (-320f * bump - 26f * speed) * h; bump += speed * h; }
            float a = (trauma * trauma * MaxShake + hum * 0.22f) * PlayerFeel.Shake, t = clock * 23f; if (a < 0.0005f && bump.sqrMagnitude < 1e-7f) return Quaternion.identity;
            float N(float row) => Mathf.PerlinNoise(t, row) * 2f - 1f; Vector3 b = bump * Mathf.Lerp(0.35f, 1f, PlayerFeel.Shake); return Quaternion.Euler(b.x + N(1.3f) * a, b.y + N(5.7f) * a, b.z + N(9.1f) * a * 1.4f);
        }

        private void Update()
        {
            if (!buzzing && rumbleEnd <= 0f) return; Gamepad p = Gamepad.current; if (p == null) { buzzing = false; rumbleEnd = 0f; return; }
            if (Time.unscaledTime < rumbleEnd && Time.timeScale > 0f) { buzzing = true; p.SetMotorSpeeds(low, high); } else Still();
        }
        private static void Still() { low = high = rumbleEnd = 0f; if (buzzing && Gamepad.current != null) Gamepad.current.ResetHaptics(); buzzing = false; }
        private void OnApplicationFocus(bool on) { if (!on) Still(); }
        private void OnDestroy() => Still();
    }
}
