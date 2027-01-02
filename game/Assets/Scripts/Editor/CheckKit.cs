using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using RPG.FirstPerson;
using RPG.Interaction;
using RPG.Items;
using RPG.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using Key = UnityEngine.InputSystem.Key;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 새 플레이 점검들이 함께 쓰는 틀. 장면을 짓고 플레이를 켠 뒤 이름으로 찾은 대본을 돌리고, 끝나면 장면을 지우고 RunMany.Exit를 부른다.
    /// 대본: yield return 초(float), 또는 다른 IEnumerator. Report로 통과와 실패를 적는다.
    /// </summary>
    [InitializeOnLoad]
    public static class CheckKit
    {
        private const string NowKey = "RPG.CheckKit", ScenePath = "Assets/Scenes/_KitCheck.unity";
        private static readonly Dictionary<string, Func<IEnumerator>> scripts = new Dictionary<string, Func<IEnumerator>> { ["Feel"] = FeelPlayCheck.Script, ["Career"] = CareerPlayCheck.Script, ["Road"] = RoadPlayCheck.Script, ["Boss"] = BossPlayCheck.Script, ["Frontier"] = FrontierPlayCheck.Script, ["Armor"] = ArmorPlayCheck.Script, ["Showcase"] = ShowcasePlayCheck.Script, ["Break"] = BreakPlayCheck.Script, ["Open"] = OpenPlayCheck.Script, ["Air"] = AirPlayCheck.Script, ["ShipUse"] = ShipUsePlayCheck.Script, ["Craft"] = CraftPlayCheck.Script, ["Wreck"] = WreckPlayCheck.Script, ["Gadget"] = GadgetPlayCheck.Script, ["FirstDay"] = FirstDayPlayCheck.Script, ["FirstHour"] = FirstHour.Script, ["FirstHourNight"] = FirstHour.Late, ["FirstHourOut"] = FirstHour.PartOut, ["FirstHourCraft"] = FirstHour.PartCraft, ["FirstHourHunt"] = FirstHour.PartHunt, ["FirstHourRelay"] = FirstHour.PartRelay, ["FirstHourCrash"] = FirstHour.Fall, ["FirstHourGrab"] = FirstHour.Grabs, ["SkyHold"] = SkyHoldCheck.Script, ["FirstLook"] = FirstLook.Script, ["Wound"] = WoundPlayCheck.Script, ["CreatureFilm"] = CreatureFilm.Script, ["Hull"] = HullCheck.Script, ["AaCost"] = AaCost.Script, ["Shadow"] = ShadowCheck.Script, ["StepFilm"] = StepFilm.Script, ["SiteShots"] = SiteShots.Script, ["UiShots"] = UiShots.Script, ["MachineFilm"] = MachineFilm.Script, ["Lock"] = LockPlayCheck.Script };
        private static readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private static string name; private static bool started, failed; private static float wait; private static int errors, lastFrame = -1; private static string firstError; private static Keyboard keys;
        private static InputSettings.BackgroundBehavior wasFocus; private static InputSettings.EditorInputBehaviorInPlayMode wasEditor;

        static CheckKit() { name = SessionState.GetString(NowKey, ""); if (name == "") return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        /// <summary>build가 장면을 채운다. 해와 넓은 바닥은 이미 있다.</summary>
        internal static void Run(string which, Action build, bool ground = true)
        {
            try
            {
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); if (ground) Box("Ground", new Vector3(0f, -.5f, 0f), new Vector3(800f, 1f, 800f), new Color32(104, 96, 84, 255));
                build(); EditorSceneManager.SaveScene(scene, ScenePath); SessionState.SetString(NowKey, which); EditorApplication.EnterPlaymode();
            }
            catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        /// <summary>만들어 둔 장면을 그대로 연다. 장면은 저장하지 않는다.</summary>
        internal static void RunIn(string which, string path, Action before = null)
        {
            try { EditorSceneManager.OpenScene(path); before?.Invoke(); SessionState.SetString(NowKey, which); EditorApplication.EnterPlaymode(); }
            catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        internal static GameObject Box(string id, Vector3 at, Vector3 size, Color32 color) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = id; g.transform.position = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Kit" + id, color, .1f); return g; }
        internal static GameObject MakePlayer(Vector3 at, float yaw, PlayerKit.Arms arms)
        {
            var p = new GameObject("Player"); p.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f)); var c = p.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0f, .9f, 0f); c.stepOffset = .35f;
            var cam = new GameObject("CameraPivot") { tag = "MainCamera" }.AddComponent<Camera>(); cam.transform.SetParent(p.transform, false); cam.transform.localPosition = new Vector3(0f, 1.65f, 0f); cam.nearClipPlane = .08f; cam.farClipPlane = 2000f; cam.fieldOfView = 70f; cam.gameObject.AddComponent<AudioListener>();
            p.AddComponent<Interactor>(); p.AddComponent<FirstPersonController>(); PlayerKit.Add(p, arms); return p;
        }
        internal static GameObject Prop(string path, Vector3 at, float yaw = 0f)
        {
            var a = AssetDatabase.LoadAssetAtPath<GameObject>(path) ?? throw new InvalidOperationException("프리팹이 없다: " + path); var g = (GameObject)PrefabUtility.InstantiatePrefab(a); g.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f)); return g;
        }

        // ---------- 대본이 쓰는 것 ----------
        internal static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[{name}Check] {(ok ? "통과" : "실패")}: {what} {note}"); }
        internal static void Press(params Key[] held) => InputSystem.QueueStateEvent(keys, new KeyboardState(held));
        /// <summary>키를 한 번 누른다.</summary>
        internal static IEnumerator Tap(Key k) { Press(k); yield return .1f; Press(); yield return .1f; }
        internal static IEnumerator Until(Func<bool> done, float seconds) { float end = Time.time + seconds; while (!done() && Time.time < end) { if (Time.timeScale == 0f) end -= Time.unscaledDeltaTime; yield return null; } }
        internal static ItemData Of(string id) => ItemBook.Find(id) ?? throw new InvalidOperationException("없는 물건: " + id);
        internal static Transform Man => Object.FindFirstObjectByType<PlayerView>().transform;
        internal static void Stand(Vector3 at, float yaw = 0f) { Transform m = Man; var c = m.GetComponent<CharacterController>(); c.enabled = false; m.SetPositionAndRotation(at + Vector3.up * .05f, Quaternion.Euler(0f, yaw, 0f)); c.enabled = true; Physics.SyncTransforms(); }

        // ---------- 돌리기 ----------
        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.frameCount == lastFrame) return; lastFrame = Time.frameCount; if (!RPG.UI.UiFocus.Busy && PlayerState.Riding == null) Cursor.lockState = CursorLockMode.Locked; // 창 없는 실행에서는 커서가 저절로 잠기지 않는다
            if (!started) { started = true; wasFocus = InputSystem.settings.backgroundBehavior; wasEditor = InputSystem.settings.editorInputBehaviorInPlayMode; InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView; keys = InputSystem.AddDevice<Keyboard>("KitKeys"); stack.Push(scripts[name]()); }
            if (Time.timeScale == 0f) wait -= Time.unscaledDeltaTime; // 창이 게임을 멈춰도 점검은 기다림을 끝내야 한다(2027-01-02: 개척지 문 앞 창에서 영원히 멈췄다)
            if (Time.time < wait) return;
            try { while (stack.Count > 0) { IEnumerator top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } if (top.Current is IEnumerator inner) { stack.Push(inner); continue; } if (top.Current is float s) wait = Time.time + s; return; } }
            catch (Exception e) { Report("검사 도중 예외", false, e.ToString()); stack.Clear(); }
            RPG.World.Air.Force = null; if (keys != null) { InputSystem.RemoveDevice(keys); keys = null; } InputSystem.settings.backgroundBehavior = wasFocus; InputSystem.settings.editorInputBehaviorInPlayMode = wasEditor;
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[{name}Check] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetString(NowKey, ""); AssetDatabase.DeleteAsset(ScenePath);
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
