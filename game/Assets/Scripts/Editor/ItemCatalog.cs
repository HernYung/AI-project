using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using RPG.Items;
using RPG.Machines;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// ItemTable의 표에서 물건 에셋, 바닥에 놓이는 프리팹, 아이콘, 총마다 붙는 자리, 제작기와 보관함 프리팹을 만든다. 여러 번 돌려도 된다(GUID와 제작 표의 고친 숫자는 지킨다).
    /// 모델이 아직 없는 물건은 회색 상자로 두고 이름을 적는다. 모델이 들어온 뒤 다시 돌리면 채워진다.
    /// 명령줄: -executeMethod RPG.EditorTools.ItemCatalog.BuildFromCommandLine (RPG_SHOTS를 주면 아이콘 모음 그림도 남긴다)
    /// </summary>
    public static class ItemCatalog
    {
        public const string Res = "Assets/Resources/Items", Dir = "Assets/World/Items", ConverterPath = Dir + "/Converter.prefab", CratePath = Dir + "/Crate_Large.prefab", FootlockerPath = Dir + "/Crate_Foot.prefab";
        private const string RecipePath = Res + "/Recipes.csv"; private const int IconSize = 192;

        [MenuItem("RPG/물건 목록 만들기")]
        public static void Build()
        {
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return; // 아이콘을 찍느라 빈 장면을 연다
            foreach (string d in new[] { Res + "/World", Res + "/Held", Dir + "/Data", Dir + "/Icons" }) Directory.CreateDirectory(d); AssetDatabase.Refresh();
            var twice = ItemTable.Rows.GroupBy(r => r.id).Where(g => g.Count() > 1).Select(g => g.Key).ToList(); if (twice.Count > 0) throw new InvalidOperationException("id가 겹친다: " + string.Join(", ", twice));
            var models = new Dictionary<ItemRow, string>(); loads = 0; var missing = new List<string>(); foreach (ItemRow r in ItemTable.Rows) { GameObject m = null; try { m = Model(r.model); } catch (Exception e) { Debug.LogError($"[Item] {r.id} 모델: {e.Message}"); } models[r] = m != null ? AssetDatabase.GetAssetPath(m) : null; if (m == null) missing.Add(r.id); Spare(); }

            var items = new List<ItemData>(); var icons = Icons(models);
            foreach (ItemRow r in ItemTable.Rows)
            {
                ItemData d = Load<ItemData>($"{Dir}/Data/{r.id}.asset"); d.id = r.id; d.displayName = r.name; d.description = r.text; d.kind = r.kind; d.weight = r.kg; d.stack = r.stack; d.icon = icons.TryGetValue(r.id, out Texture2D icon) ? icon : null;
                d.use = ItemUse.None; d.weaponId = ""; d.ammo = default; d.rounds = 0; d.heal = 0f; d.wear = WearSlot.None; d.carryBonus = 0f; d.mod = ModSlot.None; d.effects = Array.Empty<ModEffect>(); r.set?.Invoke(d);
                items.Add(d); GameObject model = At(models[r]); if (d.Carried) World(d, model); else if (model != null) d.size = WeaponAssembler.BoundsOf(model.transform, null).size; if (d.use == ItemUse.Hold) Held(d, model); EditorUtility.SetDirty(d); Spare();
            }
            ItemDatabase db = Load<ItemDatabase>(Res + "/ItemDatabase.asset"); db.items = items.ToArray(); db.mounts = Mounts(items.ToDictionary(i => i.id)); EditorUtility.SetDirty(db); AssetDatabase.SaveAssets();
            ItemBook.ClearStatics(); Recipes(items); RecipeTable.ClearStatics(); Stations();
            Debug.Log($"[Item] 물건 {items.Count}개, 아이콘 {icons.Count}장, 부착 자리가 있는 총 {db.mounts.Length}종, 제작법 {RecipeTable.All.Count}줄. 모델이 아직 없음 {missing.Count}: {string.Join(", ", missing)}");
        }

        public static void BuildFromCommandLine()
        {
            try { Build(); if (Application.isBatchMode) RunMany.Exit(0); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        private static T Load<T>(string path) where T : ScriptableObject
        {
            var d = AssetDatabase.LoadAssetAtPath<T>(path); if (d == null) { d = ScriptableObject.CreateInstance<T>(); AssetDatabase.CreateAsset(d, path); } return d;
        }

        // ---------- 모델 찾기 ----------
        // 모델을 모두 쥐고 있으면 딸린 텍스처가 10GB를 넘는다. 경로만 들고 있다가 그때그때 읽고, 몇 개마다 비운다.
        private static int loads;
        private static GameObject At(string path) => path == null ? null : AssetDatabase.LoadAssetAtPath<GameObject>(path);
        private static void Spare() { if (++loads % 8 != 0) return; AssetDatabase.SaveAssets(); EditorUtility.UnloadUnusedAssetsImmediate(); }

        /// <summary>"세트:조각"이나 "폴더"의 프리팹. 갈래는 가리지 않는다. 프리팹이 없고 FBX가 다 들어와 있으면 MachineCatalog로 만든다. 없으면 null.</summary>
        private static GameObject Model(string spec)
        {
            string[] part = spec.Split(':'); string set = part[0], piece = part.Length > 1 ? part[1] : set;
            string dir = Directory.GetDirectories(WeaponAssembler.Gear).Select(g => $"{g.Replace('\\', '/')}/{set}").FirstOrDefault(Directory.Exists); if (dir == null) return null;
            GameObject Find() => new[] { $"{dir}/machines/{piece}.prefab", $"{dir}/prefabs/{piece}.prefab", $"{dir}/{piece}.prefab" }.Select(AssetDatabase.LoadAssetAtPath<GameObject>).FirstOrDefault(p => p != null);
            GameObject found = Find(); if (found != null || !File.Exists($"{dir}/{set}.fbx") || !File.Exists($"{dir}/{set}_mask.png")) return found;
            string outDir = $"{dir}/machines"; if (!Directory.Exists(outDir) || Directory.GetFiles(outDir, "*.prefab").Length == 0) MachineCatalog.BuildSet(dir); found = Find(); if (found == null && part.Length == 1) found = Directory.GetFiles(outDir, "*.prefab").OrderBy(f => f).Select(f => AssetDatabase.LoadAssetAtPath<GameObject>(f.Replace('\\', '/'))).FirstOrDefault(); if (found == null || found.name != piece) Debug.LogWarning($"[Item] {dir}에 {piece} 조각이 없다. 있는 것: {string.Join(", ", Directory.GetFiles(outDir, "*.prefab").Select(Path.GetFileNameWithoutExtension))}"); return found;
        }

        /// <summary>모양만 베낀다(메시와 기준점). 스크립트, 콜라이더, 빛은 가져오지 않는다.</summary>
        private static Transform Shape(Transform from, Transform parent, string name = null)
        {
            var t = new GameObject(name ?? from.name).transform; t.SetParent(parent, false); t.localPosition = from.localPosition; t.localRotation = from.localRotation; t.localScale = from.localScale; t.gameObject.SetActive(from.gameObject.activeSelf);
            if (from.TryGetComponent(out MeshFilter f) && from.TryGetComponent(out MeshRenderer r) && f.sharedMesh != null) { t.gameObject.AddComponent<MeshFilter>().sharedMesh = f.sharedMesh; var skin = t.gameObject.AddComponent<MeshRenderer>(); skin.sharedMaterials = r.sharedMaterials; skin.meshLodSelectionBias = r.meshLodSelectionBias; }
            foreach (Transform c in from) Shape(c, t); return t;
        }

        // ---------- 바닥에 놓이는 물건 ----------
        private static void World(ItemData d, GameObject model)
        {
            var root = new GameObject(d.id);
            try
            {
                if (model != null) { Transform shape = Shape(model.transform, root.transform, "Model"); shape.localPosition = Vector3.zero; if (d.id == "toolbox") Lid(shape); }
                else { var box = new GameObject("Model").transform; box.SetParent(root.transform, false); var cube = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.DestroyImmediate(cube.GetComponent<Collider>()); cube.transform.SetParent(box, false); cube.transform.localScale = Vector3.one * Mathf.Clamp(Mathf.Pow(d.weight / 900f, 1f / 3f), .05f, .5f); cube.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Plate", new Color32(150, 146, 134, 255), .35f); }
                Bounds b = WeaponAssembler.BoundsOf(root.transform, null); d.size = b.size; var c = root.AddComponent<BoxCollider>(); c.center = b.center; c.size = Vector3.Max(b.size, Vector3.one * .03f); // 탄 한 발도 바닥을 뚫지 않게
                var body = root.AddComponent<Rigidbody>(); body.mass = Mathf.Max(.2f, d.weight); body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic; body.angularDamping = .6f; body.interpolation = RigidbodyInterpolation.Interpolate;
                root.AddComponent<Pickup>().Configure(d, 1); var g = root.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(.008f, root.GetComponentsInChildren<Renderer>()) }); g.RecalculateBounds(); PrefabUtility.SaveAsPrefabAsset(root, $"{Res}/World/{d.id}.prefab");
            }
            finally { Object.DestroyImmediate(root); }
        }

        /// <summary>공구함은 뚜껑이 따로 들어 있다. supply_build.py의 경첩 자리(0, .118, .147)에 얹는다.</summary>
        private static void Lid(Transform box) { GameObject lid = Model("supplies:Sup_ToolboxLid"); if (lid != null) Shape(lid.transform, box, "Lid").localPosition = new Vector3(0f, .147f, -.118f); }

        /// <summary>손에 드는 도구는 MachineCatalog의 프리팹을 잇는 변형으로 둔다. 원본을 고치면 따라간다.</summary>
        private static void Held(ItemData d, GameObject model)
        {
            string path = $"{Res}/Held/{d.id}.prefab"; GameObject source = model != null && model.GetComponent<HeldTool>() == null && !AssetDatabase.GetAssetPath(model).Contains("/machines/") ? Machined(model) : model;
            if (source == null || source.GetComponent<HeldTool>() == null) { AssetDatabase.DeleteAsset(path); if (model != null) Debug.LogWarning($"[Item] {d.id}: HeldTool이 붙은 프리팹이 없어 손에 들 수 없다"); return; }
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(source); try { inst.name = d.id; inst.GetComponent<HeldTool>().title = d.displayName; PrefabUtility.SaveAsPrefabAsset(inst, path); } finally { Object.DestroyImmediate(inst); }
        }
        private static GameObject Machined(GameObject model)
        {
            string dir = Path.GetDirectoryName(Path.GetDirectoryName(AssetDatabase.GetAssetPath(model))).Replace('\\', '/'); return File.Exists($"{dir}/{Path.GetFileName(dir)}_mask.png") ? MachineCatalog.BuildSet(dir).FirstOrDefault(p => p.GetComponent<HeldTool>() != null) : null;
        }

        // ---------- 총마다 붙는 자리 ----------
        private static readonly string[] Optics = { "reflex", "ironsight", "scope2", "scope4", "scope8", "thermal" }, Close = { "reflex", "ironsight", "scope2" };
        /// <summary>총, 자리, 맞는 부착물, 자리의 위치. 위치가 없으면 모형에서 잰다. 적힌 값은 mods_build.py의 FIT(눈으로 맞춰 본 값)에서 왔다.</summary>
        private static readonly (string gun, ModSlot slot, string[] mods, Vector3? at)[] Fits =
        {
            ("rifle_gauss", ModSlot.Sight, Optics, new Vector3(0, .153f, .16f)), ("rifle_gauss", ModSlot.Muzzle, new[] { "suppressor", "compensator", "barrel_long", "overcharge" }, new Vector3(0, .086f, .584f)),
            ("rifle_gauss", ModSlot.Under, new[] { "grip_v", "grip_angled", "laser", "light", "bipod", "launcher", "shield" }, new Vector3(0, -.020f, .388f)), ("rifle_gauss", ModSlot.Magazine, new[] { "mag_ext", "mag_drum", "mag_clip" }, new Vector3(0, 0, .149f)),
            ("rifle_gauss", ModSlot.Side, new[] { "cooler" }, new Vector3(.051f, .093f, .39f)), ("rifle_gauss", ModSlot.Stock, new[] { "battery" }, new Vector3(-.046f, .097f, -.178f)),
            ("pistol_gauss", ModSlot.Sight, new[] { "reflex" }, new Vector3(0, .0615f, .055f)), ("pistol_gauss", ModSlot.Muzzle, new[] { "suppressor_light" }, new Vector3(0, .030f, .214f)), ("pistol_gauss", ModSlot.Under, new[] { "laser" }, new Vector3(0, -.029f, .170f)), ("pistol_gauss", ModSlot.Magazine, new[] { "mag_ext_pistol" }, Vector3.zero),
            ("shotgun_breach", ModSlot.Sight, new[] { "reflex", "ironsight" }, new Vector3(0, .094f, .034f)), ("shotgun_breach", ModSlot.Muzzle, new[] { "choke" }, new Vector3(0, .05f, .492f)),
            ("smg_gauss", ModSlot.Sight, Close, new Vector3(0, .0795f, -.012f)), ("smg_gauss", ModSlot.Muzzle, new[] { "suppressor_light" }, null),
            ("carbine_scout", ModSlot.Sight, new[] { "reflex", "ironsight", "scope2", "scope4", "thermal" }, new Vector3(0, .1505f, -.003f)), ("carbine_scout", ModSlot.Muzzle, new[] { "suppressor", "compensator" }, null), ("carbine_scout", ModSlot.Under, new[] { "grip_v", "grip_angled", "laser", "light" }, null),
            ("lmg_support", ModSlot.Sight, new[] { "reflex", "ironsight", "scope2", "thermal" }, new Vector3(0, .1718f, .180f)) /* 총열 밑에는 앞손과 접힌 양각대가 있어 붙일 자리가 없다 */,
            ("sniper_marksman", ModSlot.Muzzle, new[] { "suppressor", "compensator" }, null), ("sniper_marksman", ModSlot.Under, new[] { "bipod" }, null), ("sniper_rail", ModSlot.Under, new[] { "bipod" }, null), ("sniper_silent", ModSlot.Under, new[] { "bipod" }, null),
        };

        /// <summary>레일이 좁은 총의 레일 반폭(m).</summary>
        private static readonly Dictionary<string, float> Narrow = new Dictionary<string, float> { ["shotgun_breach"] = .009f, ["smg_gauss"] = .008f, ["carbine_scout"] = .010f };

        private static WeaponMounts[] Mounts(Dictionary<string, ItemData> by)
        {
            var list = new List<WeaponMounts>();
            foreach (var gun in Fits.GroupBy(f => f.gun))
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Arms}/{gun.Key}/{gun.Key}.prefab"); if (prefab == null) { Debug.LogWarning($"[Item] {gun.Key} 프리팹이 없어 부착 자리를 만들지 못했다"); continue; }
                list.Add(new WeaponMounts { weaponId = gun.Key, mounts = gun.Select(f => new ModMount { slot = f.slot, at = f.at ?? Measure(prefab, f.slot), narrow = f.slot == ModSlot.Sight && Narrow.TryGetValue(gun.Key, out float thin) ? thin : 0f, lift = gun.Key == "lmg_support" && f.slot == ModSlot.Sight ? .014f : 0f, shifts = f.mods.Select(m => m == "launcher" ? new Vector3(0, 0, -.043f) : gun.Key == "rifle_gauss" && m == "laser" ? new Vector3(0, 0, .022f) : gun.Key == "lmg_support" && f.slot == ModSlot.Sight ? new Vector3(0, .014f, 0) : Vector3.zero).ToArray(), fits = f.mods.Select(m => by["mod_" + m]).ToArray() }).ToArray() });
            }
            return list.ToArray();
        }

        /// <summary>총 가운데 줄에서 윗면(조준)과 밑면(총열 밑)을 재고, 총구는 기준점을 쓴다.</summary>
        private static Vector3 Measure(GameObject prefab, ModSlot slot)
        {
            WeaponModel m = prefab.GetComponent<WeaponModel>(); Transform root = prefab.transform; if (slot == ModSlot.Muzzle) return root.InverseTransformPoint(m.muzzle.position);
            float z = slot == ModSlot.Sight ? .06f : Mathf.Max(.2f, root.InverseTransformPoint(m.handL.position).z), y = slot == ModSlot.Sight ? float.MinValue : float.MaxValue;
            foreach (MeshFilter f in prefab.GetComponentsInChildren<MeshFilter>())
            {
                if (f.sharedMesh == null || m.magazine != null && f.transform.IsChildOf(m.magazine)) continue;
                foreach (Vector3 v in f.sharedMesh.vertices) { Vector3 p = root.InverseTransformPoint(f.transform.TransformPoint(v)); if (Mathf.Abs(p.x) < .014f && Mathf.Abs(p.z - z) < .03f) y = slot == ModSlot.Sight ? Mathf.Max(y, p.y) : Mathf.Min(y, p.y); }
            }
            if (Mathf.Abs(y) > 1f) { y = root.InverseTransformPoint(slot == ModSlot.Sight ? m.sight.position : m.handL.position).y; Debug.LogWarning($"[Item] {prefab.name}: {slot} 자리를 재지 못해 기준점을 쓴다"); }
            Debug.Log($"[Item] {prefab.name} {slot}: 잰 자리 ({0f:F3}, {y:F3}, {z:F3})"); return new Vector3(0f, y, z);
        }

        // ---------- 제작 표 ----------
        /// <summary>처음 만들 때만 쓰는 어림값: 갈래마다 다른 계수 × 무게^0.8. 큰 물건이 더 든다(ITM-0001). 만든 뒤에는 표를 고친다.</summary>
        private static float Guess(ItemKind k, float kg) => k switch { ItemKind.Weapon => 14f, ItemKind.Melee => 8f, ItemKind.Ammo => 5f, ItemKind.Grenade => 12f, ItemKind.Tool => 10f, ItemKind.Wear => 8f, ItemKind.Mod => 16f, ItemKind.Supply => 6f, ItemKind.Part => 8f, _ => 4f } * Mathf.Pow(kg, .8f);

        /// <summary>표에 없는 물건만 뒤에 붙인다. 있는 줄(#으로 막은 줄도)은 건드리지 않는다.</summary>
        private static void Recipes(List<ItemData> items)
        {
            var text = new StringBuilder(File.Exists(RecipePath) ? File.ReadAllText(RecipePath) : ""); var has = new HashSet<string>(text.ToString().Split('\n').Select(l => l.TrimStart('#', ' ', '\uFEFF').Split(',')).Where(c => c.Length > 2 && c[0].Trim() == "make").Select(c => c[1].Trim())); string N(float v) => v.ToString("0.##", CultureInfo.InvariantCulture);
            if (text.Length == 0) text.Append("# 만들기 숫자는 이 표 하나에서 바꾼다. 모든 값은 임시다.\n# 만들지 못하게 하려면 줄 앞에 #을 붙인다(지우면 다음에 다시 생긴다).\n# rule,이름,값: recover = 분해해서 돌아오는 비율, breakTime = 분해 시간 배율\nrule,recover,0.6\nrule,breakTime,0.5\n# fuel,물건,하나의 에너지\nfuel,ore_crystal,12\nfuel,mat_crystals,30\n# make,물건,한 번에 나오는 개수,에너지,초,재료(id*수를 빈칸으로 잇는다. 비우면 에너지만)\n");
            else if (text[text.Length - 1] != '\n') text.Append('\n');
            foreach (ItemRow r in ItemTable.Rows)
            {
                if (r.found || r.id == "mat_crystals" || r.id == "mat_scrap" || r.id == "mat_oresacks" || has.Contains(r.id)) continue; ItemData d = items.First(i => i.id == r.id); int count = d.kind == ItemKind.Ammo && d.weight < .1f ? 30 : d.kind == ItemKind.Ammo && d.weight < .5f ? 3 : 1;
                float energy = Mathf.Max(.5f, Mathf.Round(Guess(d.kind, d.weight * count) * 2f) / 2f); text.Append($"make,{r.id},{count},{N(energy)},{N(Mathf.Round(Mathf.Clamp(2f + Mathf.Sqrt(energy) * .8f, 2f, 30f)))},\n");
            }
            File.WriteAllText(RecipePath, text.ToString(), new UTF8Encoding(false)); AssetDatabase.ImportAsset(RecipePath);
        }

        // ---------- 제작기와 보관함 ----------
        private static void Stations()
        {
            GameObject source = Model("fabricator");
            if (source != null)
            {
                var root = (GameObject)PrefabUtility.InstantiatePrefab(source); root.name = "Converter"; Transform Named(string n) => root.GetComponentsInChildren<Transform>().FirstOrDefault(t => t.name == n);
                Transform tool = Named("P_Tool"); if (tool == null) Debug.LogError("[Item] 제작기에 P_Tool이 없어 작업판 자리를 알 수 없다");
                else { var plate = new GameObject("Point_Plate").transform; plate.SetParent(root.transform, false); plate.position = tool.position + Vector3.down * .05f; plate.rotation = root.transform.rotation * Quaternion.Euler(0, 45, 0); var c = root.AddComponent<MassConverter>(); c.plate = plate; c.emitter = tool; c.arm = Named("Arm"); PrefabUtility.SaveAsPrefabAsset(root, ConverterPath); }
                Object.DestroyImmediate(root);
            }
            Crate(Model("storage_crate_large"), CratePath, "대형 보관함", 600f, 0f); Crate(Model("living_quarters:Footlocker"), FootlockerPath, "개인 상자", 80f, .95f);
        }

        private static void Crate(GameObject source, string path, string title, float limit, float longest)
        {
            if (source == null) return; var root = (GameObject)PrefabUtility.InstantiatePrefab(source); root.name = Path.GetFileNameWithoutExtension(path); var s = root.AddComponent<Storage>(); s.title = title; s.limit = limit; s.maxLength = longest; s.lid = root.GetComponent<Machine>();
            if (s.lid != null) while (UnityEditorInternal.ComponentUtility.MoveComponentUp(s)) if (Array.IndexOf(root.GetComponents<MonoBehaviour>(), s) < Array.IndexOf(root.GetComponents<MonoBehaviour>(), s.lid)) break; // E가 뚜껑이 아니라 상자로 가게 먼저 찾히도록
            if (s.lid != null && !(root.GetComponent<RPG.Interaction.IInteractable>() is Storage)) Debug.LogError($"[Item] {title}: 뚜껑(Machine)이 먼저 잡혀 창이 열리지 않는다"); PrefabUtility.SaveAsPrefabAsset(root, path); Object.DestroyImmediate(root);
        }

        // ---------- 아이콘 ----------
        /// <summary>흰 바탕과 검은 바탕으로 두 번 찍어 그 차이로 투명한 자리를 구한다(투명 재질과 빛도 맞다).</summary>
        private static Dictionary<string, Texture2D> Icons(Dictionary<ItemRow, string> models)
        {
            var made = new List<string>(); EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); DynamicGI.UpdateEnvironment();
            var cam = new GameObject("IconCam").AddComponent<Camera>(); cam.orthographic = true; cam.clearFlags = CameraClearFlags.SolidColor; cam.allowHDR = false; cam.nearClipPlane = .01f; cam.GetUniversalAdditionalCameraData().renderPostProcessing = false; var fill = new GameObject("Fill").AddComponent<Light>(); fill.type = LightType.Directional; fill.intensity = .7f; fill.transform.SetParent(cam.transform, false); fill.transform.localRotation = Quaternion.Euler(25, 20, 0);
            var rt = new RenderTexture(IconSize * 2, IconSize * 2, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var small = new RenderTexture(IconSize, IconSize, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var image = new Texture2D(IconSize, IconSize, TextureFormat.RGBA32, false); rt.hideFlags = small.hideFlags = image.hideFlags = HideFlags.HideAndDontSave; // Spare가 지우지 않게
            Color[] Snap(Color back) { cam.backgroundColor = back; cam.targetTexture = rt; cam.Render(); Graphics.Blit(rt, small); RenderTexture.active = small; image.ReadPixels(new Rect(0, 0, IconSize, IconSize), 0, 0); RenderTexture.active = null; return image.GetPixels(); }
            foreach (var pair in models)
            {
                if (pair.Value == null) continue; ItemRow r = pair.Key; var holder = new GameObject("Shot");
                try
                {
                    Transform shape = Shape(At(pair.Value).transform, holder.transform, "Model"); shape.localPosition = Vector3.zero; if (r.id == "toolbox") Lid(shape); bool side = r.kind == ItemKind.Weapon || r.kind == ItemKind.Mod || r.kind == ItemKind.Tool || r.kind == ItemKind.Melee; Vector3 from = (side ? new Vector3(1f, .35f, .45f) : new Vector3(.75f, .6f, 1f)).normalized;
                    Bounds b = WeaponAssembler.BoundsOf(shape, null); cam.transform.position = b.center + from * (b.size.magnitude + 1f); cam.transform.LookAt(b.center); cam.farClipPlane = b.size.magnitude * 2f + 3f; Vector2 lo = Vector2.one * 1e9f, hi = -lo;
                    for (int i = 0; i < 8; i++) { Vector3 p = cam.transform.InverseTransformPoint(b.center + Vector3.Scale(b.extents, new Vector3((i & 1) * 2 - 1, (i & 2) - 1, (i & 4) / 2 - 1))); lo = Vector2.Min(lo, p); hi = Vector2.Max(hi, p); }
                    cam.orthographicSize = Mathf.Max(hi.x - lo.x, hi.y - lo.y) * .5f * 1.02f; Snap(Color.black); Color[] dark = Snap(Color.black), light = Snap(Color.white);
                    for (int i = 0; i < dark.Length; i++) { Color d = dark[i], l = light[i]; float a = Mathf.Clamp01(1f - ((l.r - d.r) + (l.g - d.g) + (l.b - d.b)) / 3f); dark[i] = a < .004f ? Color.clear : new Color(Mathf.Clamp01(d.r / a), Mathf.Clamp01(d.g / a), Mathf.Clamp01(d.b / a), a); }
                    image.SetPixels(dark); image.Apply(); File.WriteAllBytes($"{Dir}/Icons/{r.id}.png", image.EncodeToPNG()); made.Add(r.id);
                }
                catch (Exception e) { Debug.LogError($"[Item] {r.id} 아이콘: {e.Message}"); }
                finally { Object.DestroyImmediate(holder); Spare(); }
            }
            cam.targetTexture = null; Object.DestroyImmediate(rt); Object.DestroyImmediate(small); AssetDatabase.Refresh(); var icons = new Dictionary<string, Texture2D>();
            foreach (string id in made)
            {
                string path = $"{Dir}/Icons/{id}.png"; var ti = (TextureImporter)AssetImporter.GetAtPath(path); if (ti.mipmapEnabled || !ti.alphaIsTransparency || ti.maxTextureSize != 256) { ti.textureType = TextureImporterType.Default; ti.npotScale = TextureImporterNPOTScale.None; ti.mipmapEnabled = false; ti.alphaIsTransparency = true; ti.wrapMode = TextureWrapMode.Clamp; ti.maxTextureSize = 256; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
                icons[id] = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            }
            Sheet(made); Object.DestroyImmediate(image); if (icons.Count < models.Values.Count(m => m != null)) throw new InvalidOperationException($"아이콘을 찍지 못한 물건이 있다: {icons.Count}장"); return icons;
        }

        /// <summary>RPG_SHOTS에 아이콘을 모은 그림 한 장.</summary>
        private static void Sheet(List<string> ids)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir) || ids.Count == 0) return; const int across = 16, cell = IconSize / 2; int rows = (ids.Count + across - 1) / across; var sheet = new Texture2D(across * cell, rows * cell, TextureFormat.RGB24, false); var one = new Texture2D(2, 2); var back = new Color(.16f, .18f, .19f); Color[] all = Enumerable.Repeat(back, sheet.width * sheet.height).ToArray();
            for (int k = 0; k < ids.Count; k++) { one.LoadImage(File.ReadAllBytes($"{Dir}/Icons/{ids[k]}.png")); int x0 = k % across * cell, y0 = (rows - 1 - k / across) * cell; for (int y = 0; y < cell; y++) for (int x = 0; x < cell; x++) { Color c = one.GetPixel(x * 2, y * 2); all[(y0 + y) * sheet.width + x0 + x] = Color.Lerp(back, c, c.a); } }
            sheet.SetPixels(all); File.WriteAllBytes($"{dir}/item_icons.png", sheet.EncodeToPNG()); Object.DestroyImmediate(sheet); Object.DestroyImmediate(one);
        }
    }
}
