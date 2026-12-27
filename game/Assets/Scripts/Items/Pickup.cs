using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Interaction;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Items
{
    /// <summary>바닥에 놓인 물건. 물리로 구르고, 바라보고 E로 줍는다. ItemCatalog가 만든 Resources/Items/World 프리팹에 붙어 있다.</summary>
    [RequireComponent(typeof(Rigidbody))]
    public class Pickup : MonoBehaviour, IInteractable, ISaved
    {
        [SerializeField] private ItemData item;
        [SerializeField] private int count = 1;
        public Stack Stack { get; private set; }
        /// <summary>제작기 위처럼 아직 줍지 못하게 할 때.</summary>
        public bool Locked { get; set; }
        private string sayTake, sayHeavy;
        private int saidCount = -1;

        // ---------- 저장: 장면에 놓인 것은 제 ID로, 생겨난 것(Loose)은 WorldState가 목록째 ----------
        [Serializable] public class Saved { public SavedStack stack; public Vector3 at; public Quaternion turn; public bool set; public string tag = ""; }
        /// <summary>함께 하기에서 생겨난 물건마다 붙이는 이름표.</summary>
        internal string Tag = "";
        /// <summary>플레이 중에 생겨난 물건들: 떨어뜨린 것, 캐낸 것. 제작기 작업판에 놓인 것은 제작기가 저장한다.</summary>
        public static readonly List<Pickup> Loose = new List<Pickup>();
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Loose.Clear(); Stood = null; }
        /// <summary>떨어뜨린 것이 아니라 세워 둔 것(표지등). 불을 켜는 쪽이 Stood를 받는다.</summary>
        public bool Standing { get; private set; }
        public static event Action<Pickup> Stood;
        public void Stand() { Standing = true; Stood?.Invoke(this); }
        private void OnDestroy() => Loose.Remove(this);
        public Saved State() => new Saved { stack = SavedStack.Of(Stack), at = transform.position, turn = transform.rotation, set = Standing, tag = Tag };
        public string Capture() => Stack != null ? JsonUtility.ToJson(State()) : "";
        public void Restore(string state) { if (state.Length == 0) return; var s = JsonUtility.FromJson<Saved>(state); Stack k = s.stack.Back(); if (k != null) Set(k); Place(s); }
        /// <summary>적힌 자리에 그대로 놓는다.</summary>
        public void Place(Saved s) { if (!string.IsNullOrEmpty(s.tag)) Tag = s.tag; var body = GetComponent<Rigidbody>(); transform.SetPositionAndRotation(s.at, s.turn); body.position = s.at; body.rotation = s.turn; if (!body.isKinematic) body.linearVelocity = body.angularVelocity = Vector3.zero; if (s.set) Stand(); }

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
            GameObject go = Instantiate(prefab, at, turn); go.name = s.item.id; var p = go.GetComponent<Pickup>(); p.Set(s); Loose.Add(p); var box = go.GetComponent<BoxCollider>(); go.transform.position = at - turn * box.center;
            var body = go.GetComponent<Rigidbody>(); body.position = go.transform.position; body.linearVelocity = velocity; body.angularVelocity = Random.insideUnitSphere * velocity.magnitude; return p;
        }
    }
}
