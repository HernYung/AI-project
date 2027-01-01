using System;
using System.Collections.Generic;
using System.IO;
using RPG.Core;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>한 사람의 이력: 어디까지 왔고, 무엇을 배우고 지녔고, 무슨 일을 겪었는가. 1부를 마칠 때 적고 2부가 읽는다.</summary>
    [Serializable]
    public class CareerFile
    {
        public int format = 1;
        [Tooltip("몇 부를 마쳤는가")] public int part = 1;
        public string id = "", savedAt = "", ending = "", game = "";
        public float playSeconds; public int days;
        [Tooltip("성장, 소지품, 입은 것, 탄, 도감(WorldState가 쓰는 글)")] public string hero = "";
        public List<string> events = new List<string>(); public List<int> counts = new List<int>();
        public DateTime Time => DateTime.TryParse(savedAt, null, System.Globalization.DateTimeStyles.RoundtripKind, out var t) ? t.ToLocalTime() : DateTime.MinValue;
        /// <summary>그때 이 일이 몇 번 있었는가.</summary>
        public int Count(string what) { int i = events.IndexOf(what); return i >= 0 && i < counts.Count ? counts[i] : 0; }
    }

    /// <summary>
    /// 이력을 적고 잇는다. 파일은 이 게임의 저장 폴더가 아니라 그 옆(만든이 폴더/PioneerCareer)에 둔다. 그래서 2부가 다른 게임이어도, 확장팩이어도 읽는다.
    /// 2부에서 할 일은 둘: Career.List()로 고르게 하고 Career.Begin(고른 것, 첫 장면)을 부른다. 없어진 물건과 기술은 건너뛰므로 표가 바뀌어도 깨지지 않는다.
    /// </summary>
    public class Career : MonoBehaviour
    {
        public const int Format = 1; public const string Brought = "career.brought";
        private static Career i; private static string folder; private CareerFile coming; private bool whole; private float waited;
        /// <summary>지금 주인공이 앞서 겪은 일. 새로 시작한 사람이면 null.</summary>
        public static CareerFile Past { get; private set; }
        public static string Folder { get => folder ??= Path.Combine(Path.GetDirectoryName(Application.persistentDataPath) ?? Application.persistentDataPath, "PioneerCareer"); set => folder = value; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { i = null; folder = null; Past = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { if (i != null) return; var go = new GameObject("Career"); DontDestroyOnLoad(go); i = go.AddComponent<Career>(); Save.Register("career", new Memory()); }

        /// <summary>앞선 이력도 저장에 남긴다. 2부를 하다 껐다 켜도 1부의 일을 안다.</summary>
        private class Memory : ISaved { public string Capture() => Past != null ? JsonUtility.ToJson(Past) : ""; public void Restore(string s) => Past = string.IsNullOrEmpty(s) ? null : JsonUtility.FromJson<CareerFile>(s); }

        /// <summary>지금의 주인공을 이력으로 적는다. 적은 것을 돌려주고, 못 적으면 null.</summary>
        public static CareerFile Seal(string ending, int part = 1)
        {
            WorldState world = FindFirstObjectByType<WorldState>(); if (world == null) return null;
            var c = new CareerFile { part = part, id = Guid.NewGuid().ToString("N").Substring(0, 12), savedAt = DateTime.UtcNow.ToString("o"), ending = ending, game = Application.version, playSeconds = Save.PlaySeconds, days = RPG.World.DayCycle.I != null ? RPG.World.DayCycle.I.Day : 1, hero = world.Hero() }; StoryEvents.Write(c.events, c.counts);
            try { SaveDisk.Write(Path.Combine(Folder, c.id + ".json"), JsonUtility.ToJson(c)); return c; } catch (Exception e) { Debug.LogException(e); return null; }
        }

        /// <summary>모든 이력, 새것부터. 깨진 파일은 바로 앞 것(.bak)을 읽고, 더 새 판에서 적은 것은 뺀다.</summary>
        public static List<CareerFile> List()
        {
            var all = new List<CareerFile>(); if (!Directory.Exists(Folder)) return all;
            foreach (string f in Directory.GetFiles(Folder, "*.json")) { CareerFile c = Parse(f) ?? Parse(f + ".bak"); if (c != null) all.Add(c); } all.Sort((a, b) => b.Time.CompareTo(a.Time)); return all;
        }
        private static CareerFile Parse(string path) { try { if (!File.Exists(path)) return null; var c = JsonUtility.FromJson<CareerFile>(File.ReadAllText(path)); return c != null && c.format >= 1 && c.format <= Format && c.hero.Length > 0 ? c : null; } catch (Exception e) { Debug.LogWarning($"[Career] {Path.GetFileName(path)}: {e.Message}"); return null; } }

        /// <summary>이 이력의 몸과 짐으로 새 이야기를 시작한다. whole이면 입은 옷까지 그대로(2부). 아니면 첫 장면의 차림을 따른다(1부를 다시).</summary>
        public static void Begin(CareerFile c, string scene, bool whole) { Save.NewGame(scene); i.coming = c; i.whole = whole; i.waited = 0f; }

        private void Update()
        {
            if (coming == null || Save.Restoring) return; WorldState world = FindFirstObjectByType<WorldState>(); if (world == null || RPG.Items.Inventory.I == null || RPG.Growth.PlayerGrowth.I == null) return; if ((waited += Time.unscaledDeltaTime) < 0.3f) return; // 장면의 첫 준비가 끝난 뒤에
            CareerFile c = coming; coming = null; Past = c; world.Become(c.hero, whole); StoryEvents.Raise(Brought); Debug.Log($"[Career] {c.part}부 {c.ending}의 몸으로 잇는다");
        }
    }
}
