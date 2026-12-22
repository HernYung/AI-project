using RPG.Growth;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>시술 캡슐의 임시 모델을 상자와 원통으로 만든다. 진짜 모델이 생기면 이 파일 대신 그 물체에 GrowthCapsule을 붙이고 seat와 lid를 잇는다. 폭 1.5m, 깊이 1.4m, 높이 2.6m, 앞은 +Z.</summary>
    public static class GrowthCapsuleMaker
    {
        public static GrowthCapsule Make(Transform parent, Vector3 at, Quaternion turn)
        {
            var root = new GameObject("GrowthCapsule").transform; root.SetParent(parent, false); root.SetLocalPositionAndRotation(at, turn);
            Material dark = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f), plate = WeaponRangeBuilder.Mat("Plate", new Color32(150, 146, 134, 255), .35f), light = Ship("EmitCyan") ?? plate, glass = Ship("Glass");
            Shape("Base", root, PrimitiveType.Cube, new Vector3(0, .09f, 0), new Vector3(1.5f, .18f, 1.4f), dark, true); Shape("Back", root, PrimitiveType.Cube, new Vector3(0, 1.3f, -.58f), new Vector3(1.3f, 2.3f, .24f), plate, true); Shape("Top", root, PrimitiveType.Cube, new Vector3(0, 2.46f, 0), new Vector3(1.5f, .28f, 1.4f), dark, true);
            foreach (int s in new[] { -1, 1 })
            {
                Shape("Wall", root, PrimitiveType.Cube, new Vector3(s * .65f, 1.25f, -.12f), new Vector3(.2f, 2.2f, 1.1f), plate, true); Shape("Pipe", root, PrimitiveType.Cylinder, new Vector3(s * .5f, 1.25f, -.42f), new Vector3(.09f, 1.08f, .09f), dark, false);
                Shape("Strip", root, PrimitiveType.Cube, new Vector3(s * .54f, 1.35f, .3f), new Vector3(.02f, 1.5f, .04f), light, false); Shape("Clamp", root, PrimitiveType.Cube, new Vector3(s * .68f, .5f, .35f), new Vector3(.22f, .3f, .3f), dark, false);
            }
            Shape("Bed", root, PrimitiveType.Cube, new Vector3(0, 1.1f, -.42f), new Vector3(.6f, 1.7f, .1f), dark, false);
            Transform lid = new GameObject("Lid").transform; lid.SetParent(root, false); lid.localPosition = new Vector3(-.6f, 1.25f, .5f); Material front = glass != null ? glass : plate; // 뚜껑은 왼쪽 경첩에서 열린다
            if (glass != null) Shape("Glass", lid, PrimitiveType.Cube, new Vector3(.6f, .15f, 0), new Vector3(1f, 1.7f, .03f), front, false); foreach (float y in new[] { -.95f, 1.05f }) Shape("Frame", lid, PrimitiveType.Cube, new Vector3(.6f, y, 0), new Vector3(1.2f, .14f, .08f), dark, false); foreach (float x in new[] { .06f, 1.14f }) Shape("Frame", lid, PrimitiveType.Cube, new Vector3(x, .05f, 0), new Vector3(.12f, 2.1f, .08f), dark, false);
            Transform seat = new GameObject("Seat").transform; seat.SetParent(root, false); seat.localPosition = new Vector3(0, .2f, -.05f); var fill = root.gameObject.AddComponent<BoxCollider>(); fill.center = new Vector3(0f, 1.25f, -.05f); fill.size = new Vector3(1.1f, 2.14f, .8f); /* 안을 채워 걸어 들어가 끼지 않고, 앞에 서서 보면 바로 잡힌다 */ var c = root.gameObject.AddComponent<GrowthCapsule>(); c.seat = seat; c.lid = lid; return c;
        }

        private static Material Ship(string name) => AssetDatabase.LoadAssetAtPath<Material>($"Assets/World/Props/ship/M_{name}.mat");
        private static void Shape(string name, Transform parent, PrimitiveType type, Vector3 at, Vector3 size, Material mat, bool solid)
        {
            var g = GameObject.CreatePrimitive(type); g.name = name; g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = mat; if (!solid) Object.DestroyImmediate(g.GetComponent<Collider>());
        }
    }
}
