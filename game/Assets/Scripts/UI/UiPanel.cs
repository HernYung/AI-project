using RPG.Core;
using UnityEngine;
using UnityEngine.TextCore.Text;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 모든 화면이 함께 쓰는 판의 글꼴과 색. 켜질 때 저절로 붙는다.
    /// 글꼴은 Resources/UI/Font(배포할 수 있는 한글 글꼴을 이 이름으로 넣으면 된다. 굵은 것은 FontBold)를 쓰고, 없으면 사용자 컴퓨터에 깔린 한글 글꼴을 빌린다. 빌린 글꼴은 게임에 담기지 않는다.
    /// </summary>
    public static class UiPanel
    {
        private static readonly string[] Families = { "Malgun Gothic", "맑은 고딕", "Noto Sans CJK KR", "Noto Sans KR", "Apple SD Gothic Neo", "NanumGothic" };
        private static readonly string[] Aids = { null, "cv-red", "cv-green", "cv-blue" };
        private static VisualElement top;
        /// <summary>지금 쓰는 글꼴. 한글 글꼴을 못 찾으면 null(Unity 기본 글꼴로 나온다).</summary>
        public static FontAsset Font { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { top = null; Font = null; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            var host = new GameObject("UiPanel"); Object.DontDestroyOnLoad(host); VisualElement root = Ui.Root(host, -100); if (root.panel == null) { Debug.LogError("[Ui] Resources/UI/Panel이 없다"); return; }
            top = root.panel.visualTree; Font = Pick(); if (Font != null) top.style.unityFontDefinition = FontDefinition.FromSDFFont(Font); else Debug.LogWarning("[Ui] 한글 글꼴을 찾지 못했다");
            Dress(); GameSettings.Changed += Dress;
        }

        private static void Dress() { for (int i = 1; i < Aids.Length; i++) top.EnableInClassList(Aids[i], i == (int)GameSettings.Now.color); }

        private static FontAsset Pick()
        {
            FontAsset own = Own("UI/Font"); if (own != null) { Bold(own, Own("UI/FontBold")); return own; }
            foreach (string family in Families) { FontAsset f = FontAsset.CreateFontAsset(family, "Regular"); if (f == null) continue; Bold(f, FontAsset.CreateFontAsset(family, "Bold")); return f; }
            return null;
        }

        private static FontAsset Own(string path) { var made = Resources.Load<FontAsset>(path); if (made != null) return made; var file = Resources.Load<Font>(path); return file != null ? FontAsset.CreateFontAsset(file) : null; }
        /// <summary>굵은 글자는 억지로 살찌우지 않고 굵은 글꼴로 그린다.</summary>
        private static void Bold(FontAsset regular, FontAsset bold) { if (bold != null && regular.fontWeightTable != null && regular.fontWeightTable.Length > 7) regular.fontWeightTable[7].regularTypeface = bold; }
    }
}
