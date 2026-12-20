using System;
using RPG.Mechanisms;
using UnityEditor;
using UnityEditor.Events;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 테스트 씬에 "기계 시험 구역"을 만든다. TestSceneBuilder가 호출한다.
    ///
    /// 구성 (플레이어 시작 위치에서 정면 5m):
    /// - 기계 함체: 앞면에 위로 열리는 해치가 있다
    /// - 함체 안의 기어 열: 모터 → 12T ↔ 24T, 24T와 같은 축의 10T ↔ 32T (4단 감속)
    /// - 오른쪽 조작대의 레버 2개: "동력"(기어 모터), "해치"(해치 열고 닫기)와 각각의 표시등
    ///
    /// 부품 모델은 Assets/Models/Mechanisms의 FBX(Blender 스크립트 생성품)를 쓴다.
    /// 없으면 기본 도형으로 대신 만들고 경고를 남긴다.
    /// </summary>
    public static class MechanismBayBuilder
    {
        private const float Module = 0.02f;
        private const string MaterialFolder = "Assets/Materials/Prototype";

        private static Material darkMetal, brass, steel, orangePaint, indicator;

        public static void Build(Vector3 position)
        {
            CreateMaterials();
            var bay = new GameObject("Mechanism Bay").transform;
            bay.position = position;

            BuildHousing(bay);
            MechanicalMotion hatch = BuildHatch(bay);
            GearDrive drive = BuildGearTrain(bay);
            BuildConsole(bay, hatch, drive);
        }

        // ───────── 함체 ─────────
        private static void BuildHousing(Transform bay)
        {
            var housing = new GameObject("Housing").transform;
            housing.SetParent(bay, false);
            Box(housing, "Back Wall", new Vector3(0f, 1.1f, 1.15f), new Vector3(2.4f, 2.2f, 0.1f), darkMetal);
            Box(housing, "Left Wall", new Vector3(-1.15f, 1.1f, 0.6f), new Vector3(0.1f, 2.2f, 1.2f), darkMetal);
            Box(housing, "Right Wall", new Vector3(1.15f, 1.1f, 0.6f), new Vector3(0.1f, 2.2f, 1.2f), darkMetal);
            Box(housing, "Roof", new Vector3(0f, 2.15f, 0.6f), new Vector3(2.4f, 0.1f, 1.2f), darkMetal);
            Box(housing, "Plinth", new Vector3(0f, 0.2f, 0.6f), new Vector3(2.4f, 0.4f, 1.2f), darkMetal);
            // 앞면 틀: 가운데 1.6 x 1.4 개구부 (y 0.4~1.8)
            Box(housing, "Left Jamb", new Vector3(-1.0f, 1.1f, 0.05f), new Vector3(0.4f, 2.2f, 0.1f), steel);
            Box(housing, "Right Jamb", new Vector3(1.0f, 1.1f, 0.05f), new Vector3(0.4f, 2.2f, 0.1f), steel);
            Box(housing, "Header", new Vector3(0f, 2.0f, 0.05f), new Vector3(1.6f, 0.4f, 0.1f), steel);
        }

        // ───────── 해치 ─────────
        private static MechanicalMotion BuildHatch(Transform bay)
        {
            // 경첩선: 개구부 위 가장자리, 틀 바로 앞
            var hinge = new GameObject("Hatch Hinge").transform;
            hinge.SetParent(bay, false);
            hinge.localPosition = new Vector3(0f, 1.8f, -0.04f);

            GameObject door = LoadModel("hatch_door", () => FallbackDoor());
            door.name = "Hatch Door";
            door.transform.SetParent(hinge, false);
            // 모델을 "얇은 축 → 경첩 Z, 문 몸통 → 경첩 -Y(아래로 매달림)"으로 맞춘다.
            Bounds b = LocalBounds(door);
            Vector3 thin = ThinAxis(b);
            Vector3 hang = Vector3.ProjectOnPlane(b.center, thin).normalized;
            door.transform.localRotation = Quaternion.Inverse(Quaternion.LookRotation(thin, -hang));
            SetMaterial(door, orangePaint);
            AddMeshColliders(door);

            // 문이 열리며 플레이어 쪽(-Z)으로, 위로 젖혀진다.
            var motion = hinge.gameObject.AddComponent<MechanicalMotion>();
            SetField(motion, "openRotation", new Vector3(100f, 0f, 0f));
            SetField(motion, "duration", 1.4f);
            SetField(motion, "startDelay", 0.1f);
            var body = hinge.gameObject.AddComponent<Rigidbody>();
            body.isKinematic = true;
            return motion;
        }

        // ───────── 기어 열 ─────────
        private static GearDrive BuildGearTrain(Transform bay)
        {
            // 기어 상자: 로컬 Z가 기어 축. 기어는 모두 이 아래에서 회전 identity로 시작한다(Gear.autoPhase 조건).
            var box = new GameObject("Gearbox").transform;
            box.SetParent(bay, false);
            box.localPosition = new Vector3(0f, 1.1f, 0.95f);

            const float back = 0.07f;   // 뒤층 (벽 쪽)
            const float front = -0.01f; // 앞층 (해치 쪽)

            var drive = box.gameObject.AddComponent<GearDrive>();
            SetField(drive, "rpm", 20f);
            SetField(drive, "spinUpTime", 1.2f);

            Vector3 a = new Vector3(-0.45f, -0.1f, back);
            Vector3 b = a + new Vector3(R(12) + R(24), 0f, 0f);
            Vector3 d = new Vector3(b.x, b.y, front);
            float beta = 60f * Mathf.Deg2Rad;
            Vector3 c = d + new Vector3(Mathf.Cos(beta), Mathf.Sin(beta), 0f) * (R(10) + R(32));

            Gear gearA = CreateGear(box, 12, a, null, false, drive);
            Gear gearB = CreateGear(box, 24, b, gearA, false, null);
            Gear gearD = CreateGear(box, 10, d, gearB, true, null);
            CreateGear(box, 32, c, gearD, false, null);

            // 축과 모터
            Axle(box, a, back + 0.12f);
            Axle(box, b, back + 0.12f, frontZ: front - 0.04f);
            Axle(box, c, back + 0.12f, frontZ: front - 0.04f);
            Box(box, "Motor", new Vector3(a.x, a.y, back + 0.1f), new Vector3(0.18f, 0.18f, 0.06f), steel);
            return drive;
        }

        private static Gear CreateGear(Transform parent, int teeth, Vector3 localPos, Gear driver, bool sameShaft, GearDrive drive)
        {
            var pivot = new GameObject($"Gear {teeth}T").transform;
            pivot.SetParent(parent, false);
            pivot.localPosition = localPos;

            GameObject model = LoadModel($"gear_t{teeth}", () => FallbackGear(teeth));
            model.transform.SetParent(pivot, false);
            // 모델을 "얇은 축 → 피벗 Z, 모델 +X(0번 이) → 피벗 +X"로 맞춘다.
            Vector3 thin = ThinAxis(LocalBounds(model));
            Vector3 reference = Mathf.Abs(thin.x) > 0.9f ? Vector3.forward : Vector3.right;
            model.transform.localRotation = Quaternion.Inverse(Quaternion.LookRotation(thin, Vector3.Cross(thin, reference)));
            SetMaterial(model, brass);

            var gear = pivot.gameObject.AddComponent<Gear>();
            SetField(gear, "teeth", teeth);
            SetField(gear, "module", Module);
            SetField(gear, "driver", driver);
            SetField(gear, "sameShaftAsDriver", sameShaft);
            SetField(gear, "drive", drive);
            return gear;
        }

        // ───────── 조작대 ─────────
        private static void BuildConsole(Transform bay, MechanicalMotion hatch, GearDrive drive)
        {
            var console = new GameObject("Console").transform;
            console.SetParent(bay, false);
            console.localPosition = new Vector3(1.75f, 0f, -0.6f);
            Box(console, "Desk", new Vector3(0f, 0.5f, 0f), new Vector3(0.7f, 1.0f, 0.5f), darkMetal);
            Box(console, "Back Panel", new Vector3(0f, 1.2f, 0.22f), new Vector3(0.7f, 0.4f, 0.06f), steel);

            Lever power = CreateLever(console, "동력 레버", new Vector3(-0.17f, 1.0f, -0.02f));
            Lever hatchLever = CreateLever(console, "해치 레버", new Vector3(0.17f, 1.0f, -0.02f));
            SetField(power, "onVerb", "켜기");
            SetField(power, "offVerb", "끄기");
            SetField(hatchLever, "onVerb", "열기");
            SetField(hatchLever, "offVerb", "닫기");

            IndicatorLight powerLamp = CreateLamp(console, "동력 표시등", new Vector3(-0.17f, 1.3f, 0.18f));
            IndicatorLight hatchLamp = CreateLamp(console, "해치 표시등", new Vector3(0.17f, 1.3f, 0.18f));

            UnityEventTools.AddPersistentListener(power.OnToggled, drive.SetPowered);
            UnityEventTools.AddPersistentListener(power.OnToggled, powerLamp.SetOn);
            UnityEventTools.AddPersistentListener(hatchLever.OnToggled, hatch.SetOpen);
            UnityEventTools.AddPersistentListener(hatchLever.OnToggled, hatchLamp.SetOn);
        }

        private static Lever CreateLever(Transform parent, string label, Vector3 pivotPos)
        {
            // 받침판 바닥(모델 기준 -0.18)이 조작대 윗면에 닿도록 회전축을 띄운다.
            var root = new GameObject(label).transform;
            root.SetParent(parent, false);
            root.localPosition = pivotPos + new Vector3(0f, 0.18f, 0f);

            GameObject baseModel = LoadModel("lever_base", FallbackLeverBase);
            baseModel.name = "Base";
            baseModel.transform.SetParent(root, false);
            SetMaterial(baseModel, steel);
            AddMeshColliders(baseModel);

            var handlePivot = new GameObject("Handle Pivot").transform;
            handlePivot.SetParent(root, false);
            GameObject handle = LoadModel("lever_handle", FallbackLeverHandle);
            handle.name = "Handle";
            handle.transform.SetParent(handlePivot, false);
            // 손잡이 몸통이 피벗 +Y로 서도록 맞춘다.
            Vector3 up = LocalBounds(handle).center.normalized;
            handle.transform.localRotation = Quaternion.FromToRotation(up, Vector3.up);
            SetMaterial(handle, darkMetal);

            // 조준 영역: 손잡이가 움직여도 조준이 풀리지 않도록, 손잡이가 쓸고 지나가는 범위를 덮는 고정 상자.
            // 손잡이 자체에는 콜라이더를 두지 않는다.
            var sweep = root.gameObject.AddComponent<BoxCollider>();
            sweep.center = new Vector3(0f, 0.3f, 0f);
            sweep.size = new Vector3(0.16f, 0.62f, 0.72f);

            var lever = root.gameObject.AddComponent<Lever>();
            SetField(lever, "handle", handlePivot);
            SetField(lever, "label", label);
            return lever;
        }

        private static IndicatorLight CreateLamp(Transform parent, string name, Vector3 localPos)
        {
            GameObject lamp = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            lamp.name = name;
            lamp.transform.SetParent(parent, false);
            lamp.transform.localPosition = localPos;
            lamp.transform.localScale = Vector3.one * 0.07f;
            UnityEngine.Object.DestroyImmediate(lamp.GetComponent<Collider>());
            lamp.GetComponent<Renderer>().sharedMaterial = indicator;

            var glowObject = new GameObject("Glow");
            glowObject.transform.SetParent(lamp.transform, false);
            glowObject.transform.localPosition = new Vector3(0f, 0f, -1.5f);
            Light glow = glowObject.AddComponent<Light>();
            glow.type = LightType.Point;
            glow.range = 0.35f;
            glow.intensity = 0.12f;
            glow.shadows = LightShadows.None;
            return lamp.AddComponent<IndicatorLight>();
        }

        // ───────── 모델 ─────────
        private static GameObject LoadModel(string name, Func<GameObject> fallback)
        {
            string path = $"{MechanismModelPostprocessor.Folder}/{name}.fbx";
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (asset != null) return (GameObject)PrefabUtility.InstantiatePrefab(asset);
            Debug.LogWarning($"[MechanismBayBuilder] {path}가 없어 기본 도형으로 대신합니다. tools/blender/make_mechanisms.py를 실행하세요.");
            GameObject stand = fallback();
            stand.name = name + " (대체)";
            return stand;
        }

        private static GameObject FallbackGear(int teeth)
        {
            // Unity 원기둥: 축 Y, 높이 2 → 두께 0.06, 지름 = 이끝원
            float d = Module * teeth + 2f * Module;
            var root = new GameObject();
            GameObject disc = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            disc.transform.SetParent(root.transform, false);
            disc.transform.localScale = new Vector3(d, 0.03f, d);
            UnityEngine.Object.DestroyImmediate(disc.GetComponent<Collider>());
            // 회전이 보이도록 0번 이 위치(+X)에 표식
            GameObject mark = GameObject.CreatePrimitive(PrimitiveType.Cube);
            mark.transform.SetParent(root.transform, false);
            mark.transform.localPosition = new Vector3(d * 0.5f, 0f, 0f);
            mark.transform.localScale = new Vector3(Module * 2f, 0.06f, Module * 1.5f);
            UnityEngine.Object.DestroyImmediate(mark.GetComponent<Collider>());
            return root;
        }

        private static GameObject FallbackDoor()
        {
            var root = new GameObject();
            GameObject panel = GameObject.CreatePrimitive(PrimitiveType.Cube);
            panel.transform.SetParent(root.transform, false);
            panel.transform.localPosition = new Vector3(0f, 0f, -0.7f);
            panel.transform.localScale = new Vector3(1.6f, 0.06f, 1.4f);
            UnityEngine.Object.DestroyImmediate(panel.GetComponent<Collider>());
            return root;
        }

        private static GameObject FallbackLeverBase()
        {
            var root = new GameObject();
            GameObject plate = GameObject.CreatePrimitive(PrimitiveType.Cube);
            plate.transform.SetParent(root.transform, false);
            plate.transform.localPosition = new Vector3(0f, -0.12f, 0f);
            plate.transform.localScale = new Vector3(0.26f, 0.12f, 0.34f);
            UnityEngine.Object.DestroyImmediate(plate.GetComponent<Collider>());
            return root;
        }

        private static GameObject FallbackLeverHandle()
        {
            var root = new GameObject();
            GameObject rod = GameObject.CreatePrimitive(PrimitiveType.Cube);
            rod.transform.SetParent(root.transform, false);
            rod.transform.localPosition = new Vector3(0f, 0.28f, 0f);
            rod.transform.localScale = new Vector3(0.04f, 0.56f, 0.04f);
            UnityEngine.Object.DestroyImmediate(rod.GetComponent<Collider>());
            return root;
        }

        // ───────── 도우미 ─────────
        private static float R(int teeth) => Module * teeth * 0.5f;

        /// <summary>오브젝트 루트 기준 좌표계에서 모든 메시의 경계 상자.</summary>
        private static Bounds LocalBounds(GameObject root)
        {
            Transform t = root.transform;
            Quaternion savedRot = t.localRotation;
            t.localRotation = Quaternion.identity;
            bool any = false;
            var bounds = new Bounds();
            foreach (MeshFilter mf in root.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.sharedMesh == null) continue;
                Bounds mb = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 corner = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    Vector3 p = t.InverseTransformPoint(mf.transform.TransformPoint(corner));
                    if (!any) { bounds = new Bounds(p, Vector3.zero); any = true; }
                    else bounds.Encapsulate(p);
                }
            }
            t.localRotation = savedRot;
            return bounds;
        }

        /// <summary>경계 상자에서 가장 얇은 축(양의 방향 단위 벡터).</summary>
        private static Vector3 ThinAxis(Bounds b)
        {
            Vector3 s = b.size;
            if (s.x <= s.y && s.x <= s.z) return Vector3.right;
            if (s.y <= s.z) return Vector3.up;
            return Vector3.forward;
        }

        private static GameObject Box(Transform parent, string name, Vector3 localPos, Vector3 size, Material mat)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = name;
            box.transform.SetParent(parent, false);
            box.transform.localPosition = localPos;
            box.transform.localScale = size;
            box.GetComponent<Renderer>().sharedMaterial = mat;
            return box;
        }

        private static void Axle(Transform parent, Vector3 gearPos, float backZ, float frontZ = float.NaN)
        {
            float start = float.IsNaN(frontZ) ? gearPos.z - 0.04f : frontZ;
            float length = backZ - start;
            GameObject axle = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            axle.name = "Axle";
            axle.transform.SetParent(parent, false);
            axle.transform.localPosition = new Vector3(gearPos.x, gearPos.y, start + length * 0.5f);
            axle.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            axle.transform.localScale = new Vector3(0.04f, length * 0.5f, 0.04f);
            UnityEngine.Object.DestroyImmediate(axle.GetComponent<Collider>());
            axle.GetComponent<Renderer>().sharedMaterial = steel;
        }

        /// <summary>메시가 있는 오브젝트마다 메시에 맞춘 BoxCollider를 붙인다(FBX는 메시가 자식에 있을 수 있다).</summary>
        private static void AddMeshColliders(GameObject root)
        {
            foreach (MeshFilter mf in root.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.GetComponent<Collider>() == null) mf.gameObject.AddComponent<BoxCollider>();
            }
        }

        private static void SetMaterial(GameObject root, Material mat)
        {
            foreach (Renderer r in root.GetComponentsInChildren<Renderer>()) r.sharedMaterial = mat;
        }

        private static void CreateMaterials()
        {
            darkMetal = GetOrCreateMaterial("M_DarkMetal", new Color(0.16f, 0.17f, 0.19f), 0.8f, 0.45f);
            steel = GetOrCreateMaterial("M_Steel", new Color(0.55f, 0.57f, 0.6f), 0.9f, 0.6f);
            brass = GetOrCreateMaterial("M_Brass", new Color(0.78f, 0.6f, 0.28f), 1f, 0.7f);
            orangePaint = GetOrCreateMaterial("M_OrangePaint", new Color(0.85f, 0.38f, 0.08f), 0.2f, 0.5f);
            indicator = GetOrCreateMaterial("M_Indicator", new Color(0.3f, 0.3f, 0.3f), 0f, 0.8f);
        }

        private static Material GetOrCreateMaterial(string name, Color color, float metallic, float smoothness)
        {
            string path = $"{MaterialFolder}/{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat != null) return mat;

            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null)
            {
                Debug.LogError("[MechanismBayBuilder] URP Lit 셰이더를 찾지 못했습니다.");
                shader = Shader.Find("Standard");
            }
            System.IO.Directory.CreateDirectory(MaterialFolder);
            mat = new Material(shader) { name = name };
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Metallic", metallic);
            mat.SetFloat("_Smoothness", smoothness);
            AssetDatabase.CreateAsset(mat, path);
            return mat;
        }

        /// <summary>private [SerializeField] 필드를 에디터에서 설정한다.</summary>
        private static void SetField(UnityEngine.Object target, string field, object value)
        {
            var so = new SerializedObject(target);
            SerializedProperty p = so.FindProperty(field);
            if (p == null)
            {
                Debug.LogError($"[MechanismBayBuilder] {target.GetType().Name}.{field} 필드를 찾지 못했습니다.");
                return;
            }
            switch (value)
            {
                case int i: p.intValue = i; break;
                case float f: p.floatValue = f; break;
                case bool b: p.boolValue = b; break;
                case string s: p.stringValue = s; break;
                case Vector3 v: p.vector3Value = v; break;
                case null: p.objectReferenceValue = null; break;
                case UnityEngine.Object o: p.objectReferenceValue = o; break;
                default: throw new ArgumentException($"지원하지 않는 형식: {value.GetType()}");
            }
            so.ApplyModifiedPropertiesWithoutUndo();
        }
    }
}
