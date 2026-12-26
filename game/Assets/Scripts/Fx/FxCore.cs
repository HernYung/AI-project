using System;
using UnityEngine;
using UnityEngine.Rendering;
using Random = UnityEngine.Random;

namespace RPG.Effects
{
    /// <summary>입자 모양. 연기 셰이더: Smoke~Speck, 빛 셰이더: Glow~Laser, 일그러짐: Shock~Lens.</summary>
    public enum BitKind { Smoke, Flame, Liquid, Speck, Glow, Spark, Star, Ring, Beam, Bolt, Gather, Laser, Shock, Haze, Trail, Lens }

    /// <summary>입자 하나. 안 적은 값은 0이고 알아서 채운다. life가 0이면 이번 프레임만 그린다(계속 켜 두는 광선).</summary>
    public struct Bit
    {
        public BitKind kind; public Vector3 at, vel, axis; public Color color;
        /// <summary>처음 크기, 끝 크기(0이면 처음과 같다), 사는 시간, 기다렸다 나오는 시간(초).</summary>
        public float size, grow, life, delay;
        /// <summary>drag 공기 저항, lift 위로 뜨는 가속(음수면 떨어진다), heat 처음 열·끝 열(음수면 제 색으로 빛난다), spin 도/초.</summary>
        public float drag, lift, heat, cool, spin;
        /// <summary>나타나고 사라지는 구간(0~1), 연기 그림의 시작과 끝(0~1), 빠른 만큼 늘이는 정도(불똥).</summary>
        public float fadeIn, fadeOut, from, to, stretch;
        internal float age, rot, seed;
    }

    /// <summary>튀는 조각 모양.</summary>
    public enum Piece { Rock, Shard, Plate, Blob }

    /// <summary>자국 그림의 칸. tex.py의 순서와 같다.</summary>
    public enum Mark { Dirt, Rock, Metal, Shell, Scorch, Scorch2, Acid, Acid2, Pool, Splat, Splat2, Smear, Cut, Zap, Foot, Slime, Crack }

    /// <summary>
    /// 효과의 심장: 입자·조각·자국·불빛을 정해진 칸 안에서 굴리고 한 번에 그린다. 물체를 만들지 않고 도는 동안 할당하지 않는다. 처음 쓸 때 저절로 생긴다.
    /// 상한: 입자 수(칸이 차면 다 산 것부터 바꿔 쓴다), 거리(Detail), 겹쳐 그리기(화면을 덮는 넓이의 합이 Cover를 넘으면 몇 개를 건너뛴다).
    /// </summary>
    [DefaultExecutionOrder(1000)]
    public class FxCore : MonoBehaviour
    {
        public const int MaxSoft = 2000, MaxGlow = 1500, MaxBend = 48, MaxChunks = 300, MaxMarks = 256, MaxLamps = 10;
        /// <summary>연기·불이 화면을 덮어도 되는 겹 수.</summary>
        public const float Cover = 14f;
        private const float Far = 260f;

        private struct Raw { public Vector4 a, b, c, d; }
        private struct RawMark { public Vector4 a, b, c, d, e; }
        private struct Chunk { public Vector3 at, vel, axis; public Quaternion rot; public float size, spin, floor, age, life, heat, smooth, metal, seed, nextTrail; public Color color; public Piece piece; public BitKind trail; public bool trails, rest; }
        private struct Stamp { public Vector3 at, normal, side; public Transform on; public float half, tall, deep, alpha, heat, coolFor, growFor, wet, born, life; public Color color; public Mark mark; public bool moves; }
        private struct Lamp { public Light light; public float born, life, power, flicker; }

        private readonly Bit[] soft = new Bit[MaxSoft], glow = new Bit[MaxGlow], bend = new Bit[MaxBend];
        private int softs, glows, bends, chunks, nextMark;
        private readonly Chunk[] chunk = new Chunk[MaxChunks];
        private readonly Stamp[] stamps = new Stamp[MaxMarks];
        private readonly Lamp[] lamps = new Lamp[MaxLamps];
        private readonly float[] keys = new float[MaxSoft];
        private readonly int[] order = new int[MaxSoft];
        private readonly Raw[] raw = new Raw[MaxSoft], rawChunk = new Raw[MaxChunks];
        private readonly RawMark[] rawMark = new RawMark[MaxMarks];
        private GraphicsBuffer softBuffer, glowBuffer, bendBuffer, chunkBuffer, markBuffer;
        private Material softMat, glowMat, bendMat, chunkMat, markMat;
        private MaterialPropertyBlock softProps, glowProps, bendProps, markProps;
        private readonly MaterialPropertyBlock[] pieceProps = new MaterialPropertyBlock[4];
        private readonly Mesh[] pieces = new Mesh[4];
        private Mesh box;
        private Transform eye;
        private Camera cam;
        private Vector3 eyeAt;
        private float keep = 1f, nextAmbient;
        private readonly Vector3[] ambientDirs = { Vector3.up, Vector3.forward, Vector3.right, Vector3.back, Vector3.left, Vector3.down };
        private readonly Color[] ambient = new Color[6];
        private static readonly int NoiseId = Shader.PropertyToID("_FxNoise"), UpId = Shader.PropertyToID("_FxAmbUp"), SideId = Shader.PropertyToID("_FxAmbSide"), DownId = Shader.PropertyToID("_FxAmbDown"), StartId = Shader.PropertyToID("_FxStart");

        private static FxCore one;
        private static bool dead;
        /// <summary>효과 양 배율(설정 화면에서 바꾼다). 0.25~1.5.</summary>
        public static float Quality { get; set; } = 1f;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { one = null; dead = false; Quality = 1f; }

        /// <summary>없으면 만든다. 은행이 없거나 끝나는 중이면 null.</summary>
        public static FxCore I
        {
            get
            {
                if (one != null) return one; if (dead || !Application.isPlaying || FxBank.I == null || !FxBank.I.Complete) return null;
                one = new GameObject("FxCore").AddComponent<FxCore>(); DontDestroyOnLoad(one.gameObject); return one;
            }
        }

        // ---------- 검사가 보는 값 ----------
        public int SoftCount => softs; public int GlowCount => glows; public int BendCount => bends; public int ChunkCount => chunks;
        public int MarkCount { get { int n = 0; for (int i = 0; i < stamps.Length; i++) if (stamps[i].life > 0f) n++; return n; } }
        /// <summary>지난 프레임에 연기가 화면을 덮은 겹 수(줄이기 전).</summary>
        public float Covered { get; private set; }

        /// <summary>이번 프레임의 입자를 다 넘긴 뒤. 사진 시험이 이때 카메라를 돌린다.</summary>
        public event Action Drawn;

        private void Awake()
        {
            FxBank k = FxBank.I; Material Make(Shader s) => new Material(s) { hideFlags = HideFlags.HideAndDontSave };
            softMat = Make(k.smoke); softMat.SetTexture("_SmokeA", k.smokeA); softMat.SetTexture("_SmokeB", k.smokeB); softMat.SetTexture("_Flame", k.flame); softMat.SetTexture("_Liquid", k.liquid);
            glowMat = Make(k.glow); bendMat = Make(k.distort); chunkMat = Make(k.debris); markMat = Make(k.decal); markMat.SetTexture("_DecalA", k.decalA); markMat.SetTexture("_DecalB", k.decalB); Shader.SetGlobalTexture(NoiseId, k.noise);
            GraphicsBuffer Buffer(int n, int stride) => new GraphicsBuffer(GraphicsBuffer.Target.Structured, n, stride); MaterialPropertyBlock Block(string name, GraphicsBuffer b) { var p = new MaterialPropertyBlock(); p.SetBuffer(name, b); p.SetInt(StartId, 0); return p; }
            softBuffer = Buffer(MaxSoft, 64); glowBuffer = Buffer(MaxGlow, 64); bendBuffer = Buffer(MaxBend, 64); chunkBuffer = Buffer(MaxChunks, 64); markBuffer = Buffer(MaxMarks, 80);
            softProps = Block("_FxP", softBuffer); glowProps = Block("_FxP", glowBuffer); bendProps = Block("_FxP", bendBuffer); markProps = Block("_FxD", markBuffer);
            for (int i = 0; i < 4; i++) { pieceProps[i] = Block("_FxC", chunkBuffer); pieces[i] = FxMeshes.Piece((Piece)i); }
            box = FxMeshes.Box();
            for (int i = 0; i < lamps.Length; i++) { var l = new GameObject("FxLamp").AddComponent<Light>(); l.transform.SetParent(transform, false); l.type = LightType.Point; l.shadows = LightShadows.None; l.enabled = false; lamps[i].light = l; }
        }

        private void OnDestroy()
        {
            softBuffer?.Release(); glowBuffer?.Release(); bendBuffer?.Release(); chunkBuffer?.Release(); markBuffer?.Release(); Destroy(softMat); Destroy(glowMat); Destroy(bendMat); Destroy(chunkMat); Destroy(markMat); Destroy(box); for (int i = 0; i < pieces.Length; i++) Destroy(pieces[i]); if (one == this) one = null;
        }
        private void OnApplicationQuit() => dead = true;

        // ---------- 넣기 ----------
        /// <summary>이 자리의 효과를 얼마나 그릴까(0~Quality). 가까우면 다, 멀수록 적게, 아주 멀면 0.</summary>
        public float Detail(Vector3 at)
        {
            float d = Vector3.Distance(at, eyeAt); if (d > Far) return 0f; return Quality * (d < 25f ? 1f : Mathf.Lerp(1f, 0.18f, (d - 25f) / 120f));
        }

        /// <summary>n개를 거리에 맞게 줄인 수.</summary>
        public int Some(float n, Vector3 at) { n *= Detail(at); int k = (int)n; return Random.value < n - k ? k + 1 : k; }

        public void Add(Bit b)
        {
            if (b.grow <= 0f) b.grow = b.size; if (b.fadeIn <= 0f) b.fadeIn = 0.04f; if (b.fadeOut <= 0f) b.fadeOut = 0.5f; if (b.to <= 0f) b.to = 1f; b.age = -b.delay; b.seed = Random.value; if (b.kind == BitKind.Smoke || b.kind == BitKind.Star || b.kind == BitKind.Liquid || b.kind == BitKind.Speck) b.rot = Random.value * 6.2832f;
            if (b.kind <= BitKind.Speck) Put(soft, ref softs, b); else if (b.kind <= BitKind.Laser) Put(glow, ref glows, b); else Put(bend, ref bends, b);
        }

        private static void Put(Bit[] list, ref int n, in Bit b)
        {
            if (n < list.Length) { list[n++] = b; return; }
            int worst = Random.Range(0, n); float most = -1f; // 칸이 찼다: 몇 개만 뒤져 가장 많이 산 것을 바꿔 쓴다
            for (int i = 0; i < 6; i++) { int k = Random.Range(0, n); float t = list[k].life > 0f ? list[k].age / list[k].life : 0f; if (t > most) { most = t; worst = k; } }
            list[worst] = b;
        }

        public void Toss(Piece piece, Vector3 at, Vector3 vel, float size, float life, Color color, float floor, float heat = 0f, float smooth = 0.15f, float metal = 0f, bool trails = false, BitKind trail = BitKind.Smoke)
        {
            if (chunks >= MaxChunks) { int old = 0; for (int i = 1; i < 8; i++) { int k = Random.Range(0, chunks); if (chunk[k].age / chunk[k].life > chunk[old].age / chunk[old].life) old = k; } chunk[old] = chunk[--chunks]; }
            chunk[chunks++] = new Chunk { piece = piece, at = at, vel = vel, axis = Random.onUnitSphere, rot = Random.rotationUniform, size = size, spin = Random.Range(200f, 900f), floor = floor, life = life, color = color, heat = heat, smooth = smooth, metal = metal, trails = trails, trail = trail, seed = Random.value };
        }

        /// <summary>자국을 찍는다. 움직이는 물체(on)면 따라다닌다. 같은 자리에 같은 것이 있으면 새로 만들지 않고 되살린다. heat가 양수면 잔불, 음수면 제 색으로 빛난다. alpha가 0이면 1.</summary>
        public void Stick(Mark mark, Vector3 at, Vector3 normal, float half, float life, Color color, float wet = 0f, float heat = 0f, float coolFor = 2f, float growFor = 0.05f, float alpha = 1f, Vector3 along = default, float tall = 0f, float deep = 0f, Transform on = null)
        {
            if (Detail(at) <= 0f) return; float now = Time.time; bool moves = on != null; Vector3 p = moves ? on.InverseTransformPoint(at) : at; if (tall <= 0f) tall = half; int slot = -1;
            for (int i = 0; i < stamps.Length && along == default; i++) { ref Stamp o = ref stamps[i]; if (o.life > 0f && o.mark == mark && o.on == on && (o.at - p).sqrMagnitude < half * half * 0.12f && o.half > half * 0.7f) { o.born = Mathf.Max(o.born, now - o.growFor); o.life = Mathf.Max(o.life, life); if (heat > 0f) o.heat = Mathf.Max(o.heat, heat); return; } }
            slot = nextMark; nextMark = (nextMark + 1) % MaxMarks;
            Vector3 side = along != default ? Vector3.ProjectOnPlane(along, normal) : Vector3.ProjectOnPlane(Random.onUnitSphere, normal); if (side.sqrMagnitude < 1e-4f) side = Vector3.ProjectOnPlane(Mathf.Abs(normal.y) > 0.9f ? Vector3.right : Vector3.up, normal); side.Normalize();
            stamps[slot] = new Stamp { mark = mark, at = p, normal = moves ? on.InverseTransformDirection(normal) : normal, side = moves ? on.InverseTransformDirection(side) : side, on = on, moves = moves, half = half, tall = tall, deep = deep > 0f ? deep : Mathf.Clamp(half * 0.6f, 0.06f, 0.6f), alpha = alpha, heat = heat, coolFor = coolFor, growFor = growFor, wet = wet, born = now, life = life, color = color };
        }

        public void Shine(Vector3 at, float range, float power, float life, Color color, float flicker = 0f)
        {
            if (Detail(at) <= 0f) return; int pick = 0; float least = float.MaxValue; for (int i = 0; i < lamps.Length; i++) { if (!lamps[i].light.enabled) { pick = i; break; } if (lamps[i].light.intensity * lamps[i].light.range < least) { least = lamps[i].light.intensity * lamps[i].light.range; pick = i; } }
            ref Lamp l = ref lamps[pick]; l.light.transform.position = at; l.light.range = range; l.light.color = color; l.light.intensity = power; l.light.enabled = true; l.born = Time.time; l.life = Mathf.Max(life, 0.02f); l.power = power; l.flicker = flicker;
        }

        /// <summary>at 아래 6m 안의 바닥 높이. 없으면 한참 아래.</summary>
        public static float Floor(Vector3 at) => Physics.Raycast(at + Vector3.up * 0.3f, Vector3.down, out RaycastHit h, 6f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore) ? h.point.y : at.y - 30f;

        public void Clear() { softs = glows = bends = chunks = 0; Array.Clear(stamps, 0, stamps.Length); for (int i = 0; i < lamps.Length; i++) lamps[i].light.enabled = false; }

        // ---------- 돌리고 그리기 ----------
        private void LateUpdate()
        {
            if (cam == null || !cam.isActiveAndEnabled) { cam = Camera.main; eye = cam != null ? cam.transform : null; } if (eye != null) eyeAt = eye.position; float dt = Time.deltaTime, now = Time.time;
            Ambient(now); Lamps(now); Chunks(dt); Marks(now); if (eye == null) { Sweep(bend, ref bends); Sweep(glow, ref glows); Sweep(soft, ref softs); return; }
            var rp = new RenderParams { worldBounds = new Bounds(eyeAt, Vector3.one * (Far * 2.5f)), layer = 0, renderingLayerMask = RenderingLayerMask.defaultRenderingLayerMask, shadowCastingMode = ShadowCastingMode.Off, receiveShadows = true };
            Step(bend, ref bends, dt, false); if (bends > 0) { bendBuffer.SetData(raw, 0, 0, shown); rp.material = bendMat; rp.matProps = bendProps; Draw(rp); } Sweep(bend, ref bends);
            Step(glow, ref glows, dt, false); if (glows > 0) { glowBuffer.SetData(raw, 0, 0, shown); rp.material = glowMat; rp.matProps = glowProps; Draw(rp); } Sweep(glow, ref glows);
            Step(soft, ref softs, dt, true); if (softs > 0) { softBuffer.SetData(raw, 0, 0, shown); rp.material = softMat; rp.matProps = softProps; Draw(rp); } Sweep(soft, ref softs); Drawn?.Invoke();
        }

        private int shown;
        private void Draw(in RenderParams rp) { if (shown > 0) Graphics.RenderPrimitives(rp, MeshTopology.Triangles, shown * 6, 1); }
        /// <summary>한 프레임짜리와 다 산 것을 뺀다.</summary>
        private static void Sweep(Bit[] list, ref int n) { for (int i = n - 1; i >= 0; i--) if (list[i].life <= 0f || list[i].age >= list[i].life) list[i] = list[--n]; }

        private void Step(Bit[] list, ref int n, float dt, bool sorted)
        {
            shown = 0; float lens = cam != null ? Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad) * 2f : 1f, cover = 0f; Vector3 ahead = eye != null ? eye.forward : Vector3.forward;
            for (int i = 0; i < n; i++)
            {
                ref Bit b = ref list[i]; if (b.life > 0f) { b.age += dt; if (b.age < 0f || b.age >= b.life) continue; float step = Mathf.Min(dt, b.age); b.vel.y += b.lift * step; if (b.drag > 0f) b.vel *= Mathf.Exp(-b.drag * step); b.at += b.vel * step; b.rot += b.spin * Mathf.Deg2Rad * step; }
                if (!sorted) { Write(list, i, shown++); continue; }
                float t = b.life > 0f ? b.age / b.life : 0f, size = Mathf.Lerp(b.size, b.grow, t); Vector3 to = b.at - eyeAt; float front = Vector3.Dot(to, ahead); if (front < -size) continue; float w = size / (Mathf.Max(front, size * 0.4f) * lens); w = Mathf.Min(1f, w * w * 0.45f); cover += w;
                if (w > 0.02f && b.seed > keep) continue; keys[shown] = -to.sqrMagnitude; order[shown++] = i; // 뒤에서 앞으로
            }
            if (!sorted) return; Covered = cover; keep = Mathf.MoveTowards(keep, Mathf.Clamp(Cover / Mathf.Max(cover, 0.01f), 0.15f, 1f), dt * 2f); Array.Sort(keys, order, 0, shown); for (int i = 0; i < shown; i++) Write(list, order[i], i);
        }

        private void Write(Bit[] list, int from, int to)
        {
            ref Bit b = ref list[from]; float t = b.life > 0f ? b.age / b.life : 0f, ease = 1f - (1f - t) * (1f - t), size = Mathf.Lerp(b.size, b.grow, ease), a = b.color.a * (b.life > 0f ? Mathf.Clamp01(t / b.fadeIn) * Mathf.Clamp01((1f - t) / b.fadeOut) : 1f); Vector3 at = b.at, axis = b.axis; float frame = t, heat = Mathf.Lerp(b.heat, b.cool, t);
            switch (b.kind)
            {
                case BitKind.Smoke: frame = Mathf.Lerp(b.from, b.to, t); break;
                case BitKind.Flame: axis = b.axis == Vector3.zero ? new Vector3(0f, size * 0.5f, 0f) : b.axis * size * 0.5f; at += axis * 0.88f; frame = b.seed + (b.life > 0f ? b.age : Time.time) * 0.5f; frame -= Mathf.Floor(frame); if (heat <= 0f) heat = 1f; break;
                case BitKind.Spark: axis = b.vel * (b.stretch > 0f ? b.stretch : 0.012f); if (axis.sqrMagnitude < size * size * 0.3f) axis = axis.sqrMagnitude > 1e-8f ? axis.normalized * (size * 0.55f) : Vector3.up * (size * 0.55f); break;
                case BitKind.Liquid: if (b.stretch > 0f) axis = b.vel * b.stretch; break;
            }
            if (b.kind >= BitKind.Glow && heat <= 0f) heat = 1f; float kind = b.kind >= BitKind.Shock ? b.kind - BitKind.Shock : b.kind >= BitKind.Glow ? b.kind - BitKind.Glow : (float)b.kind;
            raw[to] = new Raw { a = new Vector4(at.x, at.y, at.z, size), b = new Vector4(axis.x, axis.y, axis.z, b.rot), c = new Vector4(b.color.r, b.color.g, b.color.b, a), d = new Vector4(frame, heat, kind, b.seed) };
        }

        private void Ambient(float now)
        {
            if (now < nextAmbient) return; nextAmbient = now + 0.5f; Color up, side, down; AmbientMode mode = RenderSettings.ambientMode;
            if (mode == AmbientMode.Trilight) { up = RenderSettings.ambientSkyColor.linear; side = RenderSettings.ambientEquatorColor.linear; down = RenderSettings.ambientGroundColor.linear; } else if (mode == AmbientMode.Flat) up = side = down = RenderSettings.ambientLight.linear;
            else { RenderSettings.ambientProbe.Evaluate(ambientDirs, ambient); float k = RenderSettings.ambientIntensity; up = ambient[0] * k; side = (ambient[1] + ambient[2] + ambient[3] + ambient[4]) * (0.25f * k); down = ambient[5] * k; }
            Shader.SetGlobalVector(UpId, up); Shader.SetGlobalVector(SideId, side); Shader.SetGlobalVector(DownId, down);
        }

        private void Lamps(float now)
        {
            for (int i = 0; i < lamps.Length; i++) { ref Lamp l = ref lamps[i]; if (!l.light.enabled) continue; float t = (now - l.born) / l.life; if (t >= 1f) { l.light.enabled = false; continue; } float k = (1f - t) * (1f - t); if (l.flicker > 0f) k *= 1f - l.flicker * Random.value; l.light.intensity = l.power * k; }
        }

        private void Chunks(float dt)
        {
            for (int i = chunks - 1; i >= 0; i--)
            {
                ref Chunk c = ref chunk[i]; c.age += dt; if (c.age >= c.life) { chunk[i] = chunk[--chunks]; continue; } c.heat = Mathf.MoveTowards(c.heat, 0f, dt * 0.45f); if (c.rest) continue;
                c.vel.y -= 12f * dt; c.vel *= 1f - 0.25f * dt; c.at += c.vel * dt; c.rot = Quaternion.AngleAxis(c.spin * dt, c.axis) * c.rot; float low = c.floor + c.size * 0.3f;
                if (c.at.y < low && c.vel.y < 0f) { c.at.y = low; c.vel.y *= c.piece == Piece.Blob ? 0f : -0.35f; c.vel.x *= 0.55f; c.vel.z *= 0.55f; c.spin *= 0.5f; if (c.vel.sqrMagnitude < 0.35f) c.rest = true; }
                if (!c.trails || c.age < c.nextTrail || c.age > 1.1f) continue; c.nextTrail = c.age + 0.03f; float k = 1f - c.age / 1.1f;
                if (c.trail == BitKind.Flame) Add(new Bit { kind = BitKind.Flame, at = c.at, vel = c.vel * 0.15f, size = c.size * 5f * (0.4f + k), life = 0.28f, color = Color.white }); else Add(new Bit { at = c.at, size = c.size * 2f, grow = c.size * 9f, life = 0.7f, color = new Color(0.16f, 0.15f, 0.14f, 0.6f * k), heat = c.heat * 0.6f, from = 0.12f, to = 0.8f });
            }
            if (chunks == 0) return; int at = 0; var rp = new RenderParams(chunkMat) { worldBounds = new Bounds(eyeAt, Vector3.one * (Far * 2.5f)), shadowCastingMode = ShadowCastingMode.Off, receiveShadows = true };
            for (int p = 0; p < 4; p++)
            {
                int first = at; for (int i = 0; i < chunks; i++)
                {
                    ref Chunk c = ref chunk[i]; if ((int)c.piece != p) continue; float s = c.size * Mathf.Clamp01((c.life - c.age) * 2.5f);
                    rawChunk[at++] = new Raw { a = new Vector4(c.at.x, c.at.y, c.at.z, s), b = new Vector4(c.rot.x, c.rot.y, c.rot.z, c.rot.w), c = new Vector4(c.color.r, c.color.g, c.color.b, c.heat), d = new Vector4(c.smooth, c.metal, c.seed, 0f) };
                }
                counts[p] = at - first; pieceProps[p].SetInt(StartId, first);
            }
            chunkBuffer.SetData(rawChunk, 0, 0, at); for (int p = 0; p < 4; p++) if (counts[p] > 0) { rp.matProps = pieceProps[p]; Graphics.RenderMeshPrimitives(rp, pieces[p], 0, counts[p]); }
        }
        private readonly int[] counts = new int[4];

        private void Marks(float now)
        {
            int n = 0;
            for (int k = 0; k < stamps.Length; k++) // 오래된 것부터 그려 새 자국이 위에 온다
            {
                ref Stamp s = ref stamps[(nextMark + k) % MaxMarks]; if (s.life <= 0f) continue; float age = now - s.born; if (age >= s.life || s.moves && s.on == null) { s.life = 0f; continue; }
                Vector3 at = s.at, up = s.normal, side = s.side; if (s.moves) { if (!s.on.gameObject.activeInHierarchy) continue; at = s.on.TransformPoint(at); up = s.on.TransformDirection(up); side = s.on.TransformDirection(side); }
                float d = Vector3.Distance(at, eyeAt), a = s.alpha * Mathf.Clamp01((s.life - age) / Mathf.Min(4f, s.life * 0.3f)) * Mathf.Clamp01(2f - d / (30f + s.half * 60f)); if (a <= 0.01f) continue; float heat = s.heat * Mathf.Exp(-age / Mathf.Max(0.05f, s.coolFor)), grow = s.growFor > 0f ? Mathf.Clamp01(age / s.growFor) : 1f;
                rawMark[n++] = new RawMark { a = new Vector4(at.x, at.y, at.z, s.half), b = new Vector4(up.x, up.y, up.z, s.deep), c = new Vector4(side.x, side.y, side.z, s.tall), d = new Vector4((int)s.mark, a, heat, 1f - (1f - grow) * (1f - grow)), e = new Vector4(s.color.r, s.color.g, s.color.b, s.wet) };
            }
            if (n == 0) return; markBuffer.SetData(rawMark, 0, 0, n); Graphics.RenderMeshPrimitives(new RenderParams(markMat) { matProps = markProps, worldBounds = new Bounds(eyeAt, Vector3.one * (Far * 2.5f)), shadowCastingMode = ShadowCastingMode.Off, receiveShadows = true }, box, 0, n);
        }
    }

    /// <summary>코드로 만드는 작은 메시: 튀는 조각 넷과 상자.</summary>
    internal static class FxMeshes
    {
        public static Mesh Box()
        {
            var m = new Mesh { name = "FxBox", hideFlags = HideFlags.HideAndDontSave }; var v = new Vector3[8]; for (int i = 0; i < 8; i++) v[i] = new Vector3((i & 1) - 0.5f, (i >> 1 & 1) - 0.5f, (i >> 2) - 0.5f);
            m.vertices = v; m.triangles = new[] { 0, 2, 1, 1, 2, 3, 4, 5, 6, 5, 7, 6, 0, 1, 4, 1, 5, 4, 2, 6, 3, 3, 6, 7, 0, 4, 2, 2, 4, 6, 1, 3, 5, 3, 7, 5 }; m.RecalculateNormals(); return m;
        }

        /// <summary>20면체를 우그러뜨린다. 살점만 둥글고 나머지는 면이 각진다.</summary>
        public static Mesh Piece(Piece kind)
        {
            const float g = 1.618f; var p = new[] { new Vector3(-1, g, 0), new Vector3(1, g, 0), new Vector3(-1, -g, 0), new Vector3(1, -g, 0), new Vector3(0, -1, g), new Vector3(0, 1, g), new Vector3(0, -1, -g), new Vector3(0, 1, -g), new Vector3(g, 0, -1), new Vector3(g, 0, 1), new Vector3(-g, 0, -1), new Vector3(-g, 0, 1) };
            int[] t = { 0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8, 3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1 };
            var r = new System.Random(11 + (int)kind); Vector3 shape = kind switch { Effects.Piece.Rock => new Vector3(0.55f, 0.42f, 0.48f), Effects.Piece.Shard => new Vector3(0.16f, 0.05f, 0.62f), Effects.Piece.Plate => new Vector3(0.5f, 0.09f, 0.42f), _ => new Vector3(0.42f, 0.34f, 0.5f) };
            for (int i = 0; i < p.Length; i++) { p[i] = Vector3.Scale(p[i].normalized * (kind == Effects.Piece.Blob ? 0.85f + 0.3f * (float)r.NextDouble() : 0.6f + 0.6f * (float)r.NextDouble()), shape); if (kind == Effects.Piece.Plate) p[i].y += p[i].x * p[i].x * 0.6f; }
            var m = new Mesh { name = "FxPiece", hideFlags = HideFlags.HideAndDontSave }; if (kind == Effects.Piece.Blob) { m.vertices = p; m.triangles = t; m.RecalculateNormals(); return m; }
            var v = new Vector3[t.Length]; var index = new int[t.Length]; for (int i = 0; i < t.Length; i++) { v[i] = p[t[i]]; index[i] = i; } m.vertices = v; m.triangles = index; m.RecalculateNormals(); return m;
        }
    }
}
