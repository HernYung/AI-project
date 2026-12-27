using System.Collections.Generic;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using RPG.Core;
using RPG.Creatures;
using RPG.UI;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.Coop
{
    /// <summary>방 열기와 들어가기 화면. 첫 화면에서는 들어가고, 하던 게임의 일시정지에서는 연다.</summary>
    public static class CoopMenu
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            GameMenu.Items.Add(new GameMenu.Item { label = "함께 하기", title = true, pause = true, click = () => GameMenu.Page("함께 하기", Party.On ? Room : PlayerHealth.I != null ? Open : Enter) });
        }

        private static TextField Field(VisualElement body, string label, string key, int most, string first = "")
        {
            Ui.Text(body, label, "muted small"); var f = new TextField { maxLength = most, value = PlayerPrefs.GetString(key, first) }; f.AddToClassList("field"); f.RegisterValueChangedCallback(e => PlayerPrefs.SetString(key, e.newValue)); body.Add(f); return f;
        }

        private static void Open(VisualElement body)
        {
            TextField name = Field(body, "내 이름", "coop.name", 16); Ui.Text(body, "지금 하던 세상에 친구를 부릅니다. 최대 5명까지 함께 할 수 있고, 친구들은 승무원의 몸으로 들어옵니다. 사람이 많을수록 생물도 많아집니다.", "text gap");
            Ui.Button(body, "방 열기", () => { string why = CoopSession.Host(name.value); if (why != null) { Hud.Notice(why, true); return; } GameMenu.Back(); GameMenu.Page("함께 하기", Room); }, "wide"); Ui.Button(body, "뒤로", GameMenu.Back, "wide");
        }

        private static void Enter(VisualElement body)
        {
            TextField name = Field(body, "내 이름", "coop.name", 16), at = Field(body, "방장의 주소", "coop.at", 64); Ui.Text(body, "방장에게 주소를 물어보세요. 같은 집이면 방장 화면에 나오는 주소를 그대로 쓰면 됩니다.", "muted small");
            Ui.Button(body, "들어가기", () => { string why = CoopSession.Join(at.value, name.value); if (why != null) Hud.Notice(why, true); else Hud.Notice("방에 들어가는 중입니다.", false, 8f); }, "wide"); Ui.Button(body, "뒤로", GameMenu.Back, "wide");
        }

        private static void Room(VisualElement body)
        {
            CoopSession s = CoopSession.I; if (s == null) { GameMenu.Back(); return; }
            if (Party.Hosting) { Ui.Text(body, "친구에게 알려 줄 주소", "muted small"); foreach (string a in Addresses()) Raw(body, s.OpenPort == Link.Port ? a : $"{a}:{s.OpenPort}", "text"); Ui.Text(body, "다른 집에서 들어오려면 공유기에서 27820번 문을 이 컴퓨터로 열어 두어야 합니다.", "muted small gap"); }
            Ui.Text(body, "함께 하는 사람", "muted small"); Raw(body, PlayerPrefs.GetString("coop.name", ""), "text"); foreach (CoopMan m in s.Men.Values) if (m != null) Raw(body, m.Name, "text");
            Ui.Button(body, Party.Hosting ? "방 닫기" : "방에서 나가기", () => GameMenu.Confirm(Party.Hosting ? "방을 닫을까요? 들어온 사람은 모두 나갑니다." : "방에서 나갈까요?", Party.Hosting ? "닫기" : "나가기", () => { GameMenu.Resume(); CoopSession.Leave(); }), "wide"); Ui.Button(body, "뒤로", GameMenu.Back, "wide");
        }
        private static void Raw(VisualElement body, string text, string css) { var l = new Label(string.IsNullOrEmpty(text) ? "대원" : text); l.AddToClassList(css); body.Add(l); } // 이름과 주소는 옮기지 않는다

        /// <summary>이 컴퓨터의 집 안 주소.</summary>
        private static List<string> Addresses()
        {
            var all = new List<string>(); foreach (NetworkInterface n in NetworkInterface.GetAllNetworkInterfaces()) { if (n.OperationalStatus != OperationalStatus.Up || n.NetworkInterfaceType == NetworkInterfaceType.Loopback) continue; IPInterfaceProperties p = n.GetIPProperties(); bool way = false; foreach (GatewayIPAddressInformation g in p.GatewayAddresses) way |= g.Address.AddressFamily == AddressFamily.InterNetwork && !g.Address.Equals(IPAddress.Any); if (!way) continue; foreach (UnicastIPAddressInformation u in p.UnicastAddresses) if (u.Address.AddressFamily == AddressFamily.InterNetwork) all.Add(u.Address.ToString()); }
            if (all.Count == 0) all.Add("127.0.0.1"); return all;
        }
    }
}
