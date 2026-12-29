using System;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 내려다보면 보이는 제 몸. 눈보다 조금 뒤에 서서 걷기·달리기·앉기·뛰기를 섞어 튼다. 그림자는 Shadow 메시만 진다.
    /// 옆이나 뒤로 빨리 갈 때는 다리를 가는 쪽으로 돌리고 몸통은 보는 쪽에 둔다. 몸통이 숙여 눈을 가리면 세우고, 그래도 가까우면 물린다.
    /// </summary>
    [DefaultExecutionOrder(50)]
    public class PlayerBody : MonoBehaviour
    {
        private enum Do { Idle, Walk, WalkBack, StrafeL, StrafeR, Run, Sprint, TurnL, TurnR, CrouchIdle, CrouchWalk, JumpStart, JumpAir, JumpLand }
        private static readonly string[] Names = Enum.GetNames(typeof(Do));
        private static readonly float[] Speeds = { 0f, 1.4f, 1.1f, 0.62f, 0.62f, 3.6f, 6.5f, 90f, 90f, 0f, 0.8f, 0f, 0f, 0f }; // 자료에 빠르기가 없을 때
        private const float LeapAt = 0.27f, TurnFrom = 35f, MostTwist = 65f, MostRate = 1.35f, MostStride = 1.3f, HeavyBeat = 0.8f; /* HeavyBeat = 강화복이 달릴 때 박자를 늦추는 몫. 그만큼 보폭이 길어진다 */ // LeapAt = JumpStart에서 발이 땅을 떠나는 때

        public bool Shown { get; private set; } = true;
        public Transform Root => root;
        /// <summary>목의 자리(플레이어 기준). 검사가 눈을 가리는지 본다.</summary>
        /// <summary>몸을 바닥까지 내린 거리(m). 이동용 캡슐은 접촉 여유(skinWidth)만큼, 비탈에서는 둥근 바닥만큼 더 떠 있다.</summary>
        public float Drop { get; private set; }
        public Vector3 Neck => transform.InverseTransformPoint(neck.position);
        public bool Has(string motion) { int i = Array.IndexOf(Names, motion); return i >= 0 && has[i]; }
        public float Weight(string motion) => weight[Array.IndexOf(Names, motion)];

        private readonly bool[] has = new bool[Names.Length];
        private readonly float[] weight = new float[Names.Length], want = new float[Names.Length], length = new float[Names.Length], speed = new float[Names.Length], at = new float[Names.Length];
        private readonly AnimationClipPlayable[] clips = new AnimationClipPlayable[Names.Length];
        private PlayerView view;
        private ViewBank bank;
        private Transform root, hips, spine, chest, neck;
        private readonly Transform[] thighs = new Transform[2], feet = new Transform[2];
        private float stride = 1f, beatNow;
        private Renderer[] skins;
        private PlayableGraph graph;
        private AnimationMixerPlayable mixer;
        private float step, air, landed = 9f, leap = 9f, yaw, lastYaw, fall, pushBack, pushDown;
        private bool turning, back, flying;

        public void Setup(PlayerView v)
        {
            view = v; bank = v.Bank; if (bank.body == null) { enabled = false; return; } BodySuit.Changed -= Swap; BodySuit.Changed += Swap; PowerSuit.Changed -= Swap; PowerSuit.Changed += Swap; plated = Plated; bare = Bared;
            root = Instantiate(plated ? bank.armorBody : bare ? bank.bareBody : bank.body, transform, false).transform; root.name = "Body"; skins = root.GetComponentsInChildren<Renderer>(true);
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) { if (t.name == "Hips") hips = t; else if (t.name == "Spine") spine = t; else if (t.name == "Neck") neck = t; else if (t.name == "UpperLeg_L") thighs[0] = t; else if (t.name == "UpperLeg_R") thighs[1] = t; else if (t.name == "Foot_L") feet[0] = t; else if (t.name == "Foot_R") feet[1] = t; } if (neck != null) for (Transform t = neck.parent; t != null && t != spine; t = t.parent) chest = t; // Chest라는 메시도 있어 이름 대신 목에서 거슬러 찾는다
            var animator = root.GetComponentInChildren<Animator>(); if (hips == null || spine == null || chest == null || neck == null || animator == null) { Debug.LogError("[View] 몸 프리팹에 뼈나 Animator가 없다. ViewSetup을 다시 돌린다"); Destroy(root.gameObject); root = null; enabled = false; return; }
            graph = PlayableGraph.Create("PlayerBody"); graph.SetTimeUpdateMode(DirectorUpdateMode.Manual); mixer = AnimationMixerPlayable.Create(graph, Names.Length);
            for (int i = 0; i < Names.Length; i++)
            {
                ViewBank.Motion m = Find(Names[i]); if (m == null && i == 0) m = Find("Stand"); if (m == null) continue;
                has[i] = true; length[i] = Mathf.Max(0.05f, m.clip.length); speed[i] = m.speed > 0f ? m.speed : Speeds[i]; clips[i] = AnimationClipPlayable.Create(graph, m.clip); clips[i].SetSpeed(0); graph.Connect(clips[i], 0, mixer, i);
            }
            if (has[0]) { weight[0] = 1f; mixer.SetInputWeight(0, 1f); } AnimationPlayableOutput.Create(graph, "Body", animator).SetSourcePlayable(mixer); graph.Play(); lastYaw = transform.eulerAngles.y;
        }
        private ViewBank.Motion Find(string n) { foreach (ViewBank.Motion m in plated ? bank.armorMotions : bank.motions) if (m.name == n && m.clip != null) return m; return null; }
        private void OnDestroy() { BodySuit.Changed -= Swap; PowerSuit.Changed -= Swap; if (graph.IsValid()) graph.Destroy(); }
        private bool bare, plated;
        private bool Plated => PowerSuit.Worn && bank.armorBody != null;
        private bool Bared => !Plated && !BodySuit.Worn && bank.bareBody != null;
        /// <summary>우주복을 입거나 벗었다: 몸을 바꿔 세운다.</summary>
        private void Swap()
        {
            if (view == null || bank == null || Bared == bare && Plated == plated) return; if (graph.IsValid()) graph.Destroy(); if (root != null) { root.gameObject.SetActive(false); Destroy(root.gameObject); }
            root = hips = spine = chest = neck = null; Array.Clear(weight, 0, weight.Length); Array.Clear(at, 0, at.Length); Array.Clear(has, 0, has.Length); Shown = true; Setup(view);
        }
        private void OnDisable() { if (root != null) Show(false); }

        private void Show(bool on) { Shown = on; foreach (Renderer r in skins) if (r != null) r.enabled = on; }

        private void LateUpdate()
        {
            bool on = view.OnFoot; if (on != Shown) { Show(on); lastYaw = transform.eulerAngles.y; yaw = 0f; turning = false; } if (!on) return;
            float dt = Mathf.Min(Time.deltaTime, 0.1f); Vector3 v = view.Velocity, go = transform.InverseTransformDirection(new Vector3(v.x, 0f, v.z)), eye = view.Eye.localPosition; float pace = new Vector2(go.x, go.z).magnitude, low = Mathf.InverseLerp(1.6f, 1.1f, eye.y - (plated ? PowerSuit.Rise : 0f)); // 눈이 내려온 만큼 앉는다
            Ground(v.y, dt); Face(go, pace, dt); Mix(go, pace, low, dt);
            root.localRotation = Quaternion.Euler(0f, yaw, 0f); Settle(dt); root.localPosition = new Vector3(0f, -Drop, eye.z - (plated ? bank.armorBack : bank.bodyBack)); graph.Evaluate(0f); if (bare) hips.localPosition *= bank.bareHips; Stretch(); Straighten(eye, dt);
        }

        /// <summary>눈과 충돌은 그대로 두고 보이는 몸만 바닥에 내려놓는다.</summary>
        private void Settle(float dt)
        {
            float gap = !view.Grounded ? 0f : Physics.Raycast(transform.position + Vector3.up * 0.5f, Vector3.down, out RaycastHit floor, 1f, ~0, QueryTriggerInteraction.Ignore) ? Mathf.Clamp(floor.distance - 0.5f, 0f, 0.16f) : Drop; Drop = Mathf.Lerp(Drop, gap, 1f - Mathf.Exp(-20f * dt));
        }

        private void Ground(float rise, float dt)
        {
            bool down = view.Grounded; air = down ? 0f : air + dt; leap += dt; landed += dt; if (!down) fall = Mathf.Max(fall, -rise);
            if (!flying && (air > 0.12f || air > 0f && rise > 1.5f)) { flying = true; leap = rise > 1.5f ? LeapAt : 9f; } // 계단을 내려갈 때는 뜬 것으로 치지 않는다
            else if (down) { if (flying) { flying = false; landed = fall > 2.5f ? 0f : 9f; } fall = 0f; }
        }

        /// <summary>발이 향하는 쪽. 서 있으면 시점이 35도 넘게 돌아갔을 때 따라 돌고, 걸으면 가는 쪽으로 튼다.</summary>
        private void Face(Vector3 go, float pace, float dt)
        {
            float now = transform.eulerAngles.y; yaw = Mathf.DeltaAngle(0f, yaw - Mathf.DeltaAngle(lastYaw, now)); lastYaw = now;
            if (pace > 0.3f)
            {
                turning = false; float dir = Mathf.Atan2(go.x, go.z) * Mathf.Rad2Deg; back = Mathf.Abs(dir) > (back ? 80f : 100f); if (back) dir = Mathf.DeltaAngle(180f, dir);
                yaw = Mathf.MoveTowards(yaw, Mathf.Clamp(dir, -MostTwist, MostTwist) * Mathf.InverseLerp(1f, 2.2f, pace), 420f * dt); return;
            }
            back = false; if (Mathf.Abs(yaw) > TurnFrom) turning = true; else if (Mathf.Abs(yaw) < 3f) turning = false; if (turning) yaw = Mathf.MoveTowards(yaw, 0f, Mathf.Max(110f, Mathf.Abs(yaw) * 4f) * dt); yaw = Mathf.Clamp(yaw, -80f, 80f);
        }

        private void Mix(Vector3 go, float pace, float low, float dt)
        {
            Array.Clear(want, 0, want.Length); float rate = 0f, reach = 1f; // rate = 1초에 도는 걸음 바퀴
            if (flying) { float s = has[(int)Do.JumpStart] ? Mathf.Clamp01((length[(int)Do.JumpStart] - leap) / 0.08f) : 0f; Want(Do.JumpStart, s); Want(Do.JumpAir, 1f - s); }
            else
            {
                float move = Mathf.InverseLerp(0.15f, 0.9f, pace), slow = Mathf.InverseLerp(2.2f, 1f, pace), side = pace > 0.1f ? Mathf.Abs(go.x) / pace * slow : 0f, stand = 1f - move, land = has[(int)Do.JumpLand] ? (1f - move * 0.8f) * Mathf.Clamp01((length[(int)Do.JumpLand] - landed) / 0.25f) : 0f, rest = 1f - land;
                Want(Do.JumpLand, land); Want(turning ? yaw > 0f ? Do.TurnL : Do.TurnR : Do.Idle, stand * rest * (1f - low)); Want(Do.CrouchIdle, stand * rest * low); Want(Do.CrouchWalk, move * rest * low); move *= rest * (1f - low);
                Want(go.x < 0f ? Do.StrafeL : Do.StrafeR, move * side); move *= 1f - side; if (back) { Want(Do.WalkBack, move * slow); move *= 1f - slow; }
                const float most = MostRate * MostStride; float w = Of(Do.Walk), r = Of(Do.Run), q = Of(Do.Sprint), run = Mathf.InverseLerp(w, r, pace), dash = plated ? Mathf.InverseLerp(r, q, pace) : Mathf.InverseLerp(r * most, q * most, pace), beat = plated ? Mathf.Lerp(1f, HeavyBeat, run) : 1f, heavy = pace / Mathf.Max(0.1f, run < 1f ? Mathf.Lerp(w, r, run) : Mathf.Lerp(r, q, dash)) * beat; /* 재생과 보폭으로 따라갈 수 있는 데까지는 달리기로 */ Want(Do.Walk, move * (1f - run)); Want(Do.Run, move * run * (1f - dash)); Want(Do.Sprint, move * dash);
                for (int i = 1; i <= (int)Do.CrouchWalk; i++)
                {
                    if (want[i] <= 0f || length[i] <= 0f) continue; bool turn = i == (int)Do.TurnL || i == (int)Do.TurnR; float fast = turn ? 1.2f : speed[i] > 0f ? pace / speed[i] : 0f; // 동작보다 빨리 가면 다리를 더 재게 놀리다가, 넘치는 만큼은 보폭으로 메운다
                    if (plated && (i == (int)Do.Walk || i == (int)Do.Run || i == (int)Do.Sprint)) { reach += want[i] * (1f / beat - 1f); rate += want[i] * Mathf.Clamp(heavy, 0.5f, MostRate) / length[i]; continue; }
                    if (!turn && fast > MostRate) reach += want[i] * (Mathf.Min(fast / MostRate, MostStride) - 1f); rate += want[i] * (fast > 0f ? Mathf.Clamp(fast, 0.5f, MostRate) : 0f) / length[i];
                }
            }
            beatNow = rate * 2f; step = Mathf.Repeat(step + (back && pace > 1.6f ? -rate : rate) * dt, 1f); float soft = 1f - Mathf.Exp(-(flying || landed < 0.1f ? 22f : 11f) * dt), sum = 0f; stride = Mathf.Lerp(stride, reach, soft); // 뒤로 빨리 갈 때는 달리기를 거꾸로 튼다
            for (int i = 0; i < want.Length; i++) { if (!has[i]) continue; weight[i] = Mathf.Lerp(weight[i], want[i], soft); if (weight[i] < 0.001f) weight[i] = 0f; sum += weight[i]; }
            for (int i = 0; i < want.Length; i++)
            {
                if (!has[i]) continue; mixer.SetInputWeight(i, sum > 0f ? weight[i] / sum : i == 0 ? 1f : 0f); if (weight[i] <= 0f) { at[i] = 0f; continue; }
                switch ((Do)i)
                {
                    case Do.Idle: case Do.CrouchIdle: case Do.JumpAir: at[i] = Mathf.Repeat(at[i] + dt, length[i]); break;
                    case Do.JumpStart: at[i] = Mathf.Min(leap, length[i]); break;
                    case Do.JumpLand: at[i] = Mathf.Min(landed, length[i]); break;
                    default: at[i] = step * length[i]; break;
                }
                clips[i].SetTime(at[i]);
            }
        }
        /// <summary>엉덩이에서 다리가 앞뒤로 벌어지는 각을 stride배로 늘린다. 다리 길이는 그대로다.</summary>
        private void Stretch()
        {
            if (stride < 1.01f) return; Vector3 up = root.up, ahead = root.forward, right = root.right;
            for (int i = 0; i < 2; i++)
            {
                if (thighs[i] == null || feet[i] == null) continue; Vector3 d = feet[i].position - thighs[i].position; float out_ = Vector3.Dot(d, ahead), down = -Vector3.Dot(d, up); if (down < 0.2f) continue;
                thighs[i].rotation = Quaternion.AngleAxis((Mathf.Atan2(out_, down) - Mathf.Atan2(out_ * stride, down)) * Mathf.Rad2Deg, right) * thighs[i].rotation;
            }
        }
        /// <summary>그 속도로 앞으로 갈 때 1초에 몇 걸음 딛는가(점검용).</summary>
        public float Beat(float pace) { Mix(Vector3.forward * pace, pace, 0f, 0f); return beatNow; }
        private float Of(Do d) => speed[(int)d] > 0f ? speed[(int)d] : Speeds[(int)d];
        /// <summary>없는 동작의 몫은 비슷한 동작이나 서 있기로 간다.</summary>
        private void Want(Do d, float w) { int i = (int)d; if (!has[i]) i = d == Do.Sprint && has[(int)Do.Run] ? (int)Do.Run : d == Do.Run && has[(int)Do.Walk] ? (int)Do.Walk : 0; want[i] += w; }

        private void Straighten(Vector3 eye, float dt)
        {
            Vector3 up = transform.up, right = transform.right, ahead = transform.forward; Quaternion half = Quaternion.AngleAxis(-yaw * 0.45f, up); spine.rotation = half * spine.rotation; chest.rotation = half * chest.rotation; // 몸통은 보는 쪽으로
            Vector3 d = neck.position - hips.position; float lean = Mathf.Atan2(Vector3.Dot(d, ahead), Vector3.Dot(d, up)) * Mathf.Rad2Deg; if (lean > bank.mostLean) spine.rotation = Quaternion.AngleAxis(bank.mostLean - lean, right) * spine.rotation;
            Vector3 n = transform.InverseTransformPoint(neck.position); float k = 1f - Mathf.Exp(-18f * dt); pushBack = Mathf.Lerp(pushBack, Mathf.Clamp(eye.z - bank.neckBack - n.z, -0.3f, 0f), k); pushDown = Mathf.Lerp(pushDown, Mathf.Clamp(eye.y - bank.neckBelow - n.y, -0.35f, 0f), k); root.localPosition += new Vector3(0f, pushDown, pushBack);
        }
    }
}
