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
    /// 우주용 차량을 조립해 격납고 자리에 세운다. 외형·바퀴·팔은 tools/world/vehicle_build.py, 운전석은 ship_kit.py가 만든다.
    /// 자리는 모두 차량 좌표(Blender: x 오른쪽, y 앞, z 위)로 적고 Unity에서는 앞이 +Z가 되게 바꾼다.
    /// </summary>
    public static class VehicleAssembler
    {
        [Serializable] private class Fleet { public Car[] vehicles; }
        [Serializable] private class Car { public string name; public float radius; public Vector3[] wheels; public Limb[] arms; public Vector3 size; }
        [Serializable] private class Limb { public string side; public Vector3 shoulder, elbow; }
        /// <summary>low·high는 차체 충돌 상자, eye는 운전자 눈.</summary>
        private class Spec { public string title, cab; public Vector3 eye, low, high; public float mass, top, accel, turn, cabScale = 1f; public Vector3[] lamps; }

        private static readonly Dictionary<string, Spec> Specs = new Dictionary<string, Spec>
        {
            ["rover"] = new Spec { title = "여압 탐사차", cab = "cab_rover", eye = new Vector3(0, .62f, 2.10f), low = new Vector3(-.95f, -1.8f, .95f), high = new Vector3(.95f, 1.75f, 2.85f), mass = 4200, top = 11f, accel = 3.5f, turn = .9f, lamps = new[] { new Vector3(-.5f, 1.9f, 1.45f), new Vector3(.5f, 1.9f, 1.45f) } },
            ["strider"] = new Spec { title = "다리바퀴 작업차", cab = "cab_strider", eye = new Vector3(0, .20f, 2.0f), low = new Vector3(-.95f, -1.45f, .95f), high = new Vector3(.95f, 1.45f, 2.75f), mass = 5200, top = 8f, accel = 3f, turn = 1.1f, lamps = new[] { new Vector3(-.75f, .7f, 2.85f), new Vector3(.75f, .7f, 2.85f) } },
            ["scout"] = new Spec { title = "정찰차", cab = "dash_scout", cabScale = .903f, eye = new Vector3(-.42f, .22f, 1.86f), low = new Vector3(-.8f, -1.2f, .55f), high = new Vector3(.8f, 1.2f, 1.25f), mass = 900, top = 17f, accel = 6f, turn = 1.5f, lamps = new[] { new Vector3(-.55f, 1.35f, .95f), new Vector3(.55f, 1.35f, .95f) } },
        };
        private static Vector3 V(Vector3 b) => new Vector3(b.x, b.z, b.y);
        private static readonly Quaternion Half = Quaternion.Euler(0, 180, 0);

        /// <summary>격납고의 자리(Bay_이름)마다 차를 세우고 사슬과 잇는다. ShipAssembler.BuildPrefab 뒤에 부른다.</summary>
        public static void Park(ShipController ship)
        {
            var spots = ship.GetComponentsInChildren<Transform>(true);
            foreach (string key in Specs.Keys)
            {
                Transform bay = spots.First(t => t.name == "Bay_" + key); var v = (GameObject)PrefabUtility.InstantiatePrefab(Build(key)); v.transform.SetPositionAndRotation(bay.position, bay.rotation * Half);
                var c = v.GetComponent<VehicleController>(); c.ship = ship; c.tie = spots.First(t => t.name == "Tie_" + key).gameObject;
            }
        }

        private static GameObject Build(string key)
        {
            var car = JsonUtility.FromJson<Fleet>(File.ReadAllText($"{ShipAssembler.Dir}/Source~/vehicles.json")).vehicles.First(v => v.name == key); var spec = Specs[key]; var meshes = ShipAssembler.Meshes(); var mat = new[] { ShipAssembler.Mat($"veh_{key}") };
            var root = new GameObject($"Vehicle_{key}");
            Transform Node(string name, Transform parent, Vector3 at) { var t = new GameObject(name).transform; t.SetParent(parent, false); t.localPosition = at; return t; }
            Transform Skin(string mesh, Transform parent, Material[] m, bool flip = false)
            {
                var t = Node(mesh, parent, Vector3.zero); t.localRotation = Half; if (flip) t.localScale = new Vector3(-1, 1, 1);
                t.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[mesh]; t.gameObject.AddComponent<MeshRenderer>().sharedMaterials = m; return t;
            }
            Skin(key + "_body", root.transform, mat); var cab = Skin(spec.cab, root.transform, ShipAssembler.KitMaterials(spec.cab)); cab.localScale = Vector3.one * spec.cabScale; cab.GetComponent<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;

            var body = root.AddComponent<Rigidbody>(); body.mass = spec.mass; body.angularDamping = 1.2f; body.linearDamping = .02f; body.isKinematic = true; body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative; body.automaticCenterOfMass = false; body.centerOfMass = new Vector3(0, .75f, 0);
            var hull = root.AddComponent<BoxCollider>(); hull.center = V((spec.low + spec.high) / 2); hull.size = V(spec.high - spec.low); hull.sharedMaterial = Slick();
            var c = root.AddComponent<VehicleController>(); c.displayName = spec.title; c.radius = car.radius; c.topSpeed = spec.top; c.acceleration = spec.accel; c.turnRate = spec.turn; c.halfWidth = car.size.x / 2; c.seat = Node("Seat", root.transform, V(spec.eye));
            var parked = new List<Collider>();
            c.wheels = car.wheels.Select((w, i) =>
            {
                var hub = Node($"Wheel{i}", root.transform, V(w)); var spin = Node("Spin", hub, Vector3.zero); Skin(key + "_wheel", spin, mat, w.x < 0);
                var box = hub.gameObject.AddComponent<BoxCollider>(); box.size = new Vector3(.42f, car.radius * 1.7f, car.radius * 1.7f); parked.Add(box);
                return new VehicleController.Wheel { hub = hub, spin = spin, rest = V(w) };
            }).ToArray(); c.parkedColliders = parked.ToArray();
            c.arms = car.arms.Select(a =>
            {
                var s = Node("Arm" + a.side, root.transform, V(a.shoulder)); Skin($"{key}_arm{a.side}", s, mat); var e = Node("Fore" + a.side, s, V(a.elbow)); Skin($"{key}_fore{a.side}", e, mat);
                return new VehicleController.Arm { shoulder = s, elbow = e };
            }).ToArray();
            c.lamps = spec.lamps.Select((p, i) =>
            {
                var l = Node($"Lamp{i}", root.transform, V(p)).gameObject.AddComponent<Light>(); l.transform.localRotation = Quaternion.Euler(6, 0, 0); l.type = LightType.Spot; l.spotAngle = 70; l.innerSpotAngle = 25; l.range = 55; l.intensity = 60; l.color = new Color(1f, .95f, .86f); l.enabled = false; return l;
            }).ToArray();
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{ShipAssembler.Dir}/Vehicle_{key}.prefab"); UnityEngine.Object.DestroyImmediate(root); return prefab;
        }

        /// <summary>벽에 스칠 때 걸리지 않게 미끄러운 차체.</summary>
        private static PhysicsMaterial Slick()
        {
            string path = $"{ShipAssembler.Dir}/VehicleBody.physicMaterial"; var m = AssetDatabase.LoadAssetAtPath<PhysicsMaterial>(path); if (m != null) return m;
            m = new PhysicsMaterial { dynamicFriction = .1f, staticFriction = .1f, frictionCombine = PhysicsMaterialCombine.Minimum }; AssetDatabase.CreateAsset(m, path); return m;
        }
    }
}
