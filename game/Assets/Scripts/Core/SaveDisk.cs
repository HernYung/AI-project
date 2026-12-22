using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;
using UnityEngine;

namespace RPG.Core
{
    /// <summary>저장 목록에 보일 정보.</summary>
    [Serializable]
    public class SaveInfo
    {
        public string slot = "", title = "", scene = "";
        [Tooltip("저장한 때(UTC, ISO 8601)")] public string savedAt = "";
        public float playSeconds;
        public bool auto;
        public DateTime Time => DateTime.TryParse(savedAt, null, System.Globalization.DateTimeStyles.RoundtripKind, out var t) ? t.ToLocalTime() : DateTime.MinValue;
    }

    /// <summary>저장 파일 한 개의 내용. 물체와 체계마다 id 하나에 글(JSON) 하나.</summary>
    [Serializable]
    public class SaveData
    {
        [Serializable] public class Entry { public string id, state; }
        public int version;
        public SaveInfo info = new SaveInfo();
        public List<Entry> entries = new List<Entry>();
        [Tooltip("부서졌거나 치워져 다시 나오면 안 되는 물체")] public List<string> gone = new List<string>();

        public Entry Find(string id) => entries.Find(e => e.id == id);
        /// <summary>파일을 올릴 때 쓴다: 물체 이름이나 스크립트 이름이 바뀌었을 때.</summary>
        public void Rename(string from, string to) { var e = Find(from); if (e != null) e.id = to; int i = gone.IndexOf(from); if (i >= 0) gone[i] = to; }
    }

    /// <summary>
    /// 저장 파일을 읽고 쓰는 곳.
    /// - 쓰기: 옆에 .tmp로 다 쓴 뒤 한 번에 바꿔 끼운다. 쓰다가 꺼져도 앞 파일이 남는다. 바로 앞 파일은 .bak으로 남는다.
    /// - 읽기: 깨졌으면 .bak을 읽는다. 깨진 파일은 .bad로 옮겨 성한 .bak을 덮지 않게 한다.
    /// - 옛 파일: Upgrades에 한 단계를 더하면 판 번호가 저절로 1 오르고, 옛 파일은 읽을 때 차례로 올라온다.
    /// </summary>
    public static class SaveDisk
    {
        /// <summary>[0]은 1판 → 2판, [1]은 2판 → 3판. 이미 나간 단계는 고치지 않고 뒤에 더하기만 한다.</summary>
        public static readonly List<Action<SaveData>> Upgrades = new List<Action<SaveData>>();
        public static int Version => Upgrades.Count + 1;

        private static string folder;
        public static string Folder { get => folder ??= Path.Combine(Application.persistentDataPath, "Saves"); set => folder = value; }
        public static string PathOf(string slot) => Path.Combine(Folder, slot + ".json");
        public static bool Exists(string slot) => File.Exists(PathOf(slot)) || File.Exists(PathOf(slot) + ".bak");

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => folder = null;

        /// <summary>다른 스레드에서 불러도 된다(path는 미리 구해 넘긴다). 실패하면 예외.</summary>
        public static void Write(string path, string json)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path)); string temp = path + ".tmp"; byte[] bytes = Encoding.UTF8.GetBytes(json);
            using (var f = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None)) { f.Write(bytes, 0, bytes.Length); f.Flush(true); }
            for (int tries = 0; ; tries++)
            {
                try { if (File.Exists(path)) File.Replace(temp, path, path + ".bak", true); else File.Move(temp, path); return; }
                catch (IOException) when (tries < 4) { Thread.Sleep(60); } // 백신이나 클라우드가 잠깐 잡고 있을 때
            }
        }

        /// <summary>칸을 읽어 지금 판으로 올린다. 못 읽으면 null과 까닭.</summary>
        public static SaveData Read(string slot, out string problem)
        {
            string path = PathOf(slot); problem = null; SaveData d = Parse(path);
            if (d == null)
            {
                bool broken = File.Exists(path); d = Parse(path + ".bak");
                if (d == null) { problem = broken ? "저장 파일이 손상되어 읽을 수 없습니다." : "저장 파일이 없습니다."; return null; }
                Debug.LogWarning($"[Save] {slot}: 백업으로 읽는다");
                if (broken) try { File.Delete(path + ".bad"); File.Move(path, path + ".bad"); } catch (Exception e) { Debug.LogWarning($"[Save] 깨진 파일을 옮기지 못했다: {e.Message}"); }
            }
            if (d.version > Version) { problem = "더 새로운 버전의 게임에서 만든 저장 파일입니다."; return null; }
            try { for (; d.version < Version; d.version++) Upgrades[d.version - 1](d); }
            catch (Exception e) { Debug.LogException(e); problem = "이전 버전의 저장 파일을 변환하지 못했습니다."; return null; }
            return d;
        }

        private static SaveData Parse(string path)
        {
            try { if (!File.Exists(path)) return null; var d = JsonUtility.FromJson<SaveData>(File.ReadAllText(path)); return d != null && d.version >= 1 && !string.IsNullOrEmpty(d.info.scene) ? d : null; }
            catch (Exception e) { Debug.LogWarning($"[Save] {Path.GetFileName(path)}: {e.Message}"); return null; }
        }

        [Serializable] private class Header { public int version; public SaveInfo info; }
        /// <summary>모든 칸의 정보, 새것부터.</summary>
        public static List<SaveInfo> List()
        {
            var all = new List<SaveInfo>(); if (!Directory.Exists(Folder)) return all;
            var slots = new HashSet<string>();
            foreach (string f in Directory.GetFiles(Folder)) { string n = Path.GetFileName(f); if (n.EndsWith(".json.bak")) slots.Add(n.Substring(0, n.Length - 9)); else if (n.EndsWith(".json")) slots.Add(n.Substring(0, n.Length - 5)); }
            foreach (string s in slots)
            {
                SaveInfo info = null;
                foreach (string f in new[] { PathOf(s), PathOf(s) + ".bak" })
                    try { if (info == null && File.Exists(f)) { var h = JsonUtility.FromJson<Header>(File.ReadAllText(f)); if (h != null && h.version >= 1 && !string.IsNullOrEmpty(h.info?.scene)) info = h.info; } } catch (Exception) { } // 깨진 파일은 다음 것을 본다
                if (info != null) { info.slot = s; all.Add(info); }
            }
            all.Sort((a, b) => b.Time.CompareTo(a.Time)); return all;
        }

        public static void Delete(string slot) { foreach (string end in new[] { "", ".bak", ".bad", ".tmp" }) File.Delete(PathOf(slot) + end); }
    }
}
