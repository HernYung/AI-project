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
            Material spark = Glow("M_Spark", new Color(6f, 2.6f, 0.7f)), dust = Glow("M_Rush", new Color(1.6f, 1.1f, 0.7f, 0.5f));
            opening.sparks = new[] { new Vector3(-0.95f, 20.25f, 19.75f), new Vector3(0.85f, 20.2f, 19.8f), new Vector3(1.6f, 19.6f, 21f) }.Select((p, i) => Sparks(inside, $"Opening Sparks {i}", ShipAssembler.Local(p.x, p.y, p.z), spark)).ToArray();
            opening.rush = Rush(inside, ShipAssembler.Local(0f, 27.5f, FB + 1.8f), dust);
            opening.lamps = ship.GetComponentsInChildren<Light>(true).Where(l => l.GetComponent<LightFlicker>() == null && l.transform.parent == inside && l.transform.localPosition.y > FB).ToArray(); // 함교의 흰 등과 계기판 등. 붉은 경보등은 스스로 깜빡인다

            // ---------- 지켜볼 자리 ----------
            var watch = root.AddComponent<StoryWatch>(); watch.ship = ship; watch.player = player.transform; watch.eye = eye;
            StoryWatch.Place Panel(string name, float x) => new StoryWatch.Place { name = name, on = ship.transform, at = ShipAssembler.Local(x, 20.12f, FB + 0.92f), radius = 2.6f, angle = 11f, seconds = 0.6f, after = "opening.awake" }; // 조종대의 화면 둘과 단추판
            StoryWatch.Place Spot(string name, float x, float y, float z, float radius) => new StoryWatch.Place { name = name, on = ship.transform, at = ShipAssembler.Local(x, y, z), radius = radius };
            watch.places = new[]
            {
                Panel("console.drive", -0.66f), Panel("console.comms", 0.12f), Panel("console.life", 0.78f),
                new StoryWatch.Place { name = "wasteland.seen", at = jungle, radius = 0f, angle = 28f, seconds = 1.2f, after = "opening.outside" },
                new StoryWatch.Place { name = "relay.reached", at = relay, radius = 22f },
                Spot("cryo.seen", 0f, 20f, ShipAssembler.UpperFloor + 1.4f, 2.8f), Spot("array", 3.5f, -17.6f, ShipAssembler.SternFloor + 1f, 1.6f),
            };

            // ---------- 통신 정비반: 수리한 뒤에는 교신 시도로 바뀐다 ----------
            var array = Child(inside, "Comms Array Panel", ShipAssembler.Local(3.5f, -17.6f, ShipAssembler.SternFloor + 0.95f), Quaternion.identity); array.gameObject.AddComponent<BoxCollider>().size = new Vector3(1f, 0.6f, 1f);
            var call = Child(array, "Call", Vector3.zero, Quaternion.identity).gameObject.AddComponent<StoryPoint>(); call.prompt = "개척단 호출"; call.lockedPrompt = "통신 어레이: 손상"; call.needs = new[] { "comms.repaired" }; call.raise = "comms.call"; call.rest = 60f;
            var repair = array.gameObject.AddComponent<StoryPoint>(); repair.prompt = "통신 어레이: 부품 교체"; repair.lockedPrompt = "통신 어레이: 교체 부품 필요"; repair.needs = new[] { "craft.made" }; repair.raise = "comms.repaired"; repair.then = call;

            // ---------- 함께 떨어진 개척선 조각: 우리 배의 통신을 고친 뒤 신호 증폭기를 떼어 내면 함선 통신에 바로 이어진다(STY-0007). 저장 파일 때문에 안쪽 이름은 relay 그대로 둔다 ----------
            GameObject bow = WreckPlacer.NearPiece(relay) ?? GameObject.Find(WreckPlacer.NearName); // 땅이 없는 검사 장면은 같은 이름의 상자를 쓴다
            if (bow != null) { var link = bow.AddComponent<StoryPoint>(); link.prompt = "신호 증폭기: 떼어 내기"; link.lockedPrompt = "신호 증폭기: 우주선 통신 어레이부터 고쳐야 한다"; link.donePrompt = "신호 증폭기: 떼어 냈음"; link.needs = new[] { "comms.repaired" }; link.raise = "relay.restored"; link.sound = "machine/power_on"; }

            // ---------- 줍는 기록과 첫 무기 ----------
            Physics.SyncTransforms();
            Log(inside, "log.mess", 1f, 12.85f, ShipAssembler.UpperFloor, 24f, 0.1f); Log(inside, "log.cryo", 2.3f, 19.9f, ShipAssembler.UpperFloor, -15f); Log(inside, "log.workshop", -2.1f, 12.7f, ShipAssembler.LowerFloor, 80f); // 식탁, 동면실 걸상, 정비실 걸상
            Armory(inside); if (FirstWeapon.Length > 0) Weapon(inside, FirstWeapon, 0f, 18.6f, ShipAssembler.LowerFloor, 75f, true);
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
            var cart = (GameObject)PrefabUtility.InstantiatePrefab(ShipAssembler.KitProp("cart"), parent); cart.name = "Armory Cart"; cart.transform.localPosition = ShipAssembler.Local(0f, 18.62f, ShipAssembler.LowerFloor + 0.03f); cart.transform.localRotation = Quaternion.identity; cart.transform.localScale = Vector3.one * .8f;
            foreach (var r in cart.GetComponentsInChildren<Renderer>()) { r.shadowCastingMode = ShadowCastingMode.Off; r.forceMeshLod = 0; } Physics.SyncTransforms();
        }

        /// <summary>가구 위에 물건 하나를 놓는다.</summary>
        internal static void Weapon(Transform parent, string id, float x, float y, float floor, float yaw, bool lay = false)
        {
            GameObject prefab = Resources.Load<GameObject>("Items/World/" + id); Vector3 from = parent.TransformPoint(ShipAssembler.Local(x, y, floor + 1.5f)); if (prefab == null || !Physics.Raycast(from, -parent.up, out RaycastHit hit, 1.6f, ~0, QueryTriggerInteraction.Ignore)) { Debug.LogWarning($"[Story] {id}: 놓지 못했다"); return; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent); go.transform.rotation = parent.rotation * Quaternion.Euler(0f, yaw, lay ? 90f : 0f); go.transform.position = hit.point; go.transform.position += Vector3.up * (hit.point.y + 0.01f - WeaponAssembler.BoundsOf(go.transform, null).min.y);
        }

        private static Material Glow(string name, Color color)
        {
            string path = $"{Dir}/{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m != null) return m;
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder("Assets/World", "Story");
            m = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit")); m.SetColor("_BaseColor", color); m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 2f); m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.One); m.SetFloat("_ZWrite", 0f);
            m.SetOverrideTag("RenderType", "Transparent"); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue = (int)RenderQueue.Transparent; AssetDatabase.CreateAsset(m, path); return m;
        }

        private static ParticleSystem Particles(Transform parent, string name, Vector3 at, Quaternion turn, Material mat, int max)
        {
            var ps = Child(parent, name, at, turn).gameObject.AddComponent<ParticleSystem>(); ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear); var m = ps.main; m.playOnAwake = false; m.loop = true; m.maxParticles = max; m.simulationSpace = ParticleSystemSimulationSpace.World;
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; r.renderMode = ParticleSystemRenderMode.Stretch; return ps;
        }

        /// <summary>계기판 불꽃: 스스로는 나오지 않고 Opening이 충격마다 튀긴다.</summary>
        private static ParticleSystem Sparks(Transform parent, string name, Vector3 at, Material mat)
        {
            var ps = Particles(parent, name, at, Quaternion.Euler(-60f, 0f, 0f), mat, 300); var m = ps.main; m.startLifetime = new ParticleSystem.MinMaxCurve(0.25f, 0.9f); m.startSpeed = new ParticleSystem.MinMaxCurve(1f, 4.5f); m.startSize = new ParticleSystem.MinMaxCurve(0.004f, 0.012f); m.gravityModifier = 1f;
            var e = ps.emission; e.enabled = false; var s = ps.shape; s.shapeType = ParticleSystemShapeType.Cone; s.angle = 42f; s.radius = 0.05f;
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.lengthScale = 1f; r.velocityScale = 0.035f; return ps;
        }

        /// <summary>창밖을 앞에서 뒤로 스쳐 가는 먼지와 불티. 안개에 묻히지 않게 창 바로 앞에서만 난다.</summary>
        private static ParticleSystem Rush(Transform parent, Vector3 at, Material mat)
        {
            var ps = Particles(parent, "Opening Rush", at, Quaternion.identity, mat, 600); var m = ps.main; m.startLifetime = 0.13f; m.startSpeed = 0f; m.startSize = new ParticleSystem.MinMaxCurve(0.02f, 0.08f); // 배의 뒤쪽(+Z)으로 흐른다
            var e = ps.emission; e.rateOverTime = 1100f; var s = ps.shape; s.shapeType = ParticleSystemShapeType.Box; s.scale = new Vector3(22f, 12f, 2f);
            var v = ps.velocityOverLifetime; v.enabled = true; v.space = ParticleSystemSimulationSpace.Local; v.x = new ParticleSystem.MinMaxCurve(0f, 0f); v.y = new ParticleSystem.MinMaxCurve(3f, 6f); v.z = new ParticleSystem.MinMaxCurve(38f, 55f);
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.lengthScale = 1f; r.velocityScale = 0.05f; return ps;
        }
    }
}
