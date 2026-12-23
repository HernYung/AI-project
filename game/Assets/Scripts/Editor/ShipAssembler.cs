using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.EditorTools
{
    /// <summary>
    /// 개척함을 조립한다. tools/world/ship_build.py가 만든 ship.json(물체마다 메시·부모·자리·종류)을 그대로 따라 세우고 움직임을 잇는다.
    /// 그림체 유지: 텍스처에 색을 덧칠하지 않고(흰색), 4K로 쓰고, 재질 값은 블렌더와 같다. 외피는 한 면만 그려 함교 창밖이 보인다.
    /// </summary>
    public static class ShipAssembler
    {
        public const string Dir = "Assets/World/Props/ship";
        /// <summary>바닥 높이: 격납고(아래층), 위층, 뒤쪽 동력 구역, 함교. ship_build.py의 FL, FU, FS, FB.</summary>
        public const float LowerFloor = 5.6f, UpperFloor = 9.2f, SternFloor = 6.8f, BridgeFloor = 18.9f, RampHinge = 2.98f, RampReach = 12.2f;
        /// <summary>우주선 모델 좌표(Blender: x 오른쪽, y 앞, z 위, 땅 z=0)를 Unity 로컬로.</summary>
        public static Vector3 Local(float x, float y, float z) => new Vector3(-x, z, -y);

        [Serializable] private class Model { public Node[] nodes; public MeshInfo[] meshes; public float habFloor, habFace, rampTilt; }
        [Serializable] private class Node { public string name, mesh, parent, kind; public float data; public Vector3 pos, scale; public Quaternion rot; }
        [Serializable] private class MeshInfo { public string name; public string[] mats; }

        private static readonly Dictionary<string, Material> mats = new Dictionary<string, Material>();
        private static readonly Dictionary<string, GameObject> props = new Dictionary<string, GameObject>();
        // ship_kit.py의 EMIT과 같은 표: sRGB 색과 세기
        private static readonly Dictionary<string, (Color color, float power)> Emit = new Dictionary<string, (Color, float)>
        {
            ["EmitWhite"] = (new Color32(255, 238, 214, 255), 6f), ["EmitAmber"] = (new Color32(255, 150, 40, 255), 6f), ["EmitGreen"] = (new Color32(90, 255, 130, 255), 4f),
            ["EmitCyan"] = (new Color32(110, 220, 255, 255), 5f), ["EmitRed"] = (new Color32(255, 40, 24, 255), 6f), ["EmitGrow"] = (new Color32(255, 190, 235, 255), 5f),
        };
        private static readonly Dictionary<string, Color> LampColor = new Dictionary<string, Color>
        {
            ["warm"] = new Color(1f, .86f, .70f), ["white"] = new Color(.93f, .96f, 1f), ["cyan"] = new Color(.45f, .85f, 1f), ["red"] = new Color(1f, .12f, .07f), ["amber"] = new Color(1f, .6f, .25f), ["grow"] = new Color(1f, .72f, .92f),
        };
        // 방마다 비침(반사) 상자: 이름, 가운데, 크기 (Blender 좌표)
        private static readonly (string name, Vector3 c, Vector3 s)[] Rooms =
        {
            ("Bridge", new Vector3(0, 18.1f, 20f), new Vector3(4.2f, 5.6f, 2.4f)), ("Hangar", new Vector3(0, 0, 9.4f), new Vector3(11.1f, 21.2f, 7.9f)), ("LowerFront", new Vector3(0, 15.3f, 7.2f), new Vector3(7.4f, 9.6f, 3.4f)),
            ("Upper", new Vector3(0, 13f, 10.8f), new Vector3(7.4f, 4.9f, 3.4f)), ("Lobby", new Vector3(1.8f, 17.2f, 10.8f), new Vector3(7.4f, 3.5f, 3.4f)), ("Cryo", new Vector3(0, 19.9f, 10.8f), new Vector3(7.4f, 2.8f, 3.4f)),
            ("Reactor", new Vector3(2.6f, -12.4f, 9.3f), new Vector3(8.6f, 9f, 5.2f)), ("Aft", new Vector3(0.8f, -21.6f, 8.4f), new Vector3(7.4f, 6.5f, 3.4f)), ("Hab", new Vector3(0, 0.2f, 18.3f), new Vector3(6.2f, 11.6f, 3.4f)), ("Airlock", new Vector3(5.6f, 17.2f, 10.4f), new Vector3(4.2f, 3.1f, 2.6f)), ("Under", new Vector3(0, -9f, 2.4f), new Vector3(15f, 58f, 7f)),
        };

        private static Texture2D Tex(string file)
        {
            string path = $"{Dir}/{file}"; if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) throw new FileNotFoundException(path);
            bool normal = file.Contains("_normal"), mask = file.Contains("_mask"), screen = file.StartsWith("Screens"); int size = mask || screen || file.StartsWith("prop_") ? 2048 : 4096; var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.maxTextureSize != size || ti.sRGBTexture != !(normal || mask) || ti.textureCompression != TextureImporterCompression.CompressedHQ)
            { ti.textureType = type; ti.maxTextureSize = size; ti.sRGBTexture = !(normal || mask); ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        public static Material Mat(string name)
        {
            if (mats.TryGetValue(name, out var done) && done != null) return done;
            var m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true };
            if (Emit.TryGetValue(name, out var e)) { m.SetColor("_BaseColor", e.color); m.SetFloat("_Smoothness", .5f); m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", e.color.linear * e.power); }
            else if (name == "Cable") { m.SetColor("_BaseColor", new Color(.10f, .10f, .10f)); m.SetFloat("_Metallic", .6f); m.SetFloat("_Smoothness", .45f); }
            else if (name == "Glass") Clear(m, new Color(.03f, .045f, .05f).gamma, .45f, .92f);
            else if (name == "Frost") Clear(m, new Color(.45f, .62f, .68f).gamma, .35f, .75f);
            else if (name == "Screen") { var t = Tex("Screens.png"); m.SetColor("_BaseColor", Color.black); m.SetFloat("_Smoothness", .5f); m.EnableKeyword("_EMISSION"); m.SetTexture("_EmissionMap", t); m.SetColor("_EmissionColor", Color.white * 1.6f); }
            else
            {
                m.SetTexture("_BaseMap", Tex($"{name}_color.jpg")); m.SetTexture("_BumpMap", Tex($"{name}_normal.jpg")); m.EnableKeyword("_NORMALMAP");
                var mask = Tex($"{name}_mask.png"); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f); m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP"); m.SetFloat("_OcclusionStrength", name.StartsWith("kit_") || name.StartsWith("prop_") ? 1f : .6f);
            }
            string path = $"{Dir}/M_{name}.mat"; var old = AssetDatabase.LoadAssetAtPath<Material>(path); // 지우고 새로 만들면 이미 지어 둔 배가 재질을 잃어 분홍색이 된다
            if (old == null) AssetDatabase.CreateAsset(m, path); else { m.name = old.name; EditorUtility.CopySerialized(m, old); UnityEngine.Object.DestroyImmediate(m); m = old; EditorUtility.SetDirty(m); }
            if (m.GetColor("_EmissionColor").maxColorComponent > 0f) { m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); EditorUtility.SetDirty(m); } // 저장할 때 URP가 발광을 끄므로 뒤에 켠다
            return mats[name] = m;
        }

        private static void Clear(Material e, Color c, float alpha, float smooth)
        {
            e.SetFloat("_Surface", 1f); e.SetFloat("_Blend", 0f); e.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); e.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha); e.SetFloat("_ZWrite", 0f); e.SetFloat("_Smoothness", smooth);
            e.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); e.SetOverrideTag("RenderType", "Transparent"); e.renderQueue = (int)RenderQueue.Transparent; c.a = alpha; e.SetColor("_BaseColor", c);
        }

        /// <summary>외피 메시 이름 → 텍스처 세트.</summary>
        private static string HullSet(string mesh) => mesh.StartsWith("hull_") ? mesh.Substring(5) : mesh == "ramp_skin" ? "mid" : mesh == "side_skin" ? "bow" : mesh == "radar" ? "tower" : mesh.Split('_')[0];

        public static Dictionary<string, Mesh> Meshes()
        {
            var d = new Dictionary<string, Mesh>();
            foreach (string f in new[] { "ship_hull", "ship_kit", "vehicles" })
            {
                string path = $"{Dir}/{f}.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                if (mi.materialImportMode != ModelImporterMaterialImportMode.None || !mi.generateMeshLods)
                { mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.generateMeshLods = true; mi.SaveAndReimport(); }
                foreach (var mf in AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<MeshFilter>(true)) d[mf.name.Substring(2)] = mf.sharedMesh;
            }
            return d;
        }

        /// <summary>프리팹을 새로 만든다. 램프 각과 거주 모듈이 내릴 자리는 놓은 뒤에 정한다(RegionBuilder.PlaceCrash).</summary>
        public static GameObject BuildPrefab()
        {
            mats.Clear(); props.Clear(); var model = JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")); var meshes = Meshes(); var slots = model.meshes.ToDictionary(m => m.name, m => m.mats);
            var made = new Dictionary<string, Transform>(); var root = new GameObject("Ship"); made["Ship"] = root.transform; int asleep = 0;
            foreach (Node n in model.nodes)
            {
                if (n.name == "Ship") continue;
                Transform t = new GameObject(n.name).transform; made[n.name] = t; t.SetParent(made[n.parent], false); t.localPosition = n.pos; t.localRotation = n.rot; t.localScale = n.kind == "light" ? Vector3.one : n.scale;
                if (n.kind == "col" || n.kind == "btn") t.gameObject.AddComponent<BoxCollider>();
                if (n.kind == "light") Lamp(t, n);
                if (n.mesh.Length == 0 || n.mesh == "cryo" && Sleeper(t, asleep++)) continue;
                t.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[n.mesh]; var r = t.gameObject.AddComponent<MeshRenderer>(); bool kit = n.kind == "kit";
                r.sharedMaterials = kit ? slots[n.mesh].Select(Mat).ToArray() : new[] { Mat(HullSet(n.mesh)) };
                if (meshes[n.mesh].subMeshCount != r.sharedMaterials.Length) throw new InvalidOperationException($"재질 수가 다르다: {n.mesh} {meshes[n.mesh].subMeshCount} / {r.sharedMaterials.Length}");
                if (kit) r.shadowCastingMode = ShadowCastingMode.Off; // 실내는 외피가 해를 가린다
            }
            foreach (var r in made["Ramp"].GetComponentsInChildren<MeshRenderer>().Concat(made["Side"].GetComponentsInChildren<MeshRenderer>())) r.shadowCastingMode = ShadowCastingMode.On;

            // ---------- 움직이는 부품 ----------
            var rig = root.AddComponent<ShipRig>(); int Count(string p) => Enumerable.Range(0, 9).TakeWhile(i => made.ContainsKey(p + i)).Count();
            rig.legs = Enumerable.Range(0, Count("Leg")).Select(i => { Transform P(string n) => made[$"Leg{i}_{n}"]; return new ShipRig.Leg { mount = P("mount"), thigh = P("thigh"), link = P("link"), shin = P("shin"), foot = P("foot"), mainCylinder = P("pcyl"), mainRod = P("prod"), ankleCylinder = P("scyl"), ankleRod = P("srod") }; }).ToArray();
            rig.pods = Enumerable.Range(0, Count("Pod")).Select(i => made[$"Pod{i}_Body"]).ToArray(); rig.turrets = Enumerable.Range(0, Count("Turret")).Select(i => made[$"Turret{i}_Yaw"]).ToArray(); rig.guns = Enumerable.Range(0, rig.turrets.Length).Select(i => made[$"Turret{i}_Gun"]).ToArray(); rig.radar = made["Radar"];
            rig.brokenPod = Array.FindIndex(rig.pods, p => p.parent.localPosition.x > 0f && p.parent.localPosition.z > 0f); rig.CaptureHome(); // 왼쪽 뒤 추진기가 고장 나 있다

            var ship = root.AddComponent<ShipController>(); ship.rig = rig; ship.ramp = made["Ramp"]; ship.rampExt = made["Ramp_Ext"]; ship.interior = made["Interior"].gameObject; ship.CaptureHome();
            var lift = made["Lift"].gameObject.AddComponent<ShipLift>(); lift.gate = made["LiftGate"]; lift.lowHeight = model.nodes.First(n => n.name == "Lift").data; lift.CaptureHome();
            foreach (Node n in model.nodes.Where(n => n.kind == "door")) { var d = made[n.name].gameObject.AddComponent<ShipDoor>(); d.right = made[n.name + "_R"]; d.left = made[n.name + "_L"]; d.pads = new Renderer[] { made[n.name + "_Pad0"].GetComponent<MeshRenderer>(), made[n.name + "_Pad1"].GetComponent<MeshRenderer>() }; d.lampSlot = Array.IndexOf(slots["doorpad"], "EmitGreen"); d.lampMaterials = new[] { Mat("EmitGreen"), Mat("EmitAmber"), Mat("EmitRed") }; }
            var side = SideHatch(root.transform, made["Side"], made["SideGate"]); ship.side = side;
            void Button(string node, ShipButton.Kind kind) { var b = made[node].gameObject.AddComponent<ShipButton>(); b.ship = ship; b.lift = lift; b.hatch = side; b.kind = kind; }
            Button("Ramp", ShipButton.Kind.Door); Button("RampConsole", ShipButton.Kind.Door); Button("Btn.deploy", ShipButton.Kind.Deploy); Button("Btn.test", ShipButton.Kind.Test); Button("Lift", ShipButton.Kind.Lift); Button("CallLow", ShipButton.Kind.CallLow); Button("CallHigh", ShipButton.Kind.CallHigh); Button("SidePad", ShipButton.Kind.SideHatch);
            for (int i = 0; i < rig.legs.Length; i++) // 다리: 부딪히는 상자. 바라보면 밖에서도 램프를 내릴 수 있다
            {
                foreach (Transform t in new[] { rig.legs[i].shin, rig.legs[i].foot, rig.legs[i].link })
                {
                    Bounds b = t.GetComponent<MeshFilter>().sharedMesh.bounds; var c = new GameObject("Col").transform; c.SetParent(t, false); c.localScale = new Vector3(Mathf.Sign(t.lossyScale.x), 1f, 1f); // 뒤집힌 쪽은 되돌려 크기를 양수로
                    var box = c.gameObject.AddComponent<BoxCollider>(); box.center = Vector3.Scale(b.center, c.localScale); box.size = b.size * 0.92f;
                }
                Button($"Leg{i}", ShipButton.Kind.Door);
            }

            // ---------- 거주 모듈 ----------
            var hab = made["Hab"].gameObject.AddComponent<HabModule>(); ship.hab = hab; hab.door = made["Hab_Door"]; hab.ramp = made["Hab_Ramp"]; hab.ext0 = made["Hab_Ext0"]; hab.ext1 = made["Hab_Ext1"]; hab.rampRest = model.rampTilt * Mathf.Rad2Deg;
            hab.anchors = Enumerable.Range(0, 4).Select(i => made[$"Hab_Anchor{i}"]).ToArray(); hab.jets = Enumerable.Range(0, 4).Select(i => made[$"Hab_Jet{i}"].gameObject).ToArray();
            var glow = new GameObject("Jet Glow").AddComponent<Light>(); glow.transform.SetParent(hab.transform, false); glow.transform.localPosition = Vector3.up * .3f; glow.type = LightType.Point; glow.color = new Color(.4f, .85f, 1f); glow.intensity = 9f; glow.range = 14f; hab.glow = glow;
            foreach (Transform t in new[] { hab.door, hab.ramp }) t.gameObject.AddComponent<HabControl>().module = hab;
            GrowthCapsuleMaker.Make(hab.transform, new Vector3(0f, 2.47f, 5.2f), Quaternion.Euler(0f, 180f, 0f)); // 신체 강화 캡슐(임시 모형)
            hab.CaptureHome(); hab.ResetState(true); ship.SetPose(0f);

            foreach (var (name, c, s) in Rooms)
            {
                var p = new GameObject($"Reflection {name}").AddComponent<ReflectionProbe>(); bool inHab = name == "Hab"; p.transform.SetParent(inHab ? hab.transform : root.transform, false); p.transform.localPosition = Local(c.x, c.y, c.z) - (inHab ? hab.transform.localPosition : Vector3.zero);
                Vector3 mid = name == "Under" ? new Vector3(0, 0, 2.4f) : name == "Lobby" || name == "Reactor" || name == "Aft" ? new Vector3(0, name == "Reactor" ? -15.06f : name == "Aft" ? -22.8f : c.y, c.z) : c; // 찍는 자리는 물체를 피하고 상자는 방에 맞춘다
                p.mode = ReflectionProbeMode.Custom; p.boxProjection = true; p.center = Local(mid.x, mid.y, mid.z) - Local(c.x, c.y, c.z); p.size = new Vector3(s.x, s.z, s.y); p.blendDistance = .15f; p.importance = name == "Under" ? 1 : 2; p.resolution = 128; p.hdr = true; p.nearClipPlane = .1f; p.farClipPlane = 60f;
            }
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{Dir}/Ship.prefab"); UnityEngine.Object.DestroyImmediate(root);
            Debug.Log($"[Region] 개척함: 물체 {model.nodes.Length}, 조명 {model.nodes.Count(n => n.kind == "light")}, 문 {model.nodes.Count(n => n.kind == "door")}, 고장 난 추진기 {rig.brokenPod}"); return prefab;
        }

        /// <summary>동면 장치마다 누가 자는가. 빈 값은 서리가 짙어 안이 보이지 않는 경고 상태다(CHR-0003: 일부 장치는 경고 상태).</summary>
        private static readonly string[] Asleep = { "Crew_A", "Crew_B", "Crew_C", "Crew_D", "" };

        /// <summary>동면 장치 하나를 상태 조각으로 세우고 자는 크루를 넣는다. 원점과 방향은 옛 장치(cryo)와 같다. 크루는 움직이지 않는다. 프리팹이 없으면 false(옛 장치를 그대로 쓴다).</summary>
        private static bool Sleeper(Transform at, int i)
        {
            const string people = WeaponAssembler.Gear + "/people/"; string who = Asleep[i % Asleep.Length]; bool warn = who.Length == 0; var shell = AssetDatabase.LoadAssetAtPath<GameObject>(people + "cryo_pod_states/machines/cryo_pod_states.prefab"); var crew = warn ? null : AssetDatabase.LoadAssetAtPath<GameObject>($"{people}cryo_crew/machines/{who}.prefab");
            if (shell == null || !warn && crew == null) { Debug.LogWarning("[Region] 동면 장치나 크루 프리팹이 없다. MachineCatalog를 먼저 돌린다"); return false; }
            Transform Add(GameObject prefab, float cut) // 프리팹의 모형은 앞이 +Z가 되게 90도 돌아 있다. 되돌리면 장치와 맞는다. cut보다 작게 보이면 끈다
            {
                Transform t = UnityEngine.Object.Instantiate(prefab.transform.Find("Model").gameObject, at).transform; t.name = prefab.name; t.localPosition = Vector3.zero; t.localRotation = Quaternion.identity; foreach (Collider c in t.GetComponentsInChildren<Collider>(true)) UnityEngine.Object.DestroyImmediate(c);
                Renderer[] all = t.GetComponentsInChildren<Renderer>(true); foreach (Renderer r in all) r.shadowCastingMode = ShadowCastingMode.Off; var g = t.gameObject.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(cut, all) }); g.RecalculateBounds(); return t;
            }
            foreach (Transform t in Add(shell, .05f).GetComponentsInChildren<Transform>(true)) switch (t.name) { case "Glass_Heavy": case "Sign_Warn": case "Strips_Warn": t.gameObject.SetActive(warn); break; case "Glass_Light": case "Sign_OK": t.gameObject.SetActive(!warn); break; case "Sign_Off": case "Bed_Empty": t.gameObject.SetActive(false); break; }
            if (!warn) Add(crew, .1f); return true;
        }

        /// <summary>옆 에어록 바깥문: 접히는 외판(plate)을 자식으로 두고 줄 넷을 단다. 판을 바라봐도 조작된다.</summary>
        private static ShipSideHatch SideHatch(Transform root, Transform plate, Transform gate)
        {
            var side = new GameObject("SideHatch").AddComponent<ShipSideHatch>(); side.transform.SetParent(root, false); side.plate = plate; side.gate = gate; plate.SetParent(side.transform, true);
            Vector3 hinge = plate.localPosition; side.cableTops = new Vector3[4]; side.cableEnds = new Vector3[4]; side.cables = new Transform[4];
            for (int i = 0; i < 4; i++) // 앞의 둘은 바깥 모서리, 뒤의 둘은 경첩 쪽
            {
                float z = i % 2 == 0 ? -.84f : .84f; bool outer = i < 2; side.cableTops[i] = hinge + new Vector3(outer ? .35f : .02f, outer ? 2f : .05f, z); side.cableEnds[i] = new Vector3(0f, outer ? 1.9f : .1f, z);
                var cable = GameObject.CreatePrimitive(PrimitiveType.Cylinder); UnityEngine.Object.DestroyImmediate(cable.GetComponent<Collider>()); cable.name = $"Cable{i}"; cable.transform.SetParent(side.transform, false); cable.GetComponent<MeshRenderer>().sharedMaterial = Mat("Cable"); side.cables[i] = cable.transform;
            }
            side.CaptureHome(); return side;
        }

        /// <summary>실내 모듈 메시 하나의 재질 목록.</summary>
        public static Material[] KitMaterials(string name) => JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")).meshes.First(m => m.name == name).mats.Select(Mat).ToArray();

        /// <summary>실내 모듈 하나를 바깥에 놓을 물건으로 만든다(짐 상자, 탱크). BuildPrefab 뒤에 부른다.</summary>
        public static GameObject KitProp(string name)
        {
            string path = $"{Dir}/Prop_{name}.prefab"; if (props.TryGetValue(name, out var done) && done != null) return done;
            var model = JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")); var go = new GameObject(name); var mesh = Meshes()[name]; go.AddComponent<MeshFilter>().sharedMesh = mesh; go.AddComponent<MeshRenderer>().sharedMaterials = model.meshes.First(m => m.name == name).mats.Select(Mat).ToArray(); go.AddComponent<BoxCollider>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, path); UnityEngine.Object.DestroyImmediate(go); return props[name] = prefab;
        }

        /// <summary>이름 규칙: Light.색.번호[.pulse|.hatch], 크기 = (거리, 세기). 세기는 블렌더 점광(와트 = 세기×11)과 밝기가 같게 바꾼다.</summary>
        private static void Lamp(Transform t, Node n)
        {
            var l = t.gameObject.AddComponent<Light>(); l.type = LightType.Point; l.color = LampColor[n.name.Split('.')[1]].gamma; l.range = n.scale.x * 1.5f; l.intensity = n.scale.z * 11f / (4f * Mathf.PI * Mathf.PI); l.shadows = LightShadows.None;
            if (n.name.EndsWith(".pulse")) { var f = t.gameObject.AddComponent<LightFlicker>(); f.mode = LightFlicker.Mode.Pulse; f.speed = .8f; }
        }

        /// <summary>장면에 놓은 배의 방마다 비침을 찍어 둔다(하늘이 실내 바닥에 비치지 않게).</summary>
        public static void BakeReflections(GameObject ship, string dir)
        {
            Directory.CreateDirectory(dir);
            foreach (var p in ship.GetComponentsInChildren<ReflectionProbe>())
            {
                string path = $"{dir}/{p.name.Replace(' ', '_')}.exr"; bool ok = Lightmapping.BakeReflectionProbe(p, path); AssetDatabase.ImportAsset(path);
                p.customBakedTexture = AssetDatabase.LoadAssetAtPath<Texture>(path); EditorUtility.SetDirty(p); PrefabUtility.RecordPrefabInstancePropertyModifications(p); // 적어 두지 않으면 저장한 장면에서 빠진다
                Debug.Log($"[Region] 비침 {p.name}: {(ok && p.customBakedTexture != null ? "완료" : "실패")}");
            }
        }
    }
}
