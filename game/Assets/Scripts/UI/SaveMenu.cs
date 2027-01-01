using System.Collections.Generic;
using RPG.Core;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>첫 화면과 일시정지에 이어하기, 저장, 불러오기를 더하고 저장 알림을 띄운다. 설정의 화면 흔들림도 연출에 넘긴다.</summary>
    public static class SaveMenu
    {
        private const int Slots = 6;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            GameMenu.NewGame = () => { if (RPG.Story.Career.List().Count > 0) GameMenu.Page("새로 시작", Who); else Save.NewGame(GameMenu.FirstScene); };
            GameMenu.Items.Add(new GameMenu.Item { label = "이어하기", title = true, shown = () => SaveDisk.List().Count > 0, click = () => { List<SaveInfo> all = SaveDisk.List(); if (all.Count > 0) Save.Load(all[0].slot); } });
            GameMenu.Items.Add(new GameMenu.Item { label = "저장", pause = true, shown = () => Save.WhyNot == null, click = () => GameMenu.Page("저장", WriteList) });
            GameMenu.Items.Add(new GameMenu.Item { label = "불러오기", title = true, pause = true, shown = () => !RPG.Coop.Party.On && SaveDisk.List().Count > 0, click = () => GameMenu.Page("불러오기", ReadList) });
            Save.Written += (slot, ok) => Hud.Notice(ok ? "저장했습니다." : "저장하지 못했습니다. 디스크 공간을 확인하세요.", !ok); Save.Failed += why => Hud.Notice(why, true);
            Shake(); GameSettings.Changed += Shake;
        }
        private static void Shake() => PlayerFeel.Shake = GameSettings.Now.shake;

        /// <summary>1부를 마친 적이 있으면: 처음부터, 또는 그때의 몸과 짐으로.</summary>
        private static void Who(VisualElement body)
        {
            ScrollView list = Ui.List(body); Ui.Button(list, "처음부터", () => Save.NewGame(GameMenu.FirstScene), "wide");
            foreach (RPG.Story.CareerFile c in RPG.Story.Career.List()) { RPG.Story.CareerFile pick = c; Ui.Button(list, $"{Loc.T("지난 여정의 몸으로")}   {c.Time:yyyy-MM-dd HH:mm}   {c.days}{Loc.T("일째에 도착")}   {(int)c.playSeconds / 3600}:{(int)c.playSeconds / 60 % 60:00}", () => RPG.Story.Career.Begin(pick, GameMenu.FirstScene, false), "wide"); }
            Ui.Button(body, "뒤로", GameMenu.Back);
        }

        private static string Title(SaveInfo s) => $"{(s.auto ? "자동 저장" : "저장 " + s.slot.Replace("slot", ""))}   {(s.title.Length > 0 ? s.title + "   " : "")}{s.Time:yyyy-MM-dd HH:mm}   {(int)s.playSeconds / 3600}시간 {(int)s.playSeconds / 60 % 60}분";

        private static void ReadList(VisualElement body) { ScrollView list = Ui.List(body); foreach (SaveInfo s in SaveDisk.List()) { string slot = s.slot; Ui.Button(list, Title(s), () => Save.Load(slot), "wide"); } Ui.Button(body, "뒤로", GameMenu.Back); }

        private static void WriteList(VisualElement body)
        {
            ScrollView list = Ui.List(body); List<SaveInfo> all = SaveDisk.List();
            for (int k = 1; k <= Slots; k++)
            {
                string slot = "slot" + k; SaveInfo had = all.Find(s => s.slot == slot);
                Ui.Button(list, had != null ? Title(had) : $"저장 {k}   비어 있음", () => { if (had == null) Put(slot); else GameMenu.Confirm("이 칸에 덮어쓸까요?", "덮어쓰기", () => Put(slot)); }, "wide");
            }
            Ui.Button(body, "뒤로", GameMenu.Back);
        }
        private static void Put(string slot) { Save.Write(slot); GameMenu.Resume(); }
    }
}
