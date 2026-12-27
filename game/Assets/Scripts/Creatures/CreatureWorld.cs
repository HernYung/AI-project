using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 살아 있는 생물 목록과 함께 쓰는 것: 소리 듣기(WeaponSounds 하나만 듣고 나눠 준다), 동료 부르기, 땅 찾기, 내보내기.
    /// 생물은 Ignore Raycast 층에 둔다: 무기는 모든 층(~0)을 쏘므로 맞고, 여기서 쓰는 Solid(기본 층)에는 걸리지 않아 서로의 눈과 발을 가리지 않는다.
    /// </summary>
    public static class CreatureWorld
    {
        public const int Solid = Physics.DefaultRaycastLayers, Layer = 2;
        public static readonly List<Creature> All = new List<Creature>(128);
        /// <summary>아직 먹을 것이 남은 시체.</summary>
        public static readonly List<Creature> Corpses = new List<Creature>(32);
        /// <summary>읽을 수 있는 예비 신호. 소리와 화면이 듣는다: 옆으로 돌기, 지휘, 지휘를 잃음, 매복이 덮치기 직전, 사냥 시작, 벽 부수기.</summary>
        public enum Sign { Flank, Order, Shaken, Ambush, Hunt, Breach }
        public static event System.Action<Creature, Sign> Signed;
        internal static void Tell(Creature c, Sign s) => Signed?.Invoke(c, s);
        /// <summary>밤인가. 낮밤이 생기면 여기에 넣는다. 서식지가 읽는다.</summary>
        public static bool Night { get; set; }
        /// <summary>방장이 알려 준 생물을 만드는 중.</summary>
        internal static bool Mirroring;
        private static int packs;
        public static int NewPack() => ++packs;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { All.Clear(); Corpses.Clear(); Signed = null; Mirroring = false; Night = false; packs = 0; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Listen() { WeaponSounds.Played -= Heard; WeaponSounds.Played += Heard; }

        private static void Heard(SoundCue cue, Vector3 at, float loudness, ScriptableObject from)
        {
            for (int i = All.Count - 1; i >= 0; i--) All[i].Hear(at, loudness);
        }

        /// <summary>둘레의 동료에게 at을 알린다. 야생은 같은 종끼리, 군체는 모두. 알린 수를 돌려준다.</summary>
        public static int Alert(Creature caller, float radius, Vector3 at)
        {
            int n = 0; Vector3 here = caller.transform.position;
            for (int i = All.Count - 1; i >= 0; i--)
            {
                Creature c = All[i]; if (c == caller || c.data.faction != caller.data.faction || c.data.faction == Faction.Wild && c.data != caller.data) continue;
                if ((c.transform.position - here).sqrMagnitude < radius * radius && c.Rally(at, caller.Rival)) n++;
            }
            return n;
        }

        /// <summary>at 아래의 땅. up만큼 위에서 내려다본다. 플레이어 몸은 땅으로 치지 않는다.</summary>
        public static bool Ground(Vector3 at, float up, float down, out RaycastHit hit)
        {
            Vector3 from = at + Vector3.up * up; float left = up + down; hit = default;
            for (int i = 0; i < 2 && left > 0f; i++)
            {
                if (!Physics.Raycast(from, Vector3.down, out hit, left, Solid, QueryTriggerInteraction.Ignore)) return false;
                if (!IsPlayer(hit.collider)) return true;
                from = hit.point + Vector3.down * 0.02f; left -= hit.distance + 0.02f;
            }
            return false;
        }

        public static bool IsPlayer(Collider c) => Man(c);
        private static bool Man(Collider c) { for (int i = 0; i < PlayerHealth.All.Count; i++) if (PlayerHealth.All[i].Body == c) return true; return false; }

        public static Creature Spawn(CreatureData data, Vector3 at, float yaw, int pack = 0)
        {
            if (data == null || data.prefab == null || RPG.Coop.Party.Guest && !Mirroring) return null; // 들어온 사람의 세상에서는 방장이 알려 준 생물만 나온다
            if (Ground(at, 20f, 200f, out RaycastHit g)) at = g.point;
            Vector3 up = data.flies ? Vector3.up * data.altitude : data.centered ? Vector3.up * (data.height * 0.5f) : Vector3.zero;
            var c = Object.Instantiate(data.prefab, at + up, Quaternion.Euler(0f, yaw, 0f)).GetComponent<Creature>(); c.name = data.id; c.Settle(at, pack); return c;
        }
    }
}
