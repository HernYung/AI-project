using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using RPG.Core;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using RPG.UI;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>첫 지역에서 모든 창을 열어 뒤 풍경과 함께 찍는다. 사진 폴더는 RPG_SHOTS 아래 ui. 말마다 넘치는 글도 센다.</summary>
    public static class UiShots
    {
        [MenuItem("RPG/점검/창 사진")] public static void Run() => RunIn("UiShots", "Assets/Scenes/Region01.unity", () => { var o = Object.FindFirstObjectByType<RPG.Story.Opening>(FindObjectsInactive.Include); if (o != null) o.play = false; });
        private static string dir;

        private static IEnumerator Shot(string name)
        {
            yield return null; yield return null; string wide = ""; int n = 0; // 칸보다 넓은 글
            foreach (UIDocument d in Object.FindObjectsByType<UIDocument>(FindObjectsSortMode.None)) if (d.rootVisualElement != null) foreach (TextElement t in d.rootVisualElement.Query<TextElement>().ToList()) if (t.resolvedStyle.display == DisplayStyle.Flex && t.text.Length > 0 && t.contentRect.width > 1f && t.resolvedStyle.whiteSpace == WhiteSpace.NoWrap && t.MeasureTextSize(t.text, 0f, VisualElement.MeasureMode.Undefined, 0f, VisualElement.MeasureMode.Undefined).x > t.contentRect.width + 2f) { n++; if (n < 5) wide += " [" + t.text + "]"; }
            Report("글이 칸 안에 든다 " + name, n == 0, wide); var panel = Resources.Load<PanelSettings>("UI/Panel"); bool clear = panel.clearColor; var rt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Camera cam = Camera.main; cam.targetTexture = rt; panel.clearColor = false; panel.targetTexture = rt;
            for (int i = 0; i < 4; i++) yield return null; RenderTexture.active = rt; var page = new Texture2D(1920, 1080, TextureFormat.RGB24, false); page.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{name}.jpg", page.EncodeToJPG(90)); panel.targetTexture = null; panel.clearColor = clear; if (cam != null) cam.targetTexture = null; Object.Destroy(page); Object.Destroy(rt);
        }

        internal static IEnumerator Script()
        {
            string to = System.Environment.GetEnvironmentVariable("RPG_SHOTS"); dir = (string.IsNullOrEmpty(to) ? Path.GetFullPath("Temp/Shots") : to) + "/ui"; Directory.CreateDirectory(dir); yield return 3f; GameMenu.Resume();
            Inventory bag = Inventory.I; var screens = Object.FindFirstObjectByType<ItemScreens>(); foreach (string id in new[] { "pistol_gauss", "rifle_gauss", "shotgun_breach", "med_small", "grenade_frag", "tool_miner", "tool_welder" }) { ItemData d = ItemBook.Find(id); if (d != null) bag.Store.Add(d, id == "med_small" || id == "grenade_frag" ? 3 : 1); }
            foreach (ItemKind k in new[] { ItemKind.Ore, ItemKind.Material, ItemKind.Part, ItemKind.Mod }) foreach (ItemData d in ItemBook.Data.items.Where(x => x.kind == k && x.Carried && x.weight < 2f).Take(3)) bag.Store.Add(d, 2);
            foreach (ItemData d in ItemBook.Data.items.Where(x => x.wear != WearSlot.None).Take(3)) { bag.Store.Add(d, 1); RPG.Items.Stack s = bag.Store.stacks.FirstOrDefault(x => x.item == d); if (s != null) bag.Ask(s); } bag.SetQuick(0, ItemBook.Find("shotgun_breach")); bag.SetQuick(1, ItemBook.Find("med_small"));
            FieldInfo picked = typeof(ItemScreens).GetField("picked", BindingFlags.NonPublic | BindingFlags.Instance), dirty = typeof(ItemScreens).GetField("dirty", BindingFlags.NonPublic | BindingFlags.Instance); void Pick(string id) { picked.SetValue(screens, bag.Store.stacks.FirstOrDefault(s => s.item.id == id)); dirty.SetValue(screens, true); }
            var box = Object.FindObjectsByType<Storage>(FindObjectsSortMode.None).FirstOrDefault(s => s.name == "Personal Box"); var maker = Object.FindFirstObjectByType<MassConverter>(); var capsule = Object.FindFirstObjectByType<GrowthCapsule>(); var menu = Object.FindFirstObjectByType<GameMenu>();
            for (int l = 0; l < 4; l++)
            {
                Loc.Set((Language)l); string at = l + "_"; yield return .3f;
                screens.ShowBag(); Pick("rifle_gauss"); yield return Shot(at + "bag"); if (l == 0) { Pick("med_small"); yield return Shot(at + "bag_med"); } screens.Close();
                if (box != null) { Stand(box.transform.position + Vector3.up * .1f + (Man.position - box.transform.position).normalized); screens.ShowBox(box, bag); yield return Shot(at + "box"); screens.Close(); }
                if (maker != null) { Stand(maker.transform.position + maker.transform.forward * 1.5f); screens.ShowConverter(maker, bag); yield return Shot(at + "make"); screens.Close(); }
                Report("지도가 열린다", MapWindow.I.Show()); yield return Shot(at + "map"); MapWindow.I.Hide();
                if (capsule != null) { if (l == 0) { capsule.Interact(Man.GetComponent<Interactor>()); yield return 1.6f; } if (capsule.Window != null) { if (l > 0) capsule.Window.Show(true); capsule.Window.Open(GrowthWindow.Tab.Body); yield return Shot(at + "growth_body"); capsule.Window.Open(GrowthWindow.Tab.Skill); yield return Shot(at + "growth_skill"); capsule.Window.Show(false); } }
                GameMenu.Pause(); yield return Shot(at + "pause"); GameMenu.Resume(); typeof(GameMenu).GetMethod("ShowTitle", BindingFlags.NonPublic | BindingFlags.Instance).Invoke(menu, null); yield return Shot(at + "title"); typeof(GameMenu).GetMethod("Close", BindingFlags.NonPublic | BindingFlags.Instance).Invoke(menu, null);
            }
            Loc.Set(Language.Korean); Loading.Go(GameMenu.TitleScene); Report("불러오는 화면이 뜬다", Loading.On); yield return Shot("0_load"); yield return Until(() => !Loading.On, 20f); Report("불러오면 걷히고 첫 화면이 나온다", !Loading.On && UnityEngine.SceneManagement.SceneManager.GetActiveScene().name == GameMenu.TitleScene);
        }
    }
}
