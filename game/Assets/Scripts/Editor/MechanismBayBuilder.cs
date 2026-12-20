using System;
using System.Collections.Generic;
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
    /// - 기계 함체(machine_housing): 앞면에 위로 젖혀지는 장갑 해치와 양옆 유압 피스톤
    /// - 함체 안의 기어 열: 모터 → 12T ↔ 24T, 24T와 같은 축의 10T ↔ 32T (2단 감속)
    /// - 오른쪽 조작대(control_console)의 레버 2개: "동력"(기어 모터), "해치"(열고 닫기)와 각각의 표시등
    ///
    /// 부품 모델은 Assets/Models/Mechanisms의 FBX(tools/blender/make_mechanisms.py 생성품)를 쓴다.
    /// 부품마다 구운 텍스처(Textures/부품_BaseColor 등)가 있으면 그것으로 URP 머티리얼 M_부품을 만들어 끼운다.
    /// 텍스처가 없으면 재질 슬롯 이름(Hull, BareMetal 등)에 맞춰 단색 머티리얼 M_이름을 끼운다.
    /// 모델이 없으면 기본 도형으로 대신 만들고 경고를 남긴다. 충돌은 모델과 상관없이 보이지 않는 상자로 처리한다.
    /// 아트 방향(brain ART-0003): 어둡고 낡은 공업 시설에 네온 색을 더한다. 조명도 여기서 둔다.
    /// </summary>
    public static class MechanismBayBuilder
    {
        private const float Module = 0.02f;
        private const string MaterialFolder = "Assets/Materials/Prototype";
        private static string TextureFolder => MechanismModelPostprocessor.TextureFolder;

        /// <summary>Blender 스크립트의 EMISSION_SCALE과 같아야 한다. 발광 텍스처는 실제 세기를 이 값으로 나눠 저장돼 있다.</summary>
        private const float EmissionScale = 8f;

        // 이름: 기본색, 금속성, 부드러움, 발광색(없으면 검정), 발광 세기. Blender 스크립트의 MATERIALS와 이름을 맞춘다.
        private static readonly (string name, Color color, float metallic, float smoothness, Color emission, float intensity)[] MaterialSpecs =
        {
            ("Hull", new Color(0.115f, 0.125f, 0.135f), 0.15f, 0.5f, Color.black, 0f),
            ("HullLight", new Color(0.25f, 0.255f, 0.25f), 0.1f, 0.45f, Color.black, 0f),
            ("BareMetal", new Color(0.5f, 0.5f, 0.52f), 1f, 0.66f, Color.black, 0f),
            ("DarkMetal", new Color(0.07f, 0.072f, 0.078f), 0.85f, 0.55f, Color.black, 0f),
            ("Brass", new Color(0.62f, 0.44f, 0.19f), 1f, 0.64f, Color.black, 0f),
            ("AccentOrange", new Color(0.5f, 0.15f, 0.025f), 0.05f, 0.5f, Color.black, 0f),
            ("HazardYellow", new Color(0.75f, 0.52f, 0.03f), 0.05f, 0.45f, Color.black, 0f),
            ("HazardBlack", new Color(0.022f, 0.022f, 0.024f), 0.05f, 0.4f, Color.black, 0f),
            ("Rubber", new Color(0.018f, 0.018f, 0.02f), 0f, 0.2f, Color.black, 0f),
            ("Decal", new Color(0.5f, 0.48f, 0.43f), 0f, 0.4f, Color.black, 0f),
            ("DecalRed", new Color(0.45f, 0.04f, 0.03f), 0f, 0.4f, Color.black, 0f),
            ("Concrete", new Color(0.3f, 0.295f, 0.285f), 0f, 0.15f, Color.black, 0f),
            ("EmissiveCyan", new Color(0.02f, 0.05f, 0.06f), 0f, 0.7f, new Color(0.2f, 0.85f, 1f), 6f),
            ("EmissiveMagenta", new Color(0.06f, 0.01f, 0.04f), 0f, 0.7f, new Color(1f, 0.08f, 0.55f), 7f),
            ("EmissiveAmber", new Color(0.08f, 0.04f, 0.01f), 0f, 0.7f, new Color(1f, 0.45f, 0.05f), 5f),
            ("Screen", new Color(0.01f, 0.015f, 0.02f), 0f, 0.85f, new Color(0.1f, 0.6f, 0.75f), 2.2f),
            ("Indicator", new Color(0.3f, 0.3f, 0.3f), 0f, 0.8f, Color.black, 0f),
            ("Ground", new Color(0.16f, 0.16f, 0.165f), 0f, 0.2f, Color.black, 0f),
        };

        // 예전 단계에서 쓰다가 이름이 바뀐 머티리얼
        private static readonly string[] ObsoleteMaterials = { "M_Steel", "M_OrangePaint" };

        private static readonly Dictionary<string, Material> Materials = new Dictionary<string, Material>();

        private static Material M(string name) => Materials[name];

        public static void Build(Vector3 position)
        {
            CreateMaterials();
            var bay = new GameObject("Mechanism Bay").transform;
            bay.position = position;

            BuildFloor(bay);
            BuildHousing(bay);
            (MechanicalMotion hatch, Transform hinge) = BuildHatch(bay);
            BuildStruts(bay, hinge);
            GearDrive drive = BuildGearTrain(bay);
            BuildConsole(bay, hatch, drive);
            BuildLights(bay);
            BuildReflectionProbe(bay);
        }

        /// <summary>테스트 씬의 바닥 같은 곳에서 쓰도록 머티리얼을 내준다.</summary>
        public static Material GetMaterial(string name)
        {
            if (Materials.Count == 0) CreateMaterials();
            return Materials.TryGetValue(name, out Material m) ? m : null;
        }

        // ───────── 함체 ─────────
        private static void BuildHousing(Transform bay)
        {
            var housing = new GameObject("Housing").transform;
            housing.SetParent(bay, false);

            GameObject model = TryLoadModel("machine_housing");
            bool visibleBoxes = model == null;
            if (model != null)
            {
                model.transform.SetParent(housing, false);
                FaceBackwardsIntoPositiveZ(model);
                Dress(model, "machine_housing", M("Hull"));
            }

            // 충돌 상자. 모델이 없으면 이 상자들이 보이는 대체 도형이 된다.
            var colliders = new GameObject("Colliders").transform;
            colliders.SetParent(housing, false);
            Solid(colliders, "Back Wall", new Vector3(0f, 1.1f, 1.15f), new Vector3(2.4f, 2.2f, 0.1f), visibleBoxes, "Hull");
            Solid(colliders, "Left Wall", new Vector3(-1.15f, 1.1f, 0.6f), new Vector3(0.1f, 2.2f, 1.2f), visibleBoxes, "Hull");
            Solid(colliders, "Right Wall", new Vector3(1.15f, 1.1f, 0.6f), new Vector3(0.1f, 2.2f, 1.2f), visibleBoxes, "Hull");
            Solid(colliders, "Roof", new Vector3(0f, 2.12f, 0.6f), new Vector3(2.4f, 0.16f, 1.2f), visibleBoxes, "Hull");
            Solid(colliders, "Plinth", new Vector3(0f, 0.2f, 0.6f), new Vector3(2.5f, 0.4f, 1.3f), visibleBoxes, "DarkMetal");
            // 앞면 틀: 가운데 1.6 x 1.4 개구부 (높이 0.4~1.8)
            Solid(colliders, "Left Jamb", new Vector3(-1.0f, 1.1f, 0.05f), new Vector3(0.4f, 2.2f, 0.1f), visibleBoxes, "HullLight");
            Solid(colliders, "Right Jamb", new Vector3(1.0f, 1.1f, 0.05f), new Vector3(0.4f, 2.2f, 0.1f), visibleBoxes, "HullLight");
            Solid(colliders, "Header", new Vector3(0f, 2.0f, 0.05f), new Vector3(1.6f, 0.4f, 0.1f), visibleBoxes, "HullLight");
        }

        // ───────── 해치 ─────────
        private static (MechanicalMotion, Transform) BuildHatch(Transform bay)
        {
            // 경첩선: 개구부 위 가장자리, 틀 바로 앞
            var hinge = new GameObject("Hatch Hinge").transform;
            hinge.SetParent(bay, false);
            hinge.localPosition = new Vector3(0f, 1.8f, -0.04f);

            GameObject door = LoadModel("hatch_door", FallbackDoor);
            door.name = "Hatch Door";
            door.transform.SetParent(hinge, false);
            // 모델을 "얇은 축 → 경첩 Z, 문 몸통 → 경첩 -Y(아래로 매달림)"으로 맞춘다.
            Bounds b = LocalBounds(door);
            Vector3 thin = ThinAxis(b);
            Vector3 hang = Vector3.ProjectOnPlane(b.center, thin).normalized;
            door.transform.localRotation = Quaternion.Inverse(Quaternion.LookRotation(thin, -hang));
            Dress(door, "hatch_door", M("AccentOrange"));
            AddMeshColliders(door);

            // 문이 열리며 플레이어 쪽(-Z)으로, 위로 젖혀진다.
            var motion = hinge.gameObject.AddComponent<MechanicalMotion>();
            SetField(motion, "openRotation", new Vector3(100f, 0f, 0f));
            SetField(motion, "duration", 1.4f);
            SetField(motion, "startDelay", 0.1f);
            var body = hinge.gameObject.AddComponent<Rigidbody>();
            body.isKinematic = true;
            return (motion, hinge);
        }

        /// <summary>해치 양옆 유압 피스톤. 몸통은 함체(경첩 1.0m 아래), 막대는 문(경첩 0.25m 아래)에 붙는다.</summary>
        private static void BuildStruts(Transform bay, Transform hinge)
        {
            foreach (float sx in new[] { -1f, 1f })
            {
                var strut = new GameObject(sx < 0 ? "Strut L" : "Strut R").transform;
                strut.SetParent(bay, false);

                var bodyPivot = new GameObject("Body Pivot").transform;
                bodyPivot.SetParent(strut, false);
                bodyPivot.localPosition = new Vector3(sx * 0.88f, 0.8f, -0.04f);
                AttachAlongForward(bodyPivot, LoadModel("strut_body", () => FallbackStrut(0.028f, 0.6f)), "strut_body", M("DarkMetal"));

                var rodPivot = new GameObject("Strut Rod Pivot " + (sx < 0 ? "L" : "R")).transform;
                rodPivot.SetParent(hinge, false);
                rodPivot.localPosition = new Vector3(sx * 0.86f, -0.25f, 0f);
                AttachAlongForward(rodPivot, LoadModel("strut_rod", () => FallbackStrut(0.012f, 0.6f)), "strut_rod", M("BareMetal"));

                var piston = strut.gameObject.AddComponent<PistonStrut>();
                SetField(piston, "body", bodyPivot);
                SetField(piston, "rod", rodPivot);
                SetField(piston, "upAxis", Vector3.right);
            }
        }

        /// <summary>모델을 피벗 아래에 두고, 모델 몸통(경계 상자 중심 방향)이 피벗 +Z를 향하게 한다.</summary>
        private static void AttachAlongForward(Transform pivot, GameObject model, string modelName, Material fallback)
        {
            model.transform.SetParent(pivot, false);
            Vector3 dir = LocalBounds(model).center;
            if (dir.sqrMagnitude > 1e-8f) model.transform.localRotation = Quaternion.FromToRotation(dir.normalized, Vector3.forward);
            Dress(model, modelName, fallback);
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
            Axle(box, b, back + 0.12f, frontZ: front - 0.05f);
            Axle(box, c, back + 0.12f, frontZ: front - 0.05f);
            GameObject motor = PrimitiveBox(box, "Motor", new Vector3(a.x, a.y, back + 0.1f), new Vector3(0.18f, 0.18f, 0.06f), M("DarkMetal"));
            UnityEngine.Object.DestroyImmediate(motor.GetComponent<Collider>());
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
            // Unity로 가져오면 모델 X가 뒤집히지만, 짝수 잇수는 이 배치가 대칭이라 위상이 그대로 맞는다.
            Vector3 thin = ThinAxis(LocalBounds(model));
            Vector3 reference = Mathf.Abs(thin.x) > 0.9f ? Vector3.forward : Vector3.right;
            model.transform.localRotation = Quaternion.Inverse(Quaternion.LookRotation(thin, Vector3.Cross(thin, reference)));
            Dress(model, $"gear_t{teeth}", M("Brass"));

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

            GameObject model = TryLoadModel("control_console");
            bool visibleBoxes = model == null;
            if (model != null)
            {
                // 모델 원점은 앞면 바닥 중앙. 조작대 중심(깊이 0.5의 가운데)에 맞춘다.
                var holder = new GameObject("Model").transform;
                holder.SetParent(console, false);
                holder.localPosition = new Vector3(0f, 0f, -0.25f);
                model.transform.SetParent(holder, false);
                FaceBackwardsIntoPositiveZ(model);
                Dress(model, "control_console", M("Hull"));
            }
            Solid(console, "Desk", new Vector3(0f, 0.5f, 0f), new Vector3(0.7f, 1.0f, 0.5f), visibleBoxes, "Hull");
            Solid(console, "Back Panel", new Vector3(0f, 1.25f, 0.2f), new Vector3(0.7f, 0.5f, 0.08f), visibleBoxes, "Hull");

            Lever power = CreateLever(console, "동력 레버", new Vector3(-0.17f, 1.0f, -0.05f));
            Lever hatchLever = CreateLever(console, "해치 레버", new Vector3(0.17f, 1.0f, -0.05f));
            SetField(power, "onVerb", "켜기");
            SetField(power, "offVerb", "끄기");
            SetField(hatchLever, "onVerb", "열기");
            SetField(hatchLever, "offVerb", "닫기");

            // 표시등: 조작대 모델의 소켓 위치(x ±0.25, 높이 1.15)
            IndicatorLight powerLamp = CreateLamp(console, "동력 표시등", new Vector3(-0.25f, 1.15f, 0.14f));
            IndicatorLight hatchLamp = CreateLamp(console, "해치 표시등", new Vector3(0.25f, 1.15f, 0.14f));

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
            Dress(baseModel, "lever_base", M("BareMetal"));
            AddMeshColliders(baseModel);

            var handlePivot = new GameObject("Handle Pivot").transform;
            handlePivot.SetParent(root, false);
            GameObject handle = LoadModel("lever_handle", FallbackLeverHandle);
            handle.name = "Handle";
            handle.transform.SetParent(handlePivot, false);
            // 손잡이 몸통이 피벗 +Y로 서도록 맞춘다.
            Vector3 up = LocalBounds(handle).center.normalized;
            handle.transform.localRotation = Quaternion.FromToRotation(up, Vector3.up);
            Dress(handle, "lever_handle", M("DarkMetal"));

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
            lamp.GetComponent<Renderer>().sharedMaterial = M("Indicator");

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

        private static void BuildReflectionProbe(Transform bay)
        {
            // 금속 재질이 주변(함체, 바닥, 하늘)을 비추도록 실시간 반사 프로브를 둔다. 시작할 때 한 번 찍는다.
            var go = new GameObject("Reflection Probe");
            go.transform.SetParent(bay, false);
            go.transform.localPosition = new Vector3(0.6f, 1.2f, -1.0f);
            var probe = go.AddComponent<ReflectionProbe>();
            probe.mode = UnityEngine.Rendering.ReflectionProbeMode.Realtime;
            probe.refreshMode = UnityEngine.Rendering.ReflectionProbeRefreshMode.OnAwake;
            probe.timeSlicingMode = UnityEngine.Rendering.ReflectionProbeTimeSlicingMode.NoTimeSlicing;
            probe.size = new Vector3(8f, 5f, 8f);
            probe.boxProjection = false;
            probe.resolution = 256;
        }

        // ───────── 바닥과 조명 ─────────
        private static void BuildFloor(Transform bay)
        {
            GameObject model = TryLoadModel("bay_floor");
            if (model == null) return; // 바닥판이 없으면 땅만 쓴다
            model.name = "Bay Floor";
            model.transform.SetParent(bay, false);
            // 바닥판 중심은 구역 원점에서 플레이어 쪽(-Z)으로 치우쳐 있다. 축 변환이 다르면 바로잡는다.
            if (LocalBounds(model).center.z > 0f) model.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
            Dress(model, "bay_floor", M("Concrete"));

            // 충돌: 콘크리트 판(두께 0.06, 윗면 0.03)만. 바닥 케이블은 통과한다.
            Bounds world = new Bounds();
            bool any = false;
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>())
            {
                if (!any) { world = r.bounds; any = true; }
                else world.Encapsulate(r.bounds);
            }
            var slab = new GameObject("Floor Collider");
            slab.transform.SetParent(bay, false);
            slab.transform.position = new Vector3(world.center.x, bay.position.y, world.center.z);
            var box = slab.AddComponent<BoxCollider>();
            box.size = new Vector3(world.size.x, 0.06f, world.size.z);
        }

        private static void BuildLights(Transform bay)
        {
            var root = new GameObject("Bay Lights").transform;
            root.SetParent(bay, false);
            // 위에서 비추는 차가운 작업등(그림자), 개구부 안 시안, 네온 기둥 마젠타, 지붕 경광등 주황
            AddLight(root, "작업등", LightType.Spot, new Vector3(0.3f, 3.4f, -1.7f), new Color(0.86f, 0.93f, 1f), 4f, 9f, LightShadows.Soft,
                70f, new Vector3(0f, 0.9f, 0.4f));
            AddLight(root, "개구부 조명", LightType.Point, new Vector3(0f, 1.72f, 0.45f), new Color(0.3f, 0.85f, 1f), 0.4f, 1.6f, LightShadows.None);
            AddLight(root, "네온 반사광", LightType.Point, new Vector3(1.35f, 1.3f, -0.3f), new Color(1f, 0.1f, 0.55f), 1.4f, 3f, LightShadows.None);
            AddLight(root, "경광등 반사광", LightType.Point, new Vector3(0.35f, 2.55f, 0.25f), new Color(1f, 0.32f, 0.02f), 1.6f, 3f, LightShadows.None);
        }

        private static void AddLight(Transform parent, string name, LightType type, Vector3 localPos, Color color, float intensity, float range,
            LightShadows shadows, float spotAngle = 30f, Vector3? lookAt = null)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            if (lookAt.HasValue) go.transform.rotation = Quaternion.LookRotation(parent.TransformPoint(lookAt.Value) - go.transform.position);
            Light light = go.AddComponent<Light>();
            light.type = type;
            light.color = color;
            light.intensity = intensity;
            light.range = range;
            light.shadows = shadows;
            if (type == LightType.Spot)
            {
                light.spotAngle = spotAngle;
                light.innerSpotAngle = spotAngle * 0.6f;
            }
        }

        // ───────── 모델 ─────────
        private static GameObject TryLoadModel(string name)
        {
            string path = $"{MechanismModelPostprocessor.Folder}/{name}.fbx";
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (asset != null) return (GameObject)PrefabUtility.InstantiatePrefab(asset);
            Debug.LogWarning($"[MechanismBayBuilder] {path}가 없어 기본 도형으로 대신합니다. tools/blender/make_mechanisms.py를 실행하세요.");
            return null;
        }

        private static GameObject LoadModel(string name, Func<GameObject> fallback)
        {
            GameObject model = TryLoadModel(name);
            if (model != null) return model;
            GameObject stand = fallback();
            stand.name = name + " (대체)";
            return stand;
        }

        /// <summary>
        /// "앞면 바닥 중앙이 원점, 몸통이 뒤로 뻗는" 모델(함체, 조작대)이 +Z(플레이어 반대쪽)로 뻗게 한다.
        /// 축 변환 결과가 예상과 다르더라도 경계 상자 중심을 보고 바로잡는다.
        /// </summary>
        private static void FaceBackwardsIntoPositiveZ(GameObject model)
        {
            if (LocalBounds(model).center.z < 0f) model.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
        }

        /// <summary>구운 텍스처 머티리얼이 있으면 모든 슬롯에 끼우고, 없으면 슬롯 이름 기반 단색 머티리얼을 쓴다.</summary>
        private static void Dress(GameObject model, string modelName, Material fallback)
        {
            Material baked = ModelMaterial(modelName);
            if (baked == null)
            {
                ApplyNamedMaterials(model, fallback);
                return;
            }
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>())
            {
                Material[] mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++) mats[i] = baked;
                r.sharedMaterials = mats;
            }
        }

        private static readonly Dictionary<string, Material> ModelMaterials = new Dictionary<string, Material>();

        /// <summary>부품의 구운 텍스처로 URP Lit 머티리얼 M_부품을 만들거나 갱신한다. BaseColor 텍스처가 없으면 null.</summary>
        private static Material ModelMaterial(string modelName)
        {
            if (ModelMaterials.TryGetValue(modelName, out Material cached)) return cached;
            Texture2D baseMap = LoadTexture(modelName, "BaseColor");
            if (baseMap == null)
            {
                Debug.LogWarning($"[MechanismBayBuilder] {modelName}의 구운 텍스처가 없어 단색 머티리얼을 씁니다.");
                ModelMaterials[modelName] = null;
                return null;
            }
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            string path = $"{MaterialFolder}/M_{modelName}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(shader) { name = $"M_{modelName}" };
                AssetDatabase.CreateAsset(mat, path);
            }
            mat.shader = shader;
            mat.SetColor("_BaseColor", Color.white);
            mat.SetTexture("_BaseMap", baseMap);

            // 금속성(R)과 부드러움(A)을 한 장에서 읽는다. 맵이 있으면 _Smoothness는 곱하는 값이다.
            Texture2D ms = LoadTexture(modelName, "MetallicSmoothness");
            mat.SetTexture("_MetallicGlossMap", ms);
            SetKeyword(mat, "_METALLICSPECGLOSSMAP", ms != null);
            mat.SetFloat("_Metallic", 1f);
            mat.SetFloat("_Smoothness", 1f);
            mat.SetFloat("_SmoothnessTextureChannel", 0f);

            Texture2D normal = LoadTexture(modelName, "Normal");
            mat.SetTexture("_BumpMap", normal);
            mat.SetFloat("_BumpScale", 1f);
            SetKeyword(mat, "_NORMALMAP", normal != null);

            Texture2D emission = LoadTexture(modelName, "Emission");
            mat.SetTexture("_EmissionMap", emission);
            SetKeyword(mat, "_EMISSION", emission != null);
            mat.SetColor("_EmissionColor", emission != null ? Color.white * EmissionScale : Color.black);
            mat.globalIlluminationFlags = emission != null ? MaterialGlobalIlluminationFlags.RealtimeEmissive : MaterialGlobalIlluminationFlags.EmissiveIsBlack;

            EditorUtility.SetDirty(mat);
            ModelMaterials[modelName] = mat;
            return mat;
        }

        private static Texture2D LoadTexture(string modelName, string kind) =>
            AssetDatabase.LoadAssetAtPath<Texture2D>($"{TextureFolder}/{modelName}_{kind}.png");

        private static void SetKeyword(Material mat, string keyword, bool on)
        {
            if (on) mat.EnableKeyword(keyword);
            else mat.DisableKeyword(keyword);
        }

        /// <summary>
        /// 모델의 재질 슬롯 이름(Hull, BareMetal 등)에 맞는 URP 머티리얼 M_이름을 끼운다.
        /// 하나도 맞지 않으면(대체 도형 등) fallback을 쓴다.
        /// </summary>
        private static void ApplyNamedMaterials(GameObject root, Material fallback)
        {
            foreach (Renderer r in root.GetComponentsInChildren<Renderer>())
            {
                Material[] mats = r.sharedMaterials;
                bool any = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    string key = mats[i] != null ? mats[i].name.Replace(" (Instance)", "").Trim() : "";
                    if (Materials.TryGetValue(key, out Material m))
                    {
                        mats[i] = m;
                        any = true;
                    }
                }
                if (!any)
                {
                    for (int i = 0; i < mats.Length; i++) mats[i] = fallback;
                }
                r.sharedMaterials = mats;
            }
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

        private static GameObject FallbackStrut(float radius, float length)
        {
            var root = new GameObject();
            GameObject c = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            c.transform.SetParent(root.transform, false);
            c.transform.localPosition = new Vector3(0f, 0f, length * 0.5f);
            c.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            c.transform.localScale = new Vector3(radius * 2f, length * 0.5f, radius * 2f);
            UnityEngine.Object.DestroyImmediate(c.GetComponent<Collider>());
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

        /// <summary>충돌 상자. visible이면 기본 도형으로 보이게 두고, 아니면 렌더러를 지운다.</summary>
        private static void Solid(Transform parent, string name, Vector3 localPos, Vector3 size, bool visible, string material)
        {
            GameObject box = PrimitiveBox(parent, name, localPos, size, M(material));
            if (!visible)
            {
                UnityEngine.Object.DestroyImmediate(box.GetComponent<MeshRenderer>());
                UnityEngine.Object.DestroyImmediate(box.GetComponent<MeshFilter>());
            }
        }

        private static GameObject PrimitiveBox(Transform parent, string name, Vector3 localPos, Vector3 size, Material mat)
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
            float start = float.IsNaN(frontZ) ? gearPos.z - 0.05f : frontZ;
            float length = backZ - start;
            GameObject axle = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            axle.name = "Axle";
            axle.transform.SetParent(parent, false);
            axle.transform.localPosition = new Vector3(gearPos.x, gearPos.y, start + length * 0.5f);
            axle.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            axle.transform.localScale = new Vector3(0.022f, length * 0.5f, 0.022f);
            UnityEngine.Object.DestroyImmediate(axle.GetComponent<Collider>());
            axle.GetComponent<Renderer>().sharedMaterial = M("BareMetal");
        }

        /// <summary>메시가 있는 오브젝트마다 메시에 맞춘 BoxCollider를 붙인다(FBX는 메시가 자식에 있을 수 있다).</summary>
        private static void AddMeshColliders(GameObject root)
        {
            foreach (MeshFilter mf in root.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.GetComponent<Collider>() == null) mf.gameObject.AddComponent<BoxCollider>();
            }
        }

        private static void CreateMaterials()
        {
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null)
            {
                Debug.LogError("[MechanismBayBuilder] URP Lit 셰이더를 찾지 못했습니다.");
                shader = Shader.Find("Standard");
            }
            System.IO.Directory.CreateDirectory(MaterialFolder);
            Materials.Clear();
            ModelMaterials.Clear();
            foreach (var spec in MaterialSpecs)
            {
                string path = $"{MaterialFolder}/M_{spec.name}.mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (mat == null)
                {
                    mat = new Material(shader) { name = $"M_{spec.name}" };
                    AssetDatabase.CreateAsset(mat, path);
                }
                // 매번 값을 다시 넣어 스크립트의 값과 맞춘다.
                mat.shader = shader;
                mat.SetColor("_BaseColor", spec.color);
                mat.SetFloat("_Metallic", spec.metallic);
                mat.SetFloat("_Smoothness", spec.smoothness);
                if (spec.intensity > 0f)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.SetColor("_EmissionColor", spec.emission * spec.intensity);
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                }
                else
                {
                    mat.DisableKeyword("_EMISSION");
                    mat.SetColor("_EmissionColor", Color.black);
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
                }
                EditorUtility.SetDirty(mat);
                Materials[spec.name] = mat;
            }
            foreach (string obsolete in ObsoleteMaterials)
            {
                string path = $"{MaterialFolder}/{obsolete}.mat";
                if (AssetDatabase.LoadAssetAtPath<Material>(path) != null) AssetDatabase.DeleteAsset(path);
            }
            AssetDatabase.SaveAssets();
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
