using System;
using RPG.Weapons;
using RPG.Effects;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Machines
{
    /// <summary>
    /// 구워 둔 동작(MotionData)을 부품에 재생한다. 층이 넷이라 겹쳐 틀 수 있고(위층이 이긴다), 바꿀 때는 그때 자세에서 부드럽게 넘어간다.
    /// 반복 동작은 멀거나 안 보이면 멈추고, 문처럼 끝이 있는 동작은 안 보여도 끝까지 간다. 움직이는 부품은 플레이어를 밀거나 태우고, 끼면 기다린다. 도는 동안 할당하지 않는다.
    /// 축: FBX가 들어오면 물체의 로컬 축은 Blender 로컬 축의 x를 뒤집은 것이다. 그래서 (x, y, z) → (-x, y, z), 회전은 y와 z가 거꾸로다. 맨 위 물체만 부모 축이 달라 MotionPart.move로 돌린다.
    /// </summary>
    public class PartMotion : MonoBehaviour
    {
        /// <summary>Base = Idle·Work·Walk·Fly, Hold = Open·Deploy·Start·Stop, Action = Use·Fire·Reload·Turn, Last = Break.</summary>
        public const int Base = 0, Hold = 1, Action = 2, Last = 3;

        public MotionData data;
        [Tooltip("data.parts와 같은 순서")] public Transform[] parts = Array.Empty<Transform>();
        [Tooltip("불꽃과 연기가 나는 자리")] public Transform[] points = Array.Empty<Transform>();
        public Renderer[] skins = Array.Empty<Renderer>();
        [Tooltip("움직이는 부품의 콜라이더. 비우면 플레이어를 살피지 않는다")] public Collider[] solids = Array.Empty<Collider>();
        [Tooltip("이보다 멀면 반복 동작을 멈춘다(m)")] public float range = 90f;
        [Tooltip("플레이어가 이 안에 있을 때만 끼임을 살핀다(m)")] public float reach = 4f;
        [Tooltip("다루는 것이 없는 장식: 놓이면 스스로 Idle을 튼다")] public bool idles;

        /// <summary>검사용: 안 보여도 움직인다.</summary>
        public static bool AlwaysRun { get; set; }
        /// <summary>플레이어가 끼어 멈춰 있다.</summary>
        public bool Blocked { get; private set; }
        /// <summary>동작에 적힌 신호가 날 때(종류, 자리).</summary>
        public event Action<FxCue, Vector3> Cued;
        /// <summary>켜 두면 동작에 적힌 불꽃과 불빛을 내지 않는다(근접 무기를 휘두를 때).</summary>
        public bool Quiet { get; set; }
        /// <summary>불꽃을 주황 쇠불똥 대신 작은 청백색 전기 불티로 낸다.</summary>
        public bool Cold { get; set; }
        /// <summary>동작에서 그 효과가 처음 나는 때(초). 없으면 -1.</summary>
        public float CueAt(string clip, FxCue cue) { int c = data.Find(clip); if (c < 0) return -1f; int k = Array.IndexOf(data.clips[c].cues, cue); return k < 0 ? -1f : data.clips[c].cueAt[k]; }

        private struct Layer { public int clip; public float at, before, speed; public bool on, keep; }
        private struct Pose { public Vector3 pos, scale; public Quaternion rot; }
        private readonly Layer[] layers = new Layer[4];
        private int[] map; // [동작, 부품] → 갈래 번호
        private Pose[] now, from;
        private float[] fade, fadeFor;
        private Vector3[] drive;
        private bool[] driven;
        private bool ready, still, seen = true;
        private int nextLook;
        private const float Skin = 0.03f;

        private void Awake() => Prepare();
        private void Start() { if (idles) Play("Idle", Base); }

        public void Prepare()
        {
            if (ready) return; ready = true; int n = parts.Length; now = new Pose[n]; from = new Pose[n]; fade = new float[n]; fadeFor = new float[n]; drive = new Vector3[n]; driven = new bool[n]; map = new int[data.clips.Length * n]; nextLook = Random.Range(0, 8);
            for (int c = 0; c < data.clips.Length; c++) { for (int p = 0; p < n; p++) map[c * n + p] = -1; for (int t = 0; t < data.clips[c].tracks.Length; t++) map[c * n + data.clips[c].tracks[t].part] = t; }
            for (int i = 0; i < n; i++) now[i] = new Pose { scale = Vector3.one, rot = Quaternion.identity };
        }

        // ---------- 조작 ----------
        public bool Has(string clip) => data.Find(clip) >= 0;
        public float Length(string clip) { int c = data.Find(clip); return c < 0 ? 0f : data.clips[c].length; }
        public bool Playing(int layer) => layers[layer].on;
        public bool Playing(int layer, string clip) => layers[layer].on && data.clips[layers[layer].clip].name == clip;
        /// <summary>끝이 있는 동작이 아직 움직이는 중인가.</summary>
        public bool Busy(int layer) { ref Layer l = ref layers[layer]; return l.on && !data.clips[l.clip].loop && (l.speed > 0f ? l.at < data.clips[l.clip].length : l.speed < 0f && l.at > 0f); }
        /// <summary>그 층의 진행 0~1.</summary>
        public float Phase(int layer) => layers[layer].on ? layers[layer].at / data.clips[layers[layer].clip].length : 0f;
        public void SetSpeed(int layer, float speed) => layers[layer].speed = speed;

        /// <summary>동작을 튼다. 같은 것이 그 층에 있으면 지금 자리에서 방향과 속도만 바꾼다(문을 여는 도중에 닫기). speed가 음수면 끝에서 거꾸로. keep = 끝 자세로 머문다. 없는 동작이면 false.</summary>
        public bool Play(string clip, int layer, float speed = 1f, bool keep = false, float blend = 0.2f, bool restart = false)
        {
            Prepare(); int c = data.Find(clip); if (c < 0) return false; ref Layer l = ref layers[layer]; still = false;
            if (l.on && l.clip == c && !restart) { l.speed = speed; l.keep = keep; return true; }
            Soften(l.on ? l.clip : -1, c, blend); l = new Layer { clip = c, at = speed < 0f ? data.clips[c].length : 0f, speed = speed, on = true, keep = keep }; l.before = l.at; return true;
        }

        public void Stop(int layer, float blend = 0.3f) { if (!layers[layer].on) return; Soften(layers[layer].clip, -1, blend); layers[layer].on = false; still = false; }

        /// <summary>곧바로 끝 자세로(처음부터 열려 있는 문, 접혀 있는 장비).</summary>
        public void Snap(string clip, int layer, float phase) { if (!Play(clip, layer, 0f, true, 0f, true)) return; layers[layer].at = layers[layer].before = phase * data.clips[layers[layer].clip].length; Apply(0f); }

        /// <summary>코드가 부품을 돌린다(포탑). 도, Blender 모델 축. 아래 두 층의 회전은 무시하고, 쏠 때의 반동(Action)은 얹는다.</summary>
        public void Drive(int part, Vector3 degrees) { if (!driven[part]) { driven[part] = true; Begin(part, 0f); } drive[part] = degrees; still = false; }
        public void Release(int part, float blend = 0.6f) { if (!driven[part]) return; Begin(part, blend); driven[part] = false; still = false; }
        /// <summary>지금 부품의 회전에서 한 축의 각(도, Blender 축 0~2).</summary>
        public float Angle(int part, int axis) { Quaternion q = now[part].rot; float v = axis == 0 ? q.x : axis == 1 ? -q.y : -q.z; return Mathf.DeltaAngle(0f, 2f * Mathf.Atan2(v, q.w) * Mathf.Rad2Deg); }

        /// <summary>편집기 사진과 검사: 한 동작의 한 순간. clip이 없으면 쉬는 자세.</summary>
        public void Sample(string clip, float at)
        {
            Prepare(); for (int i = 0; i < layers.Length; i++) layers[i].on = false; for (int i = 0; i < parts.Length; i++) { fade[i] = 0f; driven[i] = false; }
            int c = clip == null ? -1 : data.Find(clip); if (c >= 0) layers[0] = new Layer { clip = c, at = at, before = at, on = true, keep = true }; Apply(0f);
        }

        /// <summary>두 동작이 건드리는 부품만 지금 자세에서 넘어간다. 상관없는 부품(도는 팬)은 그대로 돈다.</summary>
        private void Soften(int old, int next, float blend)
        {
            for (int i = 0; i < parts.Length; i++) if (old >= 0 && map[old * parts.Length + i] >= 0 || next >= 0 && map[next * parts.Length + i] >= 0) Begin(i, blend);
        }
        private void Begin(int part, float blend) { from[part] = now[part]; fade[part] = fadeFor[part] = blend; }

        // ---------- 돌기 ----------
        private void Update()
        {
            if (still) return; float dt = Time.deltaTime; bool must = false, any = false, loops = false;
            for (int i = 0; i < layers.Length; i++) { any |= layers[i].on; must |= Busy(i); loops |= layers[i].on && data.clips[layers[i].clip].loop; }
            for (int i = 0; i < parts.Length; i++) must |= fade[i] > 0f || driven[i];
            if (--nextLook <= 0) { nextLook = 8; seen = Seen(); }
            if (any && !must && !seen && !AlwaysRun) return;
            Transform man = solids.Length > 0 && Man != null && (Man.transform.position - transform.position).sqrMagnitude < reach * reach ? Man.transform : null;
            for (int i = 0; i < layers.Length; i++) layers[i].before = layers[i].at;
            if (man == null) { Blocked = false; Advance(dt); Apply(dt); } else Careful(dt);
            if (!Blocked) Cues(); still = !loops && !must; Finish();
        }

        private bool Seen()
        {
            Camera cam = Camera.main; if (cam != null && (cam.transform.position - transform.position).sqrMagnitude > range * range) return false;
            for (int i = 0; i < skins.Length; i++) if (skins[i].isVisible) return true; return false;
        }

        private void Advance(float dt)
        {
            for (int i = 0; i < layers.Length; i++)
            {
                ref Layer l = ref layers[i]; if (!l.on) continue; float length = data.clips[l.clip].length;
                l.at += dt * l.speed; l.at = data.clips[l.clip].loop ? Mathf.Repeat(l.at, length) : Mathf.Clamp(l.at, 0f, length);
            }
        }

        /// <summary>끝난 동작을 내린다.</summary>
        private void Finish()
        {
            for (int i = 0; i < layers.Length; i++) { ref Layer l = ref layers[i]; if (l.on && !l.keep && !data.clips[l.clip].loop && (l.speed > 0f && l.at >= data.clips[l.clip].length || l.speed < 0f && l.at <= 0f)) Stop(i, 0.15f); }
        }

        /// <summary>자료에 있는데 이어지지 않은 부품의 이름. 다 이어져 있으면 null.</summary>
        public string Unlinked()
        {
            if (data == null) return "자료 없음"; if (parts.Length != data.parts.Length) return $"부품 {parts.Length}개, 자료 {data.parts.Length}개";
            for (int i = 0; i < parts.Length; i++) if (parts[i] == null) return data.parts[i].name; return null;
        }
        private bool broken;

        private void Apply(float dt)
        {
            int n = parts.Length; if (broken) return; for (int i = 0; i < n; i++) if (parts[i] == null) { broken = true; enabled = false; Debug.LogError($"[Motion] {name}: 부품 {Unlinked()}이(가) 이어지지 않아 움직임을 끈다", this); return; } // 프레임마다 오류를 쌓지 않게 한 번만 알린다
            for (int i = 0; i < n; i++)
            {
                Vector3 pos = Vector3.zero, scale = Vector3.one; Quaternion rot = driven[i] ? Turn(drive[i]) : Quaternion.identity;
                for (int k = 0; k < layers.Length; k++)
                {
                    if (!layers[k].on) continue; int t = map[layers[k].clip * n + i]; if (t < 0) continue; MotionTrack track = data.clips[layers[k].clip].tracks[t]; float at = layers[k].at;
                    if (track.pos.Length > 0) { Vector3 p = Value(track.posAt, track.pos, at, track.linear); pos = new Vector3(-p.x, p.y, p.z); }
                    if (track.scale.Length > 0) scale = Value(track.scaleAt, track.scale, at, track.linear);
                    if (track.rot.Length == 0) continue; Quaternion q = Turn(Value(track.rotAt, track.rot, at, track.linear));
                    if (!driven[i]) rot = q; // 코드가 돌리는 부품은 밀림만 받는다
                }
                if (fade[i] > 0f)
                {
                    fade[i] = Mathf.Max(0f, fade[i] - dt); float w = Mathf.SmoothStep(1f, 0f, fadeFor[i] > 0f ? fade[i] / fadeFor[i] : 0f);
                    pos = Vector3.Lerp(from[i].pos, pos, w); rot = Quaternion.Slerp(from[i].rot, rot, w); scale = Vector3.Lerp(from[i].scale, scale, w);
                }
                now[i].pos = pos; now[i].rot = rot; now[i].scale = scale; ref MotionPart rest = ref data.parts[i];
                parts[i].SetLocalPositionAndRotation(rest.pos + rest.move * pos * rest.unit, rest.rot * rot); parts[i].localScale = Vector3.Scale(rest.scale, scale);
            }
        }

        private static Vector3 Value(float[] at, Vector3[] keys, float t, bool linear)
        {
            if (t <= at[0]) return keys[0];
            for (int i = 1; i < at.Length; i++) if (t <= at[i]) { float k = (t - at[i - 1]) / Mathf.Max(at[i] - at[i - 1], 1e-6f); return Vector3.LerpUnclamped(keys[i - 1], keys[i], linear ? k : k * k * (3f - 2f * k)); }
            return keys[keys.Length - 1];
        }

        /// <summary>Blender의 XYZ 순서 회전(도)을 x가 뒤집힌 축의 회전으로. X를 먼저, Z를 마지막에 돌린다.</summary>
        public static Quaternion Turn(Vector3 e) => Quaternion.AngleAxis(-e.z, Vector3.forward) * Quaternion.AngleAxis(-e.y, Vector3.up) * Quaternion.AngleAxis(e.x, Vector3.right);

        // ---------- 플레이어 ----------
        private static CharacterController man;
        private static float nextFind;
        private static CapsuleCollider probe;
        public static CharacterController Man { get { if (man == null && Time.unscaledTime >= nextFind) { nextFind = Time.unscaledTime + 2f; man = FindFirstObjectByType<CharacterController>(); } return man; } }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { man = null; nextFind = 0f; probe = null; AlwaysRun = false; }

        /// <summary>움직여 보고: 딛고 선 부품이면 함께 옮기고, 닿으면 밀어내고, 그래도 끼면 움직이기 전으로 되돌리고 기다린다.</summary>
        private void Careful(float dt)
        {
            CharacterController c = Man; bool standing = c.isGrounded, moved = false; Vector3 feet = c.transform.position + Vector3.up * 0.3f, held = default; Transform floor = null;
            if (c.enabled && Physics.Raycast(feet, Vector3.down, out RaycastHit hit, 0.45f, ~0, QueryTriggerInteraction.Ignore) && Array.IndexOf(solids, hit.collider) >= 0) { floor = hit.collider.transform; held = floor.InverseTransformPoint(hit.point); }
            Vector3 stood = floor != null ? floor.TransformPoint(held) : default; Advance(dt); Apply(dt); if (!c.enabled) return; Physics.SyncTransforms();
            if (floor != null) { Vector3 d = floor.TransformPoint(held) - stood; if (d.sqrMagnitude > 1e-10f) { c.Move(d); moved = true; } }
            for (int k = 0; k < 3 && Overlap(c, out Vector3 push); k++) { c.Move(push * 1.05f); moved = true; }
            if (standing && moved) c.Move(Vector3.down * 0.05f); // isGrounded는 마지막 Move의 결과라, 태우거나 민 뒤 바닥을 다시 딛게 한다
            Blocked = Overlap(c, out Vector3 left) && left.magnitude > Skin; if (!Blocked) return;
            for (int i = 0; i < layers.Length; i++) layers[i].at = layers[i].before; Apply(0f); Physics.SyncTransforms();
        }

        /// <summary>몸과 가장 깊이 겹친 부품에서 빠져나갈 길.</summary>
        private bool Overlap(CharacterController c, out Vector3 push)
        {
            if (probe == null) { var go = new GameObject("MotionProbe") { hideFlags = HideFlags.HideAndDontSave, layer = 2 }; go.transform.position = Vector3.down * 9000f; probe = go.AddComponent<CapsuleCollider>(); probe.isTrigger = true; }
            probe.radius = c.radius; probe.height = c.height; Vector3 at = c.transform.TransformPoint(c.center); push = default; float most = 0.005f; var body = new Bounds(at, new Vector3(c.radius * 2f, c.height, c.radius * 2f));
            for (int i = 0; i < solids.Length; i++)
            {
                Collider s = solids[i]; if (!s.enabled || !s.bounds.Intersects(body)) continue; Transform t = s.transform;
                if (Physics.ComputePenetration(probe, at, Quaternion.identity, s, t.position, t.rotation, out Vector3 dir, out float deep) && deep > most) { most = deep; push = dir * deep; }
            }
            return most > 0.005f;
        }

        // ---------- 효과 ----------
        private void Cues()
        {
            for (int i = 0; i < layers.Length; i++)
            {
                ref Layer l = ref layers[i]; if (!l.on || l.speed <= 0f || l.at == l.before) continue; MotionClip c = data.clips[l.clip];
                for (int k = 0; k < c.cueAt.Length; k++)
                {
                    float t = c.cueAt[k]; bool hit = l.at > l.before ? t >= l.before && t < l.at || t >= c.length && l.at >= c.length : t >= l.before || t < l.at; if (!hit || Quiet && (c.cues[k] == FxCue.Spark || c.cues[k] == FxCue.Beep)) continue;
                    Transform p = points.Length > 0 ? points[c.cuePoint[k]] : transform; if (Cold && c.cues[k] == FxCue.Spark) Fx.Crackle(p.position, transform.up, 0.6f); else Show(c.cues[k], p.position, transform.up); Cued?.Invoke(c.cues[k], p.position);
                }
            }
        }

        public static void Show(FxCue cue, Vector3 at, Vector3 up)
        {
            WeaponFx fx = WeaponFx.I; if (cue == FxCue.Thud) WeaponSounds.Play(SoundCue.Bounce, at, 0.05f); else if (cue == FxCue.Beep) WeaponSounds.Play(SoundCue.MineArmed, at, 0.02f); if (fx == null) return;
            switch (cue)
            {
                case FxCue.Spark: Fx.Impact(at, up, SurfaceKind.Metal, 0.7f); break;
                case FxCue.Steam: Fx.Steam(at, up); break;
                case FxCue.Flash: Fx.Flash(at, 0.4f, 0.09f, Fx.Coil, 1.3f); Fx.Shine(at, 4f, 4f, 0.14f, WeaponFx.Coil); break;
                case FxCue.Thud: if (Camera.main != null && (Camera.main.transform.position - at).sqrMagnitude < 1f) break; /* 손목 단말처럼 눈앞에서 열리는 것은 소리만: 먼지가 화면을 가린다 */ Fx.Step(at, Vector3.up, SurfaceKind.Rock, 5f, 1.6f, Vector3.zero); break;
                case FxCue.Beep: fx.Flash(at, 0.07f, 0.12f, WeaponFx.Coil); break;
            }
        }
    }
}
