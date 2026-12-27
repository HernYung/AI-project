using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace RPG.Core
{
    /// <summary>함께 하기가 저장 체계를 빌려 쓰는 문: 지금 세상을 통째로 내주고, 받은 세상을 열고, 물체 하나의 상태만 읽고 입힌다.</summary>
    public static partial class Save
    {
        /// <summary>장면의 물체가 부서지거나 치워져 사라졌다.</summary>
        internal static event Action<SaveId> Vanished;

        /// <summary>지금 세상. 저장할 수 없는 때(연출 중)에는 null.</summary>
        internal static SaveData Snapshot()
        {
            if (WhyNot != null) return null; CaptureAll(); var d = new SaveData { version = SaveDisk.Version, info = new SaveInfo { scene = SceneManager.GetActiveScene().path, savedAt = DateTime.UtcNow.ToString("o"), playSeconds = PlaySeconds } };
            foreach (var s in states) d.entries.Add(new SaveData.Entry { id = s.Key, state = s.Value }); d.gone.AddRange(gone); return d;
        }

        /// <summary>받은 세상을 연다. 판이 다르거나 없는 장소면 false.</summary>
        internal static bool Enter(SaveData d)
        {
            if (d == null || d.version != SaveDisk.Version || OpenScene == null && !Application.CanStreamedLevelBeLoaded(d.info.scene)) return false; Finish(); Open(d); return true;
        }

        /// <summary>저장되는 물체들. 차례는 장면을 다시 열기 전까지 그대로다.</summary>
        internal static IReadOnlyList<SaveId> Things => objects;
        internal static string NameOf(SaveId o, ISaved p) => Key(o, p);

        /// <summary>물체 하나에 상태를 입힌다. 그런 물체가 없으면 나중을 위해 적어만 둔다.</summary>
        internal static bool Put(string key, string state)
        {
            states[key] = state; int cut = key.LastIndexOf(':'); if (cut < 0) return false; string id = key.Substring(0, cut), type = key.Substring(cut + 1);
            foreach (SaveId o in objects) { if (o == null || o.id != id) continue; foreach (ISaved p in o.GetComponents<ISaved>()) if (p.GetType().Name == type) { Restore(key, p); return true; } } return false;
        }

        /// <summary>다른 사람의 세상에서 사라진 물체를 여기서도 치운다.</summary>
        internal static void Take(string id) { gone.Add(id); foreach (SaveId o in objects.ToArray()) if (o != null && o.id == id) { objects.Remove(o); Object.Destroy(o.gameObject); } }
    }
}
