using System;
using System.Collections.Generic;
using RPG.Interaction;
using RPG.Machines;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>상자와 창고. 바라보고 E로 열면 창이 뜬다. 뚜껑이 움직이는 상자(Machine)면 함께 여닫는다.</summary>
    public class Storage : MonoBehaviour, IInteractable, RPG.Core.ISaved
    {
        public string title = "상자", verb = "열기";
        [Tooltip("담을 수 있는 무게(kg). 0이면 끝이 없다")] public float limit = 400f;
        [Tooltip("들어가는 가장 긴 물건(m). 0이면 가리지 않는다")] public float maxLength;
        public ItemAmount[] startsWith = Array.Empty<ItemAmount>();
        public Machine lid;

        private ItemStore store;
        private string say;
        public ItemStore Store { get { if (store == null) { store = new ItemStore { limit = limit, maxLength = maxLength }; foreach (ItemAmount a in startsWith) if (a.item != null) store.Add(a.item, a.count); } return store; } }
        /// <summary>창을 띄우는 쪽(ItemScreens)이 듣는다.</summary>
        public static event Action<Storage, Inventory> Opened;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Opened = null;

        [Serializable] private class Saved { public List<SavedStack> items; }
        public string Capture() => JsonUtility.ToJson(new Saved { items = SavedStack.All(Store) });
        public void Restore(string state) => SavedStack.Fill(Store, JsonUtility.FromJson<Saved>(state).items);

        public string Prompt => say ??= $"{title}: {verb}";
        public bool CanInteract => true;
        public void Interact(Interactor interactor) { if (interactor == null || !interactor.TryGetComponent(out Inventory bag)) return; if (lid != null) lid.Open(true); Opened?.Invoke(this, bag); }
        public void Close() { if (lid != null) lid.Open(false); }
    }
}
