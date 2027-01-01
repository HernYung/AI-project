using System;
using RPG.Core;
using RPG.Creatures;
using RPG.Machines;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 사이오닉 추출기의 탱크(IDEA-0061). 결정은 채광기로 캐고, 나머지 두 형태는 추출기로 빨아들인다.
    /// 날것(쓰러진 생물): 빨리 차고 버릴 것이 없지만 탱크에서 조금씩 샌다. 용액(샘물): 천천히 차고 새지 않지만 풀어 쓰면 일부만 남는다.
    /// 제작기에 대고 쓰면 거점 에너지로 붓는다. 플레이어에게 하나만 있고, 도구를 넣어 두어도 남는다.
    /// </summary>
    public class PsiTank : MonoBehaviour, ISaved
    {
        /// <summary>끝까지 뽑은 몸에서 얻는 성장 재료. 유전자 개조에 쓴다.</summary>
        public const string Specimen = "specimen";
        public const float Capacity = 60f, FluidYield = 0.6f;
        private const float Leak = 0.004f, BodyRate = 7f, PoolRate = 2.5f, PourRate = 40f; // Leak: 초마다 0.4%, 3분이면 절반

        public static PsiTank I { get; private set; }
        /// <summary>쓰러진 생물에게서 얻은 날것. 샌다.</summary>
        public float Raw { get; private set; }
        /// <summary>물에 녹아 있던 용액. 새지 않는다.</summary>
        public float Fluid { get; private set; }
        public float Total => Raw + Fluid;
        /// <summary>제작기에 부으면 얻을 거점 에너지.</summary>
        public float Worth => Raw + Fluid * FluidYield;
        /// <summary>추출기 옆에 띄울 한마디.</summary>
        public string Say { get; private set; } = "";
        /// <summary>빨아들였다(양) 또는 부었다(음수).</summary>
        public static event Action<float> Moved;
        private float sayUntil;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Moved = null; }
        private void Awake() { I = this; Save.Register("psi_tank", this); }
        private void OnDestroy() { if (I == this) I = null; }

        [Serializable] private struct Kept { public float raw, fluid; }
        public string Capture() => JsonUtility.ToJson(new Kept { raw = Raw, fluid = Fluid });
        public void Restore(string state) { var k = JsonUtility.FromJson<Kept>(state); Raw = Mathf.Max(0f, k.raw); Fluid = Mathf.Clamp(k.fluid, 0f, Capacity - Mathf.Min(Raw, Capacity)); }

        private void Update()
        {
            if (Raw > 0f) { Raw *= Mathf.Exp(-Leak * Time.deltaTime); if (Raw < 0.05f) Raw = 0f; }
            if (Say.Length > 0 && Time.time > sayUntil) Say = "";
        }

        private void Tell(string s) { Say = s; sayUntil = Time.time + 1.2f; }

        /// <summary>쓰러진 생물에게서 빨아들인다.</summary>
        public bool Draw(Creature body, float seconds, Vector3 at, Vector3 tip, out Vector3 from, out Vector3 to)
        {
            from = at; to = tip; float room = Capacity - Total; if (body.Psi < 0.05f) { Tell("남은 에너지가 없다"); return false; } if (room <= 0.01f) { Tell("탱크가 가득 찼다"); return false; }
            float n = body.DrawPsi(Mathf.Min(BodyRate * seconds, room)); Raw += n; Tell($"날것 추출: {Mathf.CeilToInt(body.Psi)} 남음"); Moved?.Invoke(n); RPG.Growth.PlayerGrowth g = RPG.Growth.PlayerGrowth.I;
            if (body.Psi <= 0f) { int take = body.data.health >= 900f ? 4 : body.data.health >= 250f ? 2 : 1; if (g != null) g.AddStock(Specimen, take); RPG.Audio.Sound.Play("feel/chip", at, 0.6f, 0.75f); RPG.UI.Hud.Notice($"생체 표본 {take}개를 얻었다", false, 3f); RPG.Story.StoryEvents.Raise("psi.drained"); } return true;
        }

        /// <summary>추출기가 seconds만큼 일했다. 한 일이 있으면 true, 빛이 흐를 두 끝을 돌려준다.</summary>
        public bool Work(Collider c, Vector3 at, Vector3 tip, float seconds, out Vector3 from, out Vector3 to)
        {
            from = at; to = tip; if (c == null) return false; float room = Capacity - Total;
            if (c.GetComponentInParent<MassConverter>() is MassConverter m)
            {
                from = tip; to = at; if (Total <= 0f) { Tell("탱크가 비었다"); return false; }
                float free = m.capacity - m.Energy; if (free <= 0.01f) { Tell("제작기가 가득 찼다"); return false; }
                float part = Mathf.Min(1f, PourRate * seconds / Total, free / Mathf.Max(0.01f, Worth)), gain = Worth * part, gone = Total * part; Raw *= 1f - part; Fluid *= 1f - part; m.Refund(gain); Tell("붓는 중"); Moved?.Invoke(-gone); return true;
            }
            if (c.GetComponentInParent<Creature>() is Creature body)
            {
                if (body.Dead) return Draw(body, seconds, at, tip, out from, out to); Tell("살아 있는 생물에게는 쓸 수 없다"); return false;
            }
            if (c.GetComponentInParent<PsiPool>() is PsiPool pool)
            {
                if (pool.Left < 0.05f) { Tell("샘이 말랐다. 다시 고일 때까지 기다린다"); return false; } if (room <= 0.01f) { Tell("탱크가 가득 찼다"); return false; }
                float n = pool.Draw(Mathf.Min(PoolRate * seconds, room)); Fluid += n; Tell($"용액 추출: {Mathf.CeilToInt(pool.Left)} 남음"); Moved?.Invoke(n); return true;
            }
            if (c.GetComponentInParent<OreVein>() != null) Tell("결정은 채광기로 캔다"); return false;
        }
    }
}
