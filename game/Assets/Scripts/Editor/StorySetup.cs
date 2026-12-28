using System.Linq;
using RPG.Core;
using RPG.Player;
using RPG.Story;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>첫 지역에 이야기 체계를 놓는다: 목표·대사·교신·기록, 오프닝 좌석과 불꽃, 바라볼 자리, 통신 정비반, 줍는 기록. 배와 플레이어를 놓은 뒤에 부른다.</summary>
    public static class StorySetup
    {
        private const string Dir = "Assets/World/Story";
        /// <summary>무기고(아래층 정비실 뒤의 창고)에 놓아 둘 첫 무기의 물건 이름(ITM-0002). 문을 열면 정면의 공구 수레 위에 보인다.</summary>
        private const string FirstWeapon = "pistol_gauss";

        public static Opening Place(ShipController ship, Vector3 relay, Vector3 jungle)
        {
            var player = Object.FindFirstObjectByType<FirstPersonController>(); Transform eye = player.GetComponentInChildren<Camera>().transform, inside = ship.interior.transform; const float FB = ShipAssembler.BridgeFloor;
            var root = new GameObject("Story"); root.AddComponent<SaveId>().id = "Story"; // 이야기 상태의 ID는 장면이 바뀌어도 하나
            root.AddComponent<Objectives>(); root.AddComponent<Dialogue>(); root.AddComponent<Journal>(); root.AddComponent<Comms>().groundHeight = ship.transform.position.y; root.AddComponent<StoryItems>(); root.AddComponent<StorySky>(); root.AddComponent<WorldState>(); root.AddComponent<StoryHud>();

            // ---------- 오프닝 ----------
            var opening = root.AddComponent<Opening>(); opening.ship = ship; opening.player = player;
            opening.seat = Child(inside, "Opening Seat", ShipAssembler.Local(-0.75f, 19.0f, FB + 1.28f), Quaternion.Euler(4f, 180f, 0f)); // 배의 앞은 Unity에서 -Z
            Material spark = Glow("M_Spark", new Color(6f, 2.6f, 0.7f));
            Streak(spark, new Color(3f, 1.85f, 1.05f)); // 파랑이 거의 없으면 색 번짐이 빨강과 초록으로 갈라 연두로 보인다
            opening.sparks = new[] { new Vector3(-0.95f, 20.25f, 19.75f), new Vector3(0.85f, 20.2f, 19.8f), new Vector3(1.6f, 19.6f, 21f) }.Select((p, i) => Sparks(inside, $"Opening Sparks {i}", ShipAssembler.Local(p.x, p.y, p.z), spark)).ToArray();
            opening.windows = Windows(inside); Strays(ship.transform, inside, opening.windows, opening.seat.localPosition);
            opening.lamps = ship.GetComponentsInChildren<Light>(true).Where(l => l.GetComponent<LightFlicker>() == null && l.transform.parent == inside && l.transform.localPosition.y > FB).ToArray(); // 함교의 흰 등과 계기판 등. 붉은 경보등은 스스로 깜빡인다

            if (ship.side != null) { ship.side.needsPower = true; if (PrefabUtility.IsPartOfPrefabInstance(ship.side)) PrefabUtility.RecordPrefabInstancePropertyModifications(ship.side); } // 첫 출구는 격납고 램프. 옆 에어록은 동력로를 고친 뒤에 열린다

            // ---------- 지켜볼 자리 ----------
            var watch = root.AddComponent<StoryWatch>(); watch.ship = ship; watch.player = player.transform; watch.eye = eye;
            StoryWatch.Place Panel(string name, float x) => new StoryWatch.Place { name = name, on = ship.transform, at = ShipAssembler.Local(x, 20.12f, FB + 0.92f), radius = 5f, angle = 15f, seconds = 0.4f, after = "opening.awake" }; // 조종대의 화면 둘과 단추판. 의자 뒤에서도 읽히므로 거기서도 본 것으로 친다(2.6m일 때는 양옆 화면이 2.64m라 목표가 멈췄다)
            StoryWatch.Place Spot(string name, float x, float y, float z, float radius) => new StoryWatch.Place { name = name, on = ship.transform, at = ShipAssembler.Local(x, y, z), radius = radius };
            watch.places = new[]
            {
                Panel("console.drive", -0.66f), Panel("console.comms", 0.12f), Panel("console.life", 0.78f),
                new StoryWatch.Place { name = "wasteland.seen", at = jungle, radius = 0f, angle = 28f, seconds = 1.2f, after = "opening.outside" },
                new StoryWatch.Place { name = "relay.reached", at = relay, radius = 22f }, new StoryWatch.Place { name = "relay.part", at = relay, radius = 0f }, // 앞은 닿는 곳, 뒤는 떼어 낼 물건을 가리키는 표시
                Spot("place.armory", 0f, 18.6f, ShipAssembler.LowerFloor + 1f, 2f), Spot("place.box", -1.95f, 14.2f, ShipAssembler.UpperFloor + 0.6f, 2f), Spot("place.suit", 5.64f, 18.3f, ShipAssembler.UpperFloor + 1.2f, 1.5f), Spot("place.workshop", -2.8f, 12.4f, ShipAssembler.LowerFloor + 1.1f, 2f), Spot("place.ramp", -2.6f, ShipAssembler.CargoY, ShipAssembler.LowerFloor + 1.4f, 2.6f), Spot("place.test", -5.2f, -0.22f, ShipAssembler.LowerFloor + 1.75f, 2f), // 첫 목표가 가리키는 자리
                Spot("cryo.seen", 0f, 20f, ShipAssembler.UpperFloor + 1.4f, 2.8f), Spot("array", 3.5f, -17.6f, ShipAssembler.SternFloor + 1f, 1.6f),
            };

            // ---------- 통신 정비반: 수리한 뒤에는 교신 시도로 바뀐다 ----------
            var array = Child(inside, "Comms Array Panel", ShipAssembler.Local(3.5f, -17.6f, ShipAssembler.SternFloor + 0.95f), Quaternion.identity); array.gameObject.AddComponent<BoxCollider>().size = new Vector3(1f, 0.6f, 1f);
            var call = Child(array, "Call", Vector3.zero, Quaternion.identity).gameObject.AddComponent<StoryPoint>(); call.prompt = "개척단 호출"; call.lockedPrompt = "통신 어레이: 손상"; call.needs = new[] { "comms.repaired" }; call.raise = "comms.call"; call.rest = 60f;
            var repair = array.gameObject.AddComponent<StoryPoint>(); repair.prompt = "통신 어레이: 부품 교체"; repair.lockedPrompt = "통신 어레이: 교체 부품 필요"; repair.needs = new[] { "craft.part_antenna|got.part_antenna" }; repair.raise = "comms.repaired"; repair.then = call;

            // ---------- 함께 떨어진 개척선 조각: 우리 배의 통신을 고친 뒤 신호 증폭기를 떼어 내면 함선 통신에 바로 이어진다(STY-0007). 저장 파일 때문에 안쪽 이름은 relay 그대로 둔다 ----------
            GameObject bow = WreckPlacer.NearPiece(relay) ?? GameObject.Find(WreckPlacer.NearName); // 땅이 없는 검사 장면은 같은 이름의 상자를 쓴다
            if (bow != null && bow.GetComponentInChildren<Renderer>() != null && System.Array.Find(watch.places, p => p.name == "relay.reached") is StoryWatch.Place spot) { Vector3 heart = WeaponAssembler.BoundsOf(bow.transform, null).center; spot.at = new Vector3(heart.x, relay.y, heart.z); } // 조각이 옮겨 앉으면 표시도 따라간다
            GameObject held = null, bare = null; if (bow != null && bow.name == WreckPlacer.NearMain) { GameObject amp = WreckPlacer.Fixture(bow, out held, out bare) ?? Amplifier.Mount(bow, ship.transform.position, out held, out bare); if (amp != null) { bow = amp; System.Array.Find(watch.places, p => p.name == "relay.part").at = amp.transform.position; } }
            if (bow != null) { var link = bow.AddComponent<StoryPoint>(); link.before = held; link.after = bare; link.prompt = "신호 증폭기: 떼어 내기"; link.lockedPrompt = "신호 증폭기: 우주선 통신 어레이부터 고쳐야 한다"; link.donePrompt = "신호 증폭기: 떼어 냈음"; link.needs = new[] { "comms.repaired" }; link.raise = "relay.restored"; link.sound = "machine/power_on"; }

            // ---------- 줍는 기록과 첫 무기 ----------
            Physics.SyncTransforms();
            Log(inside, "log.mess", 1f, 12.85f, ShipAssembler.UpperFloor, 24f, 0.1f); Log(inside, "log.cryo", 2.3f, 19.9f, ShipAssembler.UpperFloor, -15f); Log(inside, "log.workshop", -2.1f, 12.7f, ShipAssembler.LowerFloor, 80f); // 식탁, 동면실 걸상, 정비실 걸상
            Armory(inside); if (FirstWeapon.Length > 0) { Weapon(inside, FirstWeapon, 0f, 18.98f, ShipAssembler.LowerFloor, 75f, true); Weapon(inside, "ammo_pistol", -.33f, 18.98f, ShipAssembler.LowerFloor, 20f, false, 28); }
            UseSetup.Place(ship, relay);
            return opening;
        }

        private static Transform Child(Transform parent, string name, Vector3 at, Quaternion turn) { Transform t = new GameObject(name).transform; t.SetParent(parent, false); t.localPosition = at; t.localRotation = turn; return t; }

        /// <summary>가구 위에 기록 단말을 놓는다. 모양은 임시(상자 셋). sink는 가구의 충돌 상자가 겉모양보다 높은 만큼.</summary>
        private static void Log(Transform parent, string id, float x, float y, float floor, float yaw, float sink = 0f)
        {
            Transform t = Child(parent, "Log " + id, ShipAssembler.Local(x, y, floor + 1.5f), Quaternion.Euler(0f, yaw, 0f));
            if (Physics.Raycast(t.position, -parent.up, out RaycastHit hit, 1.6f, ~0, QueryTriggerInteraction.Ignore)) t.position = hit.point - parent.up * sink; else Debug.LogWarning($"[Story] {id}: 놓을 면을 찾지 못했다");
            void Part(string name, Vector3 at, Vector3 size, Material m) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = name; Object.DestroyImmediate(g.GetComponent<Collider>()); g.transform.SetParent(t, false); g.transform.localPosition = at; g.transform.localScale = size; var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; }
            Material dark = ShipAssembler.Mat("Cable"); Part("Case", new Vector3(0f, 0.022f, 0f), new Vector3(0.24f, 0.044f, 0.17f), dark); Part("Grip", new Vector3(0f, 0.03f, -0.095f), new Vector3(0.2f, 0.03f, 0.03f), dark); Part("Lamp", new Vector3(0f, 0.046f, 0.045f), new Vector3(0.12f, 0.004f, 0.02f), ShipAssembler.Mat("EmitAmber"));
            var box = t.gameObject.AddComponent<BoxCollider>(); box.center = new Vector3(0f, 0.13f, 0f); box.size = new Vector3(0.3f, 0.3f, 0.24f); t.gameObject.AddComponent<LogPickup>().logId = id;
        }

        /// <summary>무기고의 총 자리: 배의 다른 방에서도 쓰는 공구 수레. 창고 문 정면, 선반 앞에 선다.</summary>
        private static void Armory(Transform parent)
        {
            // 가운데 잡동사니 선반 자리에 총기 작업대를 놓는다. 권총은 그 위에 있다. 작업대는 아직 쓰는 물건이 아니라 E가 걸리지 않게 한다
            GameObject bench = UseSetup.Put($"{WeaponAssembler.Gear}/base/weapon_bench/machines/weapon_bench.prefab", parent, "Armory Bench"); if (bench == null) return; Transform old = UseSetup.Find(parent, "rack.382"); if (old != null) old.gameObject.SetActive(false);
            bench.transform.localPosition = ShipAssembler.Local(0f, 19.3f, ShipAssembler.LowerFloor + 0.03f); bench.transform.localRotation = Quaternion.LookRotation(UseSetup.Way(0f, -1f)); if (bench.TryGetComponent(out RPG.Machines.Machine use)) Object.DestroyImmediate(use);
            foreach (var r in bench.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off; Physics.SyncTransforms(); Bounds b = WeaponAssembler.BoundsOf(bench.transform, null); Debug.Log($"[Story] 총기 작업대 크기 {b.size:F2}");
            Lamp(parent, "Armory Lamp", 0f, 18.75f, ShipAssembler.LowerFloor + 1.95f);
        }

        /// <summary>처음 챙길 물건이 눈에 띄게 하는 작은 작업등.</summary>
        internal static void Lamp(Transform parent, string name, float x, float y, float z)
        {
            var l = Child(parent, name, ShipAssembler.Local(x, y, z), Quaternion.Euler(90f, 0f, 0f)).gameObject.AddComponent<Light>(); l.type = LightType.Spot; l.spotAngle = 78f; l.innerSpotAngle = 30f; l.range = 3.2f; l.intensity = 9f; l.color = new Color(1f, .86f, .66f); l.shadows = LightShadows.None;
        }

        /// <summary>가구 위에 물건 하나를 놓는다.</summary>
        internal static void Weapon(Transform parent, string id, float x, float y, float floor, float yaw, bool lay = false, int count = 1)
        {
            GameObject prefab = Resources.Load<GameObject>("Items/World/" + id); Vector3 from = parent.TransformPoint(ShipAssembler.Local(x, y, floor + 1.5f)); if (prefab == null || !Physics.Raycast(from, -parent.up, out RaycastHit hit, 1.6f, ~0, QueryTriggerInteraction.Ignore)) { Debug.LogWarning($"[Story] {id}: 놓지 못했다"); return; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent); go.transform.rotation = parent.rotation * Quaternion.Euler(0f, yaw, lay ? 90f : 0f); go.transform.position = hit.point; go.transform.position += Vector3.up * (hit.point.y + 0.01f - WeaponAssembler.BoundsOf(go.transform, null).min.y);
            if (count > 1) { var p = new SerializedObject(go.GetComponent<RPG.Items.Pickup>()); p.FindProperty("count").intValue = count; p.ApplyModifiedPropertiesWithoutUndo(); }
            if (go.TryGetComponent(out Rigidbody still)) { still.isKinematic = true; PrefabUtility.RecordPrefabInstancePropertyModifications(still); } // 얹어 둔 물건이 시작하자마자 가구에서 미끄러져 떨어지지 않게
        }

        private static Material Glow(string name, Color color)
        {
            string path = $"{Dir}/{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m != null) return m;
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder("Assets/World", "Story");
            m = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit")); m.SetColor("_BaseColor", color); m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 2f); m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.One); m.SetFloat("_ZWrite", 0f);
            m.SetOverrideTag("RenderType", "Transparent"); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue = (int)RenderQueue.Transparent; AssetDatabase.CreateAsset(m, path); return m;
        }

        /// <summary>네모난 막대로 보이지 않게 가운데만 밝은 둥근 무늬를 입힌다. 늘여 그리면 끝이 가는 줄이 된다.</summary>
        private static void Streak(Material m, Color color)
        {
            string path = $"{Dir}/Streak.asset"; var t = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (t == null)
            {
                const int n = 64; t = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp }; for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) { float r = new Vector2(x - 31.5f, y - 31.5f).magnitude / 31.5f, a = Mathf.Pow(Mathf.Clamp01(1f - r), 1.6f); t.SetPixel(x, y, new Color(1f, 1f, 1f, a)); }
                t.Apply(true); AssetDatabase.CreateAsset(t, path);
            }
            m.SetTexture("_BaseMap", t); m.SetColor("_BaseColor", color); EditorUtility.SetDirty(m);
        }
        private static void Fade(ParticleSystem ps) { var c = ps.sizeOverLifetime; c.enabled = true; c.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 1f, 1f, .15f)); }

        private static ParticleSystem Particles(Transform parent, string name, Vector3 at, Quaternion turn, Material mat, int max)
        {
            var ps = Child(parent, name, at, turn).gameObject.AddComponent<ParticleSystem>(); ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear); var m = ps.main; m.playOnAwake = false; m.loop = true; m.maxParticles = max; m.simulationSpace = ParticleSystemSimulationSpace.World;
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; r.renderMode = ParticleSystemRenderMode.Stretch; return ps;
        }

        /// <summary>계기판 불꽃: 스스로는 나오지 않고 Opening이 충격마다 튀긴다.</summary>
        private static ParticleSystem Sparks(Transform parent, string name, Vector3 at, Material mat)
        {
            var ps = Particles(parent, name, at, Quaternion.Euler(-60f, 0f, 0f), mat, 300); var m = ps.main; m.startLifetime = new ParticleSystem.MinMaxCurve(0.25f, 0.9f); m.startSpeed = new ParticleSystem.MinMaxCurve(1f, 4.5f); m.startSize = new ParticleSystem.MinMaxCurve(0.003f, 0.008f); m.gravityModifier = 1f; Fade(ps);
            var e = ps.emission; e.enabled = false; var s = ps.shape; s.shapeType = ParticleSystemShapeType.Cone; s.angle = 42f; s.radius = 0.05f;
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.lengthScale = 1f; r.velocityScale = 0.022f; return ps;
        }

        /// <summary>창 바로 바깥을 두르는 상자(배 안 좌표): 함교 창 넷의 겉에서 4cm. 뒤와 위아래는 함교를 다 품는다.</summary>
        private static Bounds Windows(Transform inside)
        {
            Bounds b = default; int n = 0; foreach (MeshFilter f in inside.GetComponentsInChildren<MeshFilter>()) { if (!f.name.StartsWith("window.5")) continue; foreach (Vector3 v in f.sharedMesh.vertices) { Vector3 p = inside.InverseTransformPoint(f.transform.TransformPoint(v)); if (p.y < ShipAssembler.BridgeFloor - .5f) continue; if (n++ == 0) b = new Bounds(p, Vector3.zero); else b.Encapsulate(p); } }
            if (n == 0) { Debug.LogWarning("[Story] 함교 창을 찾지 못했다"); return default; } b.Expand(.08f); b.Encapsulate(new Vector3(b.center.x, ShipAssembler.BridgeFloor - .6f, b.max.z + 3f)); b.Encapsulate(new Vector3(b.center.x, ShipAssembler.BridgeFloor + 3.2f, b.max.z)); Debug.Log($"[Story] 함교 창밖 상자 {b.min:F2} ~ {b.max:F2}"); return b;
        }
        /// <summary>좌석에서 보이는 창밖의 떠 있는 조각을 찾으려고, 상자 바깥 3m 안에서 이쪽을 보는 면을 가진 물체를 적는다.</summary>
        private static void Strays(Transform all, Transform inside, Bounds box, Vector3 eye)
        {
            Bounds wide = box; wide.Expand(6f); var found = new System.Collections.Generic.List<(string name, int n, Bounds at)>();
            foreach (MeshFilter f in all.GetComponentsInChildren<MeshFilter>())
            {
                if (f.sharedMesh == null || !f.sharedMesh.isReadable) continue; Vector3[] v = f.sharedMesh.vertices; for (int i = 0; i < v.Length; i++) v[i] = inside.InverseTransformPoint(f.transform.TransformPoint(v[i])); int[] t = f.sharedMesh.triangles; int n = 0; Bounds at = default; bool turned = f.transform.lossyScale.x * f.transform.lossyScale.y * f.transform.lossyScale.z < 0f;
                for (int i = 0; i < t.Length; i += 3) { Vector3 a = v[t[i]], b = v[t[i + 1]], c = v[t[i + 2]], m = (a + b + c) / 3f; if (box.Contains(m) || !wide.Contains(m) || m.z > box.center.z || m.y < box.min.y + 1f) continue; Vector3 up = Vector3.Cross(b - a, c - a) * (turned ? -1f : 1f); if (Vector3.Dot(up, eye - m) <= 0f) continue; if (n++ == 0) at = new Bounds(m, Vector3.zero); else at.Encapsulate(m); }
                if (n > 0) found.Add((f.name, n, at));
            }
            foreach (var k in found.OrderByDescending(k => k.n).Take(12)) Debug.Log($"[Story] 창밖의 면 {k.name}: {k.n}개, {k.at.min:F1} ~ {k.at.max:F1}");
        }
    }
}
