using System;
using RPG.Creatures;
using RPG.Items;
using RPG.Machines;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 왼팔의 단말기. 소지품 창을 열면 팔을 들어 뚜껑을 편 뒤에 창이 뜨고, 닫으면 내린다. 지도 창이 생기면 Lift를 부르면 된다.
    /// 화면에는 체력, 산소, 목표를 그린다. 그림판은 내용이 바뀐 몇 프레임만 켜고 그림은 텍스처에 남는다.
    /// </summary>
    [DefaultExecutionOrder(70)]
    public class WristTerminal : MonoBehaviour
    {
        private const float LiftSeconds = 0.42f, DeploySpeed = 3.4f, Critical = 0.3f;
        private const int Wide = 512, High = 400, DrawFrames = 3;
        /// <summary>왼 손등을 눈앞 아래에 가로로 눕힌다. 든 것은 오른쪽 아래로 비킨다.</summary>
        private static readonly HandClip Look = new HandClip("Terminal", 0.42f).W(0, 0, 0, 0, stop: true).W(0.34f, 9, -14, -5, 22, 14, 12, true).LE(0, -26, -46, 20, 0, 0, 40).LE(0.36f, 15.3f, -19.8f, 32.9f, 22.9f, -130.3f, 57, "Relax", true).Stay();

        /// <summary>팔을 들고 있다.</summary>
        public bool Raised { get; private set; }
        /// <summary>화면을 새로 그린 횟수. 검사가 본다.</summary>
        public int Drawn { get; private set; }
        public Texture Screen => shown;
        public Transform Model => motion != null ? motion.transform : null;

        private PlayerView view;
        private PartMotion motion;
        private RenderTexture page, shown; // page에 그리고, 다 그려지면 shown에 옮겨 보여 준다
        private PanelSettings panel;
        private Material glass;
        private GameObject host;
        private UIDocument doc;
        private VisualElement sheet, life, air;
        private Label lifeText, airText, goal;
        private Action open;
        private float raisedAt, look;
        private int lifeWas = -1, airWas = -1, drawing;
        private string goalWas;
        private bool opened;

        public void Setup(PlayerView v)
        {
            view = v; ViewBank b = v.Bank; if (b.terminal == null) { enabled = false; return; }
            Transform t = Instantiate(b.terminal, v.Arsenal.View.Arms.left.lower, false).transform; t.name = "WristTerminal"; t.localPosition = b.terminalAt; t.localRotation = b.terminalTurn; motion = t.GetComponent<PartMotion>(); Fit(); BodySuit.Changed += Fit; PowerSuit.Changed += Fit; motion.Snap("Deploy", PartMotion.Hold, 0f); Paper(t); ItemScreens.Raise = LiftBag;
        }
        /// <summary>맨팔에는 띠를 팔 굵기만큼 조인다.</summary>
        private void Fit() { if (motion == null) return; bool plated = PowerSuit.Worn && view.Bank.armorArms != null; motion.transform.localPosition = plated ? view.Bank.armorTerminalAt : view.Bank.terminalAt; motion.transform.localScale = view.Bank.terminalScale * (plated ? view.Bank.armorTerminalSize : BodySuit.Worn || view.Bank.bareArms == null ? 1f : BareFit); }
        private const float BareFit = 0.6f;
        private void OnDestroy()
        {
            BodySuit.Changed -= Fit; PowerSuit.Changed -= Fit; if (ItemScreens.Raise == LiftBag) ItemScreens.Raise = null; if (host != null) Destroy(host); if (panel != null) Destroy(panel); if (glass != null) Destroy(glass); if (page != null) { page.Release(); Destroy(page); } if (shown != null) { shown.Release(); Destroy(shown); }
        }

        // ---------- 들기 ----------
        private bool LiftBag(ItemScreens s) => Lift(s.ShowBag);
        /// <summary>팔을 든 뒤 창을 연다. 지금 들 수 없으면(장전, 무기 바꾸기 등) false이고, 부른 쪽이 창을 바로 연다.</summary>
        public bool Lift(Action show)
        {
            if (!enabled || motion == null) return false; if (Raised) return !opened; WeaponArsenal a = view.Arsenal; Gun gun = a.Current;
            if (!view.OnFoot || !a.isActiveAndEnabled || a.Switching || a.View.Aiming > 0.1f || gun != null && gun.Reloading || a.View.Acting != null && a.View.Acting != "Inspect" || !a.View.Act(Look)) return false;
            Raised = true; opened = false; open = show; raisedAt = Time.unscaledTime; look = 0f; motion.Play("Deploy", PartMotion.Hold, DeploySpeed, true); return true;
        }
        private void Lower() { Raised = false; open = null; if (view.Arsenal.View.Acting == Look.name) view.Arsenal.View.StopAct(); motion.Play("Deploy", PartMotion.Hold, -DeploySpeed, true); }

        private void LateUpdate()
        {
            if (drawing > 0 && --drawing == 0) { Graphics.Blit(page, shown); host.SetActive(false); } /* 판을 끄면 빈 화면이 한 번 더 그려지므로 그 전에 옮긴다 */ if (!Raised) return;
            if (Time.unscaledTime >= look) { look = Time.unscaledTime + 0.5f; Read(); }
            if (!opened) { if (!view.OnFoot || view.Arsenal.View.Acting != Look.name) { Lower(); return; } if (Time.unscaledTime - raisedAt < LiftSeconds) return; opened = true; open?.Invoke(); if (motion != null) motion.Play("Use", PartMotion.Action); return; }
            if (!UiFocus.Busy || !view.OnFoot) Lower(); // 창이 닫혔다
        }

        // ---------- 화면 ----------
        private void Paper(Transform t)
        {
            var asset = Resources.Load<PanelSettings>("UI/Panel"); var style = Resources.Load<StyleSheet>("UI/Ui"); if (asset == null || style == null) return;
            page = new RenderTexture(Wide, High, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "WristTerminal" }; shown = new RenderTexture(Wide, High, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "WristTerminal Shown", useMipMap = true, autoGenerateMips = true, anisoLevel = 4 }; panel = Instantiate(asset); panel.name = "WristTerminal"; panel.targetTexture = page; panel.scaleMode = PanelScaleMode.ConstantPixelSize; panel.scale = 1f; panel.clearColor = true; panel.colorClearValue = new Color(0.012f, 0.03f, 0.045f, 1f);
            foreach (Renderer r in t.GetComponentsInChildren<Renderer>(true)) { Material[] m = r.sharedMaterials; int k = Array.FindIndex(m, x => x != null && x.name == "M_TerminalScreen"); if (k < 0) continue; if (glass == null) glass = new Material(m[k]); m[k] = glass; r.sharedMaterials = m; } if (glass != null) glass.SetTexture("_BaseMap", shown);
            host = new GameObject("WristTerminal Page"); host.SetActive(false); host.transform.SetParent(transform, false); doc = host.AddComponent<UIDocument>(); doc.panelSettings = panel;
            sheet = Ui.Box(null, "root"); sheet.styleSheets.Add(style); if (UiPanel.Font != null) sheet.style.unityFontDefinition = FontDefinition.FromSDFFont(UiPanel.Font); sheet.style.paddingLeft = sheet.style.paddingRight = 28; sheet.style.paddingTop = 20;
            life = Line("체력", out lifeText); VisualElement breath = Ui.Box(sheet, "row between"); Ui.Text(breath, "공기", "text").style.fontSize = 28; airText = Ui.Text(breath, "", "text"); airText.style.fontSize = 28; Label head = Ui.Text(sheet, "목표", "text muted"); head.style.marginTop = 14; head.style.fontSize = 24; goal = Ui.Text(sheet, "", "text"); goal.style.fontSize = 28; goal.style.maxHeight = 104; goal.style.overflow = Overflow.Hidden;
        }
        private VisualElement Line(string name, out Label value)
        {
            VisualElement row = Ui.Box(sheet, "row between"); Ui.Text(row, name, "text").style.fontSize = 28; value = Ui.Text(row, "", "text"); value.style.fontSize = 28; VisualElement bar = Ui.Bar(sheet); bar.parent.style.height = 14; bar.parent.style.marginBottom = 10; return bar;
        }

        /// <summary>보이는 값이 바뀌었을 때만 다시 그린다. 막대는 5%씩 움직인다.</summary>
        private void Read()
        {
            if (host == null) return; PlayerHealth hp = PlayerHealth.I; float body = hp != null ? hp.Health / Mathf.Max(1f, hp.maxHealth) : 1f; int l = Mathf.CeilToInt(body * 20f), a = (SuitHelmet.Bare ? 2 : 0) + (RPG.World.Air.Breathable(view.Eye.position) ? 1 : 0); string g = Hud.Goal; if (l == lifeWas && a == airWas && string.Equals(g, goalWas)) return;
            lifeWas = l; airWas = a; goalWas = g; lifeText.text = l * 5 + "%"; airText.text = a >= 2 ? "헬멧 벗음" : a == 1 ? "숨 쉴 수 있음" : "헬멧 필요"; goal.text = g.Length > 0 ? g : "없음"; Ui.Fill(life, l * 0.05f); life.parent.EnableInClassList("warn", body < Critical);
            host.SetActive(true); doc.rootVisualElement.Add(sheet); drawing = DrawFrames; Drawn++;
        }
    }
}
