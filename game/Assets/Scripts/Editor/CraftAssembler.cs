using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Items;
using RPG.Machines;
using RPG.World;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// gear/vehicles의 새 차량 다섯을 몰 수 있는 프리팹으로 조립하고 배 가까이에 세운다. MachineCatalog가 만든 모형 프리팹(machines)에서 시작한다.
    /// 자리는 모두 Blender 좌표(x 앞, y 왼쪽, z 위). 달릴 때는 상자 충돌체, 세워 두면 모형 그대로의 충돌체라 안을 걸을 수 있다.
    /// 속도와 무게는 임시 값이다.
    /// </summary>
    public static class CraftAssembler
    {
        public class Spec
        {
            public string key, title; public Vector3 low, high; public float mass, top, accel, turn, radius, travel = .16f, turnRadius, half; public Vector3[] hubs = Array.Empty<Vector3>(); public string[] parts = Array.Empty<string>(), steers = Array.Empty<string>(); public string yoke = ""; public CraftRig.Tool tool; public float drive = 1f; public bool crabs = true, fly; public CraftFlight.Kind kind;
            public Vector3[] lamps; public string door, doorName, bed; public float turnTo, far, body;
        }

        public static readonly Spec[] Specs =
        {
            new Spec { key = "crawler_base", title = "이동 기지", low = new Vector3(-5.4f, -2.25f, 1f), high = new Vector3(5.9f, 2.25f, 5.2f), mass = 26000, top = 3.2f, accel = 1.2f, turn = .35f, radius = .645f, half = 2.5f, crabs = false, hubs = Four(3.72f, -3.72f, 1.98f, 1.98f, .645f), parts = new[] { "Pod_FL", "Pod_FR", "Pod_RL", "Pod_RR" }, tool = CraftRig.Tool.Base, drive = .9f, lamps = new[] { new Vector3(6f, 1.3f, 2.1f), new Vector3(6f, -1.3f, 2.1f) }, door = "Door", doorName = "이동 기지 문", turnTo = 200f, far = 62f, body = 7.5f },
            new Spec { key = "excavator", title = "굴착기", low = new Vector3(-4.4f, -1.6f, .8f), high = new Vector3(1.6f, 1.7f, 3.7f), mass = 12000, top = 3.8f, accel = 1.8f, turn = .55f, radius = .62f, half = 1.9f, crabs = false, hubs = Four(1.32f, -1.78f, 1.27f, 1.27f, .62f), parts = new[] { "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR" }, tool = CraftRig.Tool.Dig, drive = 1.6f, lamps = new[] { new Vector3(1.3f, 1.2f, 3.6f), new Vector3(1.3f, -.6f, 3.2f) }, turnTo = 235f, far = 58f, body = 5f },
            new Spec { key = "hauler", title = "광물 운반차", low = new Vector3(-4.4f, -1.7f, 1f), high = new Vector3(4.6f, 1.7f, 3.5f), mass = 14000, top = 11f, accel = 2.4f, turn = .7f, radius = .92f, travel = .22f, turnRadius = 7f, half = 2f, crabs = false, hubs = new[] { new Vector3(1.78f, 1.44f, .92f), new Vector3(1.78f, -1.44f, .92f), new Vector3(-.82f, 1.44f, .92f), new Vector3(-.82f, -1.44f, .92f), new Vector3(-3.42f, 1.44f, .92f), new Vector3(-3.42f, -1.44f, .92f) }, parts = new[] { "Steer_FL", "Steer_FR", "Wheel_ML", "Wheel_MR", "Wheel_RL", "Wheel_RR" }, steers = new[] { "Steer_FL", "Steer_FR" }, yoke = "Yoke", tool = CraftRig.Tool.Dump, drive = 5f, bed = "Bed", lamps = new[] { new Vector3(4.65f, 1.2f, 1.5f), new Vector3(4.65f, -1.2f, 1.5f) }, turnTo = 265f, far = 58f, body = 5.5f },
            new Spec { key = "hover_bike", title = "부양 바이크", low = new Vector3(-1.6f, -.5f, .42f), high = new Vector3(1.5f, .5f, 1.35f), mass = 260, top = 24f, accel = 9f, turn = 1.7f, half = 1.3f, yoke = "Yoke", fly = true, kind = CraftFlight.Kind.Hover, lamps = new[] { new Vector3(1.6f, 0f, 1f) }, turnTo = 170f, far = 44f, body = 2.2f },
            new Spec { key = "dropship", title = "강하선", low = new Vector3(-6.6f, -2.3f, .75f), high = new Vector3(6.9f, 2.3f, 4.5f), mass = 9000, top = 42f, accel = 7f, turn = .8f, half = 4f, yoke = "YokeL", fly = true, kind = CraftFlight.Kind.Lift, lamps = new[] { new Vector3(6.6f, .9f, 1.2f), new Vector3(6.6f, -.9f, 1.2f) }, door = "Ramp", doorName = "강하선 경사로", turnTo = 135f, far = 72f, body = 8.5f },
        };
        private static Vector3[] Four(float front, float rear, float yf, float yr, float z) => new[] { new Vector3(front, yf, z), new Vector3(front, -yf, z), new Vector3(rear, yr, z), new Vector3(rear, -yr, z) };
        /// <summary>Blender 자리 → 차의 로컬(앞 = +Z).</summary>
        internal static Vector3 V(Vector3 b) => new Vector3(-b.y, b.z, b.x);

        public static string PathOf(string key) => $"{WeaponAssembler.Gear}/vehicles/{key}/drive/Craft_{key}.prefab";

        /// <summary>배 둘레의 평평한 곳에 다섯 대를 세우고, 동력로를 고친 뒤에 나타나게 묶는다.</summary>
        public static void Park(ShipController ship)
        {
            var made = new List<GameObject>(); Vector3 c = ship.transform.position;
            foreach (Spec s in Specs)
            {
                GameObject prefab = Build(s); if (prefab == null) continue; Vector3 at = c, up = Vector3.up; bool room = false; foreach (var (t, f) in new[] { (0f, 0f), (0f, 8f), (180f, 0f), (0f, 45f), (180f, 45f) }) if (UseSetup.Spot(c.x, c.z, s.turnTo + t, s.far + f, s.body, 9f, out at, out up)) { room = true; break; } if (!room) { Debug.LogWarning($"[Craft] {s.title}: 세울 평지가 없다"); continue; }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab); go.name = $"Craft_{s.key}"; Vector3 face = Vector3.ProjectOnPlane(Quaternion.Euler(0f, 90f, 0f) * (at - c), up); go.transform.SetPositionAndRotation(at + up * .04f, Quaternion.LookRotation(face, up));
                var car = go.GetComponent<VehicleController>(); car.ship = ship; made.Add(go); PrefabUtility.RecordPrefabInstancePropertyModifications(car);
            }
            Physics.SyncTransforms(); new GameObject("Cargo Drop").AddComponent<CargoDrop>().items = made.ToArray(); Debug.Log($"[Craft] 새 차량 {made.Count}/{Specs.Length}대");
        }

        [MenuItem("RPG/새 차량 프리팹 만들기")] public static void BuildAll() { foreach (Spec s in Specs) Build(s); }

        public static GameObject Build(string key) => Build(Specs.First(s => s.key == key));
        private static GameObject Build(Spec s)
        {
            string dir = $"{WeaponAssembler.Gear}/vehicles/{s.key}"; var from = AssetDatabase.LoadAssetAtPath<GameObject>($"{dir}/machines/{s.key}.prefab"); if (from == null) { Debug.LogWarning($"[Craft] {s.key}: 모형 프리팹이 없다"); return null; }
            var root = (GameObject)PrefabUtility.InstantiatePrefab(from); PrefabUtility.UnpackPrefabInstance(root, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction); root.name = $"Craft_{s.key}";
            try
            {
                foreach (Machine m in root.GetComponents<Machine>()) Object.DestroyImmediate(m); WreckPlacer.Levels(root, $"{dir}/{s.key}_LOD1.fbx", new[] { "" }, new[] { .16f, .006f }, false); if (!File.Exists($"{dir}/{s.key}_LOD1.fbx")) Debug.LogWarning($"[Craft] {s.key}: 먼 거리 모형이 없다");
                var by = new Dictionary<string, Transform>(); foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) by[t.name] = t; Transform Of(string n) => by.TryGetValue(n, out Transform t) ? t : throw new InvalidOperationException($"{s.key}: {n}이(가) 없다");
                Transform Node(string n, Transform parent, Vector3 at) { var t = new GameObject(n).transform; t.SetParent(parent, false); t.localPosition = at; return t; }
                Transform At(string n, string from2, Transform parent) { Transform t = new GameObject(n).transform; t.SetPositionAndRotation(Of(from2).position, root.transform.rotation); t.SetParent(parent, true); return t; }
                Collider[] real = root.GetComponentsInChildren<Collider>(true); var motion = root.GetComponent<PartMotion>();
                var body = root.AddComponent<Rigidbody>(); body.mass = s.mass; body.angularDamping = s.fly ? .4f : 1.2f; body.linearDamping = .02f; body.isKinematic = true; body.useGravity = !s.fly; body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative; body.automaticCenterOfMass = false; body.centerOfMass = new Vector3(0f, s.radius > 0f ? s.radius * 1.1f : s.low.z + .3f, 0f);
                Transform hull = Node("MovingHull", root.transform, Vector3.zero); var moving = new List<Collider>(); var box = hull.gameObject.AddComponent<BoxCollider>(); box.center = V((s.low + s.high) / 2f); Vector3 size = V(s.high - s.low); box.size = new Vector3(Mathf.Abs(size.x), size.y, size.z); box.sharedMaterial = Slick(); moving.Add(box);
                if (s.fly && s.kind == CraftFlight.Kind.Lift) for (int i = 0; i < 4; i++) { var foot = hull.gameObject.AddComponent<SphereCollider>(); foot.radius = .24f; foot.center = V(new Vector3(i < 2 ? 1.55f : -2.75f, i % 2 == 0 ? 2.3f : -2.3f, .24f)); moving.Add(foot); }
                foreach (Collider c in moving) c.enabled = false;

                var car = root.AddComponent<VehicleController>(); car.displayName = s.title; car.topSpeed = s.top; car.acceleration = s.accel; car.turnRate = s.turn; car.halfWidth = s.half; car.turnRadius = s.turnRadius; car.crabs = s.crabs; if (s.radius > 0f) car.radius = s.radius; car.travel = s.travel; car.arms = Array.Empty<VehicleController.Arm>();
                car.seat = At("Seat", "P_Eye", root.transform); car.exitAt = At("Exit", "P_Exit", root.transform); car.parkedColliders = real; car.movingColliders = moving.ToArray();
                car.wheels = s.hubs.Select((h, i) => { Transform hub = Node($"Hub{i}", root.transform, V(h)); return new VehicleController.Wheel { hub = hub, spin = Node("Spin", hub, Vector3.zero), rest = V(h) }; }).ToArray(); // 자리만 재는 빈 바퀴. 보이는 바퀴는 CraftRig가 옮긴다
                car.lamps = s.lamps.Select((p, i) => { var l = Node($"Lamp{i}", root.transform, V(p)).gameObject.AddComponent<Light>(); l.transform.localRotation = Quaternion.Euler(6f, 0f, 0f); l.type = LightType.Spot; l.spotAngle = 70f; l.innerSpotAngle = 25f; l.range = 55f; l.intensity = 60f; l.color = new Color(1f, .95f, .86f); l.enabled = false; return l; }).ToArray();

                var rig = root.AddComponent<CraftRig>(); car.rig = rig; rig.motion = motion; rig.car = car; rig.tool = s.tool; rig.driveSpeed = s.drive; rig.wheels = s.parts.Select(Of).ToArray(); rig.steers = s.steers; rig.yoke = s.yoke; rig.door = s.door != null; if (by.TryGetValue("P_Bite", out Transform bite)) rig.bite = bite;
                rig.cabin = by.Where(p => p.Key.StartsWith("P_Light")).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => { Transform t = At("Cabin " + p.Key, p.Key, p.Value.parent); var l = t.gameObject.AddComponent<Light>(); l.type = LightType.Point; l.range = 4.5f; l.intensity = 2.2f; l.color = new Color(1f, .93f, .82f); l.shadows = LightShadows.None; l.enabled = false; return l; }).ToArray(); // 실내등: 타거나 문을 열면 켜진다
                if (s.door != null) { var d = Of(s.door).gameObject.AddComponent<CraftDoor>(); d.rig = rig; d.label = s.doorName; motion.solids = Of(s.door).GetComponentsInChildren<Collider>(true); } else motion.solids = Array.Empty<Collider>(); // 걸어 드나드는 문만 끼임을 살핀다
                if (s.bed != null) { var hold = Of(s.bed).gameObject.AddComponent<Storage>(); hold.title = s.title + " 짐칸"; hold.limit = 3000f; }
                if (s.fly) { var f = root.AddComponent<CraftFlight>(); car.flight = f; f.kind = s.kind; f.motion = motion; f.half = s.kind == CraftFlight.Kind.Hover ? new Vector2(.7f, 1.4f) : new Vector2(2.3f, 2.2f); if (s.kind == CraftFlight.Kind.Lift) { f.spinUp = 2.5f; f.legs = true; f.pods = new[] { "Pod_FL", "Pod_FR", "Pod_RL", "Pod_RR" }; } }
                Directory.CreateDirectory($"{dir}/drive"); return PrefabUtility.SaveAsPrefabAsset(root, PathOf(s.key));
            }
            catch (Exception e) { Debug.LogError($"[Craft] {s.key}: {e.Message}\n{e.StackTrace}"); return null; }
            finally { Object.DestroyImmediate(root); }
        }

        private static PhysicsMaterial Slick()
        {
            string path = $"{WeaponAssembler.Gear}/vehicles/CraftBody.physicMaterial"; var m = AssetDatabase.LoadAssetAtPath<PhysicsMaterial>(path); if (m != null) return m;
            m = new PhysicsMaterial { dynamicFriction = .1f, staticFriction = .1f, frictionCombine = PhysicsMaterialCombine.Minimum }; AssetDatabase.CreateAsset(m, path); return m;
        }
    }
}
