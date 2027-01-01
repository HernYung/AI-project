using System.Collections.Generic;
using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 개척지. 도착한 날의 전쟁 단계에 맞는 모습만 켠다. 0 평온: 사람을 만나면 끝. 1 교전(정사): 한 무리를 함께 막는다. 2 포위: 두 무리를 막는다. 3 괴멸: 통신실의 기록을 읽는다.
    /// 땅을 넘어선 뒤(colony.reached)에는 단계가 굳는다. 끝을 본 뒤에도 이 자리에 머물 수 있다.
    /// </summary>
    public class Colony : MonoBehaviour
    {
        public const string Joined = "colony.joined", Siege = "colony.siege", Held = "colony.held";
        public static Colony I { get; private set; }
        [Tooltip("문 앞, 사람을 만나는 마당")] public Transform gate, yard;
        [Tooltip("단계마다 켜는 것")] public GameObject[] stages = new GameObject[4];
        private float next; private int shown = -1, wave; private readonly List<Creature> foes = new List<Creature>(); private bool fighting, haunted; private float restUntil, waveAt; private int marked;
        /// <summary>점검용: 지금 몰려온 것들.</summary>
        public IReadOnlyList<Creature> Foes => foes;
        public int Wave => wave;

        private void OnEnable() => StoryEvents.Raised += Told; private void OnDisable() => StoryEvents.Raised -= Told;
        /// <summary>들어온 사람에게도 알린다. 방장 것은 싸움이 직접 띄운다.</summary>
        private void Told(string id, int n) { if (!RPG.Coop.Party.Guest || n != 1) return; if (id == Siege) Hud.Notice("서쪽에서 군체가 몰려온다", true, 4f); else if (id == Held) Hud.Notice("몰려온 무리를 막아 냈다", false, 5f); }

        private void Awake() { I = this; foreach (GameObject g in stages) if (g != null) g.SetActive(false); }
        private void OnDestroy() { if (I == this) I = null; }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || PlayerHealth.I == null) return; next = Time.time + 0.5f; float far = Vector3.Distance(PlayerHealth.I.transform.position, yard.position); int s = WarClock.Stage;
            if (s != shown && (shown < 0 || far > 320f || StoryEvents.Has(Road.Reached))) { shown = s; for (int k = 0; k < stages.Length; k++) if (stages[k] != null) stages[k].SetActive(k == s); }
            if (!StoryEvents.Has(Road.Reached) || StoryEvents.Has(Joined)) return; if (RPG.Coop.Party.Guest) { Watch(); return; }
            PlayerHealth first = PlayerHealth.Nearest(yard.position); if (first != null) far = Vector3.Distance(first.transform.position, yard.position); // 누가 먼저 닿든 시작한다
            if (Fought && !StoryEvents.Has(Held)) Defend(far); if (shown == 3 && !haunted && far < 110f) { haunted = true; Send(8, yard.position, 25f, 45f, false); }
        }

        /// <summary>먼저 싸워야 하는 처지인가.</summary>
        private static bool Fought => WarClock.Stage == 1 || WarClock.Stage == 2;
        /// <summary>그날 몰려오는 무리의 수.</summary>
        public static int Waves => WarClock.Stage == 1 ? 1 : 2;

        /// <summary>남은 것을 나침반에 띄운다. 오래 끌면 마당에서 먼 것은 돌아간 것으로 친다.</summary>
        private void Chase()
        {
            if (Time.time > waveAt + 110f) for (int k = foes.Count - 1; k >= 0; k--) { PlayerHealth p = PlayerHealth.Nearest(foes[k].transform.position); if (p != null && Vector3.Distance(p.transform.position, foes[k].transform.position) < 45f) continue; Destroy(foes[k].gameObject); foes.RemoveAt(k); }
            Point();
        }
        private void Point()
        {
            int n = Mathf.Min(3, foes.Count); for (int k = 0; k < n; k++) Hud.Mark("foe" + k, foes[k].transform, "몰려온 무리"); for (int k = n; k < marked; k++) Hud.Unmark("foe" + k); marked = n;
        }
        /// <summary>들어온 사람: 마당 둘레의 군체를 나침반에 띄운다.</summary>
        private void Watch()
        {
            foes.Clear(); if (Fought && StoryEvents.Has(Siege) && !StoryEvents.Has(Held)) foreach (Creature c in CreatureWorld.All) if (c != null && !c.Dead && c.data != null && c.data.id.StartsWith("hive_") && Vector3.Distance(c.transform.position, yard.position) < 130f) foes.Add(c); Point();
        }

        private void Defend(float far)
        {
            foes.RemoveAll(c => c == null || c.Dead); if (!fighting) { if (far > 75f) return; fighting = true; wave = 0; restUntil = Time.time + (Waves == 1 ? 12f : 6f); if (!StoryEvents.Has(Siege)) StoryEvents.Raise(Siege); return; }
            Chase(); if (foes.Count > 0) { PlayerHealth p = PlayerHealth.Nearest(yard.position); if (p != null && !p.Dead) foreach (Creature c in foes) if (!c.Engaged) c.Summon(p.transform.position, 60f); return; } if (Time.time < restUntil) return;
            if (wave >= Waves) { fighting = false; StoryEvents.Raise(Held); Hud.Notice("몰려온 무리를 막아 냈다", false, 5f); return; } wave++; waveAt = Time.time; restUntil = Time.time + 5f; Hud.Notice(wave == 1 ? "서쪽에서 군체가 몰려온다" : "한 무리가 더 온다", true, 4f); Send(Waves == 1 ? 5 : wave == 1 ? 7 : 9, gate.position, 55f, 75f, true);
        }

        private void Send(int n, Vector3 about, float near, float far, bool west)
        {
            if (RPG.Coop.CoopBank.I == null) { Debug.LogError("[Colony] 생물 표가 없다"); return; } CreatureData[] all = RPG.Coop.CoopBank.I.creatures; CreatureData Kind(string id) => System.Array.Find(all, d => d != null && d.id == id); CreatureData run = Kind("hive_runner"), war = Kind("hive_warrior"); int pack = CreatureWorld.NewPack(), had = 0; n = RPG.Coop.Party.Many(n); PlayerHealth p = PlayerHealth.Nearest(about);
            for (int k = 0; k < n * 8 && had < n; k++) { Vector3 to = Quaternion.Euler(0f, west ? 270f + Random.Range(-35f, 35f) : Random.Range(0f, 360f), 0f) * Vector3.forward * Random.Range(near, far); if (!CreatureWorld.Ground(about + to, 60f, 120f, out RaycastHit g) || g.normal.y < 0.7f) continue; Creature c = CreatureWorld.Spawn(had % 4 == 3 ? war : run, g.point, Random.Range(0f, 360f), pack); if (c == null) return; had++; foes.Add(c); if (west && p != null) c.Summon(p.transform.position, 60f); }
        }

        /// <summary>지금 사람을 만날 수 없는 까닭. 만날 수 있으면 빈 글.</summary>
        public static string Wait => !StoryEvents.Has(Road.Reached) ? "아직" : Fought && !StoryEvents.Has(Held) ? "먼저 몰려온 무리를 막는다" : Apart ? "모두 마당에 모여야 한다" : "";
        /// <summary>함께 하는 사람 가운데 쓰러졌거나 멀리 있는 이가 있다. 결말은 모두가 같이 본다.</summary>
        private static bool Apart { get { if (!RPG.Coop.Party.On || I == null) return false; foreach (PlayerHealth p in PlayerHealth.All) if (p != null && (p.Dead || Vector3.Distance(p.transform.position, I.yard.position) > 70f)) return true; return false; } }
    }

    /// <summary>개척지에서 만나는 사람이나 마지막 기록. 바라보고 E로 이야기를 끝낸다.</summary>
    public class ColonyMeet : MonoBehaviour, RPG.Interaction.IInteractable
    {
        public string prompt = "이름을 말한다";
        public string Prompt => StoryEvents.Has(Colony.Joined) ? "" : Colony.Wait.Length > 0 ? Colony.Wait : prompt;
        public bool CanInteract => !StoryEvents.Has(Colony.Joined) && Colony.Wait.Length == 0;
        public void Interact(RPG.Interaction.Interactor who) { if (CanInteract) StoryEvents.Raise(Colony.Joined); }
    }
}
