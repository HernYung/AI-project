using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using RPG.Core;
using RPG.FirstPerson;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace RPG.World
{
    /// <summary>
    /// 체험 장면(Showcase)의 규칙: 예비 탄이 줄지 않고, 구석에 조작 안내를 띄우고, 혹시 땅 밑으로 빠지면 처음 자리로 돌려놓는다. 저장은 하지 않는다.
    /// 실행 파일을 "-tour 폴더"로 켜면 정해진 자리를 돌며 화면을 찍고 프레임 시간을 재어 tour.csv에 적은 뒤 꺼진다.
    /// </summary>
    public class Showcase : MonoBehaviour
    {
        [Serializable] public struct Stop { public string name; public Vector3 eye, look; }
        [Tooltip("-tour가 도는 자리(월드)")] public Stop[] stops = new Stop[0];
        [Tooltip("이보다 낮으면 처음 자리로")] public float floor = -12f;
        private const string Help = "이동 WASD · 달리기 Shift · 점프 Space\n왼쪽 클릭 발사 · 오른쪽 클릭 조준 · R 장전\n1 소총 · 2 권총\n예비 탄은 줄지 않습니다 · 탄창이 비면 R\n문은 다가가면 열립니다 · 단추와 승강기는 바라보고 E\nN 헬멧 벗기 · 쓰기(배 안에서) · F1 안내 숨기기\n{0}\n사격장: 위층 에어록에서 바깥문 조작판(E)을 열고 나가기\nESC 메뉴와 종료";

        private FirstPersonController player; private CharacterController body; private WeaponArsenal arsenal; private VisualElement card; private bool shown = true; private Vector3 home; private Quaternion facing;

        private void Start()
        {
            player = FindFirstObjectByType<FirstPersonController>(); body = player.GetComponent<CharacterController>(); arsenal = player.GetComponent<WeaponArsenal>(); home = player.transform.position; facing = player.transform.rotation; Save.Hold(this);
            var lift = FindFirstObjectByType<ShipLift>(); if (lift != null) lift.Call(true); /* 아래층에서 시작하므로 승강기도 아래에 둔다 */ SuitHelmet.Set(true); /* 배 안에서는 헬멧을 벗고 시작한다. 밖에 나가면 규칙대로 저절로 쓴다 */ GameMenu.Items.Clear(); // 저장과 불러오기는 체험판에 없다
            VisualElement root = Ui.Root(gameObject, 5); root.pickingMode = PickingMode.Ignore; card = Ui.Box(root, ""); card.pickingMode = PickingMode.Ignore; IStyle s = card.style; s.position = Position.Absolute; s.left = 24f; s.top = 24f; s.paddingLeft = s.paddingRight = 14f; s.paddingTop = s.paddingBottom = 10f; s.backgroundColor = new Color(.03f, .04f, .05f, .55f);
            Label text = Ui.Text(card, Help.Replace("{0}", Filled() ? "캐릭터: 식당 앞문으로 나가 계단 아래 격납고" : "격납고: 식당 앞문으로 나가 계단 아래(받침은 캐릭터가 설 자리)")); text.style.fontSize = 17f; text.style.color = new Color(.93f, .95f, .96f); text.style.whiteSpace = WhiteSpace.Normal;
            string[] a = Environment.GetCommandLineArgs(); int i = Array.IndexOf(a, "-tour"); if (i >= 0 && i + 1 < a.Length && !Application.isEditor) StartCoroutine(Tour(a[i + 1]));
        }
        private static bool Filled() { for (int i = 1; i <= 5; i++) { GameObject s = GameObject.Find("CharacterSlot_" + i); if (s != null && s.GetComponentInChildren<Renderer>() != null) return true; } return false; }
        private void OnDestroy() => Save.Release(this);

        private void Update()
        {
            foreach (AmmoType t in Ammo) if (arsenal.Ammo(t) < 200) arsenal.SetAmmo(t, 300);
            if (Keyboard.current != null && Keyboard.current.f1Key.wasPressedThisFrame) { shown = !shown; Ui.Show(card, shown); }
            if (player.transform.position.y < floor && PlayerState.Riding == null) Home();
        }
        private static readonly AmmoType[] Ammo = (AmmoType[])Enum.GetValues(typeof(AmmoType));
        private void Home() { body.enabled = false; player.transform.SetPositionAndRotation(home, facing); body.enabled = true; }

        private IEnumerator Tour(string dir)
        {
            Directory.CreateDirectory(dir); QualitySettings.vSyncCount = 0; Application.targetFrameRate = -1; Application.runInBackground = true; player.enabled = false; body.enabled = false; arsenal.Scripted = true; Camera cam = Camera.main; Transform eye = cam.transform; var times = new FrameTiming[1];
            var text = new StringBuilder($"# {SystemInfo.graphicsDeviceName}, {Screen.width}x{Screen.height}, {QualitySettings.names[QualitySettings.GetQualityLevel()]}\n자리,평균ms,느린1%ms,평균FPS,CPUms,GPUms\n"); yield return new WaitForSecondsRealtime(5f);
            foreach (Stop s in stops)
            {
                Vector3 d = s.look - s.eye; player.transform.rotation = Quaternion.Euler(0f, Quaternion.LookRotation(d).eulerAngles.y, 0f); player.transform.position += s.eye - eye.position; eye.rotation = Quaternion.LookRotation(d); bool fire = s.name.Contains("사격"); arsenal.ScriptFire = fire;
                yield return new WaitForSecondsRealtime(fire ? .6f : 2.5f); ScreenCapture.CaptureScreenshot($"{dir}/{s.name}.png"); yield return new WaitForSecondsRealtime(.7f);
                var frames = new List<float>(); double cpu = 0, gpu = 0; int got = 0; float end = Time.realtimeSinceStartup + 3f;
                while (Time.realtimeSinceStartup < end) { yield return null; frames.Add(Time.unscaledDeltaTime * 1000f); FrameTimingManager.CaptureFrameTimings(); if (FrameTimingManager.GetLatestTimings(1, times) == 1 && times[0].gpuFrameTime > 0) { cpu += times[0].cpuMainThreadFrameTime; gpu += times[0].gpuFrameTime; got++; } }
                arsenal.ScriptFire = false; frames.Sort(); float sum = 0f; foreach (float f in frames) sum += f; float mean = sum / frames.Count; got = Mathf.Max(1, got);
                text.AppendLine(string.Format(CultureInfo.InvariantCulture, "{0},{1:F2},{2:F2},{3:F0},{4:F2},{5:F2}", s.name, mean, frames[(int)(frames.Count * .99f)], 1000f / mean, cpu / got, gpu / got));
            }
            File.WriteAllText($"{dir}/tour.csv", text.ToString(), new UTF8Encoding(true)); GameMenu.Pause(); yield return new WaitForSecondsRealtime(1f); ScreenCapture.CaptureScreenshot($"{dir}/메뉴.png"); yield return new WaitForSecondsRealtime(1.5f); Application.Quit();
        }
    }
}
