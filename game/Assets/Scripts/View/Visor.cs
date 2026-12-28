using System;
using RPG.Core;
using RPG.Creatures;
using RPG.Items;
using RPG.Machines;
using RPG.World;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 헬멧 안쪽 테두리와 유리. 카메라에 붙어 걸음과 고개를 조금 늦게 따라온다. 입은 헬멧에 따라 테두리가 바뀐다.
    /// 유리의 김은 달린 숨과 추위, 물방울과 먼지는 날씨, 금은 체력이 정한다. 테두리의 다섯 등은 늘 켜져 있고(산소는 줄지 않는다) 경고등은 체력이다. 벗으면(SuitHelmet) 위로 사라진다.
    /// </summary>
    [DefaultExecutionOrder(60)]
    public class Visor : MonoBehaviour
    {
        private const float DropSeconds = 0.6f;
        private static readonly int BreathId = Shader.PropertyToID("_Breath"), RainId = Shader.PropertyToID("_Rain"), DustId = Shader.PropertyToID("_Dust"), CrackId = Shader.PropertyToID("_Crack"), ShowId = Shader.PropertyToID("_Show");
        private static readonly float[] CrackBelow = { 0.6f, 0.35f, 0.15f }; // 체력이 이보다 낮으면 한 단계씩

        /// <summary>유리에 낀 것들 0~1.</summary>
        public float Breath { get; private set; }
        public float Rain { get; private set; }
        public float Dust { get; private set; }
        /// <summary>금 0~3단계.</summary>
        public float Crack { get; private set; }
        public int CrackStage { get; private set; }
        public string Worn { get; private set; }
        public bool Shown => frame != null && frame.go.activeSelf;

        private sealed class Frame { public GameObject go; public PartMotion motion; public Renderer[] shell, glass, pips; public Material[] lit; public Renderer warn; }
        private PlayerView view;
        private Transform root;
        private Frame[] frames;
        private Frame frame;
        private Material glass, soft;
        private Renderer softRing;
        private readonly System.Collections.Generic.List<Mesh> opened = new System.Collections.Generic.List<Mesh>();
        private readonly float[] sent = { -1f, -1f, -1f, -1f, -1f };
        private float drop = 1f, tired, clock, step, lookAt;
        private int pips = -1, picked = -1;
        private Quaternion lastTurn;
        private Vector2 lag;
        private bool frameOn = true;

        public void Setup(PlayerView v)
        {
            view = v; frames = new Frame[v.Bank.helmets.Length]; if (frames.Length == 0) { enabled = false; return; }
            root = new GameObject("Visor").transform; root.SetParent(v.Eye, false); lastTurn = v.Eye.rotation; drop = PlayerFeel.Locked ? 0f : 1f; Soften(); Pick();
        }
        private void OnEnable() { if (root != null) root.gameObject.SetActive(true); }
        private void OnDisable() { if (root != null) root.gameObject.SetActive(false); }
        private void OnDestroy() { foreach (Mesh m in opened) Destroy(m); foreach (UnityEngine.Object x in made) Destroy(x); if (glass != null) Destroy(glass); if (dim != null) Destroy(dim); if (soft != null) { Destroy(softRing.GetComponent<MeshFilter>().sharedMesh); Destroy(soft); } if (root != null) Destroy(root.gameObject); }

        private void Pick()
        {
            string item = Inventory.I != null ? Inventory.I.Worn(WearSlot.Head)?.item.id : null; if (PowerSuit.Worn) item = view.Bank.armorHelmet; int k = 0; for (int i = 0; i < frames.Length; i++) if (view.Bank.helmets[i].item == item) k = i; if (k == picked) return;
            if (picked >= 0) drop = 0f; picked = k; Worn = view.Bank.helmets[k].item; if (frame != null) frame.go.SetActive(false); frame = frames[k] ?? (frames[k] = Make(view.Bank.helmets[k].frame)); if (frame == null) return; frame.go.SetActive(true); pips = -1; Shell();
        }

        private Frame Make(GameObject prefab)
        {
            if (prefab == null) return null; var f = new Frame { go = Instantiate(prefab, root, false) }; Open(f.go, prefab.name); Gasket(f.go, prefab.name); f.motion = f.go.GetComponent<PartMotion>(); Renderer[] all = f.go.GetComponentsInChildren<Renderer>(true); f.warn = Array.Find(all, r => r.name == "Warn");
            f.glass = Array.FindAll(all, r => r.name == "Glass"); f.shell = Array.FindAll(all, r => r.name != "Glass" && r.name != "Warn"); f.pips = Array.FindAll(all, r => r.name.StartsWith("Pip_", StringComparison.Ordinal)); Array.Sort(f.pips, (a, b) => string.CompareOrdinal(a.name, b.name)); f.lit = Array.ConvertAll(f.pips, r => r.sharedMaterial); foreach (Renderer r in f.shell) if (!r.name.StartsWith("Pip_", StringComparison.Ordinal)) r.sharedMaterials = Array.ConvertAll(r.sharedMaterials, Dim); if (f.warn != null) f.warn.enabled = false;
            if (f.glass.Length > 0) { if (glass == null) glass = new Material(f.glass[0].sharedMaterial); foreach (Renderer r in f.glass) r.sharedMaterial = glass; } return f;
        }

        /// <summary>테두리 위쪽의 흰 띠 등은 눈앞에서 너무 밝다. 상태를 알리는 다섯 등(Pip)은 그대로 둔다.</summary>
        private Material Dim(Material m)
        {
            if (m == null || !m.name.StartsWith("M_EmitCoil", StringComparison.Ordinal)) return m; if (dim != null) return dim; dim = new Material(m);
            foreach (string p in new[] { "_BaseColor", "_EmissionColor", "_Color" }) if (dim.HasProperty(p)) { Color c = dim.GetColor(p); dim.SetColor(p, new Color(c.r * 0.06f, c.g * 0.06f, c.b * 0.06f, c.a)); } return dim;
        }
        private Material dim;

        [Serializable] private class Opening { public float k; public float[] b, B; }
        /// <summary>모델의 창은 화면의 3분의 1을 가린다. 눈에서 본 방향마다 창 가(b)를 화면 끝 가까이(B)로 밀고 그 바깥 두께를 k배로 눌러, 모양과 등은 남기고 15% 아래만 가리게 한다. 표는 tools/world/visor_open.py가 만든다.</summary>
        private void Open(GameObject go, string name)
        {
            TextAsset text = Resources.Load<TextAsset>("View/" + name.Replace("visor_frame_", "visor_open_")); if (text == null) return; Opening o = JsonUtility.FromJson<Opening>(text.text); int n = o.b.Length; Matrix4x4 eye = go.transform.worldToLocalMatrix; const float Wide = 1.24482f, Tall = 0.70021f, Thin = 0.5f; // Thin: 창 가를 화면 끝으로 더 미는 몫
            foreach (MeshFilter mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.name == "Glass" || !mf.sharedMesh.isReadable) continue; Mesh m = Instantiate(mf.sharedMesh); opened.Add(m); Vector3[] v = m.vertices; Matrix4x4 to = eye * mf.transform.localToWorldMatrix, back = to.inverse;
                for (int i = 0; i < v.Length; i++)
                {
                    Vector3 p = to.MultiplyPoint3x4(v[i]); if (p.z < 0.002f) continue; float x = p.x / p.z / Wide, y = p.y / p.z / Tall, q = Mathf.Sqrt(x * x + y * y); if (q < 0.05f) continue;
                    float a = Mathf.Repeat(Mathf.Atan2(y, x) / (Mathf.PI * 2f), 1f) * n; int e = (int)a % n, g = (e + 1) % n; float t = a - (int)a, edge = Mathf.Lerp(o.b[e], o.b[g], t), far = Mathf.Lerp(o.B[e], o.B[g], t), rim = q / Mathf.Max(Mathf.Abs(x), Mathf.Abs(y)); if (far < rim) far = Mathf.Lerp(far, rim, Thin); float k = (q >= edge ? far + (q - edge) * o.k : far - (edge - q) * (q < edge * 0.5f ? 1f : 0f)) / q;
                    p.x *= k; p.y *= k; v[i] = back.MultiplyPoint3x4(p);
                }
                m.vertices = v; m.RecalculateBounds(); mf.sharedMesh = m;
            }
        }

        /// <summary>창 가를 도는 매끈한 고무 패킹과 그 바깥의 얇은 금속 테. 눌린 모델의 울퉁불퉁한 안쪽 가를 덮는다.</summary>
        private void Gasket(GameObject go, string name)
        {
            TextAsset text = Resources.Load<TextAsset>("View/" + name.Replace("visor_frame_", "visor_open_")); MeshRenderer like = Array.Find(go.GetComponentsInChildren<MeshRenderer>(true), r => r.name.StartsWith("Frame", StringComparison.Ordinal)); if (text == null || like == null) return;
            Opening o = JsonUtility.FromJson<Opening>(text.text); int n = o.B.Length; const float Wide = 1.24482f, Tall = 0.70021f; var raw = new float[n]; var path = new Vector2[n];
            for (int i = 0; i < n; i++) { float a = i * Mathf.PI * 2f / n, x = Mathf.Cos(a), y = Mathf.Sin(a), rim = 1f / Mathf.Max(Mathf.Abs(x), Mathf.Abs(y)); raw[i] = o.B[i] < rim ? Mathf.Lerp(o.B[i], rim, 0.5f) : o.B[i]; }
            for (int i = 0; i < n; i++) { float sum = 0f, all = 0f; for (int k = -9; k <= 9; k++) { float w = Mathf.Exp(-k * k / 24f); sum += raw[(i + k + n) % n] * w; all += w; } float a = i * Mathf.PI * 2f / n, r = Mathf.Min(sum / all, raw[i] + 0.01f); path[i] = new Vector2(Mathf.Cos(a) * r * Wide, Mathf.Sin(a) * r * Tall); }
            Part("Gasket", new[] { new Vector2(0.030f, 0.0960f), new Vector2(0.006f, 0.0945f), new Vector2(-0.008f, 0.0925f), new Vector2(-0.016f, 0.0895f), new Vector2(-0.014f, 0.0865f), new Vector2(-0.004f, 0.0845f), new Vector2(0.010f, 0.0840f), new Vector2(0.016f, 0.0855f) }, new Color(0.010f, 0.010f, 0.011f), 0f, 0.34f);
            Part("Bezel", new[] { new Vector2(0.013f, 0.0865f), new Vector2(0.015f, 0.0825f), new Vector2(0.020f, 0.0812f), new Vector2(0.040f, 0.0808f), new Vector2(0.046f, 0.0818f), new Vector2(0.050f, 0.0850f), new Vector2(0.090f, 0.0840f) }, new Color(0.022f, 0.023f, 0.026f), 0.10f, 0.30f);

            void Part(string label, Vector2[] cut, Color color, float metal, float smooth)
            {
                int m = cut.Length; var v = new Vector3[(n + 1) * m]; var tri = new int[n * (m - 1) * 6]; int q = 0;
                for (int i = 0; i <= n; i++)
                {
                    Vector2 p = path[i % n], along = path[(i + 1) % n] - path[(i + n - 1) % n], out2 = new Vector2(along.y, -along.x).normalized;
                    for (int k = 0; k < m; k++) { Vector2 e = p + out2 * cut[k].x; float d = cut[k].y * (1f - 0.16f * (e.x / 1.245f) * (e.x / 1.245f)); v[i * m + k] = new Vector3(e.x * d, e.y * d, d); }
                    if (i < n) for (int k = 0; k + 1 < m; k++) { int a = i * m + k, b = a + m; tri[q++] = a; tri[q++] = a + 1; tri[q++] = b; tri[q++] = b; tri[q++] = a + 1; tri[q++] = b + 1; }
                }
                var mesh = new Mesh { name = label, vertices = v, triangles = tri }; mesh.uv = new Vector2[v.Length]; mesh.RecalculateNormals(); Vector3[] nn = mesh.normals; for (int k = 0; k < m; k++) nn[k] = nn[n * m + k] = (nn[k] + nn[n * m + k]).normalized; mesh.normals = nn; mesh.RecalculateTangents(); mesh.RecalculateBounds(); opened.Add(mesh);
                var g = new GameObject(label); g.layer = like.gameObject.layer; g.transform.SetParent(go.transform, false); g.AddComponent<MeshFilter>().sharedMesh = mesh; var r = g.AddComponent<MeshRenderer>(); r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false;
                var mat = new Material(like.sharedMaterial) { name = label }; made.Add(mat); mat.SetColor("_BaseColor", color); mat.SetTexture("_BaseMap", Texture2D.whiteTexture); mat.SetTexture("_BumpMap", Flat(new Color(0.5f, 0.5f, 1f, 1f), true)); mat.SetTexture("_MetallicGlossMap", Flat(new Color(metal, 1f, 0f, 1f), true)); mat.SetFloat("_Smoothness", smooth); mat.SetTexture("_OcclusionMap", Texture2D.whiteTexture); mat.SetFloat("_Cull", 0f); r.sharedMaterial = mat;
            }
        }
        private readonly System.Collections.Generic.List<UnityEngine.Object> made = new System.Collections.Generic.List<UnityEngine.Object>();
        private Texture2D Flat(Color c, bool linear) { var t = new Texture2D(1, 1, TextureFormat.RGBA32, false, linear); t.SetPixel(0, 0, c); t.Apply(false, true); made.Add(t); return t; }

        /// <summary>눈앞 10cm의 테두리는 초점이 맞지 않는다: 화면 가장자리만 덮는 고리가 그 안의 가까운 것을 흐리고 어둡게 한다. 화면 그림과 깊이를 읽지 못하는 품질에서는 쓰지 않는다.</summary>
        private void Soften()
        {
            var urp = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline as UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset; Shader s = Resources.Load<Shader>("View/VisorSoft"); if (s == null || urp == null || !urp.supportsCameraOpaqueTexture || !urp.supportsCameraDepthTexture) return;
            const float In = 0.78f; var m = new Mesh { name = "VisorSoft" }; m.vertices = new[] { new Vector3(-1f, -1f), new Vector3(1f, -1f), new Vector3(1f, 1f), new Vector3(-1f, 1f), new Vector3(-In, -In), new Vector3(In, -In), new Vector3(In, In), new Vector3(-In, In) };
            m.triangles = new[] { 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7 }; m.bounds = new Bounds(Vector3.zero, Vector3.one * 1000f);
            var g = new GameObject("Soft"); g.layer = view.Eye.gameObject.layer; g.transform.SetParent(root, false); g.AddComponent<MeshFilter>().sharedMesh = m; soft = new Material(s); softRing = g.AddComponent<MeshRenderer>(); softRing.sharedMaterial = soft; softRing.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; softRing.receiveShadows = false; softRing.enabled = false;
        }

        private void Shell() { frameOn = GameSettings.Now.visor; foreach (Renderer r in frame.shell) r.enabled = frameOn; }

        private void LateUpdate()
        {
            float dt = Mathf.Min(Time.deltaTime, 0.1f); clock += dt; if (clock > lookAt) { lookAt = clock + 0.25f; Pick(); } if (frame == null) return;
            bool held = PlayerFeel.Locked; if (held) drop = 0f; float scope = view.Arsenal != null ? view.Arsenal.View.Scope : 0f; float seal = SuitHelmet.Seal; bool on = !held && scope < 0.5f && seal > 0.001f; if (frame.go.activeSelf != on) { frame.go.SetActive(on); lastTurn = view.Eye.rotation; } Read(dt); if (softRing != null && softRing.enabled != (on && frameOn)) softRing.enabled = on && frameOn; if (!on) return;
            if (drop < 1f) { if (drop == 0f && frame.motion != null) frame.motion.Play("Start", PartMotion.Action, 1f, false, 0f, true); drop = Mathf.MoveTowards(drop, 1f, dt / DropSeconds); }
            if (frameOn != GameSettings.Now.visor) Shell(); if (frame.motion != null && !frame.motion.Playing(PartMotion.Base)) frame.motion.Play("Idle", PartMotion.Base); Place(dt); Lights(); Glass();
        }

        /// <summary>화면 비율과 시야각이 달라도 테두리가 가장자리에 붙게 늘린다. 조준해서 확대하면 그대로 밖으로 밀려난다.</summary>
        private void Place(float dt)
        {
            float tall = Mathf.Tan(GameSettings.Now.fov * 0.5f * Mathf.Deg2Rad) / 0.70021f, shake = PlayerFeel.Shake; root.localScale = new Vector3(tall * view.Cam.aspect * 0.5625f, tall, 1f); // 모델은 세로 70도, 16:9에 맞춰 만들었다
            Quaternion now = view.Eye.rotation; Vector3 d = (Quaternion.Inverse(lastTurn) * now).eulerAngles; lastTurn = now; lag = Vector2.ClampMagnitude(Vector2.Lerp(lag - new Vector2(Mathf.DeltaAngle(0f, d.x), Mathf.DeltaAngle(0f, d.y)) * 0.05f, Vector2.zero, 1f - Mathf.Exp(-9f * dt)), 0.8f);
            Vector3 v = view.OnFoot && view.Grounded ? view.Velocity : Vector3.zero; v.y = 0f; float speed = v.magnitude, k = Mathf.Clamp01(speed / 4.5f) * shake; step = Mathf.Repeat(step + dt * Mathf.Lerp(6f, 11f, Mathf.InverseLerp(2f, 7.5f, speed)), Mathf.PI * 2f);
            float up = 1f - Mathf.Min(drop, SuitHelmet.Seal), late = step - 0.5f; root.localPosition = new Vector3(Mathf.Sin(late) * 0.0006f * k, Mathf.Abs(Mathf.Cos(late)) * -0.0009f * k + up * up * 0.32f, 0f); root.localRotation = Quaternion.Euler(lag.x * shake, lag.y * shake, Mathf.Sin(late) * 0.12f * k);
        }

        private void Lights()
        {
            int n = frame.pips.Length; if (n != pips) { pips = n; if (view.Bank.pipOff != null) for (int i = 0; i < frame.pips.Length; i++) frame.pips[i].sharedMaterial = i < n ? frame.lit[i] : view.Bank.pipOff; }
            if (frame.warn == null) return; PlayerHealth hp = PlayerHealth.I; bool low = hp != null && hp.Health < hp.maxHealth * 0.3f, on = frameOn && low && Mathf.Repeat(clock, 1f) < 0.55f; if (frame.warn.enabled != on) frame.warn.enabled = on;
        }

        /// <summary>김, 물, 먼지, 금이 얼마나 끼었는지.</summary>
        private void Read(float dt)
        {
            Vector3 v = view.OnFoot ? view.Velocity : Vector3.zero; v.y = 0f; bool run = v.sqrMagnitude > 36f; tired = Mathf.MoveTowards(tired, run ? 1f : 0f, dt * (run ? 0.15f : 0.10f));
            float open = 1f - Mathf.Clamp01(Indoor.Amount), cold = DayCycle.I != null && DayCycle.I.Night ? view.Bank.coldFog * open : 0f, breath = Mathf.Sin(clock * Mathf.Lerp(1.5f, 3.2f, tired)), fog = Mathf.Clamp01(tired * 0.75f + cold) * (0.7f + 0.3f * Mathf.Max(0f, breath)); Breath = Mathf.MoveTowards(Breath, fog, dt * (fog > Breath ? 0.5f : 0.18f));
            float rain = Weather.Now.rain * open, sand = Weather.Now.sand * open; Rain = rain > Rain ? Mathf.MoveTowards(Rain, rain, 0.35f * dt) : Mathf.MoveTowards(Rain, rain, 0.10f * dt); Dust = Mathf.Clamp01(Dust + ((sand > Dust ? 0.06f * sand : -0.006f) - 0.12f * rain) * dt); // 비가 먼지를 씻는다
            PlayerHealth hp = PlayerHealth.I; float life = hp != null ? hp.Health / Mathf.Max(1f, hp.maxHealth) : 1f; int stage = 0; for (int i = 0; i < CrackBelow.Length; i++) if (life < CrackBelow[i] + (CrackStage > i ? 0.08f : 0f)) stage = i + 1; CrackStage = stage; Crack = Mathf.MoveTowards(Crack, stage, dt * (stage > Crack ? 9f : 0.5f)); // 갈 때는 한순간, 아물 때는 천천히
        }

        private void Glass()
        {
            if (glass == null) return; float aim = view.Arsenal != null ? view.Arsenal.View.Aiming : 0f, show = GameSettings.Now.glass * (1f - 0.75f * aim) * Mathf.Min(drop, SuitHelmet.Seal); bool any = show > 0.01f && (Breath > 0.01f || Rain > 0.01f || Dust > 0.01f || Crack > 0.01f);
            foreach (Renderer r in frame.glass) if (r.enabled != any) r.enabled = any; if (!any) return; Send(0, BreathId, Breath); Send(1, RainId, Rain); Send(2, DustId, Dust); Send(3, CrackId, Crack); Send(4, ShowId, show);
        }
        private void Send(int i, int id, float v) { if (Mathf.Abs(sent[i] - v) < 0.002f) return; sent[i] = v; glass.SetFloat(id, v); }

        /// <summary>검사와 사진: 낀 정도를 바로 정한다. 다음 프레임부터 다시 제 규칙대로 변한다.</summary>
        public void Set(float breath, float rain, float dust, float crack) { Breath = breath; Rain = rain; Dust = dust; Crack = crack; }
    }
}
