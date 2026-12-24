using System;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 개척함 겉에 달린 움직이는 장비: 선체 속으로 접히는 다리 넷과 덮개, 기우는 수직 추진기 넷, 포탑 셋, 회전 레이더.
    /// 다리는 받침이 레일을 타고 내려온 뒤 펴진다. 발목 자리와 땅의 기울기를 주면 무릎과 피스톤을 거기에 맞추고 발바닥을 땅에 눕힌다.
    /// 함교 조종대의 '외부 장비 점검'을 켜면 추진기와 포탑이 차례로 움직였다가 제자리로 돌아온다.
    /// 고장 난 추진기(brokenPod)는 비스듬히 멈춰 있고 점검 때 덜컥거리기만 한다. 고치면 -1로 둔다.
    /// </summary>
    public class ShipRig : MonoBehaviour
    {
        /// <summary>다리 하나. 허벅지 → 연결대 → 정강이 → 발이 이어지고, 피스톤 두 벌은 양 끝 관절을 따라 방향을 맞춘다.</summary>
        [Serializable]
        public class Leg
        {
            public Transform mount, thigh, link, shin, foot, mainCylinder, mainRod, ankleCylinder, ankleRod;
            [Tooltip("받침의 높이: 접었을 때, 다 내려왔을 때(배 기준)")] public float up, down;
            [Tooltip("발목 관절에서 발바닥까지")] public float sole;
            [HideInInspector] public float mainRest, ankleRest, hipHeight;
            [HideInInspector] public Vector3 home;
            [HideInInspector] public Vector2 toKnee, toShin, toAnkle, ankleFromHip; // 옆에서 본(앞뒤, 위아래) 관절 사이 거리
            public Transform Root => mount.parent;
        }

        /// <summary>다리 칸 덮개 한 장: 먼저 lift만큼 들린 뒤 slide로 미끄러지거나 axis 둘레로 젖혀진다.</summary>
        [Serializable] public class Cover { public Transform part; public Vector3 lift, slide, axis; public float angle; [HideInInspector] public Vector3 home; }

        public Leg[] legs;
        public Cover[] covers = new Cover[0];
        public Transform[] pods, turrets, guns;
        [Tooltip("분사 불꽃. 켜질 때만 보인다")] public Transform[] flames = new Transform[0];
        [Tooltip("다리를 접고 있을 때 추진기를 눕혀 두는 각(도)")] public float[] podStow = new float[0];
        [Tooltip("추진기를 기울이는 유압 실린더. 추진기마다 둘씩: 통(선체 쪽 눈에 고정), 봉(회전축 지렛대에 물림)")] public Transform[] tiltCyls = new Transform[0], tiltRods = new Transform[0];
        [Tooltip("0도일 때 지렛대 눈 자리(포드 기준)")] public Vector3[] tiltEyes = new Vector3[0];
        public Transform radar;
        public int brokenPod = -1;
        public float brokenTilt = 32f, radarSpeed = 24f;
        public const float TestSeconds = 14f;
        private const float Folded = 2.15f, Longest = 7.1f; // 엉덩이 관절에서 발목까지: 다 접었을 때, 다 폈을 때(m)

        private float test = -1f;
        public bool Testing => test >= 0f;
        /// <summary>추진기가 아래를 보는 정도. 0 = 눕힘(추락, 비행), 1 = 아래로(이착륙).</summary>
        public float Hover { get; private set; } = 1f;
        public float Burn { get; private set; }
        public void StartTest() { if (!Testing) test = 0f; }

        private void Update() => Tick(Time.deltaTime);

        private static Vector2 InMount(Leg g, Vector3 world) { Vector3 p = g.mount.InverseTransformPoint(world); return new Vector2(-p.z, p.y); }
        private static float Angle(Vector2 d) => Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg;
        private static float AngleInMount(Leg g, Transform from, Transform to) => Angle(InMount(g, to.position) - InMount(g, from.position));
        private static Vector2 Turned(Vector2 v, float deg) { float r = deg * Mathf.Deg2Rad, c = Mathf.Cos(r), s = Mathf.Sin(r); return new Vector2(v.x * c - v.y * s, v.x * s + v.y * c); }

        /// <summary>처음 자세(에디터에서 조립할 때 한 번): 관절 거리와 피스톤의 기본 방향을 재고 추진기를 제자리에 둔다. 조립한 자세 = 관절 회전 0.</summary>
        public void CaptureHome()
        {
            foreach (Leg g in legs)
            {
                foreach (Transform t in new[] { g.thigh, g.link, g.shin, g.foot, g.mainCylinder, g.mainRod, g.ankleCylinder, g.ankleRod }) t.localRotation = Quaternion.identity;
                Vector2 hip = InMount(g, g.thigh.position), knee = InMount(g, g.link.position), shin = InMount(g, g.shin.position), ankle = InMount(g, g.foot.position);
                g.toKnee = knee - hip; g.toShin = shin - knee; g.toAnkle = ankle - shin; g.ankleFromHip = ankle - hip; g.hipHeight = hip.y; g.home = g.Root.localPosition;
                g.mainRest = AngleInMount(g, g.mainCylinder, g.mainRod); g.ankleRest = AngleInMount(g, g.ankleCylinder, g.ankleRod);
            }
            foreach (Cover c in covers) c.home = c.part.localPosition;
            SetPods(1f); SetBurn(0f); for (int i = 0; i < legs.Length; i++) SetLeg(i, 0f);
        }

        /// <summary>다 접었을 때 발바닥의 높이(배 기준).</summary>
        public float StowedSole(int i) => legs[i].up + legs[i].hipHeight - Folded - legs[i].sole;

        /// <summary>제자리에서 똑바로 내린다. soleY = 발바닥 높이(배 기준). StowedSole보다 위로는 안 간다.</summary>
        public void SetLeg(int i, float soleY) { Vector3 p = legs[i].home; p.y = Mathf.Min(soleY, StowedSole(i)) + legs[i].sole; SetLeg(i, p, Vector3.up); }

        /// <summary>발목 관절을 배 기준 ankle에 두고 발바닥을 normal(배 기준 땅의 법선)에 눕힌다. 앞뒤로 어긋난 만큼은 두 관절이, 옆으로 어긋난 몇 mm는 받침이 맞춘다.</summary>
        public void SetLeg(int i, Vector3 ankle, Vector3 normal)
        {
            Leg g = legs[i]; float travel = Mathf.Max(0f, g.up + g.hipHeight - Folded - ankle.y), slide = Mathf.Min(travel, g.up - g.down), h = Mathf.Min(Folded + travel - slide, Longest);
            g.Root.localPosition = new Vector3(ankle.x, g.up - slide, g.home.z);
            float ahead = -(Quaternion.Inverse(g.Root.localRotation) * new Vector3(0f, 0f, ankle.z - g.home.z)).z;
            // 정강이는 기울지 않는다. 엉덩이와 무릎 두 관절만 두 변 삼각형으로 푼다
            var shin = new Vector2(g.ankleFromHip.x + ahead, -h) - g.toAnkle; float l1 = g.toKnee.magnitude, l2 = g.toShin.magnitude, r = shin.magnitude;
            float t = Angle(shin) - Mathf.Acos(Mathf.Clamp((l1 * l1 + r * r - l2 * l2) / (2f * l1 * r), -1f, 1f)) * Mathf.Rad2Deg, a = Mathf.DeltaAngle(Angle(g.toKnee), t), w = Mathf.DeltaAngle(Angle(g.toShin), Angle(shin - Turned(g.toKnee, a)));
            Quaternion X(float deg) => Quaternion.AngleAxis(deg, Vector3.right);
            Vector3 up = Quaternion.Inverse(g.Root.localRotation) * normal; up.x *= Mathf.Sign(g.Root.localScale.x); Quaternion flat = Quaternion.FromToRotation(Vector3.up, up); // 뒤집힌 다리는 좌우를 되돌린다
            g.thigh.localRotation = X(a); g.link.localRotation = X(w - a); g.shin.localRotation = X(-w); g.foot.localRotation = flat;
            float m = AngleInMount(g, g.mainCylinder, g.mainRod) - g.mainRest, n = AngleInMount(g, g.ankleCylinder, g.ankleRod) - g.ankleRest;
            g.mainCylinder.localRotation = X(m); g.mainRod.localRotation = X(m); g.ankleCylinder.localRotation = X(n - w); g.ankleRod.localRotation = Quaternion.Inverse(flat) * X(n);
        }

        /// <summary>다리가 내려갈 수 있는 가장 낮은 발목 높이(배 기준, 여유 15cm).</summary>
        public float LowestAnkle(int i) => legs[i].down + legs[i].hipHeight - Longest + .15f;

        /// <summary>다리 칸 덮개 0(닫힘)~1(열림).</summary>
        public void SetCovers(float open)
        {
            foreach (Cover c in covers)
            {
                c.part.localPosition = c.home + c.lift * Ease(0f, .25f, open) + c.slide * Ease(.2f, 1f, open);
                c.part.localRotation = Quaternion.AngleAxis(c.angle * Ease(.1f, 1f, open), c.axis);
            }
        }

        private static float Ease(float a, float b, float t) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, t));
        private float Rest(int i) => i < podStow.Length ? Mathf.Lerp(podStow[i], 0f, Hover) : 0f;

        /// <summary>추진기 넷을 눕힌 자세(0)와 아래로 뿜는 자세(1) 사이에 둔다.</summary>
        public void SetPods(float hover) { Hover = hover; for (int i = 0; i < pods.Length; i++) SetPod(i, Rest(i)); }

        /// <summary>수직 추진기 기울기(도). 0 = 아래로 분사, + = 분사구가 뒤로 가는 전진 자세.</summary>
        public void SetPod(int i, float tilt)
        {
            Quaternion turn = pods[i].localRotation = Quaternion.AngleAxis(-Mathf.Clamp(i == brokenPod ? brokenTilt + (tilt - Rest(i)) * 0.04f : tilt, 0f, 86.5f), Vector3.right); // 실린더가 닿는 범위
            for (int k = i * 2; k < i * 2 + 2 && k < tiltCyls.Length; k++)
            {
                Vector3 eye = pods[i].localPosition + turn * (tiltEyes[k] - pods[i].localPosition); Quaternion aim = Quaternion.FromToRotation(Vector3.up, eye - tiltCyls[k].localPosition);
                tiltCyls[k].localRotation = aim; tiltRods[k].localPosition = eye; tiltRods[k].localRotation = aim;
            }
        }

        /// <summary>분사 세기 0~1.</summary>
        public void SetBurn(float power)
        {
            Burn = power;
            foreach (Transform f in flames) { f.gameObject.SetActive(power > 0.01f); f.localScale = new Vector3(1f, Mathf.Max(0.05f, power), 1f); }
        }

        /// <summary>포탑 조준(도): 좌우 yaw, 위아래 pitch(+ = 위).</summary>
        public void SetTurret(int i, float yaw, float pitch) { turrets[i].localRotation = Quaternion.AngleAxis(yaw, Vector3.up); guns[i].localRotation = Quaternion.AngleAxis(pitch, Vector3.right); }

        public void Tick(float dt)
        {
            if (radar != null) radar.localRotation *= Quaternion.AngleAxis(radarSpeed * dt, Vector3.up);
            if (test < 0f) return;
            test += dt; SetTestPose(test);
            if (test >= TestSeconds) test = -1f;
        }

        /// <summary>점검 동작의 한 순간(초). 시작과 끝은 제자리다. 배를 깔고 있을 때는 분사구가 땅을 치지 않게 조금만 움직인다.</summary>
        public void SetTestPose(float t)
        {
            float swing = Mathf.Lerp(8f, 48f, Hover);
            for (int i = 0; i < pods.Length; i++) { float u = Mathf.Clamp01((t - i * 0.6f) / 8f); float way = Mathf.Sin(u * Mathf.PI * 2f); SetPod(i, Rest(i) + way * way * (Rest(i) > 44f ? -swing : swing)); }
            for (int i = 0; i < turrets.Length; i++) { float u = Mathf.Clamp01((t - 5f - i * 0.8f) / 7f); SetTurret(i, Mathf.Sin(u * Mathf.PI * 2f) * 70f, Mathf.Sin(u * Mathf.PI) * 14f); }
        }
    }
}
