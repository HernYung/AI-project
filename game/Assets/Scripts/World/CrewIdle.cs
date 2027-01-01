using RPG.Coop;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace RPG.World
{
    /// <summary>깨어나 배 안에서 지내는 승무원. 작업복 차림으로 서서 숨을 쉰다. 몸은 CoopBank의 것을 쓴다(사람 자료는 저장소에 없으므로 장면이 붙들지 않게 한다). 없으면 우주복 몸이다.</summary>
    public class CrewIdle : MonoBehaviour
    {
        [Tooltip("CoopBank의 번호")] public int number = 1; [Tooltip("언제나 헬멧까지 쓴 우주복 차림(개척지 사람)")] public bool suited;
        private PlayableGraph graph; private AnimationClipPlayable clip; private Transform hips, model; private float length, at, tall = 1f; private Renderer face; private Transform head, neck, armL, armR, legL, legR; private bool tied; private const float Away = 3f, ToeIn = 9f; private Quaternion headTo, neckTo, gaze = Quaternion.identity;

        private void OnEnable()
        {
            CoopBank b = CoopBank.I; if (b == null || model != null) return; bool bare = !suited && number < b.bare.Length && b.bare[number] != null; bool loose = dress >= 0 ? dress > 0 : (number + (DayCycle.I != null ? DayCycle.I.Day : 0)) % 2 == 0; /* 날마다 번갈아 묶고 다닌다 */ GameObject from = bare ? b.Bare(number, loose) : number < b.bodies.Length ? b.bodies[number] : null; if (from == null) return;
            model = Instantiate(from, transform, false).transform; tall = bare ? b.bareHips[number] : b.hips[number]; foreach (Transform t in model.GetComponentsInChildren<Transform>(true)) if (t.name == "Hips") hips = t; else if (t.name == "Head") head = t; else if (t.name == "Neck") neck = t; else if (t.name == "UpperArm_L") armL = t; else if (t.name == "UpperArm_R") armR = t; else if (t.name == "UpperLeg_L") legL = t; else if (t.name == "UpperLeg_R") legR = t; tied = bare && loose; if (head != null) { Quaternion back = Quaternion.Inverse(transform.rotation); headTo = back * head.rotation; if (neck != null) neckTo = back * neck.rotation; } gaze = Quaternion.identity; face = model.GetComponentInChildren<Renderer>();
            CoopBank.Motion m = System.Array.Find(b.motions, x => x.name == "Idle"); if (m == null) return; length = m.clip.length; at = number * 1.37f % length; graph = PlayableGraph.Create("CrewIdle"); graph.SetTimeUpdateMode(DirectorUpdateMode.Manual); clip = AnimationClipPlayable.Create(graph, m.clip); clip.SetSpeed(0);
            AnimationPlayableOutput.Create(graph, "Crew", model.GetComponentInChildren<Animator>()).SetSourcePlayable(clip); graph.Play(); Pose();
        }
        private int dress = -1;
        /// <summary>옷차림을 정해 다시 세운다: 1 = 허리에 묶음, 0 = 다 입음.</summary>
        public void Wear(int how) { dress = how; if (graph.IsValid()) graph.Destroy(); if (model != null) { model.gameObject.SetActive(false); Destroy(model.gameObject); model = null; } OnEnable(); }
        private void OnDestroy() { if (graph.IsValid()) graph.Destroy(); }
        private void LateUpdate() { if (graph.IsValid() && (face == null || face.isVisible)) { at = Mathf.Repeat(at + Time.deltaTime, length); Pose(); } }
        private void Pose() { clip.SetTime(at); graph.Evaluate(0f); if (hips != null) hips.localPosition *= tall; Toe(legL); Toe(legR); if (tied) { Spread(armL); Spread(armR); } Look(); }
        /// <summary>서 있는 동작의 발끝이 너무 벌어져 다리를 안쪽으로 조금 돌린다.</summary>
        private void Toe(Transform leg) { if (leg != null) leg.rotation = Quaternion.AngleAxis(-Mathf.Sign(transform.InverseTransformPoint(leg.position).x) * ToeIn, transform.up) * leg.rotation; }
        /// <summary>허리에 묶은 옷만큼 팔을 몸에서 뗀다.</summary>
        private void Spread(Transform arm) { if (arm != null) arm.rotation = Quaternion.AngleAxis(Mathf.Sign(transform.InverseTransformPoint(arm.position).x) * Away, transform.forward) * arm.rotation; }
        /// <summary>고개를 들어 앞을 본다. 사람이 가까이 앞에 오면 그쪽을 본다(좌우 55도, 위아래 25도까지).</summary>
        private void Look()
        {
            if (head == null) return; Quaternion want = Quaternion.identity; Camera eye = Camera.main;
            if (eye != null)
            {
                Vector3 to = transform.InverseTransformDirection(eye.transform.position - head.position - transform.up * 0.06f); float side = Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg, up = Mathf.Atan2(to.y, new Vector2(to.x, to.z).magnitude) * Mathf.Rad2Deg;
                if (to.magnitude < 3.5f && Mathf.Abs(side) < 85f) want = Quaternion.Euler(-Mathf.Clamp(up, -25f, 25f), Mathf.Clamp(side, -55f, 55f), 0f);
            }
            gaze = Quaternion.Slerp(gaze, want, 1f - Mathf.Exp(-3.5f * Time.deltaTime)); Quaternion body = transform.rotation, half = Quaternion.Slerp(Quaternion.identity, gaze, 0.4f);
            if (neck != null) neck.rotation = Quaternion.Slerp(neck.rotation, body * half * neckTo, 0.6f); head.rotation = Quaternion.Slerp(head.rotation, body * gaze * headTo, 0.85f);
        }
    }
}
