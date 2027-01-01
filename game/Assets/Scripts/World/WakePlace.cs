using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using UnityEngine;

namespace RPG.World
{
    /// <summary>쓰러진 뒤 깨어날 자리. 처음 자리, 거주 모듈 안, 관문 앞, 개척지 문 안 가운데 가 본 적이 있고 쓰러진 곳에서 가장 가까운 곳. 겪은 일에서 셈하므로 저장하지 않는다.</summary>
    public static class WakePlace
    {
        public static void Nearest(Vector3 fell, ref Vector3 at, ref Quaternion turn)
        {
            if (CampFog.I == null) return; float best = Flat(fell, at); Vector3 p;
            HabModule hab = Object.FindFirstObjectByType<HabModule>(); if (hab != null && hab.State == HabModule.Stage.Landed && StoryEvents.Has("hab.entered") && Flat(fell, hab.transform.position) < best && Inside(hab, out p)) { best = Flat(fell, p); at = p; turn = Quaternion.LookRotation(-hab.transform.forward); }
            if (StoryEvents.Has(Road.Gate) && Road.Find(Road.Gate, out Vector3 gate) && Flat(fell, gate) < best && Clear(gate + Vector3.left * 170f, out p)) { best = Flat(fell, p); at = p; turn = Quaternion.LookRotation(Vector3.right); } // 관문의 것이 알아채지 못할 만큼 서쪽
            if (StoryEvents.Has(Road.Reached) && Colony.I != null && Flat(fell, Colony.I.yard.position) < best && Clear(Colony.I.yard.position, out p)) { at = p; turn = Quaternion.LookRotation(Vector3.left); }
        }
        private static float Flat(Vector3 a, Vector3 b) => new Vector2(a.x - b.x, a.z - b.z).sqrMagnitude;
        private static bool Fits(Vector3 p) => !Physics.CheckCapsule(p + Vector3.up * 0.5f, p + Vector3.up * 1.5f, 0.34f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore);

        private static bool Inside(HabModule hab, out Vector3 at)
        {
            foreach (float z in new[] { 1f, 0.5f, 1.5f, 0f, 2f, -2.5f }) if (Physics.Raycast(hab.transform.TransformPoint(0f, 4f, z), Vector3.down, out RaycastHit g, 2.5f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) && Fits(g.point + Vector3.up * 0.05f)) { at = g.point + Vector3.up * 0.05f; return true; } at = default; return false;
        }
        private static bool Clear(Vector3 about, out Vector3 at)
        {
            for (int k = 0; k < 24; k++) if (CreatureWorld.Ground(about + Quaternion.Euler(0f, k * 137.5f, 0f) * Vector3.forward * (k * 1.8f), 60f, 160f, out RaycastHit g) && g.normal.y > 0.8f && !CreatureLand.Deep(g.point) && Fits(g.point + Vector3.up * 0.1f)) { at = g.point + Vector3.up * 0.1f; return true; } at = default; return false;
        }
    }
}
