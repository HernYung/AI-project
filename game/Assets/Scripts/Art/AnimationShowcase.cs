using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace RPG.Art
{
    /// <summary>
    /// 리깅된 모델의 동작 클립을 차례로 재생하는 시험용 컴포넌트.
    /// Animator Controller 없이 PlayableGraph로 바로 돌린다(인간형 아바타, 일반 리그 모두).
    ///
    /// 쓰는 법: 모델 루트(Animator가 있는 오브젝트)에 붙이고 clips에 FBX 안의 클립을 넣는다.
    /// 반복 클립(대기, 걷기, 주행 등)은 holdSeconds 동안 되풀이하고, 한 번짜리(공격, 사망 등)는 한 번 재생한다.
    /// 클립 사이는 blendSeconds만큼 섞는다. 화면 왼쪽 위에 지금 동작 이름을 띄울 수 있다.
    /// art/rigged_v2/README.md 참고.
    /// </summary>
    [RequireComponent(typeof(Animator))]
    public class AnimationShowcase : MonoBehaviour
    {
        [Tooltip("차례로 재생할 클립")]
        public AnimationClip[] clips;

        [Tooltip("반복 클립을 몇 초 동안 보여줄지")]
        public float holdSeconds = 4f;

        [Tooltip("다음 클립으로 넘어갈 때 섞는 시간")]
        public float blendSeconds = 0.25f;

        [Tooltip("한 번짜리 클립이 끝난 뒤 멈춰 보여줄 시간")]
        public float pauseAfterOneShot = 0.8f;

        [Tooltip("화면에 동작 이름 표시")]
        public bool showLabel = true;

        [Tooltip("켜면 걷기·달리기에서 모델이 실제로 앞으로 나간다. 시험 줄에서는 제자리가 보기 좋다.")]
        public bool applyRootMotion = false;

        private PlayableGraph _graph;
        private AnimationMixerPlayable _mixer;
        private int _index;
        private int _prev = -1;
        private float _clipTime;
        private float _blend;

        private void OnEnable()
        {
            if (clips == null || clips.Length == 0)
            {
                Debug.LogWarning($"{name}: AnimationShowcase에 클립이 없다.", this);
                enabled = false;
                return;
            }

            _graph = PlayableGraph.Create($"{name}_Showcase");
            _graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            var animator = GetComponent<Animator>();
            animator.applyRootMotion = applyRootMotion;
            var output = AnimationPlayableOutput.Create(_graph, "Animation", animator);
            _mixer = AnimationMixerPlayable.Create(_graph, clips.Length);
            output.SetSourcePlayable(_mixer);
            for (int i = 0; i < clips.Length; i++)
            {
                var p = AnimationClipPlayable.Create(_graph, clips[i]);
                p.SetApplyFootIK(false);
                _graph.Connect(p, 0, _mixer, i);
                _mixer.SetInputWeight(i, 0f);
            }
            _index = 0;
            _mixer.SetInputWeight(0, 1f);
            _graph.Play();
        }

        private void OnDisable()
        {
            if (_graph.IsValid()) _graph.Destroy();
        }

        private void Update()
        {
            if (!_graph.IsValid()) return;
            float dt = Time.deltaTime;
            AnimationClip clip = clips[_index];
            bool loop = clip.isLooping;

            // 지금 클립 시간: 반복은 되감고, 한 번짜리는 끝에서 멈춘다
            _clipTime += dt;
            float t = loop ? Mathf.Repeat(_clipTime, Mathf.Max(clip.length, 0.01f)) : Mathf.Min(_clipTime, clip.length);
            _mixer.GetInput(_index).SetTime(t);

            // 섞기
            if (_prev >= 0)
            {
                _blend += blendSeconds > 0f ? dt / blendSeconds : 1f;
                float w = Mathf.Clamp01(_blend);
                _mixer.SetInputWeight(_index, w);
                _mixer.SetInputWeight(_prev, 1f - w);
                if (w >= 1f) _prev = -1;
            }

            float showFor = loop ? holdSeconds : clip.length + pauseAfterOneShot;
            if (_clipTime >= showFor && clips.Length > 1) Next();

            _graph.Evaluate(0f);
        }

        private void Next()
        {
            if (_prev >= 0) _mixer.SetInputWeight(_prev, 0f);
            _prev = _index;
            _index = (_index + 1) % clips.Length;
            _clipTime = 0f;
            _blend = 0f;
            _mixer.GetInput(_index).SetTime(0);
            _mixer.SetInputWeight(_index, 0f);
        }

        private void OnGUI()
        {
            if (!showLabel || clips == null || clips.Length == 0) return;
            var cam = Camera.main;
            if (cam == null) return;
            Vector3 sp = cam.WorldToScreenPoint(transform.position + Vector3.up * 0.2f);
            if (sp.z < 0f) return;
            string label = $"{name} · {clips[_index].name}";
            GUI.Label(new Rect(sp.x - 90f, Screen.height - sp.y, 180f, 22f), label);
        }
    }
}
