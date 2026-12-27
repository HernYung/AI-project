using RPG.Core;
using UnityEngine;
using UnityEngine.TextCore.Text;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 모든 화면이 함께 쓰는 판의 글꼴과 색. 켜질 때 저절로 붙는다.
    /// 글꼴은 게임에 담은 것(Resources/UI/Fonts, 모두 OFL)을 쓴다. 한국어·영어·일본어는 프리텐다드 JP, 중국어는 노토 산스 SC. 화면 글자는 Ui.uss가 걸고, 여기 것은 그림체 밖의 글자(손목 단말)가 쓴다.
    /// </summary>
    public static class UiPanel
    {
        private static readonly string[] Aids = { null, "cv-red", "cv-green", "cv-blue" };
        private static VisualElement top;
        /// <summary>지금 말의 글꼴.</summary>
        public static FontAsset Font { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { top = null; Font = null; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            var host = new GameObject("UiPanel"); Object.DontDestroyOnLoad(host); VisualElement root = Ui.Root(host, -100); if (root.panel == null) { Debug.LogError("[Ui] Resources/UI/Panel이 없다"); return; }
            top = root.panel.visualTree; Pick(); Loc.Changed += Pick;
            Dress(); GameSettings.Changed += Dress;
        }

        private static void Dress() { for (int i = 1; i < Aids.Length; i++) top.EnableInClassList(Aids[i], i == (int)GameSettings.Now.color); }

        private static void Pick()
        {
            string name = Loc.Now == Language.Chinese ? "NotoSansSC-" : "PretendardJP-"; FontAsset made = Own(name + "Medium"); if (made == null) { Debug.LogWarning("[Ui] 글꼴을 찾지 못했다: " + name); return; }
            Bold(made, Own(name + "Bold")); Font = made; top.style.unityFontDefinition = FontDefinition.FromSDFFont(Font);
        }
        private static FontAsset Own(string name) { var file = Resources.Load<Font>("UI/Fonts/" + name); return file != null ? FontAsset.CreateFontAsset(file) : null; }
        /// <summary>굵은 글자는 억지로 살찌우지 않고 굵은 글꼴로 그린다.</summary>
        private static void Bold(FontAsset regular, FontAsset bold) { if (bold != null && regular.fontWeightTable != null && regular.fontWeightTable.Length > 7) regular.fontWeightTable[7].regularTypeface = bold; }
    }
}
