using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 주인공 몸과 시점을 실제 플레이로 검사한다: 몸과 그림자, 걸음 섞기, 눈 가림, 헬멧와 유리, 설정 끄기, 손목 단말기, 물건 쓰기와 그만두기, 조종석, 가까운 자름면.
    /// RPG_SHOTS가 있으면 사진을 찍는다. ViewBank가 없거나 RPG_REBUILD=1이면 먼저 만든다. 끝나면 만든 장면을 지운다.
    /// 명령줄(-quit 없이, -nographics 없이): -executeMethod RPG.EditorTools.ViewPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class ViewPlayCheck
    {
        private const string Key = "RPG.ViewPlayCheck", ScenePath = "Assets/Scenes/_ViewCheck.unity";
        private static readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private static float wait; private static int lastFrame = -1, errors; private static bool started, failed; private static string firstError;
        private static PlayerView view; private static PlayerBody body; private static Visor visor; private static WristTerminal wrist; private static ItemHands hands; private static Cockpit cockpit; private static Inventory bag; private static WeaponArsenal arsenal; private static ItemScreens screens; private static Transform man, eye;
        private static Keyboard keys; private static InputSettings.BackgroundBehavior wasFocus; private static InputSettings.EditorInputBehaviorInPlayMode wasEditor;
        private static string Dir => Environment.GetEnvironmentVariable("RPG_SHOTS");

        static ViewPlayCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        public static void Run()
        {
            try
            {
                if (AssetDatabase.LoadAssetAtPath<ViewBank>("Assets/Resources/View/ViewBank.asset") == null || Environment.GetEnvironmentVariable("RPG_REBUILD") == "1") ViewSetup.Build();
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab)); Box("Ground", new Vector3(0, -.5f, 0), new Vector3(400, 1, 400), new Color32(104, 96, 84, 255)); Box("Wall", new Vector3(0, 2, 14), new Vector3(20, 4, .5f), new Color32(120, 126, 118, 255));
                // 먼 곳의 떨림: 60m 앞에 5mm 띄워 겹친 두 판. 깊이가 모자라면 얼룩진다
                Box("FarA", new Vector3(200, 3, 60), new Vector3(10, 6, .1f), new Color32(200, 40, 40, 255)); Box("FarB", new Vector3(200, 3, 59.995f), new Vector3(10, 6, .1f), new Color32(40, 200, 40, 255));
                var p = new GameObject("Player"); p.transform.position = new Vector3(0, .05f, 0); var c = p.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0, .9f, 0); var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(p.transform, false); cam.transform.localPosition = new Vector3(0, 1.65f, 0); cam.nearClipPlane = .08f; cam.farClipPlane = 4000f; cam.fieldOfView = 70f; cam.tag = "MainCamera"; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; cam.gameObject.AddComponent<AudioListener>();
                p.AddComponent<Interactor>(); p.AddComponent<FirstPersonController>(); PlayerKit.Add(p, PlayerKit.Arms.All);
                float x = -14f; foreach (string k in new[] { "rover", "scout", "strider" }) { var asset = AssetDatabase.LoadAssetAtPath<GameObject>($"{ShipAssembler.Dir}/Vehicle_{k}.prefab"); if (asset == null) continue; var car = (GameObject)PrefabUtility.InstantiatePrefab(asset); car.transform.position = new Vector3(x, 1.2f, -16f); x += 14f; }
                EditorSceneManager.SaveScene(scene, ScenePath); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
            }
            catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }
        private static void Box(string name, Vector3 at, Vector3 size, Color32 color) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = name; g.transform.position = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("View" + name, color, .1f); }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[ViewCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }
        private static void Pass(string what) => Debug.Log($"[ViewCheck] 건너뜀: {what}");

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.frameCount == lastFrame) return; lastFrame = Time.frameCount; if (!started) { started = true; stack.Push(Script()); } if (Time.time < wait) return;
            try { while (stack.Count > 0) { IEnumerator top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } if (top.Current is IEnumerator inner) { stack.Push(inner); continue; } if (top.Current is float s) wait = Time.time + s; return; } }
            catch (Exception e) { Report("검사 도중 예외", false, e.ToString()); stack.Clear(); }
            Finish();
        }

        private static void Finish()
        {
            if (keys != null) { InputSystem.RemoveDevice(keys); InputSystem.settings.backgroundBehavior = wasFocus; InputSystem.settings.editorInputBehaviorInPlayMode = wasEditor; } if (File.Exists("Temp/view_settings.json")) File.Delete("Temp/view_settings.json");
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[ViewCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); AssetDatabase.DeleteAsset(ScenePath);
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }

        private static void Press(params UnityEngine.InputSystem.Key[] held) => InputSystem.QueueStateEvent(keys, new KeyboardState(held));
        private static ItemData Of(string id) => ItemBook.Find(id) ?? throw new InvalidOperationException("없는 물건: " + id);
        private static void Look(float pitch) => eye.localRotation = Quaternion.Euler(pitch, 0, 0);
        private static void Stand(Vector3 at, float yaw = 0f) { var c = man.GetComponent<CharacterController>(); c.enabled = false; man.SetPositionAndRotation(at + Vector3.up * .05f, Quaternion.Euler(0, yaw, 0)); c.enabled = true; Physics.SyncTransforms(); }
        private static void Hurt(float n) => PlayerHealth.I.TakeDamage(new DamageInfo { amount = n, point = PlayerHealth.I.Center, direction = Vector3.forward });
        private static IEnumerator Until(Func<bool> done, float seconds) { float end = Time.time + seconds; while (!done() && Time.time < end) yield return null; }

        private static IEnumerator Script()
        {
            wasFocus = InputSystem.settings.backgroundBehavior; wasEditor = InputSystem.settings.editorInputBehaviorInPlayMode; InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView; keys = InputSystem.AddDevice<Keyboard>("CheckKeys"); GameSettings.File = "Temp/view_settings.json";
            view = Object.FindFirstObjectByType<PlayerView>(); Report("플레이어에 시점이 붙었다", view != null && view.Bank != null); if (view == null || view.Bank == null) yield break; man = view.transform; eye = view.Eye; body = man.GetComponent<PlayerBody>(); visor = man.GetComponent<Visor>(); wrist = man.GetComponent<WristTerminal>(); hands = man.GetComponent<ItemHands>(); cockpit = man.GetComponent<Cockpit>(); bag = Inventory.I; arsenal = view.Arsenal; screens = man.GetComponent<ItemScreens>(); Cursor.lockState = CursorLockMode.Locked;
            view.Cam.aspect = 16f / 9f; /* 창 없이 돌면 화면이 4:3이라 16:9 사진에서 헬멧가 좁게 찍힌다 */ Report("가까운 자름면", view.Cam.nearClipPlane <= .041f, $"{view.Cam.nearClipPlane}m, 깊이 뒤집기 {SystemInfo.usesReversedZBuffer}"); yield return Far();
            yield return Body(); yield return Helmet(); yield return Terminal(); yield return Items(); yield return Cars();
        }

        /// <summary>5mm 띄운 판 둘이 60m 밖에서 섞여 보이지 않는다.</summary>
        private static IEnumerator Far()
        {
            Stand(new Vector3(200, 0, 0)); arsenal.EquipBare(); yield return 1f; Look(-2f); yield return null; Vector3 lo = view.Cam.WorldToViewportPoint(new Vector3(195, .5f, 60)), hi = view.Cam.WorldToViewportPoint(new Vector3(205, 5.5f, 60)); int px = Mathf.CeilToInt(lo.x * 1280) + 3, py = Mathf.CeilToInt(lo.y * 720) + 3; Color[] c = Pixels(px, py, Mathf.FloorToInt(hi.x * 1280) - 3 - px, Mathf.FloorToInt(hi.y * 720) - 3 - py); /* 판 안쪽만 */ int bad = c.Count(p => p.r > p.g); Report("먼 판이 떨리지 않는다", bad == 0 && c.Length > 500, $"뒤 판이 비친 점 {bad}/{c.Length}"); Shot("far"); Stand(Vector3.zero); Look(0f); yield return .3f;
        }

        // ---------- 몸 ----------
        private static IEnumerator Body()
        {
            if (view.Bank.body == null) { Report("몸 프리팹", false); yield break; } var skins = body.Root.GetComponentsInChildren<Renderer>(true); Report("그림자는 Shadow 메시만 진다", skins.Count(r => r.shadowCastingMode == ShadowCastingMode.ShadowsOnly) == 1 && skins.All(r => r.name == "Shadow" ? r.shadowCastingMode == ShadowCastingMode.ShadowsOnly : r.shadowCastingMode == ShadowCastingMode.Off)); Report("몸이 보인다", body.Shown);
            yield return Clear("서 있기"); foreach (float p in new[] { 35f, 60f, 85f }) { Look(p); yield return .2f; Shot($"body_down{p:F0}"); } Look(0f);
            bool full = body.Has("Walk") && body.Has("Run"); if (!full) Pass("걷기 동작: Human.fbx가 없어 서 있기만 한다");
            foreach (var (name, held, motion) in new[] { ("걷기", new[] { UnityEngine.InputSystem.Key.W }, "Run"), ("옆걸음", new[] { UnityEngine.InputSystem.Key.D }, "Run"), ("뒷걸음", new[] { UnityEngine.InputSystem.Key.S }, "Run"), ("달리기", new[] { UnityEngine.InputSystem.Key.W, UnityEngine.InputSystem.Key.LeftShift }, "Sprint") })
            {
                Stand(new Vector3(-60, 0, -60)); Look(60f); Press(held); yield return .7f; float speed = new Vector2(view.Velocity.x, view.Velocity.z).magnitude; Report(name + ": 움직인다", speed > 3f, $"{speed:F1}m/s"); if (full) { string m = body.Has(motion) ? motion : "Run"; Report(name + ": 동작이 섞인다", body.Weight(m) + body.Weight("Run") > .3f, $"{m} {body.Weight(m):F2}, Walk {body.Weight("Walk"):F2}"); } yield return Clear(name); Shot("body_" + (held.Length > 1 ? "sprint" : held[0].ToString())); Press(); yield return .4f;
            }
            Stand(new Vector3(-60, 0, -60)); Press(UnityEngine.InputSystem.Key.Space); yield return .25f; Report("뛰면 뜬다", !view.Grounded); if (body.Has("JumpAir") || body.Has("JumpStart")) Report("뛰는 동작", (body.Has("JumpAir") ? body.Weight("JumpAir") : 0f) + (body.Has("JumpStart") ? body.Weight("JumpStart") : 0f) > .4f); Shot("body_jump"); yield return Clear("뛰기"); Press(); yield return 1f;
            Press(UnityEngine.InputSystem.Key.C); yield return .1f; Press(); Look(55f); yield return .8f; Report("C를 누르면 앉는다", view.Legs.Crouching && eye.localPosition.y < 1.1f && man.GetComponent<CharacterController>().height < 1.3f, $"눈 {eye.localPosition.y:F2}m"); if (body.Has("CrouchIdle")) Report("눈이 내려오면 앉는다", body.Weight("CrouchIdle") > .7f); yield return Clear("앉기", body.Has("CrouchIdle")); Shot("body_crouch"); Press(UnityEngine.InputSystem.Key.C); yield return .1f; Press(); Look(0f); yield return .6f; Report("다시 누르면 일어선다", !view.Legs.Crouching && Mathf.Abs(eye.localPosition.y - 1.65f) < .02f, $"눈 {eye.localPosition.y:F2}m");
            PlayerFeel.Move = 0f; yield return .2f; Report("연출 동안 몸과 헬멧가 감춰진다", !body.Shown && !visor.Shown); PlayerFeel.Move = 1f; yield return 1f; Report("연출이 끝나면 돌아온다", body.Shown && visor.Shown);
        }

        /// <summary>0.4초 동안 목이 눈보다 뒤와 아래에 있는가.</summary>
        private static IEnumerator Clear(string when, bool strict = true)
        {
            float near = -9f, high = -9f, end = Time.time + .4f; while (Time.time < end) { yield return null; Vector3 n = body.Neck, e = eye.localPosition; near = Mathf.Max(near, n.z - e.z); high = Mathf.Max(high, n.y - e.y); } string note = $"목은 눈보다 {-near * 100f:F0}cm 뒤, {-high * 100f:F0}cm 아래"; if (strict) Report(when + ": 몸이 눈을 가리지 않는다", near < -.10f && high < -.06f, note); else Pass($"{when}: {note}");
        }

        // ---------- 헬멧 ----------
        private static IEnumerator Helmet()
        {
            Report("기본 헬멧", visor.Shown && visor.Worn == view.Bank.helmets[0].item, visor.Worn); GameSettings.Now.glass = 1f; yield return .5f; Shot("visor_clean"); Color[] clean = Pixels(580, 310, 120, 100);
            foreach (var (name, b, r, d, c) in new[] { ("breath", 1f, 0f, 0f, 0f), ("rain", 0f, 1f, 0f, 0f), ("dust", 0f, 0f, 1f, 0f), ("crack1", 0f, 0f, 0f, 1f), ("crack2", 0f, 0f, 0f, 2f), ("crack3", 0f, 0f, 0f, 3f) })
            {
                visor.Set(b, r, d, c); yield return null; Color[] now = Pixels(580, 310, 120, 100); float diff = 0f; for (int i = 0; i < now.Length; i++) diff += Mathf.Abs(now[i].grayscale - clean[i].grayscale); diff /= now.Length; Report($"유리 {name}: 가운데는 옅다", diff < .06f, $"밝기 차이 {diff:F3}"); visor.Set(b, r, d, c); yield return null; Shot("visor_" + name);
            }
            visor.Set(0, 0, 0, 0); PlayerHealth hp = PlayerHealth.I; Hurt(hp.maxHealth * .5f); yield return .4f; Report("다치면 금이 간다", visor.CrackStage == 1, $"{visor.CrackStage}단계, 체력 {hp.Health:F0}"); Hurt(hp.maxHealth * .4f); yield return .4f; Report("많이 다치면 3단계", visor.CrackStage == 3); Shot("visor_hurt"); hp.Heal(1000f); yield return .3f; Report("나으면 아문다", visor.CrackStage == 0);
            foreach (ViewBank.Helmet h in view.Bank.helmets.Skip(1)) { ItemData item = ItemBook.Find(h.item); if (item == null) { Pass("없는 헬멧 " + h.item); continue; } bag.Store.Add(item, 1); bag.Wear(bag.Store.Find(item)); yield return 1.2f; Report("헬멧를 바꾸면 테두리가 바뀐다", visor.Worn == h.item, h.item); Shot("visor_" + h.item); } bag.TakeOff(WearSlot.Head);
            GameSettings.Now.visor = false; GameSettings.Now.glass = 0f; visor.Set(1, 1, 1, 3); yield return null; yield return null; Report("설정에서 테두리와 유리를 끈다", !Rings().Any(r => r.enabled), $"켜진 것 {Rings().Count(r => r.enabled)}"); GameSettings.Now.visor = true; GameSettings.Now.glass = 1f; visor.Set(0, 0, 0, 0); yield return .2f;
            yield return .8f; foreach (float fov in new[] { 55f, 100f }) { GameSettings.Now.fov = fov; view.Cam.fieldOfView = fov; yield return .1f; Shot($"visor_fov{fov:F0}"); } GameSettings.Now.fov = 70f; view.Cam.fieldOfView = 70f;
        }
        private static IEnumerable<Renderer> Rings() => eye.Find("Visor").GetComponentsInChildren<Renderer>();

        // ---------- 손목 단말기 ----------
        private static IEnumerator Terminal()
        {
            if (wrist == null || !wrist.enabled || !screens.Usable) { Report("손목 단말기", false, "단말기나 UI/Panel이 없다"); yield break; } arsenal.Equip(0); yield return 1.5f; Hud.Objective("발전기에 전원을 넣는다"); int drawn = wrist.Drawn;
            Press(UnityEngine.InputSystem.Key.Tab); yield return null; yield return null; Press(); yield return .15f; Report("소지품 키를 누르면 먼저 팔을 든다", wrist.Raised && screens.Open == ItemScreens.Page.None); yield return .2f; Renderer pane = wrist.Model.GetComponentsInChildren<Renderer>().First(r => r.sharedMaterials.Any(m => m != null && m.name.StartsWith("M_TerminalScreen"))); Vector3 at = view.Cam.WorldToViewportPoint(pane.bounds.center); Report("단말기가 화면 안에 온다", at.z > .1f && at.x > .1f && at.x < .9f && at.y > .05f && at.y < .8f, $"{at:F2}"); Shot("wrist_up");
            yield return .5f; Report("그다음 창이 열린다", screens.Open == ItemScreens.Page.Bag); Shot("wrist_open"); Report("단말기 화면을 그렸다", wrist.Drawn == drawn + 1, $"{wrist.Drawn - drawn}번"); Save(wrist.Screen as RenderTexture, "wrist_page"); Report("단말기 화면에 글이 있다", Inked(wrist.Screen as RenderTexture) > .01f, $"그려진 넓이 {Inked(wrist.Screen as RenderTexture) * 100f:F1}%"); Facing(); int same = wrist.Drawn; yield return 1.5f; Report("그대로면 다시 그리지 않는다", wrist.Drawn == same); RPG.World.Air.Force = RPG.World.Air.Kind.Ship; yield return .8f; Report("값이 바뀌면 다시 그린다", wrist.Drawn == same + 1); Save(wrist.Screen as RenderTexture, "wrist_page_low");
            screens.Close(); yield return .6f; Report("창을 닫으면 팔을 내린다", !wrist.Raised && arsenal.View.Acting == null); yield return .5f;
        }

        private static float Inked(RenderTexture page)
        {
            RenderTexture old = RenderTexture.active; RenderTexture.active = page; var t = new Texture2D(page.width, page.height, TextureFormat.RGBA32, false); t.ReadPixels(new Rect(0, 0, page.width, page.height), 0, 0); RenderTexture.active = old; Color32[] p = t.GetPixels32(); Object.Destroy(t); return p.Count(c => c.r + c.g + c.b > 260) / (float)p.Length;
        }
        /// <summary>펼친 화면의 네 귀가 눈앞에 있고 글이 바로 읽히는 쪽을 본다.</summary>
        private static void Facing()
        {
            foreach (Renderer r in wrist.Model.GetComponentsInChildren<Renderer>())
            {
                int k = Array.FindIndex(r.sharedMaterials, m => m != null && m.name.StartsWith("M_TerminalScreen")); if (k < 0) continue; Mesh mesh = r.GetComponent<MeshFilter>().sharedMesh; int[] tri = mesh.GetTriangles(k); Vector3[] v = mesh.vertices; Vector2[] uv = mesh.uv; Vector3 mid = Vector3.zero, side = Vector3.zero, up = Vector3.zero; Vector2 mean = Vector2.zero;
                foreach (int i in tri) { mid += v[i]; mean += uv[i]; } mid /= tri.Length; mean /= tri.Length; float xx = 0f, yy = 0f, xy = 0f; foreach (int i in tri) { Vector2 d = uv[i] - mean; up += (v[i] - mid) * d.y; side += (v[i] - mid) * d.x; xx += d.x * d.x; yy += d.y * d.y; xy += d.x * d.y; } (side, up) = (side * yy - up * xy, up * xx - side * xy); /* 대각선 꼭짓점이 두 번 세어져 기우는 것을 푼다 */ Transform t = r.transform; Vector3 at = view.Cam.WorldToViewportPoint(t.TransformPoint(mid)), to = (eye.position - t.TransformPoint(mid)).normalized;
                float off = Vector3.Angle(-Vector3.Cross(t.TransformVector(side), t.TransformVector(up)), to), tilt = Mathf.Abs(Mathf.Atan2(eye.InverseTransformVector(t.TransformVector(side)).y, eye.InverseTransformVector(t.TransformVector(side)).x)) * Mathf.Rad2Deg; /* 그림의 오른쪽×위로 앞면을 안다 */ Report("단말기 화면이 눈을 본다", off < 40f && tilt < 35f && at.x > .25f && at.x < .75f && at.y > .15f && at.y < .75f, $"비낀 각 {off:F0}도, 기운 각 {tilt:F0}도, 자리 {at:F2}"); return;
            }
            Report("단말기 화면이 눈을 본다", false, "화면 재질이 없다");
        }

        // ---------- 물건 쓰기 ----------
        private static IEnumerator Items()
        {
            if (hands == null) { Report("물건 쓰기", false, "ItemHands가 없다"); yield break; } PlayerHealth hp = PlayerHealth.I; hp.regenPerSecond = 0f; Look(0f); arsenal.Equip(0); yield return 1.2f; RPG.World.Air.Force = RPG.World.Air.Kind.Ship; SuitHelmet.Set(true); /* 헬멧을 벗어야 먹는다. 벗고 쓰기는 AirPlayCheck가 본다 */
            foreach (string id in new[] { "ration", "water", "flares", "beacon" })
            {
                ItemData item = Of(id); if (id == "flares" && item.use != ItemUse.Place) { Pass("신호탄: ItemCatalog를 다시 만들면 쓸 수 있다"); continue; } bag.Store.Add(item, 2); if (hp.Health > 60f) Hurt(40f); yield return .3f; int left = bag.Store.Count(item); float life = hp.Health; bool asked = bag.Ask(bag.Store.Find(item)); Report(id + ": 손에 든다", asked && hands.Using == item && bag.Store.Count(item) == left);
                yield return Until(() => arsenal.View.Acting != null && arsenal.View.Acting.StartsWith("Item."), 3f); string clip = arsenal.View.Acting; Report(id + ": 동작이 돈다", clip == "Item." + id, clip ?? "없음"); yield return .5f; Shot($"use_{id}_a"); yield return .75f; Shot($"use_{id}_b"); yield return .55f; Shot($"use_{id}_c"); Report(id + ": 동작이 끝나기 전에는 줄지 않는다", bag.Store.Count(item) == left);
                yield return Until(() => hands.Using == null, 3f); Report(id + ": 쓰였다", (id == "flares" ? bag.Store.Count(item) == left && bag.Store.Find(item).used == 1 : bag.Store.Count(item) == left - 1) && (id == "ration" || id == "water" ? hp.Health > life : Object.FindFirstObjectByType<Lit>() != null)); yield return 1.3f; Report(id + ": 들던 무기로 돌아온다", arsenal.Index == 0); if (id == "beacon") { Pickup set = Pickup.Loose.LastOrDefault(p => p.Standing); Report("표지등: 세워 둔 것으로 적힌다", set != null); if (set != null) { var kept = JsonUtility.FromJson<Pickup.Saved>(JsonUtility.ToJson(set.State())); Object.Destroy(set.gameObject); yield return null; Pickup again = Pickup.Spawn(kept.stack.Back(), kept.at, kept.turn, Vector3.zero); again.Place(kept); yield return .2f; Report("표지등: 저장에서 돌아와도 불이 켜진다", again.GetComponent<Lit>() != null && (again.transform.position - kept.at).magnitude < .1f); } } if (id == "flares" || id == "beacon") { Look(30f); yield return .2f; Shot($"use_{id}_after"); Look(0f); foreach (Lit l in Object.FindObjectsByType<Lit>(FindObjectsSortMode.None)) Object.Destroy(l.gameObject); }
            }
            foreach (bool shot in new[] { true, false })
            {
                ItemData food = Of("ration"); if (bag.Store.Count(food) == 0) bag.Store.Add(food, 2); if (hp.Health > 80f) Hurt(30f); yield return .3f; int left = bag.Store.Count(food); bag.Ask(bag.Store.Find(food)); yield return Until(() => arsenal.View.Acting == "Item.ration", 3f); yield return .4f; if (shot) Hurt(5f); else arsenal.Equip(1); yield return null; yield return null; string how = shot ? "맞으면" : "무기를 꺼내면"; Report(how + " 그만두고 줄지 않는다", hands.Using == null && bag.Store.Count(food) == left); yield return 1.6f; Report(how + " 무기가 손에 있다", arsenal.Index == (shot ? 0 : 1), $"{arsenal.Index}");
            }
            hp.Heal(1000f); yield return null; ItemData full = Of("ration"); int had = bag.Store.Count(full); Report("멀쩡하면 먹지 않는다", !bag.Ask(bag.Store.Find(full)) && hands.Using == null && bag.Store.Count(full) == had); SuitHelmet.Set(false); yield return .3f;
        }

        // ---------- 조종석 ----------
        private static IEnumerator Cars()
        {
            var cars = Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None); if (cars.Length == 0) Pass("차 프리팹이 없다");
            foreach (VehicleController car in cars)
            {
                ViewBank.Cabin cabin = view.Bank.cabins.FirstOrDefault(c => car.GetComponentsInChildren<Transform>(true).Any(t => t.name == c.replaces)); if (cabin == null) { Report(car.name + ": 맞는 조종석", false); continue; } Renderer rough = car.GetComponentsInChildren<Renderer>(true).FirstOrDefault(r => r.name == cabin.replaces);
                car.Board(man.GetComponent<FirstPersonController>(), man.GetComponent<Interactor>()); yield return 2.6f; Report(car.name + ": 조종석이 붙고 거친 것은 꺼진다", cockpit.Now != null && cockpit.Now.activeInHierarchy && (rough == null || rough.forceRenderingOff)); Report(car.name + ": 몸은 감추고 헬멧는 남는다", !body.Shown && visor.Shown); eye.localRotation = Quaternion.Euler(18, 0, 0); yield return null; Shot(car.name + "_still"); if (cockpit.Now == null) { car.Leave(true); continue; }
                PartMotion m = cockpit.Now.GetComponent<PartMotion>(); string name = cabin.controls.First(c => c.stick || c.part == "Yoke" || c.part == "Bars").part; Transform wheel = m.parts[m.data.Part(name)]; Quaternion rest = wheel.localRotation; car.Command = new Vector3(1f, 1f, 0f); yield return .8f; float turned = Quaternion.Angle(rest, wheel.localRotation); Report(car.name + $": {name}이 돈다", turned > 5f && cockpit.Steer > .9f, $"{turned:F0}도"); Shot(car.name + "_right"); car.Command = new Vector3(-1f, .3f, 0f); yield return 1f; Report(car.name + ": 반대로도 돈다", cockpit.Steer < -.9f); Shot(car.name + "_left");
                car.Command = Vector3.zero; yield return 2f; car.Leave(true); yield return .3f; Report(car.name + ": 내리면 되돌아온다", cockpit.Now == null && (rough == null || !rough.forceRenderingOff) && body.Shown && PlayerState.Riding == null);
            }
        }

        // ---------- 사진 ----------
        private static RenderTexture Render(int w, int h) { Camera cam = view.Cam; var rt = RenderTexture.GetTemporary(w, h, 32, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = rt; cam.Render(); cam.targetTexture = null; return rt; }
        private static Color[] Pixels(int x, int y, int w, int h) { RenderTexture rt = Render(1280, 720); var t = new Texture2D(w, h, TextureFormat.RGB24, false); RenderTexture.active = rt; t.ReadPixels(new Rect(x, y, w, h), 0, 0); RenderTexture.active = null; Color[] c = t.GetPixels(); Object.Destroy(t); RenderTexture.ReleaseTemporary(rt); return c; }
        private static void Shot(string name) { if (string.IsNullOrEmpty(Dir)) return; RenderTexture rt = Render(1280, 720); Save(rt, name); RenderTexture.ReleaseTemporary(rt); }
        private static void Save(RenderTexture rt, string name) { if (string.IsNullOrEmpty(Dir) || rt == null) return; Directory.CreateDirectory(Dir); var t = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false); RenderTexture.active = rt; t.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{Dir}/view_{name}.png", t.EncodeToPNG()); Object.Destroy(t); }
    }
}
