using System;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 개척함 겉에 달린 움직이는 장비: 접히는 다리 넷, 기우는 수직 추진기 넷, 포탑 셋, 회전 레이더.
    /// 함교 조종대의 '외부 장비 점검'을 켜면 추진기와 포탑이 차례로 움직였다가 제자리로 돌아온다.
    /// 고장 난 추진기(brokenPod)는 비스듬히 멈춰 있고 점검 때 덜컥거리기만 한다.
    /// </summary>
    public class ShipRig : MonoBehaviour
    {
        /// <summary>다리 하나. 허벅지 → 연결대 → 정강이 → 발이 이어지고, 피스톤 두 벌은 양 끝 관절을 따라 방향을 맞춘다.</summary>
        [Serializable]
        public class Leg { public Transform mount, thigh, link, shin, foot, mainCylinder, mainRod, ankleCylinder, ankleRod; [HideInInspector] public float mainRest, ankleRest; }

        public Leg[] legs;
        public Transform[] pods, turrets, guns;
        public Transform radar;
        public int brokenPod = -1;
        public float brokenTilt = 32f, radarSpeed = 24f;
        public const float TestSeconds = 14f;
        // 다 접었을 때의 관절 각(도). 블렌더에서 발이 배 밑에 붙는 자세로 맞춘 값
        private const float Thigh = -50f, Link = 75f, Shin = -79f;

        private float test = -1f;
        public bool Testing => test >= 0f;
        public void StartTest() { if (!Testing) test = 0f; }

        private void Update() => Tick(Time.deltaTime);

        private static float AngleInMount(Leg g, Transform from, Transform to)
        {
            Vector3 d = g.mount.InverseTransformPoint(to.position) - g.mount.InverseTransformPoint(from.position);
            return Mathf.Atan2(d.y, -d.z) * Mathf.Rad2Deg;
        }

        /// <summary>처음 자세(에디터에서 조립할 때 한 번): 피스톤의 기본 방향을 재고 고장 난 추진기를 기울인다.</summary>
        public void CaptureHome()
        {
            foreach (Leg g in legs) { g.mainRest = AngleInMount(g, g.mainCylinder, g.mainRod); g.ankleRest = AngleInMount(g, g.ankleCylinder, g.ankleRod); }
            for (int i = 0; i < pods.Length; i++) SetPod(i, 0f);
        }

        /// <summary>다리 접기 0(펴고 섬)~1(배 밑에 접음).</summary>
        public void SetLeg(int i, float fold)
        {
            Leg g = legs[i]; float a = Thigh * fold, b = Link * fold, c = Shin * fold; Quaternion X(float deg) => Quaternion.AngleAxis(deg, Vector3.right);
            g.thigh.localRotation = X(a); g.link.localRotation = X(b); g.shin.localRotation = X(c); g.foot.localRotation = X(-(a + b + c)); // 발바닥은 늘 수평
            float m = AngleInMount(g, g.mainCylinder, g.mainRod) - g.mainRest, n = AngleInMount(g, g.ankleCylinder, g.ankleRod) - g.ankleRest;
            g.mainCylinder.localRotation = X(m); g.mainRod.localRotation = X(m - (a + b + c)); g.ankleCylinder.localRotation = X(n - (a + b)); g.ankleRod.localRotation = X(n);
        }

        /// <summary>수직 추진기 기울기(도). 0 = 아래로 분사, + = 분사구가 뒤로 가는 전진 자세.</summary>
        public void SetPod(int i, float tilt) => pods[i].localRotation = Quaternion.AngleAxis(-(i == brokenPod ? brokenTilt + tilt * 0.04f : tilt), Vector3.right);

        /// <summary>포탑 조준(도): 좌우 yaw, 위아래 pitch(+ = 위).</summary>
        public void SetTurret(int i, float yaw, float pitch) { turrets[i].localRotation = Quaternion.AngleAxis(yaw, Vector3.up); guns[i].localRotation = Quaternion.AngleAxis(pitch, Vector3.right); }

        public void Tick(float dt)
        {
            if (radar != null) radar.localRotation *= Quaternion.AngleAxis(radarSpeed * dt, Vector3.up);
            if (test < 0f) return;
            test += dt; SetTestPose(test);
            if (test >= TestSeconds) test = -1f;
        }

        /// <summary>점검 동작의 한 순간(초). 시작과 끝은 제자리다.</summary>
        public void SetTestPose(float t)
        {
            for (int i = 0; i < pods.Length; i++) { float u = Mathf.Clamp01((t - i * 0.6f) / 8f); SetPod(i, Mathf.Sin(u * Mathf.PI * 2f) * 48f * Mathf.SmoothStep(0f, 1f, Mathf.Min(u, 1f - u) * 5f)); }
            for (int i = 0; i < turrets.Length; i++) { float u = Mathf.Clamp01((t - 5f - i * 0.8f) / 7f); SetTurret(i, Mathf.Sin(u * Mathf.PI * 2f) * 70f, Mathf.Sin(u * Mathf.PI) * 14f); }
        }
    }
}
