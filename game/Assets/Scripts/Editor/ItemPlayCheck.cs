using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Items;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;
using Stack = RPG.Items.Stack;

namespace RPG.EditorTools
{
    /// <summary>
    /// 물건 체계를 실제 플레이로 검사한다: 표, 줍고 버리기, 무게 제한, 탄약, 입기, 빠른 칸, 도구, 부착물, 상자, 광맥, 제작기(만들기·그만두기·분해), 창.
    /// 물건 목록이 없으면 먼저 만든다. RPG_REBUILD=1이면 있어도 다시 만든다. 사진은 RPG_SHOTS(item_*.png).
    /// 명령줄(-quit 없이, -nographics 없이): -executeMethod RPG.EditorTools.ItemPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class ItemPlayCheck
    {
        private const string Key = "RPG.ItemPlayCheck";
        private static readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private static float wait; private static int lastFrame = -1, errors; private static bool started, failed; private static string firstError;
        private static Inventory bag; private static WeaponArsenal arsenal; private static ItemScreens screens; private static Transform eye; private static CharacterController body; private static Interactor hands;

        static ItemPlayCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        public static void Run()
        {
            try
            {
                if (AssetDatabase.LoadAssetAtPath<ItemDatabase>(ItemCatalog.Res + "/ItemDatabase.asset") == null || Environment.GetEnvironmentVariable("RPG_REBUILD") == "1") ItemCatalog.Build();
                EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab));
                var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Ground"; floor.transform.localScale = new Vector3(20, 1, 20); floor.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Ground", new Color32(104, 96, 84, 255), .1f); Player(); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
            }
            catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        private static void Player()
        {
            var p = new GameObject("Player"); p.transform.position = new Vector3(0, .05f, 0); var c = p.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0, .9f, 0); var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(p.transform, false); cam.transform.localPosition = new Vector3(0, 1.65f, 0); cam.nearClipPlane = .03f; cam.fieldOfView = 70f; cam.tag = "MainCamera"; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; cam.gameObject.AddComponent<AudioListener>();
            p.AddComponent<Interactor>(); p.AddComponent<ViewModel>().Configure(cam, AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab)); p.AddComponent<WeaponArsenal>().Configure(WeaponAssembler.AllWeapons(), WeaponAssembler.AllGrenades()); p.AddComponent<PlayerHealth>(); p.AddComponent<Inventory>(); p.AddComponent<ItemScreens>();
        }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[ItemCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        /// <summary>한 프레임에 한 걸음. float를 내면 그만큼(초) 기다린다.</summary>
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.frameCount == lastFrame) return; lastFrame = Time.frameCount; if (!started) { started = true; stack.Push(Script()); } if (Time.time < wait) return;
            try { while (stack.Count > 0) { IEnumerator top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } if (top.Current is IEnumerator inner) { stack.Push(inner); continue; } if (top.Current is float s) wait = Time.time + s; return; } }
            catch (Exception e) { Report("검사 도중 예외", false, e.ToString()); stack.Clear(); }
            Finish();
        }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[ItemCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false);
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }

        private static ItemData Of(string id) => ItemBook.Find(id) ?? throw new InvalidOperationException("없는 물건: " + id);
        private static void Stand(Vector3 at, float yaw = 0f) { body.enabled = false; body.transform.SetPositionAndRotation(at + Vector3.up * .05f, Quaternion.Euler(0, yaw, 0)); eye.localRotation = Quaternion.identity; body.enabled = true; Physics.SyncTransforms(); }
        private static void LookAt(Vector3 at) { Vector3 d = at - eye.position; body.transform.rotation = Quaternion.LookRotation(new Vector3(d.x, 0, d.z)); eye.rotation = Quaternion.LookRotation(d); }
        private static int Lying(ItemData d) => Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Where(p => p.Stack != null && p.Stack.item == d).Sum(p => p.Stack.count);
        private static void Empty() { foreach (Stack s in bag.Store.stacks.ToList()) bag.Store.Split(s, s.count); foreach (Pickup p in Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None)) Object.Destroy(p.gameObject); }

        private static IEnumerator Script()
        {
            bag = Inventory.I; arsenal = bag.GetComponent<WeaponArsenal>(); screens = bag.GetComponent<ItemScreens>(); body = bag.GetComponent<CharacterController>(); hands = bag.GetComponent<Interactor>(); eye = bag.GetComponentInChildren<Camera>().transform; arsenal.Scripted = true;
            Table(); yield return Ground(); yield return Weight(); Worn(); yield return Quick(); yield return Mods(); yield return Vein(); yield return Siphon(); yield return Box(); yield return Converter();
        }

        // ---------- 표 ----------
        private static void Table()
        {
            ItemData[] all = ItemBook.Data.items; var bad = all.Where(d => string.IsNullOrWhiteSpace(d.displayName) || string.IsNullOrWhiteSpace(d.description) || d.weight <= 0f || d.stack < 1).Select(d => d.id).ToList(); Report("모든 물건에 이름·설명·무게가 있다", bad.Count == 0, $"{all.Length}개 {string.Join(", ", bad)}");
            var same = all.GroupBy(d => d.displayName).Where(g => g.Count() > 1).Select(g => g.Key).ToList(); Report("이름이 겹치지 않는다", same.Count == 0, string.Join(", ", same)); var flat = all.Where(d => d.Carried && d.WorldPrefab == null).Select(d => d.id).ToList(); Report("바닥에 놓을 프리팹이 있다", flat.Count == 0, string.Join(", ", flat));
            Debug.Log($"[ItemCheck] 참고: 아이콘 없음(모델이 아직 없다) {string.Join(", ", all.Where(d => d.icon == null).Select(d => d.id))}"); Debug.Log($"[ItemCheck] 참고: 들 수 없는 도구 {string.Join(", ", all.Where(d => d.use == ItemUse.Hold && d.HeldPrefab == null).Select(d => d.id))}");
            var lost = Enumerable.Range(0, arsenal.WeaponCount).Select(i => arsenal.DataAt(i).id).Where(id => all.All(d => d.weaponId != id)).ToList(); Report("무기마다 물건이 있다", lost.Count == 0, string.Join(", ", lost));
            int wrong = RecipeTable.Read(Resources.Load<TextAsset>("Items/Recipes").text); Report("제작 표를 다 읽었다", wrong == 0 && RecipeTable.All.Count > 100, $"{RecipeTable.All.Count}줄, 틀린 줄 {wrong}");
            {
                var gain = new List<string>(); var loads = RecipeTable.All.Where(k => k.item.use == ItemUse.Load && k.item.rounds > 0).ToList(); // 만들고 분해하거나 태우거나 탄으로 바꿔서 에너지가 늘어나는 물건
                foreach (Recipe k in RecipeTable.All) { if (k.energy <= 0f) gain.Add(k.item.id + " 0원"); float back = Mathf.Max(MassConverter.Worth(k.item), RecipeTable.Fuel(k.item)) * k.count; if (back >= k.energy) gain.Add($"{k.item.id} {k.energy:0.#}→{back:0.#}"); }
                foreach (Recipe a in loads) foreach (Recipe b in loads) if (a.item.ammo == b.item.ammo && MassConverter.Worth(b.item) / b.item.rounds >= a.energy / a.count / a.item.rounds) gain.Add($"{a.item.id}→{b.item.id}");
                Report("만들고 분해해서 에너지가 늘어나는 물건이 없다", gain.Count == 0, string.Join(", ", gain.Take(8)));
            }
        }

        // ---------- 줍기, 버리기, 무게 ----------
        private static IEnumerator Ground()
        {
            Empty(); Stand(Vector3.zero); ItemData iron = Of("ore_iron"); Pickup p = Pickup.Spawn(iron, 3, new Vector3(0, .8f, 1.3f), Vector3.zero); yield return 1.2f; Report("떨어진 물건이 바닥에 멈춘다", p.transform.position.y > -.05f && p.transform.position.y < .5f, $"높이 {p.transform.position.y:F2}m"); LookAt(p.GetComponent<Collider>().bounds.center); yield return .1f;
            Report("바라보면 줍기 안내가 뜬다", ReferenceEquals(hands.Current, p) && p.CanInteract, p.Prompt); p.Interact(hands); yield return .1f; Report("줍는다", bag.Store.Count(iron) == 3 && p == null, $"{bag.Store.Count(iron)}개");
            Pickup d = bag.Drop(bag.Store.Find(iron), 2); yield return 1f; Report("버린다", bag.Store.Count(iron) == 1 && d != null && d.Stack.count == 2 && d.transform.position.y < .5f, $"지닌 {bag.Store.Count(iron)}, 바닥 {Lying(iron)}");
            int before = arsenal.Ammo(AmmoType.Light); ItemData box = Of("ammo_box_small"); bag.Take(new Stack(box, 1)); Report("탄약은 예비 탄이 된다", arsenal.Ammo(AmmoType.Light) == before + box.rounds, $"{before} → {arsenal.Ammo(AmmoType.Light)}"); Report("예비 탄을 덜어 물건으로 만든다", bag.Unload(box) && bag.Store.Count(box) == 1 && arsenal.Ammo(AmmoType.Light) == before);
        }

        private static IEnumerator Weight()
        {
            Empty(); yield return .1f; ItemData plate = Of("part_armorplate"); int fits = Mathf.FloorToInt(bag.Limit / plate.weight); var s = new Stack(plate, fits + 2); int took = bag.Take(s); Report("무게만큼만 든다", took == fits && s.count == 2 && bag.Load <= bag.Limit, $"{took}개, {bag.Load:F0}/{bag.Limit:F0}kg"); Report("더는 줍지 못한다", !bag.CanTake(s));
        }

        private static void Worn()
        {
            Empty(); float limit = bag.Limit; ItemData pack = Of("pack_basic"), cargo = Of("pack_cargo"); bag.Take(new Stack(pack, 1)); bag.Use(bag.Store.Find(pack)); Report("입으면 더 든다", bag.Worn(WearSlot.Back)?.item == pack && bag.Store.Count(pack) == 0 && Mathf.Approximately(bag.Limit, limit + pack.carryBonus), $"{limit:F0} → {bag.Limit:F0}kg");
            bag.Take(new Stack(cargo, 1)); bag.Use(bag.Store.Find(cargo)); Report("같은 자리는 바꿔 입는다", bag.Worn(WearSlot.Back)?.item == cargo && bag.Store.Count(pack) == 1); bag.TakeOff(WearSlot.Back); Report("벗으면 돌아온다", bag.Worn(WearSlot.Back) == null && bag.Store.Count(cargo) == 1 && Mathf.Approximately(bag.Limit, limit));
        }

        // ---------- 빠른 칸과 부착물 ----------
        private static IEnumerator Quick()
        {
            Empty(); ItemData gun = Of("shotgun_breach"), med = Of("med_small"), frag = Of("grenade_frag"); foreach (ItemData d in new[] { gun, med, frag }) bag.Store.Add(d, 2); bag.SetQuick(0, gun); bag.SetQuick(1, med); bag.UseQuick(0); yield return 1.6f; Report("빠른 칸으로 총을 든다", arsenal.Current != null && arsenal.Current.data.id == gun.weaponId);
            Report("다치지 않았으면 구급함을 아낀다", !bag.UseQuick(1) && bag.Store.Count(med) == 2); PlayerHealth hp = PlayerHealth.I; hp.TakeDamage(new DamageInfo { amount = 60f, type = DamageType.Pierce, point = hp.Center, direction = Vector3.forward }); float hurt = hp.Health; bag.UseQuick(1); Report("구급함으로 낫는다", hp.Health > hurt + 20f && bag.Store.Count(med) == 1, $"{hurt:F0} → {hp.Health:F0}");
            LookAt(new Vector3(0, 1.4f, 30f)); int left = bag.Store.Count(frag); bag.Use(bag.Store.Find(frag)); Report("수류탄을 던진다", bag.Store.Count(frag) == left - 1 && Object.FindFirstObjectByType<Grenade>() != null); yield return 4f;
        }

        private static IEnumerator Mods()
        {
            Empty(); ItemData rifle = Of("rifle_gauss"); bag.Take(new Stack(rifle, 1)); Stack s = bag.Store.Find(rifle); bag.Use(s); yield return 1.6f; WeaponData normal = arsenal.DataAt(arsenal.Index); string[] put = { "mod_scope4", "mod_suppressor", "mod_mag_ext", "mod_bipod" };
            foreach (string id in put) { bag.Store.Add(Of(id), 1); if (!bag.Attach(s, Of(id))) Report(id + " 끼우기", false); } bag.Store.Add(Of("mod_choke"), 1); Report("맞지 않는 부착물은 끼우지 못한다", !bag.Attach(s, Of("mod_choke"))); yield return .3f; WeaponData now = arsenal.Current.data;
            Report("부착물이 수치를 바꾼다", now != normal && now.magazine > normal.magazine && now.loudness < normal.loudness && now.range < normal.range && Mathf.Approximately(now.zoom, 4f), $"탄창 {normal.magazine} → {now.magazine}, 소리 {normal.loudness:F2} → {now.loudness:F2}, 사거리 {normal.range:F0} → {now.range:F0}"); Report("원본 수치는 그대로다", Mathf.Approximately(normal.zoom, 1.5f) && normal.magazine == 32, $"{normal.zoom:F1}배, {normal.magazine}발"); var g = arsenal.Current.GetComponent<GunMods>(); Report("총에 부착물이 보인다", g != null && g.Shown == put.Length, $"{(g == null ? 0 : g.Shown)}개");
            Shot("item_mods", eye.GetComponent<Camera>()); bag.Store.Add(Of("mod_reflex"), 1); bag.Attach(s, Of("mod_reflex")); Report("같은 자리는 바꿔 끼운다", !s.mods.Contains(Of("mod_scope4")) && bag.Store.Count(Of("mod_scope4")) == 1); foreach (ItemData m in s.mods.ToList()) bag.Detach(s, m); yield return .3f; Report("빼면 원래 수치로 돌아온다", arsenal.Current.data == normal && g.Shown == 0);
        }

        // ---------- 광맥과 상자 ----------
        private static IEnumerator Vein()
        {
            Empty(); ItemData miner = Of("tool_miner"), ore = Of("ore_iron"); var spot = new Vector3(20, 0, 0); var vein = Object.Instantiate(GearCatalog.Piece("field/ores", "Ore_IronVein"), spot, Quaternion.identity); Bounds b = WeaponAssembler.BoundsOf(vein.transform, null); Stand(new Vector3(b.center.x, 0, b.min.z - .9f)); bag.Take(new Stack(miner, 1));
            bag.Use(bag.Store.Find(miner)); yield return 2f; RPG.Machines.HeldTool t = RPG.Machines.HeldTool.InHand; Report("소지품에서 채광기를 든다", t != null && bag.InHand != null && t.gameObject.activeInHierarchy); if (t == null) { Object.Destroy(vein); yield break; }
            int chips = 0, clean = 0; bool broke = false; void Whole(OreVein v) => clean++; OreVein.Clean += Whole; void Chip(OreVein v, Pickup p) => chips++; void Broke(OreVein v) => broke = true; OreVein.Chipped += Chip; OreVein.Broken += Broke; t.Scripted = true; t.ScriptUse = true; float end = Time.time + 20f; bool shot = false;
            while (!broke && Time.time < end && vein != null) { Collider c = vein.GetComponentInChildren<Collider>(); LookAt(new Vector3(c.bounds.center.x, Mathf.Lerp(c.bounds.min.y, c.bounds.max.y, .45f), c.bounds.center.z)); if (chips == 3 && !shot) { shot = true; Shot("item_vein", eye.GetComponent<Camera>()); } yield return null; }
            t.ScriptUse = false; OreVein.Chipped -= Chip; OreVein.Broken -= Broke; OreVein.Clean -= Whole; yield return .8f; Report("광맥이 깨지며 덩이가 나온다", broke && chips == 6 && Lying(ore) == 6 + clean && vein == null, $"덩이 {chips}, 바닥 {Lying(ore)}"); bag.Stow(); yield return 1f; Report("도구를 넣는다", RPG.Machines.HeldTool.InHand == null && bag.Store.Count(miner) == 1);
            var second = Object.Instantiate(GearCatalog.Piece("field/ores", "Ore_CrystalVein"), spot + Vector3.right * 8f, Quaternion.identity); var made = second.AddComponent<OreVein>(); made.item = Of("ore_crystal"); made.TakeDamage(new DamageInfo { amount = 130f, type = DamageType.Blast, point = second.transform.position + Vector3.up * .5f }); yield return .1f; Report("폭발에도 덩이가 떨어진다", made.Left == 4 && Lying(Of("ore_crystal")) == 2, $"남은 {made.Left}"); string kept = made.Capture(); var third = Object.Instantiate(GearCatalog.Piece("field/ores", "Ore_CrystalVein"), spot + Vector3.right * 12f, Quaternion.identity); var again = third.AddComponent<OreVein>(); again.item = made.item; again.Restore(kept); Report("캐다 만 광맥은 불러와도 다시 차지 않는다", again.Left == 4 && Mathf.Abs(again.Crack - made.Crack) < .01f && third.transform.localScale.x < .95f, $"남은 {again.Left}, 크기 {third.transform.localScale.x:F2}"); Object.Destroy(third); Object.Destroy(second);
        }

        /// <summary>사이오닉 추출기: 쓰러진 생물의 날것(샌다), 샘의 용액(안 샌다), 제작기에 붓기, 저장.</summary>
        private static IEnumerator Siphon()
        {
            Empty(); ItemData tool = Of("tool_sampler"); PsiTank tank = PsiTank.I; Report("추출기 탱크가 있다", tank != null && tank.Total == 0f); if (tank == null || tool == null) yield break; bag.Take(new Stack(tool, 1)); bag.Use(bag.Store.Find(tool)); yield return 2f; var t = RPG.Machines.HeldTool.InHand; Report("추출기를 든다", t != null && t.kind == RPG.Machines.HeldTool.Kind.Extractor, t != null ? t.kind.ToString() : "없음"); if (t == null) yield break; t.Scripted = true;
            IEnumerator Hold(Vector3 at, float seconds) { float end = Time.time + seconds; t.ScriptUse = true; while (Time.time < end) { LookAt(at); yield return null; } t.ScriptUse = false; }
            Stand(new Vector3(40, 0, 0)); Creature c = CreatureWorld.Spawn(CreatureAssembler.Load("wild_hulkback"), new Vector3(40, 0, 3.4f), 90f); c.enabled = false; yield return .3f; Vector3 chest = c.body.Chest; Stand(new Vector3(40, 0, chest.z - 2.2f)); yield return Hold(chest, .6f); Report("살아 있는 생물에게서는 빨지 못한다", tank.Total == 0f && !c.Dead, tank.Say);
            c.enabled = true; c.TakeDamage(new DamageInfo { amount = 1e6f, type = DamageType.Pierce, point = chest, direction = Vector3.forward }); yield return 2.5f; float had = c.Psi; Bounds lie = new Bounds(c.transform.position + Vector3.up * .3f, Vector3.one); var skins = c.GetComponentsInChildren<SkinnedMeshRenderer>(); if (skins.Length > 0) { lie = skins[0].bounds; foreach (var k in skins) lie.Encapsulate(k.bounds); } Vector3 aim = c.body.Chest;
            Stand(new Vector3(aim.x, 0, aim.z - 2f)); yield return .2f; yield return Hold(aim, 1f); Shot("item_siphon", eye.GetComponent<Camera>()); yield return Hold(aim, 1.5f); float raw = tank.Raw; Report("쓰러진 생물에게서 날것을 빤다", raw > 3f && c.Psi < had, $"시체 {had:F1} → {c.Psi:F1}, 탱크 {raw:F1}, 말 {tank.Say}");
            yield return 4f; Report("날것은 샌다", tank.Raw < raw - .01f && tank.Raw > raw * .9f, $"{raw:F2} → {tank.Raw:F2}"); Object.Destroy(c.gameObject);
            PsiPool pool = PsiPoolMaker.Place(null, "check", new Vector3(50, 0, 0), Vector3.up, 3); yield return .3f; Stand(new Vector3(50, 0, -2.6f)); yield return Hold(new Vector3(50, .15f, -.5f), 1f); Shot("item_pool", eye.GetComponent<Camera>()); yield return Hold(new Vector3(50, .15f, -.5f), 1.5f); float fluid = tank.Fluid; Report("샘에서 용액을 빤다", fluid > 3f && pool.Left < pool.full, $"샘 {pool.Left:F1}/{pool.full:F0}, 탱크 {fluid:F1}, 말 {tank.Say}"); yield return 2f; Report("용액은 새지 않는다", Mathf.Approximately(tank.Fluid, fluid));
            string kept = tank.Capture(); tank.Restore("{\"raw\":0,\"fluid\":0}"); bool none = tank.Total == 0f; tank.Restore(kept); Report("탱크에 든 것이 저장된다", none && Mathf.Abs(tank.Fluid - fluid) < .01f);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ItemCatalog.ConverterPath); var m = Object.Instantiate(prefab, new Vector3(60, 0, 0), Quaternion.identity).GetComponent<MassConverter>(); yield return .3f; Bounds box = WeaponAssembler.BoundsOf(m.transform, null); Stand(new Vector3(box.center.x, 0, box.min.z - 1f)); float before = m.Energy, worth = tank.Worth; yield return Hold(box.center, 2f); Report("제작기에 부으면 거점 에너지가 된다", tank.Total < .05f && Mathf.Abs(m.Energy - before - worth) < .5f, $"{before:F1} → {m.Energy:F1}, 셈 {worth:F1}, 말 {tank.Say}"); Object.Destroy(m.gameObject); Object.Destroy(pool.gameObject); bag.Stow(); yield return 1f;
        }

        private static IEnumerator Box()
        {
            Empty(); Stand(new Vector3(0, 0, 20)); var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ItemCatalog.FootlockerPath); bool foot = prefab != null; if (!foot) prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ItemCatalog.CratePath); if (prefab == null) { Report("보관함 프리팹이 있다", false); yield break; }
            var s = Object.Instantiate(prefab, new Vector3(0, 0, 21.6f), Quaternion.identity).GetComponent<Storage>(); ItemData med = Of("med_small"), rifle = Of("sniper_marksman"); bag.Store.Add(med, 4); bag.Store.Add(rifle, 1); s.maxLength = .85f; int moved = s.Store.Pull(bag.Store, bag.Store.Find(med), 3); Report("상자에 넣는다", moved == 3 && s.Store.Count(med) == 3 && bag.Store.Count(med) == 1);
            Report("긴 물건은 작은 상자에 들어가지 않는다", s.Store.Pull(bag.Store, bag.Store.Find(rifle), 1) == 0 && bag.Store.Count(rifle) == 1, $"{rifle.displayName} {rifle.Length:F2}m"); s.Interact(hands); yield return 1f; if (s.lid != null) Report("뚜껑이 함께 열린다", s.lid.Opened);
            if (screens.Usable) { Report("상자 창이 뜬다", screens.Open == ItemScreens.Page.Box && UiFocus.Busy); yield return Screen("item_ui_box"); screens.Close(); Report("창을 닫으면 다시 움직인다", !UiFocus.Busy); screens.ShowBag(); yield return Screen("item_ui_bag"); screens.Close(); } else Debug.Log("[ItemCheck] 건너뜀: Resources/UI가 없어 창을 보지 못했다");
            bag.TakeFrom(s.Store, s.Store.Find(med), 3); Report("상자에서 꺼낸다", bag.Store.Count(med) == 4 && s.Store.stacks.Count == 0); Object.Destroy(s.gameObject);
        }

        // ---------- 제작기 ----------
        private static IEnumerator Converter()
        {
            Empty(); var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ItemCatalog.ConverterPath); if (prefab == null) { Report("제작기 프리팹이 있다", false); yield break; } var c = Object.Instantiate(prefab, new Vector3(-20, 0, 0), Quaternion.identity).GetComponent<MassConverter>(); yield return .2f; Vector3 front = c.plate.position - c.transform.position; front.y = 0f; Stand(c.transform.position + front.normalized * 2f); LookAt(c.plate.position + Vector3.up * .15f);
            ItemData ore = Of("ore_crystal"), gun = Of("pistol_gauss"); Recipe r = RecipeTable.For(gun); Report("에너지가 없으면 만들지 못한다", !c.Make(r, bag.Store), c.Why(r, bag.Store)); bag.Store.Add(ore, 8); int fed = c.Feed(bag.Store, ore, 8); Report("광석을 넣으면 에너지가 찬다", fed == 8 && Mathf.Approximately(c.Energy, 8 * RecipeTable.Fuel(ore)) && bag.Store.Count(ore) == 0, $"{c.Energy:F0}");
            if (screens.Usable) { c.Interact(hands); Report("제작기 창이 뜬다", screens.Open == ItemScreens.Page.Converter); yield return Screen("item_ui_converter"); screens.Close(); }
            float full = c.Energy, last = -1f, biggest = 0f; int calls = 0; bool rising = true, half = false; void Go(MassConverter m, float t, Vector3 at) { calls++; rising &= t >= last; biggest = Mathf.Max(biggest, t - Mathf.Max(0f, last)); last = t; } c.Progress += Go; Report("만들기를 시작한다", c.Make(r, bag.Store) && Mathf.Approximately(c.Energy, full - r.energy), $"에너지 {full:F0} → {c.Energy:F0}, {r.seconds:F0}초");
            float end = Time.time + r.seconds + 3f; while (c.Now != MassConverter.State.Idle && Time.time < end) { if (!half && c.Filled > .5f) { half = true; Report("굳는 형체가 보인다", Object.FindFirstObjectByType<Forming>() != null); Shot("item_forming", eye.GetComponent<Camera>()); } yield return null; }
            c.Progress -= Go; Report("진행 값이 0에서 1까지 이어진다", rising && last >= .999f && calls > 10, $"{calls}번, 가장 큰 걸음 {biggest:F3}"); Pickup made = Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).FirstOrDefault(p => p.Stack?.item == gun); Report("물건이 작업판에 놓인다", made != null && c.PlateBusy); Report("작업판이 차 있으면 또 만들지 못한다", c.Why(r, bag.Store) != null); Shot("item_made", eye.GetComponent<Camera>()); if (made == null) yield break; made.TakeInto(bag); yield return .1f; Report("가져가면 비워진다", bag.Store.Count(gun) == 1 && c.Ready);
            float was = c.Energy, worth = MassConverter.Worth(gun); Report("분해를 시작한다", worth > 0f && worth < r.energy && c.Break(bag.Store, bag.Store.Find(gun)) && bag.Store.Count(gun) == 0); yield return r.seconds + 1f; Report("분해하면 에너지가 돌아온다", c.Now == MassConverter.State.Idle && Mathf.Abs(c.Energy - was - worth) < .1f, $"{was:F1} → {c.Energy:F1}");
            was = c.Energy; c.Make(r, bag.Store); yield return r.seconds * .4f; c.Cancel(bag.Store); yield return .1f; Report("그만두면 굳은 몫만 잃는다", c.Now == MassConverter.State.Idle && c.Energy < was && c.Energy > was - r.energy && Object.FindFirstObjectByType<Forming>() == null, $"{was:F1} → {c.Energy:F1}"); Object.Destroy(c.gameObject);
        }

        // ---------- 사진 ----------
        private static string Dir => Environment.GetEnvironmentVariable("RPG_SHOTS");
        private static void Save(RenderTexture rt, string name) { var t = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false); RenderTexture.active = rt; t.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{Dir}/{name}.png", t.EncodeToPNG()); Object.Destroy(t); }
        private static void Shot(string name, Camera cam)
        {
            if (string.IsNullOrEmpty(Dir)) return; var rt = RenderTexture.GetTemporary(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = rt; cam.Render(); cam.targetTexture = null; Save(rt, name); RenderTexture.ReleaseTemporary(rt);
        }
        /// <summary>창은 카메라에 찍히지 않아 화면 바탕을 잠시 그림으로 돌린다.</summary>
        private static IEnumerator Screen(string name)
        {
            if (string.IsNullOrEmpty(Dir)) { yield return .1f; yield break; } var panel = Resources.Load<PanelSettings>("UI/Panel"); RenderTexture old = panel.targetTexture; var rt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); panel.targetTexture = rt; for (int i = 0; i < 6; i++) yield return null; Save(rt, name); panel.targetTexture = old; Object.Destroy(rt);
        }
    }
}
