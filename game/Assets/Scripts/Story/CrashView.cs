using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace RPG.Story
{
    /// <summary>
    /// 불시착 동안 창밖에 보이는 것. 배는 이미 땅에 서 있으므로 함교 창 바로 바깥에 상자를 세워 그 안쪽에 불길, 구름, 땅을 그린다(Resources/Sky/CrashView.shader).
    /// 땅은 둘째 카메라가 실제 지역 위를 배가 온 길로 날며 찍은 화면이다. 그 카메라에는 이미 떨어져 있는 배를 감춘다. 연출이 끝나면 모두 치운다.
    /// </summary>
    public class CrashView : MonoBehaviour
    {
        /// <summary>구간의 경계(초): 불길 → 구름 → 땅 → 충돌.</summary>
        public const float Peel = 3.8f, Below = 7.8f, Contact = 12f;
        private static readonly int ViewId = Shader.PropertyToID("_View"), NoseId = Shader.PropertyToID("_Nose"), SunId = Shader.PropertyToID("_Sun");

        private Camera inner, outer; private RenderTexture shot; private Material mat; private Transform seat, ship; private Renderer[] hull; private Light glow, red; private float farWas; private Vector3 from, to; private readonly float[] floor = new float[33];
        private Quaternion heading;

        /// <summary>둘째 카메라가 땅을 찍고 있는가(점검용).</summary>
        public bool Flying => outer != null && outer.enabled;
        /// <summary>창에 비친 불의 세기 0~1. 실내등이 이것을 따른다.</summary>
        public float Fire { get; private set; }

        public static CrashView Make(Camera eye, Transform seat, Transform ship, Transform inside, Bounds box)
        {
            var shader = Resources.Load<Shader>("Sky/CrashView"); if (shader == null || box.size == Vector3.zero) { Debug.LogWarning("[Story] 불시착의 창밖을 그리지 못한다"); return null; }
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube); go.name = "Crash View"; Destroy(go.GetComponent<Collider>()); go.transform.SetParent(inside, false); go.transform.localPosition = box.center; go.transform.localScale = box.size;
            var v = go.AddComponent<CrashView>(); v.Build(eye, seat, ship, shader); return v;
        }

        private void Build(Camera eye, Transform at, Transform body, Shader shader)
        {
            inner = eye; seat = at; ship = body; mat = new Material(shader); mat.SetTexture("_Noise", Resources.Load<Texture2D>("Sky/Noise")); var r = GetComponent<MeshRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
            int h = Mathf.Clamp(eye.pixelHeight * 3 / 4, 360, 1080); shot = new RenderTexture(Mathf.RoundToInt(h * eye.aspect), h, 24, RenderTextureFormat.DefaultHDR) { name = "CrashWorld", antiAliasing = 1 }; mat.SetTexture("_World", shot);
            outer = new GameObject("Crash Camera").AddComponent<Camera>(); outer.transform.SetParent(transform.parent, false); outer.targetTexture = shot; outer.depth = eye.depth - 10f; outer.nearClipPlane = 1f; outer.farClipPlane = Mathf.Max(eye.farClipPlane, 3000f); outer.clearFlags = CameraClearFlags.Skybox; outer.enabled = false;
            var data = outer.GetUniversalAdditionalCameraData(); data.renderPostProcessing = false; data.renderShadows = false; data.requiresColorOption = data.requiresDepthOption = CameraOverrideOption.Off;
            farWas = eye.farClipPlane; eye.farClipPlane = 40f; // 창밖은 상자가 가리므로 본 카메라는 함교만 그린다
            hull = ship.GetComponentsInChildren<Renderer>(); RenderPipelineManager.beginCameraRendering += Before; RenderPipelineManager.endCameraRendering += After;

            // 배가 온 길: 앞(-Z)으로 미끄러져 왔으니 뒤에서 들어온다. 패인 고랑과 배 자리를 비켜 옆으로 나란히 난다
            Vector3 ahead = Vector3.ProjectOnPlane(-ship.forward, Vector3.up).normalized, side = Vector3.Cross(Vector3.up, ahead), home = seat.position; heading = Quaternion.LookRotation(ahead); from = home - ahead * 900f + side * 150f + Vector3.up * 470f; to = home - ahead * 190f + side * 95f + Vector3.up * 6f;
            Terrain land = Terrain.activeTerrain; for (int i = 0; i < floor.Length; i++) { Vector3 p = Path(i / (floor.Length - 1f)); floor[i] = land != null ? land.SampleHeight(p) + land.transform.position.y + 24f : -999f; }
            glow = Lamp("Crash Glow", new Vector3(0f, .25f, 1.5f), 6f); red = Lamp("Crash Alarm", new Vector3(.7f, 1.1f, -.5f), 5f); red.color = new Color(1f, .10f, .05f); Step(0f, 0f);
        }

        private Light Lamp(string name, Vector3 at, float range) { var l = new GameObject(name).AddComponent<Light>(); l.transform.SetParent(transform.parent, false); l.transform.position = seat.TransformPoint(at); l.type = LightType.Point; l.range = range; l.shadows = LightShadows.None; l.intensity = 0f; return l; }
        private Vector3 Path(float k) => Vector3.Lerp(from, to, k);

        private void Before(ScriptableRenderContext c, Camera cam) { if (cam != outer) return; foreach (Renderer r in hull) if (r != null) r.forceRenderingOff = true; }
        private void After(ScriptableRenderContext c, Camera cam) { if (cam != outer) return; foreach (Renderer r in hull) if (r != null) r.forceRenderingOff = false; }

        /// <summary>한 프레임. 눈을 놓은 다음에 부른다. clock은 불시착이 시작된 뒤의 초, jolt는 충격 0~1.</summary>
        public void Step(float clock, float jolt)
        {
            float S(float a, float b) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, clock));
            float fire = 1f - S(Peel, Peel + 1.8f), spread = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-1.2f, 2f, clock)), cloud = S(Peel - .6f, Peel + .6f) * (1f - S(Below - 1.4f, Below + .8f)), fall = Mathf.InverseLerp(Peel, Contact, clock), dive = Mathf.InverseLerp(Below - 1f, Contact, clock);
            Vector3 nose = seat.rotation * Quaternion.Euler(-7f, -3f, 0f) * Vector3.forward, sun = RenderSettings.sun != null ? -RenderSettings.sun.transform.forward : Vector3.up; mat.SetVector(ViewId, new Vector4(fire, spread, cloud, clock)); mat.SetVector(NoseId, new Vector4(nose.x, nose.y, nose.z, Mathf.Lerp(.6f, 2.2f, dive))); mat.SetVector(SunId, new Vector4(sun.x, sun.y, sun.z, 1f));

            // 하늘에서 본 지역. 끝으로 갈수록 빨리 다가오고, 기울었던 배가 닿기 직전에 바로 선다
            outer.enabled = clock > Peel - .3f;
            if (outer.enabled)
            {
                float k = Mathf.Pow(fall, 1.5f), at = k * (floor.Length - 1f); int i = Mathf.Min((int)at, floor.Length - 2); Vector3 p = Path(k); p.y = Mathf.Max(p.y, Mathf.Lerp(Mathf.Max(floor[i], floor[Mathf.Max(0, i - 1)]), Mathf.Max(floor[i + 1], floor[Mathf.Min(floor.Length - 1, i + 2)]), at - i));
                float bank = Mathf.Lerp(-19f, 13f, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.15f, .9f, fall))) + Mathf.Sin(clock * 2.1f) * 3f, pitch = Mathf.Lerp(4f, 21f, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.25f, .6f, fall))) - 11f * Mathf.InverseLerp(.8f, 1f, fall);
                outer.transform.SetPositionAndRotation(p, heading * Quaternion.Euler(pitch, 0f, bank) * Quaternion.Inverse(seat.rotation) * inner.transform.rotation); outer.fieldOfView = inner.fieldOfView; outer.aspect = inner.aspect;
            }

            float flick = Mathf.PerlinNoise(clock * 9f, 4f) * .7f + Mathf.PerlinNoise(clock * 23f, 9f) * .5f; Fire = fire * spread; Color warm = Color.Lerp(new Color(1f, .74f, .52f), new Color(1f, .42f, .12f), Fire);
            glow.color = warm; glow.intensity = Mathf.Lerp(.9f, 7f, Fire) * (Fire > .05f ? .45f + flick : 1f); red.intensity = clock < 2f ? 0f : 2.4f * Mathf.Pow(Mathf.Clamp01(Mathf.Sin(clock * (clock < Below ? 5.2f : 8.5f))), 2f) * (1f + jolt);
        }

        private void OnDestroy()
        {
            RenderPipelineManager.beginCameraRendering -= Before; RenderPipelineManager.endCameraRendering -= After; if (inner != null) inner.farClipPlane = farWas; if (hull != null) foreach (Renderer r in hull) if (r != null) r.forceRenderingOff = false;
            if (glow != null) Destroy(glow.gameObject); if (red != null) Destroy(red.gameObject); if (outer != null) { outer.targetTexture = null; Destroy(outer.gameObject); } if (shot != null) { shot.Release(); Destroy(shot); } if (mat != null) Destroy(mat);
        }
    }
}
