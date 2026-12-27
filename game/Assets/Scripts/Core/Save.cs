using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using RPG.Creatures;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace RPG.Core
{
    /// <summary>
    /// 저장되는 것. 장면에 놓인 스크립트는 이것만 구현하면 된다. 고정 ID는 저절로 붙는다(SaveId).
    /// 장면을 연 뒤 코드로 만든 것과 MonoBehaviour가 아닌 체계는 Save.Register("이름", this)를 한 번 부른다.
    /// 새로 생겨난 물체들(떨어진 물건, 지은 건물)은 그것을 만드는 관리자가 목록째 저장하고 Restore에서 다시 만든다.
    /// </summary>
    public interface ISaved
    {
        /// <summary>지금 상태를 글로. 보통 JsonUtility.ToJson(작은 구조체).</summary>
        string Capture();
        /// <summary>글에서 상태로. 장면이 새로 열리고 모든 Start가 끝난 뒤에 불린다. 소리나 알림을 내지 않는다.</summary>
        void Restore(string state);
    }

    /// <summary>
    /// 저장과 불러오기.
    /// - Save.Write("slot1") 직접 저장, Save.Auto() 자동 저장(auto1~3을 돌려 쓴다), Save.Load(칸), Save.NewGame(장면), SaveDisk.List() 목록
    /// - 연출 중처럼 저장하면 안 될 때: Save.Hold(this) … Save.Release(this)
    /// 불러오기는 늘 장면을 새로 연 뒤 상태를 입힌다. 파일 쓰기는 다른 스레드에서 한다.
    /// </summary>
    public static partial class Save
    {
        public const int AutoSlots = 3;
        /// <summary>자동 저장 간격(초). 0이면 정한 때에만.</summary>
        public static float AutoSeconds { get; set; } = 300f;
        /// <summary>자동 저장을 몰아서 하지 않는 최소 간격(초).</summary>
        public const float AutoGap = 30f;

        /// <summary>파일에서 상태를 입히는 중(장면을 여는 동안 포함). 시작 연출은 이때 시작하지 않는다.</summary>
        public static bool Restoring { get; private set; }
        public static float PlaySeconds { get; internal set; }
        /// <summary>목록에 보일 제목. 목표 체계가 넣는다.</summary>
        public static Func<string> Describe { get; set; }
        /// <summary>장면을 여는 방법. 검사에서만 바꾼다.</summary>
        public static Action<string> OpenScene { get; set; }

        /// <summary>파일까지 다 썼을 때: 칸, 성공했는가. "저장했습니다" 알림 자리.</summary>
        public static event Action<string, bool> Written;
        /// <summary>불러온 상태를 다 입혔을 때.</summary>
        public static event Action Loaded;
        /// <summary>불러오지 못한 까닭(사용자에게 보일 글).</summary>
        public static event Action<string> Failed;

        private static readonly List<SaveId> objects = new List<SaveId>();
        private static readonly Dictionary<string, ISaved> systems = new Dictionary<string, ISaved>();
        private static readonly Dictionary<string, string> states = new Dictionary<string, string>(); // 마지막으로 읽거나 저장한 상태. 지금 장면에 없는 것도 잃지 않는다
        private static readonly HashSet<string> gone = new HashSet<string>();
        private static readonly HashSet<object> holds = new HashSet<object>();
        private static readonly List<ISaved> parts = new List<ISaved>();
        private static Task writing; private static string writingSlot;
        private static bool leaving, begun, autoWanted;
        private static float nextAuto, lastAuto;
        private static int autoSlot;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics()
        {
            Restoring = leaving = begun = autoWanted = false; PlaySeconds = nextAuto = 0f; lastAuto = float.NegativeInfinity; autoSlot = 0; AutoSeconds = 300f; Describe = null; OpenScene = null; Written = null; Loaded = null; Failed = null; Vanished = null; writing = null; writingSlot = null;
            objects.Clear(); systems.Clear(); states.Clear(); gone.Clear(); holds.Clear(); SceneManager.sceneLoaded -= SceneOpened;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            SceneManager.sceneLoaded += SceneOpened; var go = new GameObject("Save"); Object.DontDestroyOnLoad(go); go.AddComponent<SaveRunner>();
        }

        // ---------- 저장 ----------
        /// <summary>지금 저장할 수 없는 까닭. 할 수 있으면 null.</summary>
        public static string WhyNot => Restoring || leaving ? "불러오는 중입니다." : holds.Count > 0 ? "지금은 저장할 수 없습니다." : PlayerHealth.I != null && PlayerHealth.I.Dead ? "쓰러진 동안에는 저장할 수 없습니다." : null;
        public static void Hold(object who) => holds.Add(who);
        public static void Release(object who) => holds.Remove(who);

        public static bool Write(string slot, string title = null, bool auto = false)
        {
            if (WhyNot != null) return false;
            Finish(); CaptureAll();
            var d = new SaveData { version = SaveDisk.Version, info = new SaveInfo { slot = slot, title = title ?? Describe?.Invoke() ?? "", scene = SceneManager.GetActiveScene().path, savedAt = DateTime.UtcNow.ToString("o"), playSeconds = PlaySeconds, auto = auto } };
            foreach (var s in states) d.entries.Add(new SaveData.Entry { id = s.Key, state = s.Value });
            d.gone.AddRange(gone);
            string json = JsonUtility.ToJson(d), path = SaveDisk.PathOf(slot); writingSlot = slot; writing = Task.Run(() => SaveDisk.Write(path, json));
            begun = true; nextAuto = Time.unscaledTime + AutoSeconds; return true;
        }

        /// <summary>자동 저장을 부탁한다. 지금 안 되면 될 때 한다.</summary>
        public static void Auto() => autoWanted = true;

        private static void CaptureAll()
        {
            foreach (SaveId o in objects)
            {
                if (o == null) continue; o.GetComponents(parts);
                foreach (ISaved p in parts) Capture(Key(o, p), p);
            }
            foreach (var s in systems) Capture(s.Key, s.Value);
        }

        private static void Capture(string id, ISaved p) { try { states[id] = p.Capture(); } catch (Exception e) { Debug.LogError($"[Save] {id} 저장 실패, 앞 상태를 둔다"); Debug.LogException(e); } } // 하나가 틀려도 나머지는 저장한다
        private static string Key(SaveId o, ISaved p) => $"{o.id}:{p.GetType().Name}";

        /// <summary>쓰던 파일을 마저 쓰고 결과를 알린다.</summary>
        internal static void Finish()
        {
            if (writing == null) return; bool ok = true;
            try { writing.Wait(); } catch (AggregateException e) { ok = false; Debug.LogError($"[Save] {writingSlot} 쓰기 실패: {e.InnerException?.Message}"); }
            writing = null; Written?.Invoke(writingSlot, ok);
        }

        internal static void Tick()
        {
            if (writing != null && writing.IsCompleted) Finish();
            float now = Time.unscaledTime; if (begun && AutoSeconds > 0f && now >= nextAuto) autoWanted = true;
            if (!autoWanted || writing != null || now - lastAuto < AutoGap || WhyNot != null) return;
            if (autoSlot == 0) { DateTime oldest = DateTime.MaxValue; var all = SaveDisk.List(); for (int i = AutoSlots; i >= 1; i--) { var had = all.Find(s => s.slot == "auto" + i); DateTime at = had?.Time ?? DateTime.MinValue; if (at <= oldest) { oldest = at; autoSlot = i; } } }
            autoWanted = false; lastAuto = now; Write("auto" + autoSlot, null, true); autoSlot = autoSlot % AutoSlots + 1;
        }

        // ---------- 불러오기 ----------
        public static bool Load(string slot)
        {
            Finish(); SaveData d = SaveDisk.Read(slot, out string problem); if (d == null) { Debug.LogWarning($"[Save] {slot}: {problem}"); Failed?.Invoke(problem); return false; }
            if (OpenScene == null && !Application.CanStreamedLevelBeLoaded(d.info.scene)) { Failed?.Invoke("저장된 장소를 찾을 수 없습니다."); return false; }
            Open(d); return true;
        }

        /// <summary>파일이나 다른 사람에게서 받은 내용으로 장면을 연다.</summary>
        private static void Open(SaveData d)
        {
            Clear(); Restoring = true; PlaySeconds = d.info.playSeconds;
            foreach (var e in d.entries) states[e.id] = e.state;
            gone.UnionWith(d.gone); Leave(d.info.scene);
        }

        public static void NewGame(string scene) { Finish(); Clear(); begun = false; PlaySeconds = 0f; Leave(scene); }

        private static void Clear() { states.Clear(); gone.Clear(); holds.Clear(); autoWanted = false; }
        private static void Leave(string scene) { leaving = true; if (OpenScene != null) OpenScene(scene); else SceneManager.LoadScene(scene); }

        private static void SceneOpened(Scene scene, LoadSceneMode mode)
        {
            objects.RemoveAll(o => o == null); leaving = false;
            foreach (var mb in Object.FindObjectsByType<MonoBehaviour>(FindObjectsInactive.Include, FindObjectsSortMode.None)) // 장면을 열 때 한 번
            {
                if (mb == null || mb.gameObject.scene != scene || !(mb is ISaved || mb is SaveId)) continue;
                if (!mb.TryGetComponent(out SaveId o)) o = mb.gameObject.AddComponent<SaveId>();
                if (string.IsNullOrEmpty(o.id)) o.id = SaveId.PathOf(o.transform);
                Add(o);
            }
            if (Restoring) SaveRunner.I.RestoreSoon();
        }

        private static void Add(SaveId o)
        {
            if (objects.Contains(o)) return; string id = o.id; int n = 1;
            while (objects.Exists(x => x != null && x.id == o.id)) o.id = $"{id}~{++n}";
            if (n > 1) Debug.LogWarning($"[Save] 같은 ID가 둘이다: {id}", o);
            objects.Add(o);
        }

        internal static void RestoreAll()
        {
            foreach (SaveId o in objects.ToArray())
            {
                if (o == null) continue; if (gone.Contains(o.id)) { Object.Destroy(o.gameObject); continue; }
                foreach (ISaved p in o.GetComponents<ISaved>()) Restore(Key(o, p), p);
            }
            foreach (var s in new List<KeyValuePair<string, ISaved>>(systems)) Restore(s.Key, s.Value);
            Physics.SyncTransforms(); Restoring = false; begun = true; nextAuto = Time.unscaledTime + AutoSeconds; Loaded?.Invoke();
        }

        private static void Restore(string id, ISaved p) { if (!states.TryGetValue(id, out string s)) return; try { p.Restore(s); } catch (Exception e) { Debug.LogError($"[Save] {id} 되살리기 실패"); Debug.LogException(e); } }

        // ---------- 등록 ----------
        /// <summary>장면에 놓이지 않은 체계를 등록한다. 이미 읽어 둔 상태가 있으면 바로 입힌다. id는 판이 바뀌어도 그대로 둔다.</summary>
        public static void Register(string id, ISaved system) { systems[id] = system; if (!Restoring) Restore(id, system); }
        public static void Unregister(string id) { if (!systems.TryGetValue(id, out var s)) return; if (!leaving && !Restoring) Capture(id, s); systems.Remove(id); }

        /// <summary>물체가 사라질 때. 장면이 닫히는 것이 아니면 다시 나오지 않게 적어 둔다.</summary>
        internal static void Lost(SaveId o) { if (!leaving && !Restoring && o.gameObject.scene.isLoaded && objects.Remove(o)) { gone.Add(o.id); Vanished?.Invoke(o); } }
    }
}
