using UnityEngine;

namespace RPG.Effects
{
    /// <summary>효과가 쓰는 셰이더와 그림. Resources/FxBank.asset 하나뿐이고 FxBuilder가 만든다. 셰이더를 여기서 가리켜야 빌드에 들어간다.</summary>
    public class FxBank : ScriptableObject
    {
        public Shader smoke, glow, distort, decal, debris, surface, cloak, shield, holo, membrane;
        public Texture2D smokeA, smokeB, flame, liquid, noise, decalA, decalB;

        private static FxBank one;
        private static bool looked;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { one = null; looked = false; }

        public static FxBank I
        {
            get { if (!looked) { looked = true; one = Resources.Load<FxBank>("FxBank"); if (one == null) Debug.LogWarning("[Fx] Resources/FxBank.asset이 없다. 메뉴 RPG/효과 은행 만들기를 한 번 돌린다."); } return one; }
        }

        public bool Complete => smoke && glow && distort && decal && debris && surface && cloak && shield && holo && membrane && smokeA && smokeB && flame && liquid && noise && decalA && decalB;
    }
}
