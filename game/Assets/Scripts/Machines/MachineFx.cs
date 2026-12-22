using RPG.Effects;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>기계가 내는 빛: 일하는 동안 서는 보호막, 홀로그램으로 보이는 부품. 보호막은 보이기만 한다(막는 규칙은 아직 없다). MachineCatalog가 붙인다.</summary>
    public class MachineFx : MonoBehaviour
    {
        public Machine machine;
        [Tooltip("보호막 반지름(m). 0이면 없다")] public float shield;
        [Tooltip("보호막 한가운데(이 물체 기준)")] public Vector3 center;
        [Tooltip("홀로그램 재질로 바꿔 보일 부품")] public GameObject hologram;
        [ColorUsage(false, true)] public Color color = new Color(0.25f, 1.3f, 1.8f);

        /// <summary>보호막이 서 있는가.</summary>
        public bool Shielded => dome != null && dome.On;
        private ShieldFx dome;

        private void Start() { if (hologram != null) SurfaceFx.On(hologram).Holo(true, color); }

        private void Update() // 불러온 상태는 알림이 없어 직접 본다
        {
            bool on = shield > 0f && machine.Now == Machine.State.Working; if (on == Shielded) return; if (dome == null) dome = ShieldFx.Make(transform, center, shield); if (dome != null) dome.On = on;
        }
    }
}
