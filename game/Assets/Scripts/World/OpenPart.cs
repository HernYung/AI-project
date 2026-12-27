using RPG.Audio;
using RPG.Core;
using RPG.Interaction;
using RPG.Items;
using UnityEngine;

namespace RPG.World
{
    /// <summary>가구의 문이나 서랍 하나. 문을 보고 E로 여닫고, 열린 안쪽을 보고 E를 누르면 든 것을 꺼내는 창이 뜬다. 움직일 때만 돈다.</summary>
    public class OpenPart : MonoBehaviour, IInteractable, ISaved
    {
        public enum Kind { Hinge, Flip, Slide }
        public Kind kind; public string label = "문"; [Tooltip("여는 각(도) 또는 거리(m)")] public float amount = 100f; public float seconds = 0.6f;
        [Tooltip("열렸을 때만 켜지는 안쪽. 창고와 물건 진열이 붙어 있다")] public ShelfView inside; [Tooltip("함께 움직이는 짝")] public OpenPart twin;

        private float at; private Vector3 home; private bool ready;
        public bool Opened { get; private set; }
        /// <summary>0 닫힘, 1 다 열림.</summary>
        public float Along => at;
        public string Prompt => $"{label}: {(Opened ? "닫기" : "열기")}";
        public bool CanInteract => true;

        private void Awake() { Ready(); enabled = false; if (inside != null) inside.Show(Opened); }
        private void Ready() { if (ready) return; ready = true; home = transform.localPosition; }
        public void Interact(Interactor who) { Clear(who != null ? who.GetComponent<CharacterController>() : null); Set(!Opened); }

        public void Set(bool open)
        {
            if (Opened == open) return; Ready(); Opened = open; enabled = true; if (twin != null) twin.Set(open); if (open && inside != null) inside.Show(true);
            if (twin == null || GetInstanceID() < twin.GetInstanceID()) Sound.Play((kind == Kind.Slide ? "machine/drawer_" : "machine/locker_") + (open ? "open" : "close"), transform.position);
        }

        /// <summary>다른 사람이 여닫았다. 짝은 따로 소식이 온다.</summary>
        internal void Swing(bool open) { if (Opened == open) return; Clear(PlayerBody()); Set(open); }
        private static CharacterController PlayerBody() => RPG.Creatures.PlayerHealth.I != null ? RPG.Creatures.PlayerHealth.I.GetComponent<CharacterController>() : null;

        /// <summary>문짝이 여는 사람을 밀거나 가두지 않는다.</summary>
        private void Clear(CharacterController body)
        {
            if (body == null) return; foreach (Collider c in GetComponentsInChildren<Collider>(true)) Physics.IgnoreCollision(c, body); if (inside != null && inside.TryGetComponent(out Collider m)) Physics.IgnoreCollision(m, body);
            if (twin != null && twin.twin == this) foreach (Collider c in twin.GetComponentsInChildren<Collider>(true)) Physics.IgnoreCollision(c, body);
        }

        private void Update()
        {
            at = Mathf.MoveTowards(at, Opened ? 1f : 0f, Time.deltaTime / seconds); Pose(); if (at != (Opened ? 1f : 0f)) return; enabled = false; if (!Opened && inside != null) inside.Show(false);
        }

        private void Pose()
        {
            float k = at * at * (3f - 2f * at); if (kind == Kind.Slide) transform.localPosition = home + Vector3.forward * (amount * k); else transform.localRotation = Quaternion.AngleAxis(amount * k, kind == Kind.Hinge ? Vector3.up : Vector3.left);
        }

        public string Capture() => Opened ? "1" : "0";
        public void Restore(string state) { Ready(); Opened = state == "1"; at = Opened ? 1f : 0f; Pose(); if (inside != null) inside.Show(Opened); if (Opened) Clear(PlayerBody()); }
    }
}
