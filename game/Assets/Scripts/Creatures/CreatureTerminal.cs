using RPG.Interaction;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>생물 시험장의 부르기 단추: 바라보고 E를 누르면 정한 자리에 그 종이 나온다. data가 비었으면 모두 치운다.</summary>
    public class CreatureTerminal : MonoBehaviour, IInteractable
    {
        public CreatureData data;
        public Transform spot;
        [Tooltip("무리로 부른다")] public bool pack;

        public string Prompt => data == null ? "모두 치우기" : pack ? $"{data.displayName} 무리 부르기" : $"{data.displayName} 부르기";
        public bool CanInteract => true;

        private void Awake() => Creature.ShowNumbers = true;

        public void Interact(Interactor interactor)
        {
            if (data == null) { for (int i = CreatureWorld.All.Count - 1; i >= 0; i--) Destroy(CreatureWorld.All[i].gameObject); return; }
            int n = pack ? Mathf.Max(3, data.pack.y) : 1, id = n > 1 ? CreatureWorld.NewPack() : 0; float yaw = Quaternion.LookRotation(transform.position - spot.position).eulerAngles.y;
            for (int i = 0; i < n; i++) { Vector2 r = Random.insideUnitCircle * (n > 1 ? 2f + data.radius * n : 0f); CreatureWorld.Spawn(data, spot.position + new Vector3(r.x, 0f, r.y), yaw, id); }
        }
    }
}
