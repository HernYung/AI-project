using RPG.Machines;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>시험용 포탑을 코드로 만든다. 겨누고 쏘는 일은 GunTurret이 그대로 한다. 진짜 포탑 프리팹이 생기면 AbilityUser.turretPrefab에 넣고 이것은 쓰지 않는다.</summary>
    public class PlacedTurret : MonoBehaviour
    {
        private MotionData motionData;
        private WeaponData gun;
        private Material steel, dark;

        public static GameObject Make(Vector3 at, Quaternion turn, float damage, float range)
        {
            var root = new GameObject("PlacedTurret"); root.SetActive(false); var own = root.AddComponent<PlacedTurret>(); own.steel = Paint(new Color(0.36f, 0.36f, 0.32f), 0.4f); own.dark = Paint(new Color(0.12f, 0.12f, 0.12f), 0.5f);
            Transform r = root.transform; for (int i = 0; i < 3; i++) { Transform leg = Block("Leg", r, Vector3.zero, new Vector3(0.09f, 0.75f, 0.09f), own.dark, false).transform; leg.localRotation = Quaternion.Euler(0f, i * 120f, 0f) * Quaternion.Euler(-32f, 0f, 0f); leg.localPosition = Quaternion.Euler(0f, i * 120f, 0f) * new Vector3(0f, 0.3f, -0.22f); }
            Block("Post", r, new Vector3(0f, 0.55f, 0f), new Vector3(0.24f, 0.4f, 0.24f), own.steel, true);

            // PartMotion은 부품의 z를 위로, y를 왼쪽으로 놓은 축에서 돌린다(Blender 모델 축). 모양은 바로 세운 채 붙인다
            Transform yaw = Pivot("Yaw", r, r, new Vector3(0f, 0.78f, 0f), Quaternion.Euler(-90f, 0f, 0f)), pitch = Pivot("Pitch", yaw, r, new Vector3(0f, 0.95f, 0f), Quaternion.LookRotation(Vector3.forward, Vector3.left));
            Part("Cradle", yaw, r, new Vector3(0f, 0.84f, 0f), new Vector3(0.42f, 0.12f, 0.3f), own.steel); Part("Side", yaw, r, new Vector3(0.19f, 0.95f, 0f), new Vector3(0.05f, 0.2f, 0.22f), own.dark); Part("Side", yaw, r, new Vector3(-0.19f, 0.95f, 0f), new Vector3(0.05f, 0.2f, 0.22f), own.dark);
            Part("Body", pitch, r, new Vector3(0f, 0.97f, 0f), new Vector3(0.28f, 0.2f, 0.5f), own.steel); Part("Barrel", pitch, r, new Vector3(0f, 0.97f, 0.45f), new Vector3(0.07f, 0.07f, 0.5f), own.dark); Transform muzzle = Pivot("Muzzle", pitch, r, new Vector3(0f, 0.97f, 0.72f), Quaternion.identity);

            own.motionData = ScriptableObject.CreateInstance<MotionData>(); own.motionData.parts = new[] { Rest(yaw), Rest(pitch) }; own.gun = ScriptableObject.CreateInstance<WeaponData>(); WeaponData g = own.gun;
            g.id = g.displayName = "시험용 포탑"; g.mode = FireMode.Auto; g.damage = damage; g.rpm = 300f; g.speed = 850f; g.range = range; g.spreadAim = 0.7f; g.loudness = 0.6f;
            var motion = root.AddComponent<PartMotion>(); motion.data = own.motionData; motion.parts = new[] { yaw, pitch }; motion.points = new[] { muzzle };
            var t = root.AddComponent<GunTurret>(); t.motion = motion; t.gun = g; t.muzzles = new[] { muzzle }; t.yaw = 0; t.pitch = 1; t.muzzleAt = new Vector3(0f, 0.02f, 0.72f); r.SetPositionAndRotation(at, turn); root.SetActive(true); return root;
        }

        private static Material Paint(Color c, float metal) { var m = new Material(Shader.Find("Universal Render Pipeline/Lit")); m.SetColor("_BaseColor", c); m.SetFloat("_Metallic", metal); m.SetFloat("_Smoothness", 0.35f); return m; }
        private static MotionPart Rest(Transform t) => new MotionPart { name = t.name, pos = t.localPosition, rot = t.localRotation, scale = Vector3.one, move = Quaternion.identity, unit = 1f };
        /// <summary>뿌리(원점에 바로 선 상태) 기준 자리와 방향으로 놓은 축.</summary>
        private static Transform Pivot(string name, Transform parent, Transform root, Vector3 at, Quaternion turn) { Transform t = new GameObject(name).transform; t.SetPositionAndRotation(root.TransformPoint(at), root.rotation * turn); t.SetParent(parent, true); return t; }
        private static void Part(string name, Transform parent, Transform root, Vector3 at, Vector3 size, Material m) => Block(name, root, at, size, m, false).transform.SetParent(parent, true);

        private static GameObject Block(string name, Transform parent, Vector3 at, Vector3 size, Material m, bool solid)
        {
            GameObject g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = name; g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = m; if (!solid) { Collider c = g.GetComponent<Collider>(); c.enabled = false; Destroy(c); } return g;
        }

        /// <summary>날아가던 총알이 아직 수치를 읽으므로 조금 뒤에 지운다.</summary>
        private void OnDestroy() { Destroy(gun, 2f); Destroy(motionData, 2f); Destroy(steel); Destroy(dark); }
    }
}
