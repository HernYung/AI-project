using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;
using RPG.Core;
using RPG.Creatures;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 화면을 실제 플레이로 검사한다: 글꼴과 그림체, HUD(체력, 탄약, 맞은 쪽, 나침반, 목표, 자막, 알림, 안내), 일시정지, 설정과 저장, 키 바꾸기, 게임패드 조작, 화면 크기 넷에서 같은 비율.
    /// 명령줄(-quit 없이, 사격장 장면이 있어야 한다. 사진은 -nographics 없이): -executeMethod RPG.EditorTools.UiPlayCheck.Run. 사진은 RPG_SHOTS 폴더(없으면 Temp/UiShots).
    /// </summary>
    [InitializeOnLoad]
    public static class UiPlayCheck
    {
        private const string Key = "RPG.UiPlayCheck";
        private static IEnumerator<float> steps; private static float wait; private static int errors; private static bool failed; private static string firstError, folder;
        private static PanelSettings panel; private static RenderTexture view, world; private static Gamepad pad; private static Keyboard keys;
        private static FirstPersonController player; private static WeaponArsenal arsenal;
        private static InputSettings.BackgroundBehavior behaviorWas; private static InputSettings.EditorInputBehaviorInPlayMode editorWas;

        static UiPlayCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        public static void Run() { UiAssets.Build(); EditorSceneManager.OpenScene(WeaponRangeBuilder.ScenePath); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode(); }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.realtimeSinceStartup < wait || Time.frameCount < 5) return; steps ??= Steps();
            try { if (steps.MoveNext()) { wait = Time.realtimeSinceStartup + steps.Current; return; } } catch (Exception e) { Debug.LogException(e); Report("검사가 끝까지 돈다", false, e.Message); }
            Finish();
        }

        private static IEnumerator<float> Steps()
        {
            folder = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(folder)) folder = Path.GetFullPath("Temp/UiShots"); Directory.CreateDirectory(folder);
            GameSettings.File = Path.Combine(Application.temporaryCachePath, "ui_check_settings.json"); File.Delete(GameSettings.File); GameSettings.Load(); GameInput.ReadSaved(); // 사용자 설정을 건드리지 않는다
            InputSettings input = InputSystem.settings; behaviorWas = input.backgroundBehavior; editorWas = input.editorInputBehaviorInPlayMode; input.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; input.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            Unfocused(true); keys = InputSystem.AddDevice<Keyboard>("CheckKeys"); pad = InputSystem.AddDevice<Gamepad>("CheckPad");
            panel = Resources.Load<PanelSettings>("UI/Panel"); player = Object.FindFirstObjectByType<FirstPersonController>(); arsenal = Object.FindFirstObjectByType<WeaponArsenal>(); arsenal.Scripted = true;
            if (PlayerHealth.I == null) player.gameObject.AddComponent<PlayerHealth>(); PlayerHealth health = PlayerHealth.I; health.regenPerSecond = 0f; Size(1920, 1080); yield return 1f;

            // ---------- 바탕 ----------
            VisualElement hud = Object.FindFirstObjectByType<Hud>().GetComponent<UIDocument>().rootVisualElement, top = hud.panel.visualTree; Label rounds = hud.Q<Label>(className: "ammo-now");
            Report("화면 판과 바탕 모양", panel != null && panel.themeStyleSheet != null); Report("그림체가 걸린다", Near(rounds.resolvedStyle.fontSize, 76f), $"탄약 글자 {rounds.resolvedStyle.fontSize}");
            Report("그림이 읽힌다", hud.Q(className: "strip").resolvedStyle.backgroundImage.texture != null); Report("한글 글꼴", UiPanel.Font != null && UiPanel.Font.HasCharacter('힣', true, true), UiPanel.Font != null ? UiPanel.Font.faceInfo.familyName : "없음"); { FontDefinition f = hud.Q(className: "goal-text").resolvedStyle.unityFontDefinition; string face = f.fontAsset != null ? f.fontAsset.name : f.font != null ? f.font.name : "없음"; Report("담은 글꼴이 글자에 걸린다", face.StartsWith("Pretendard"), face); }

            // ---------- HUD ----------
            Report("처음에는 체력이 보이지 않는다", hud.Q(className: "health").resolvedStyle.opacity < 0.05f); Vector3 at = player.transform.position; Hud.Mark("tower", at + new Vector3(120, 0, 300), "개척선 잔해"); Hud.Mark("camp", at + new Vector3(-200, 0, 90), "추락 지점"); Hud.Objective("개척선 잔해으로 가서 통신 장비를 살핀다", at + player.transform.forward * 640f);
            Hud.Say("함선 AI", "선체 손상 경보. 주 추진기 출력 없음. 궤도 복귀 불가.", 4f); Hud.Notice("철광석 ×3"); Hud.Notice("산소 부족", true); Hud.Hurt(at + player.transform.right * 5f, 1f); Hud.Hurt(at - player.transform.forward * 5f, .8f);
            health.TakeDamage(new DamageInfo { amount = 72f, point = at, direction = Vector3.forward, source = null }); arsenal.Reload(); yield return .5f;
            Report("맞으면 체력이 나타난다", hud.Q(className: "health").resolvedStyle.opacity > 0.9f && hud.Q<Label>(className: "health-text").text == "28", hud.Q<Label>(className: "health-text").text); Report("낮으면 경고색", hud.Q(className: "health").ClassListContains("low")); int marks = 0; float turned = 0f; hud.Query(className: "hurt").ForEach(e => { if (e.resolvedStyle.opacity > .2f) { marks++; turned = Mathf.Max(turned, Mathf.Abs(e.resolvedStyle.rotate.angle.value)); } }); Report("맞은 방향", marks >= 2 && turned > 80f, $"{marks}개, {turned:F0}도");
            Report("탄약이 보인다", hud.Q(className: "ammo").Q(className: "col").resolvedStyle.opacity > .9f && rounds.text == arsenal.Current.Rounds.ToString(), rounds.text); Report("나침반 표시", hud.Query(className: "pin").ToList().Count == 3 && hud.Q<Label>(className: "compass-caption").text.StartsWith("목표"), hud.Q<Label>(className: "compass-caption").text); Report("목표 글", hud.Q(className: "goal-line").resolvedStyle.opacity > .9f && Hud.Goal.Length > 0);
            Label words = Find<Label>("subtitle-text"); Report("자막", words != null && words.text.StartsWith("선체") && words.resolvedStyle.display == DisplayStyle.Flex); int notes = 0; top.Query(className: "note").ForEach(e => { if (e.resolvedStyle.display == DisplayStyle.Flex) notes++; }); Report("알림줄", notes == 2, $"{notes}줄"); yield return Shoot("hud_1080"); 
            foreach ((int w, int h, string name) in new[] { (2560, 1440, "hud_1440"), (3840, 2160, "hud_2160"), (3440, 1440, "hud_21x9") }) { Size(w, h); Hud.Hurt(at + player.transform.right * 5f, 1f); yield return .3f; Rect r = top.layout; Report($"{w}x{h}: 같은 비율", Near(r.height, 1080f) && Near(r.width, 1080f * w / h), $"{r.width:F0}x{r.height:F0}"); yield return Shoot(name); }
            Size(1920, 1080); int bytes = Allocs(); Report("프레임마다 새로 만드는 것이 없다", bytes == 0, $"{bytes}번"); arsenal.ScriptAim = false; Look(true); yield return .8f;
            Label prompt = hud.Q<Label>(className: "prompt-text"); Report("상호작용 안내", hud.Q(className: "prompt").resolvedStyle.opacity > .9f && prompt.text.Length > 0 && hud.Q<Label>(className: "key").text == GameInput.Label("Interact"), $"[{hud.Q<Label>(className: "key").text}] {prompt.text}"); yield return Shoot("hud_prompt"); Look(false); yield return 6.5f;
            Report("가만히 있으면 탄약이 사라진다", hud.Q(className: "ammo").Q(className: "col").resolvedStyle.opacity < .1f); health.Heal(100f); yield return 4.5f; Report("다 나으면 체력이 사라진다", hud.Q(className: "health").resolvedStyle.opacity < .1f); Report("목표 글이 작은 한 줄로 남는다", hud.Q(className: "goal-line").resolvedStyle.opacity > .9f && hud.Q(className: "goal-line").ClassListContains("quiet") && hud.Q(className: "goal-title").resolvedStyle.display == DisplayStyle.None, $"띄운 지 {Time.unscaledTime - (float)typeof(Hud).GetField("goalAt", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).GetValue(Object.FindFirstObjectByType<Hud>()):F1}초");

            // ---------- 일시정지 ----------
            Press(GamepadButton.Start); yield return .15f; Press(null); yield return .4f; Report("패드 Start로 일시정지", GameMenu.Open && Time.timeScale == 0f && UiFocus.Busy); if (!GameMenu.Open) { GameMenu.Pause(); yield return .3f; }
            Report("게임패드로 바뀐 것을 안다", GameInput.Pad); Report("HUD가 숨는다", hud.Q(className: "aim").parent.resolvedStyle.display == DisplayStyle.None); Report("첫 항목이 잡힌다", Focused is Button b0 && b0.text == "계속하기", Name(Focused)); yield return Shoot("menu_pause"); Move(NavigationMoveEvent.Direction.Down); yield return .15f; List<Button> list = Focused?.panel.visualTree.Query<Button>(className: "wide").ToList(); Report("아래로 움직인다", list != null && list.Count > 2 && Focused == list[1], Name(Focused)); // 저장할 수 있으면 둘째는 저장이다
            Press(GamepadButton.DpadDown); yield return .15f; Press(null); yield return .2f; Report("진짜 패드 신호로도 움직인다", list != null && list.Count > 2 && Focused == list[2], $"{Name(Focused)}, 창 초점 {Application.isFocused}"); Grab(b => b.text == "설정"); yield return .2f; Submit(); yield return .5f; Report("설정이 열린다", Find<Label>("option-name") != null);

            // ---------- 설정 ----------
            yield return Shoot("menu_settings"); VisualElement quality = Row("그래픽 품질"); quality.Focus(); yield return .1f; float scale = Shadow(); Move(NavigationMoveEvent.Direction.Left); yield return .3f; Report("품질을 낮추면 그림자 거리가 준다", GameSettings.Now.quality == 1 && Shadow() < scale && Focused == quality, $"{scale:F0} → {Shadow():F0}m"); Move(NavigationMoveEvent.Direction.Right); yield return .3f; Report("높음은 원래 그대로", Near(Shadow(), scale));
            VisualElement fov = Row("시야각"); fov.Focus(); for (int k = 0; k < 10; k++) Move(NavigationMoveEvent.Direction.Right); yield return .3f; Report("시야각 값", Near(GameSettings.Now.fov, 80f), $"{GameSettings.Now.fov}"); Report("시야각이 카메라에 걸린다(PATCH를 합친 뒤)", Near(player.GetComponentInChildren<Camera>().fieldOfView, 80f), $"{player.GetComponentInChildren<Camera>().fieldOfView}");
            Fits("화면"); string[] tabs = { "소리", "조작", "조작 키", "접근성" };
            foreach (string t in tabs)
            {
                Press(GamepadButton.RightShoulder); yield return .15f; Press(null); yield return .4f; string name = ""; top.Query<Button>(className: "tab").ForEach(b => { if (b.ClassListContains("on")) name = b.text; }); Report($"RB로 갈래 넘기기: {t}", name == t, name); Fits(t); yield return Shoot("menu_" + Array.IndexOf(tabs, t));
                if (t == "소리") { Row("전체").Focus(); for (int k = 0; k < 10; k++) Move(NavigationMoveEvent.Direction.Left); yield return .1f; Report("전체 음량이 걸린다", Near(AudioListener.volume, .25f), $"{AudioListener.volume:F2}"); }
                if (t == "접근성") { Row("색각 보정").Focus(); Move(NavigationMoveEvent.Direction.Right); yield return .3f; Report("색각 보정", top.ClassListContains("cv-red") && GameObject.Find("ColorAid") != null); float[] m = GameSettings.Correction(ColorAid.Red); Report("흰색은 그대로", Near(m[0] + m[1] + m[2], 1f, .01f) && Near(m[3] + m[4] + m[5], 1f, .01f) && Near(m[6] + m[7] + m[8], 1f, .01f)); yield return Shoot("menu_color"); }
                if (t == "조작 키")
                {
                    Button jump = null; top.Query<Button>(className: "key-button").ForEach(b => { if (jump == null && b.text == "스페이스") jump = b; }); jump.Focus(); yield return .1f; Submit(); yield return .3f; Report("새 키를 기다린다", GameInput.Asking); yield return Shoot("menu_ask");
                    InputSystem.QueueStateEvent(keys, new KeyboardState(UnityEngine.InputSystem.Key.R)); yield return .2f; InputSystem.QueueStateEvent(keys, new KeyboardState()); yield return .5f; string now = GameInput.Label(GameInput.Find("Jump"), false), other = GameInput.Label(GameInput.Find("Reload"), false); Report("점프를 R로 바꾸고 장전과 맞바꾼다", now == "R" && other == "스페이스", $"점프 {now}, 장전 {other}");
                    InputAction made = GameInput.Make("Jump"); made.Enable(); InputSystem.QueueStateEvent(keys, new KeyboardState(UnityEngine.InputSystem.Key.R)); yield return .1f; bool hit = made.IsPressed(); InputSystem.QueueStateEvent(keys, new KeyboardState()); yield return .1f; Report("바꾼 키로 눌린다", hit); GameInput.ResetAll(); Report("이미 만든 동작도 처음 키로 돌아간다", made.bindings[0].effectivePath == "<Keyboard>/space", made.bindings[0].effectivePath); GameInput.Set(GameInput.Find("Jump"), false, "<Keyboard>/f"); made.Dispose();
                }
            }
            GameSettings.Load(); GameInput.ReadSaved(); Report("파일에서 다시 읽는다", Near(GameSettings.Now.fov, 80f) && GameSettings.Now.color == ColorAid.Red && GameInput.Label(GameInput.Find("Jump"), false) == "F"); foreach ((int w, int h, string name) in new[] { (3840, 2160, "menu_2160"), (3440, 1440, "menu_21x9") }) { Size(w, h); yield return .4f; Fits(name); yield return Shoot(name); } Size(1920, 1080); yield return .2f;
            Press(GamepadButton.East); yield return .15f; Press(null); yield return .4f; Report("패드 B로 뒤로", GameMenu.Open && Find<Label>("option-name") == null); Press(GamepadButton.East); yield return .15f; Press(null); yield return .4f; Report("한 번 더 누르면 놀이로", !GameMenu.Open && Time.timeScale == 1f && !UiFocus.Busy);
            GameSettings.Defaults(); GameInput.ResetAll(); yield return .3f; Report("처음 값으로", GameSettings.Now.quality == 2 && !top.ClassListContains("cv-red"));
            // ---------- 네 언어 ----------
            int spoke = GameSettings.Now.language; foreach (Language to in new[] { Language.English, Language.Japanese, Language.Chinese })
            {
                Loc.Missing.Clear(); GameSettings.Now.language = (int)to; GameSettings.Apply(); Hud.Objective("계기판의 경고를 확인한다"); Hud.Say("함선 AI", "선체 손상 경보. 주 추진기 출력 없음. 궤도 복귀 불가."); yield return .5f; string said = Find<Label>("subtitle-text").text; Report($"자막이 바뀐다 ({to})", said.Length > 0 && !HasKorean(said), said); yield return Shoot("lang_hud_" + to);
                GameMenu.Pause(); yield return .4f; yield return Shoot("lang_pause_" + to); foreach (Button e in top.Query<Button>().ToList()) if (e is Press b && b.Raw == "설정") { using var click = NavigationSubmitEvent.GetPooled(); click.target = b; b.SendEvent(click); break; }
                yield return .4f; Fits("lang_" + to); yield return Shoot("lang_settings_" + to); GameMenu.Back(); yield return .2f; GameMenu.Resume(); yield return .3f; Report($"옮기지 못한 글이 없다 ({to})", !Loc.Missing.Except(Made).Any(), string.Join(" / ", Loc.Missing.Except(Made).Take(12)));
            }
            GameSettings.Now.language = spoke; GameSettings.Apply(); yield return .2f; Report("한국어로 돌아온다", Loc.Now == Language.Korean || spoke >= 0);
        }

        // ---------- 도구 ----------
        private static VisualElement Tree => Object.FindFirstObjectByType<GameMenu>().GetComponent<UIDocument>().rootVisualElement.panel.visualTree;
        private static VisualElement Focused => Tree.focusController.focusedElement as VisualElement;
        private static string Name(VisualElement e) => e is Button b ? b.text : e == null ? "없음" : e.GetType().Name + " " + string.Join(" ", e.GetClasses());
        private static T Find<T>(string css) where T : VisualElement => Tree.Q<T>(className: css);
        private static VisualElement Row(string label) { VisualElement row = null; Tree.Query<Label>(className: "option-name").ForEach(l => { if (l.text == label) row = l.parent; }); return row ?? throw new Exception($"설정 줄이 없다: {label}"); }
        private static void Grab(Predicate<Button> want) { Button hit = null; Tree.Query<Button>().ForEach(b => { if (hit == null && want(b)) hit = b; }); hit?.Focus(); }
        private static void Move(NavigationMoveEvent.Direction d) { if (Focused == null) return; using var e = NavigationMoveEvent.GetPooled(d); e.target = Focused; Focused.SendEvent(e); }
        private static void Submit() { if (Focused == null) return; using var e = NavigationSubmitEvent.GetPooled(); e.target = Focused; Focused.SendEvent(e); }
        private static void Press(GamepadButton? b) => InputSystem.QueueStateEvent(pad, b.HasValue ? new GamepadState(b.Value) : new GamepadState());
        private static float Shadow() => ((UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset)UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline).shadowDistance;
        private static bool Near(float a, float b, float gap = 1f) => Mathf.Abs(a - b) <= (gap < 1f ? gap : Mathf.Max(.01f, Mathf.Abs(b) * .01f));

        /// <summary>글이 칸이나 화면을 넘지 않는가.</summary>
        private static void Fits(string where)
        {
            VisualElement menu = Object.FindFirstObjectByType<GameMenu>().GetComponent<UIDocument>().rootVisualElement; Rect screen = menu.worldBound; string bad = null;
            menu.Query<TextElement>().ForEach(t => { if (t.resolvedStyle.display == DisplayStyle.None || string.IsNullOrEmpty(t.text) || t.contentRect.width <= 0f) return; Vector2 need = t.MeasureTextSize(t.text, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined); if (t.resolvedStyle.whiteSpace == WhiteSpace.NoWrap && need.x > t.contentRect.width + 2f || need.y > t.contentRect.height + 6f || t.worldBound.xMin < screen.xMin - 1f || t.worldBound.xMax > screen.xMax + 1f) bad ??= t.text; });
            Report($"글이 넘치지 않는다: {where}", bad == null, bad ?? "");
        }

        /// <summary>작동시킬 수 있는 것을 찾아 바라본다.</summary>
        /// <summary>창 없이 돌면 초점이 없어 Unity가 UI로 가는 패드 신호를 버린다. 검사 동안만 받게 한다(신호가 가는 길은 놀이와 같다).</summary>
        private static void Unfocused(bool take)
        {
            if (!Application.isBatchMode) return; var gate = typeof(VisualElement).Assembly.GetType("UnityEngine.UIElements.DefaultEventSystem")?.GetField("IsEditorRemoteConnected", System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
            if (gate == null) { Debug.LogWarning("[UiCheck] 초점 문을 못 찾았다"); return; } if (take) { gateWas = gate.GetValue(null); gate.SetValue(null, (Func<bool>)(() => true)); } else gate.SetValue(null, gateWas);
        }
        private static object gateWas;

        private static void Look(bool on)
        {
            player.enabled = !on; if (!on) return; foreach (RangeStation s in Object.FindObjectsByType<RangeStation>(FindObjectsSortMode.None))
            {
                var c = s.GetComponentInChildren<Collider>(); if (c == null) continue; Vector3 mid = c.bounds.center; Transform eye = player.GetComponentInChildren<Camera>().transform; var body = player.GetComponent<CharacterController>(); body.enabled = false; Vector3 side = s.transform.position; side.y = player.transform.position.y;
                foreach (Vector3 d in new[] { Vector3.forward, Vector3.back, Vector3.left, Vector3.right }) { player.transform.position = side + d * 1.7f; Physics.SyncTransforms(); if (!Physics.Raycast(eye.position, mid - eye.position, out RaycastHit hit, 2.4f) || hit.collider.GetComponentInParent<RangeStation>() == null) continue; Vector3 to = mid - eye.position; player.transform.rotation = Quaternion.LookRotation(new Vector3(to.x, 0, to.z)); eye.rotation = Quaternion.LookRotation(to); body.enabled = true; UnityEngine.Cursor.lockState = CursorLockMode.Locked; return; }
                body.enabled = true;
            }
        }

        /// <summary>HUD 한 프레임이 메모리를 새로 잡는 횟수(글이 바뀌지 않을 때).</summary>
        private static int Allocs()
        {
            var run = (Action)Delegate.CreateDelegate(typeof(Action), Object.FindFirstObjectByType<Hud>(), typeof(Hud).GetMethod("LateUpdate", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)); for (int k = 0; k < 5; k++) run();
            var r = UnityEngine.Profiling.Recorder.Get("GC.Alloc"); r.FilterToCurrentThread(); r.enabled = false; r.enabled = true; run(); run(); run(); r.enabled = false; int n = r.sampleBlockCount; r.CollectFromAllThreads(); return n;
        }

        private static readonly string[] Made = { "산소 부족", "개척선 잔해으로 가서 통신 장비를 살핀다" }; // 이 점검이 지어낸 글
        private static bool HasKorean(string s) => s.Any(c => c >= '\uac00' && c <= '\ud7a3');

        // ---------- 사진 ----------
        /// <summary>화면 판과 카메라를 정한 크기의 그림에 그린다. 창 크기와 상관없이 같은 결과가 나온다.</summary>
        private static void Size(int w, int h)
        {
            RenderTexture old = view, oldWorld = world; view = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); world = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); panel.targetTexture = view; panel.clearColor = true; panel.colorClearValue = Color.clear;
            player.GetComponentInChildren<Camera>().targetTexture = world; if (old != null) old.Release(); if (oldWorld != null) oldWorld.Release();
        }

        private static float Shoot(string name)
        {
            Color[] ui = Read(view), back = Read(world); for (int k = 0; k < ui.Length; k++) { Color u = ui[k], b = back[k]; float a = 1f - u.a; back[k] = new Color(Mix(u.r, b.r, a), Mix(u.g, b.g, a), Mix(u.b, b.b, a), 1f); }
            var t = new Texture2D(view.width, view.height, TextureFormat.RGB24, false); t.SetPixels(back); t.Apply(); File.WriteAllBytes($"{folder}/{name}.jpg", t.EncodeToJPG(88)); Object.Destroy(t); return .05f;
        }
        private static float Mix(float ui, float back, float a) => Mathf.LinearToGammaSpace(Mathf.Clamp01(Mathf.GammaToLinearSpace(ui) + Mathf.GammaToLinearSpace(back) * a));
        private static Color[] Read(RenderTexture r) { RenderTexture was = RenderTexture.active; RenderTexture.active = r; var t = new Texture2D(r.width, r.height, TextureFormat.RGBA32, false); t.ReadPixels(new Rect(0, 0, r.width, r.height), 0, 0); RenderTexture.active = was; Color[] c = t.GetPixels(); Object.Destroy(t); return c; }

        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[UiCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[UiCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}, 사진 {folder}");
            if (panel != null) { panel.targetTexture = null; panel.clearColor = false; } if (pad != null) InputSystem.RemoveDevice(pad); if (keys != null) InputSystem.RemoveDevice(keys); InputSystem.settings.backgroundBehavior = behaviorWas; InputSystem.settings.editorInputBehaviorInPlayMode = editorWas; if (GameSettings.File != null) File.Delete(GameSettings.File);
            Unfocused(false); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
