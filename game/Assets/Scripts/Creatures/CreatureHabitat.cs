using System;
using System.Collections.Generic;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>서식지: 반경 안에 정한 종을 정한 수만큼 채운다. 플레이어 눈앞에서는 내보내지 않고, 플레이어가 아주 멀어지면 거둔다. 죽은 만큼은 시간이 지나 다시 찬다.</summary>
    public class CreatureHabitat : MonoBehaviour
    {
        private static bool Now(Hours h) => h == Hours.Any || h == Hours.Night == CreatureWorld.Night;
        /// <summary>자리에 정한 때가 없으면 종의 때를 따른다.</summary>
        private static Hours Of(Entry e) => e.hours != Hours.Any ? e.hours : e.data.hours;
        public enum Hours { Any, Day, Night }
        [Serializable] public class Entry { public CreatureData data; public int count = 3; public Hours hours; [NonSerialized] public int alive; [NonSerialized] public float nextAt; }

        public float radius = 60f;
        [Tooltip("배 둘레의 안전 지대 안에도 나온다. 먼저 덤비지 않는 종에만 켠다")] public bool gentle;
        public Entry[] entries = Array.Empty<Entry>();
        [Tooltip("플레이어가 이보다 가까운 자리에는 내보내지 않는다")] public float minPlayerDistance = 70f;
        [Tooltip("플레이어가 이보다 멀면 비운다")] public float maxPlayerDistance = 420f;
        [Tooltip("죽은 뒤 다시 채울 때까지(초)")] public float respawnSeconds = 120f;

        private readonly List<Creature> mine = new List<Creature>(32);
        private float nextLook;

        /// <summary>채울 수. 첨탑이 무너진 땅의 군체는 절반만 돌아온다.</summary>
        private static int Want(Entry e) { int n = RPG.Coop.Party.Many(e.count); return e.data.faction == Faction.Hive && RPG.World.Frontier.Ebbing ? n / 2 : n; }

        private void Update()
        {
            if (Time.time < nextLook) return; nextLook = Time.time + 0.5f; if (RPG.Coop.Party.Guest) return; PlayerHealth p = PlayerHealth.Nearest(transform.position); if (p == null) return; Vector3 player = p.transform.position;
            if ((player - transform.position).magnitude - radius > maxPlayerDistance) { Clear(); return; }
            Retire(player);
            foreach (Entry e in entries) // 한 번에 한 무리만
            {
                if (e.data == null || Time.time < e.nextAt || e.alive >= Want(e) || !Now(Of(e))) continue;
                if (!Spot(player, out Vector3 at)) continue; int n = Mathf.Min(Want(e) - e.alive, Random.Range(e.data.pack.x, e.data.pack.y + 1)), pack = n > 1 ? CreatureWorld.NewPack() : 0;
                for (int i = 0; i < n; i++)
                {
                    Vector2 r = i == 0 ? Vector2.zero : Random.insideUnitCircle * (2f + e.data.radius * 2f * n); Creature c = CreatureWorld.Spawn(e.data, at + new Vector3(r.x, 0f, r.y), Random.Range(0f, 360f), pack); if (c == null) break;
                    c.Died += Lost; mine.Add(c); e.alive++;
                }
                return;
            }
        }

        /// <summary>때가 지난 종은 플레이어가 멀고 싸우지 않을 때 하나씩 물러난다.</summary>
        private void Retire(Vector3 player)
        {
            for (int i = mine.Count - 1; i >= 0; i--)
            {
                Creature c = mine[i]; if (c == null) { mine.RemoveAt(i); foreach (Entry e in entries) if (e.data == c.data) { e.alive--; break; } continue; } // 밖에서 치운 것
                if (c.Busy || Close(c.transform.position)) continue;
                foreach (Entry e in entries) if (e.data == c.data && !Now(Of(e))) { c.Died -= Lost; mine.RemoveAt(i); e.alive--; Destroy(c.gameObject); return; }
            }
        }

        /// <summary>누구든 한 사람에게 가까운가.</summary>
        private bool Close(Vector3 at) { for (int i = 0; i < PlayerHealth.All.Count; i++) if ((at - PlayerHealth.All[i].transform.position).sqrMagnitude < minPlayerDistance * minPlayerDistance) return true; return false; }

        /// <summary>너무 가파르지 않고 플레이어와 먼 자리.</summary>
        private bool Spot(Vector3 player, out Vector3 at)
        {
            at = default;
            for (int i = 0; i < 8; i++)
            {
                Vector2 r = Random.insideUnitCircle * radius; Vector3 p = transform.position + new Vector3(r.x, 0f, r.y); if (Close(p) || CreatureLand.Deep(p) || !gentle && CreatureLand.Safe(p)) continue;
                if (CreatureWorld.Ground(p, 60f, 200f, out RaycastHit g) && g.normal.y > 0.8f) { at = g.point; return true; }
            }
            return false;
        }

        private void Lost(Creature c)
        {
            c.Died -= Lost; mine.Remove(c); foreach (Entry e in entries) if (e.data == c.data) { e.alive--; e.nextAt = Time.time + respawnSeconds; return; }
        }

        private void Clear()
        {
            if (mine.Count == 0) return; for (int i = mine.Count - 1; i >= 0; i--) if (mine[i] != null) { mine[i].Died -= Lost; Destroy(mine[i].gameObject); }
            mine.Clear(); foreach (Entry e in entries) { e.alive = 0; e.nextAt = 0f; }
        }

        private void OnDrawGizmosSelected() { Gizmos.color = new Color(1f, 0.4f, 0.2f); Gizmos.DrawWireSphere(transform.position, radius); }
    }
}
