using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>모델마다 유리 부분만 떼어 둔 목록. 큰 모델을 실행 중에 읽을 수 있게 두면 메모리가 두 배로 들어서 유리만 따로 갖는다. 모델은 이름으로 찾는다(직접 가리키면 모두 불러오게 된다).</summary>
    public class GlassBank : ScriptableObject
    {
        [Serializable] public class Pane { public Vector3[] at; public int[] tris; public Vector3 middle, normal; public float area; }
        [Serializable] public class Entry { public string key; public int slot; public bool tempered; public Pane[] panes; }
        public Entry[] entries = Array.Empty<Entry>();
        [Tooltip("금 간 선")] public Material crack;

        private Dictionary<string, Entry> table; private static GlassBank bank; private static bool looked;
        public static GlassBank I { get { if (!looked) { looked = true; bank = Resources.Load<GlassBank>("GlassBank"); } return bank; } }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { bank = null; looked = false; }

        public static string KeyOf(Mesh m) => m.name + "#" + m.vertexCount;
        public Entry Find(Mesh m) { if (m == null) return null; if (table == null) { table = new Dictionary<string, Entry>(); foreach (Entry e in entries) table[e.key] = e; } return table.TryGetValue(KeyOf(m), out Entry x) ? x : null; }
    }
}
