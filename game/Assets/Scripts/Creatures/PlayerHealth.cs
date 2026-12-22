using RPG.Player;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 플레이어의 체력: 맞고, 잠시 뒤 저절로 낫고, 죽으면 시작 자리에서 다시 깨어난다. 붉은 테두리, 맞은 방향, 체력 막대를 임시로 IMGUI로 그린다.
    /// 플레이어 오브젝트(CharacterController가 있는 곳)에 붙인다. 생물은 PlayerHealth.I로 플레이어를 찾는다.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class PlayerHealth : MonoBehaviour, ICreatureTarget
    {
        public static PlayerHealth I { get; private set; }

        public float maxHealth = 100f;
        [Tooltip("마지막으로 맞은 뒤 낫기 시작할 때까지(초)")] public float regenDelay = 5f;
        [Tooltip("초당 낫는 양")] public float regenPerSecond = 14f;
        [Tooltip("쓰러진 뒤 다시 깨어날 때까지(초)")] public float respawnSeconds = 2.8f;

        private struct Mark { public Vector3 from; public float at, power; }
        private const float MarkSeconds = 1.4f;
        private readonly Mark[] marks = new Mark[6];
        private int nextMark, shownHealth = -1;
        private float hurtAt = float.NegativeInfinity, diedAt, flash;
        private Vector3 start, push;
        private Quaternion startTurn;
        private bool lookWasOn;
        private CharacterController controller;
        private FirstPersonController look;
        private Transform eye;
        private Texture2D edge, arc;
        private GUIStyle style;
        private string text = "";

        public float Health { get; private set; }
        public bool Dead { get; private set; }
        /// <summary>검사용: 다치지 않는다.</summary>
        public bool Invulnerable { get; set; }
        public Collider Body => controller;
        public Vector3 Feet => transform.position;
        public float BodyRadius => CreatureMover.PlayerRadius;
        public float BodyHeight => CreatureMover.PlayerHeight;
        public GameObject Thing => gameObject;
        public Vector3 Center => transform.TransformPoint(controller.center);
        public Vector3 Eye => eye != null ? eye.position : Center;
        public Vector3 Velocity => controller.velocity;
        /// <summary>보는 쪽.</summary>
        public Vector3 Looking => eye != null ? eye.forward : transform.forward;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => I = null;

        private void Awake()
        {
            I = this; useGUILayout = false; controller = GetComponent<CharacterController>(); look = GetComponent<FirstPersonController>(); Camera cam = GetComponentInChildren<Camera>(); if (cam != null) eye = cam.transform;
            Health = maxHealth; SetStart(transform.position, transform.rotation); edge = MakeEdge(128); arc = MakeArc(256, 64);
        }

        private void OnDestroy() { if (I == this) I = null; Destroy(edge); Destroy(arc); }

        /// <summary>다시 깨어날 자리.</summary>
        public void SetStart(Vector3 at, Quaternion turn) { start = at; startTurn = turn; }
        public void Heal(float amount) { if (!Dead) Health = Mathf.Min(maxHealth, Health + amount); }
        /// <summary>몸을 민다(m/s). 빠르게 줄어든다.</summary>
        public void Push(Vector3 velocity) => push = Vector3.ClampMagnitude(push + velocity, 14f);

        public void TakeDamage(in DamageInfo hit)
        {
            if (Dead || Invulnerable || hit.amount <= 0f) return;
            if (hit.source == gameObject && hit.type != DamageType.Blast) return; // 화염과 전기는 쏘는 순간 제 몸도 걸린다(Gun.Spray, Gun.Discharge). 제 폭발에는 다친다
            Health -= hit.amount; hurtAt = Time.time; flash = Mathf.Clamp01(flash + 0.25f + hit.amount / maxHealth);
            marks[nextMark] = new Mark { from = hit.source != null && hit.source != gameObject ? hit.source.transform.position : hit.point - hit.direction * 3f, at = Time.time, power = Mathf.Clamp01(0.45f + hit.amount / 40f) }; nextMark = (nextMark + 1) % marks.Length;
            if (Health > 0f) return;
            Health = 0f; Dead = true; diedAt = Time.time; push = Vector3.zero; lookWasOn = look != null && look.enabled; if (lookWasOn) look.enabled = false; // 조작과 발사가 멎는다(커서가 풀린다)
        }

        private void Update()
        {
            float now = Time.time, dt = Time.deltaTime; flash = Mathf.MoveTowards(flash, 0f, dt * 1.6f);
            if (Dead) { if (now - diedAt >= respawnSeconds) Respawn(); return; }
            if (Health < maxHealth && now - hurtAt >= regenDelay) Health = Mathf.Min(maxHealth, Health + regenPerSecond * dt);
            if (push.sqrMagnitude > 0.05f && controller.enabled) { controller.Move(push * dt); push = Vector3.Lerp(push, Vector3.zero, 1f - Mathf.Exp(-6f * dt)); }
        }

        private void Respawn()
        {
            controller.enabled = false; transform.SetPositionAndRotation(start, startTurn); controller.enabled = true; if (TryGetComponent(out StatusEffects s)) s.Clear();
            Dead = false; Health = maxHealth; flash = 0f; for (int i = 0; i < marks.Length; i++) marks[i].at = float.NegativeInfinity; if (lookWasOn) look.enabled = true;
        }

        // ---------- 화면 ----------
        private void OnGUI()
        {
            if (Event.current.type != EventType.Repaint) return; float w = Screen.width, h = Screen.height, now = Time.time, low = 1f - Health / maxHealth; Color old = GUI.color;
            float red = Mathf.Clamp01(flash * 0.8f + Mathf.InverseLerp(0.45f, 1f, low) * (0.65f + 0.2f * Mathf.Sin(now * 5f))); if (red > 0.01f) { GUI.color = new Color(0.55f, 0.02f, 0.02f, red); GUI.DrawTexture(new Rect(0, 0, w, h), edge); }
            if (Dead) { GUI.color = new Color(0f, 0f, 0f, Mathf.Clamp01((now - diedAt) / (respawnSeconds * 0.7f))); GUI.DrawTexture(new Rect(0, 0, w, h), Texture2D.whiteTexture); }
            else
            {
                Matrix4x4 matrix = GUI.matrix; var mid = new Vector2(w / 2f, h / 2f); float r = h * 0.24f; Vector3 f = transform.forward;
                for (int i = 0; i < marks.Length; i++)
                {
                    float t = (now - marks[i].at) / MarkSeconds; if (marks[i].power <= 0f || t >= 1f) continue; Vector3 to = marks[i].from - transform.position; to.y = 0f; if (to.sqrMagnitude < 0.01f) continue;
                    GUIUtility.RotateAroundPivot(Vector3.SignedAngle(f, to, Vector3.up), mid); GUI.color = new Color(0.9f, 0.12f, 0.08f, marks[i].power * (1f - t)); GUI.DrawTexture(new Rect(mid.x - r * 0.5f, mid.y - r, r, r * 0.25f), arc); GUI.matrix = matrix;
                }
                float bar = h * 0.24f, y = h - 48f; GUI.color = new Color(0f, 0f, 0f, 0.5f); GUI.DrawTexture(new Rect(30, y, bar, 10), Texture2D.whiteTexture); GUI.color = Color.Lerp(new Color(0.85f, 0.95f, 1f, 0.9f), new Color(0.95f, 0.2f, 0.12f, 0.95f), Mathf.InverseLerp(0.4f, 0.8f, low)); GUI.DrawTexture(new Rect(30, y, bar * (1f - low), 10), Texture2D.whiteTexture);
                int v = Mathf.CeilToInt(Health); if (v != shownHealth) { shownHealth = v; text = v.ToString(); } style ??= new GUIStyle(GUI.skin.label) { fontSize = Mathf.RoundToInt(h * 0.028f) }; GUI.Label(new Rect(30, y - h * 0.045f, 200, h * 0.045f), text, style);
            }
            GUI.color = old;
        }

        /// <summary>가운데는 비고 가장자리로 갈수록 짙은 테두리.</summary>
        private static Texture2D MakeEdge(int n) => Draw(n, n, (x, y) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.62f, 1.3f, Mathf.Sqrt(x * x + y * y))));
        /// <summary>맞은 쪽을 가리키는 휜 띠. 양 끝이 옅다.</summary>
        private static Texture2D MakeArc(int w, int h) => Draw(w, h, (x, y) => { float line = y - 0.55f + x * x * 0.55f; return Mathf.Clamp01(1f - Mathf.Abs(line) / 0.28f) * Mathf.Clamp01((1f - Mathf.Abs(x)) * 2f); });

        private static Texture2D Draw(int w, int h, System.Func<float, float, float> alpha)
        {
            var t = new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.DontSave }; var px = new Color32[w * h];
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) px[y * w + x] = new Color32(255, 255, 255, (byte)(255f * Mathf.Clamp01(alpha((x + 0.5f) / w * 2f - 1f, (y + 0.5f) / h * 2f - 1f))));
            t.SetPixels32(px); t.Apply(false, true); return t;
        }
    }
}
