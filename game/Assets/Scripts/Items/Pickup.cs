using RPG.Interaction;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>바닥에 놓인 물건. 물리로 구르고, 바라보고 E로 줍는다. ItemCatalog가 만든 Resources/Items/World 프리팹에 붙어 있다.</summary>
    [RequireComponent(typeof(Rigidbody))]
    public class Pickup : MonoBehaviour, IInteractable
    {
        [SerializeField] private ItemData item;
        [SerializeField] private int count = 1;
        public Stack Stack { get; private set; }
        /// <summary>제작기 위처럼 아직 줍지 못하게 할 때.</summary>
        public bool Locked { get; set; }
        private string sayTake, sayHeavy;
        private int saidCount = -1;

        public void Configure(ItemData i, int n) { item = i; count = n; }
        private void Awake() { if (Stack == null && item != null) Set(new Stack(item, count)); }
        public void Set(Stack s) { Stack = s; saidCount = -1; GetComponent<Rigidbody>().mass = Mathf.Clamp(s.Weight, 0.2f, 60f); }

        private void Say() { if (saidCount == Stack.count) return; saidCount = Stack.count; string n = Stack.count > 1 ? $"{Stack.item.displayName} {Stack.count}개" : Stack.item.displayName; sayTake = n + ": 줍기"; sayHeavy = n + ": 무거워서 더 들 수 없다"; }
        public string Prompt { get { if (Stack == null) return ""; Say(); return Inventory.I == null || Inventory.I.CanTake(Stack) ? sayTake : sayHeavy; } }
        public bool CanInteract => !Locked && Stack != null && Inventory.I != null && Inventory.I.CanTake(Stack);
        public void Interact(Interactor interactor) { if (interactor != null && interactor.TryGetComponent(out Inventory bag)) TakeInto(bag); }
        /// <summary>들 수 있는 만큼 줍는다. 다 주우면 사라진다.</summary>
        public void TakeInto(Inventory bag) { if (Locked || Stack == null) return; bag.Take(Stack); if (Stack.count <= 0) { Stack = null; Destroy(gameObject); } }

        public static Pickup Spawn(ItemData item, int count, Vector3 at, Vector3 velocity) => Spawn(new Stack(item, count), at, Quaternion.Euler(0f, Random.value * 360f, 0f), velocity);
        /// <summary>물건을 세상에 내놓는다. at = 물건 한가운데.</summary>
        public static Pickup Spawn(Stack s, Vector3 at, Quaternion turn, Vector3 velocity)
        {
            GameObject prefab = s.item.WorldPrefab; if (prefab == null) { Debug.LogError($"[Item] {s.item.id}: 바닥에 놓을 프리팹이 없다. 물건 목록을 다시 만든다"); return null; }
            GameObject go = Instantiate(prefab, at, turn); go.name = s.item.id; var p = go.GetComponent<Pickup>(); p.Set(s); var box = go.GetComponent<BoxCollider>(); go.transform.position = at - turn * box.center;
            var body = go.GetComponent<Rigidbody>(); body.position = go.transform.position; body.linearVelocity = velocity; body.angularVelocity = Random.insideUnitSphere * velocity.magnitude; return p;
        }
    }
}
