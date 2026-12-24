using System;
using RPG.Audio;
using RPG.Core;
using RPG.Interaction;
using RPG.Items;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 우주선의 동력로(CHR-0003). 부품을 갈아 끼우면 출력이 돌아오고 동면 장치에 전원이 들어간다. 드는 부품은 임시 값이다.
    /// 고치기 전에는 둘레의 등이 어둡게 떨린다. 고치면 reactor.repaired를 알린다.
    /// </summary>
    public class ShipReactor : MonoBehaviour, IInteractable, ISaved
    {
        [Serializable] public struct Part { public string item; public int count; }

        [Tooltip("임시 값")] public Part[] needs = { new Part { item = "part_circuit", count = 2 }, new Part { item = "part_coilpack", count = 1 } };
        public float seconds = 6f;
        public Light[] lamps = Array.Empty<Light>();
        [Tooltip("고장일 때 남는 밝기")] public float dim = 0.12f;

        public static ShipReactor I { get; private set; }
        public bool Repaired { get; private set; }
        public bool Working => left > 0f;
        private float left, clock; private float[] full; private string need, has; private float readAt;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => I = null;
        private void Awake() { I = this; full = Array.ConvertAll(lamps, l => l != null ? l.intensity : 0f); }
        private void Start() { if (Repaired && !StoryEvents.Has("reactor.repaired")) StoryEvents.Raise("reactor.repaired"); }
        private void OnDestroy() { if (I == this) I = null; }

        private bool Ready { get { if (Inventory.I == null) return false; foreach (Part p in needs) { ItemData d = ItemBook.Find(p.item); if (d == null || Inventory.I.Store.Count(d) < p.count) return false; } return true; } }
        private string Need()
        {
            if (Time.time < readAt && need != null) return need; readAt = Time.time + 0.5f; string s = ""; foreach (Part p in needs) { ItemData d = ItemBook.Find(p.item); if (d != null) s += $"{(s.Length > 0 ? ", " : "")}{d.displayName} {(Inventory.I != null ? Inventory.I.Store.Count(d) : 0)}/{p.count}"; } return need = s;
        }
        public string Prompt => Repaired ? "동력로: 작동 중" : Working ? "동력로: 부품을 갈아 끼우는 중" : (Ready ? "동력로 고치기: " : "동력로: 부품 필요. ") + Need();
        public bool CanInteract => !Repaired && !Working && Ready;
        public void Interact(Interactor interactor)
        {
            if (!CanInteract) return; foreach (Part p in needs) Inventory.I.Store.Remove(ItemBook.Find(p.item), p.count); left = seconds; readAt = 0f; Sound.Play("machine/latch", transform.position);
        }

        private void Update()
        {
            clock += Time.deltaTime;
            if (Working) { left -= Time.deltaTime; Sound.Keep(GetInstanceID(), "machine/electric_loop", transform, 0.6f); if (left <= 0f) { left = 0f; Repaired = true; Sound.Play("machine/power_on", transform.position); Hud.Notice("동력로 출력이 돌아왔다. 동면 장치에 전원이 들어간다"); StoryEvents.Raise("reactor.repaired"); } }
            for (int i = 0; i < lamps.Length; i++) if (lamps[i] != null) lamps[i].intensity = Mathf.MoveTowards(lamps[i].intensity, full[i] * (Repaired ? 1f : dim * (0.6f + 0.8f * Mathf.PerlinNoise(clock * 7f, i * 9f))), full[i] * Time.deltaTime * (Repaired ? 0.6f : 4f));
        }

        [Serializable] private struct Saved { public bool done; }
        /// <summary>고치는 도중에 저장하면 부품은 이미 들어갔으므로 고친 것으로 적는다.</summary>
        public string Capture() => JsonUtility.ToJson(new Saved { done = Repaired || Working });
        public void Restore(string state) => Repaired = JsonUtility.FromJson<Saved>(state).done;
    }
}
