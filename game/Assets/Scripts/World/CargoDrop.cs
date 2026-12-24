using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 이야기의 어느 일이 있은 뒤에 나타나는 화물. 동력로를 고치면 배의 하역 장치가 새 차량을 밖에 내려놓는다(임시 설정).
    /// 플레이어가 보고 있지 않거나 멀 때 나타난다. 감춘 동안에도 저장에는 들어간다.
    /// </summary>
    public class CargoDrop : MonoBehaviour
    {
        public string need = "reactor.repaired";
        public GameObject[] items = System.Array.Empty<GameObject>();
        [TextArea] public string note = "하역 장치가 차량을 배 옆에 내려놓았다";
        public bool Done { get; private set; }
        private float next;

        private void Start() { if (StoryEvents.Has(need)) Show(); else foreach (GameObject g in items) g.SetActive(false); }

        private void Update()
        {
            if (Done || Time.time < next) return; next = Time.time + 1f; if (!StoryEvents.Has(need)) return; Camera eye = Camera.main;
            foreach (GameObject g in items) if (eye != null) { Vector3 to = g.transform.position - eye.transform.position; if (to.magnitude < 160f && Vector3.Dot(to.normalized, eye.transform.forward) > 0.35f && !Physics.Linecast(eye.transform.position, g.transform.position + Vector3.up * 2f, ~0, QueryTriggerInteraction.Ignore)) return; }
            Show(); Hud.Notice(note, false, 6f);
        }
        private void Show() { Done = true; foreach (GameObject g in items) g.SetActive(true); }
    }
}
