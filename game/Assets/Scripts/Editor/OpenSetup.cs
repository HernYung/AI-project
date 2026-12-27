using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Items;
using RPG.World;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>배 가구의 문과 서랍을 단다. tools/world/ship_open.py가 만든 ship_open.fbx·json을 따른다. ShipAssembler가 부른다.</summary>
    public static class OpenSetup
    {
        [Serializable] public class Sheet { public Furniture[] furniture; public Mats[] meshes; }
        [Serializable] public class Mats { public string name; public string[] mats; }
        [Serializable] public class Furniture { public string name; public Part[] parts; public ShelfView.Slot[] solid; }
        [Serializable] public class Part { public string mesh, kind, title; public Vector3 pos, face, faceSize; public int twin; public float amount, carry, maxLength; public ShelfView.Slot[] slots; }
        public static Sheet Load()
        {
            Sheet a = Read("ship_open"), b = Read("ship_open2"); return new Sheet { furniture = a.furniture.Concat(b.furniture).ToArray(), meshes = a.meshes.Concat(b.meshes).ToArray() }; Sheet Read(string n) => JsonUtility.FromJson<Sheet>(File.ReadAllText($"{ShipAssembler.Dir}/Source~/{n}.json"));
        }

        // 가구마다 들어 있을 만한 것 (id, 가장 많은 수). 무기와 탄은 넣지 않는다
        private static readonly Dictionary<string, (string id, int most)[]> Goods = new Dictionary<string, (string, int)[]>
        {
            ["사물함"] = new[] { ("water", 1), ("ration", 2), ("flares", 1), ("med_small", 1), ("oxygen", 1), ("tool_flashlight", 1) }, ["위 칸"] = new[] { ("med_small", 1), ("ration", 1), ("syringe", 1), ("data_card", 1) },
            ["침대 밑 서랍"] = new[] { ("ration", 1), ("water", 1), ("data_card", 1), ("med_small", 1) }, ["작업대 서랍"] = new[] { ("part_boltbox", 1), ("syringe", 1), ("data_card", 2) },
            ["수레 서랍"] = new[] { ("part_boltbox", 1), ("syringe", 1), ("data_card", 1) }, ["조리대 아래 칸"] = new[] { ("water", 2), ("ration", 2) }, ["찬장"] = new[] { ("ration", 2), ("water", 1) },
            ["보급 상자"] = new[] { ("ration", 3), ("water", 3), ("part_boltbox", 1), ("med_small", 1), ("syringe", 2), ("flares", 1) }, ["화물 문"] = new[] { ("mat_scrap", 1), ("mat_iron", 1), ("part_cables", 1), ("part_insulation", 1), ("fuel_can", 1) },
        };

        /// <summary>furniture(몸통이 놓인 자리)에 움직이는 부품을 단다. 부품 수를 돌려준다.</summary>
        public static int Fit(Transform t, string name, Sheet sheet, Dictionary<string, Mesh> meshes, Func<string, Material> mat, int seed)
        {
            Furniture f = sheet.furniture.FirstOrDefault(x => x.name == name); if (f == null) return 0; var rnd = new System.Random(seed); Vector3 S = t.localScale, inv = new Vector3(1f / S.x, 1f / S.y, 1f / S.z);
            Transform whole = t.Cast<Transform>().FirstOrDefault(c => c.name.StartsWith("Col.")); // 통짜 충돌 상자를 몸통 모양으로 나눈다
            for (int i = 0; i < f.solid.Length; i++) { Transform c = i == 0 && whole != null ? whole : Child($"Col.{name}{i}", t, Vector3.zero); c.localPosition = f.solid[i].at; c.localScale = f.solid[i].size; if (!c.TryGetComponent(out BoxCollider _)) c.gameObject.AddComponent<BoxCollider>(); }
            var made = new OpenPart[f.parts.Length]; for (int i = 0; i < f.parts.Length; i++)
            {
                Part p = f.parts[i]; bool slide = p.kind == "slide"; // 가구가 늘어나 있어도 문이 비틀리지 않게 배율을 풀고 돌린 뒤 다시 건다
                var frame = Child($"Open {i}", t, p.pos); frame.localScale = inv; var leaf = Child("Leaf", frame, Vector3.zero); var skin = Child("Skin", leaf, Vector3.zero); skin.localScale = S;
                Mesh m = meshes[p.mesh]; skin.gameObject.AddComponent<MeshFilter>().sharedMesh = m; var r = skin.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterials = sheet.meshes.First(x => x.name == p.mesh).mats.Select(mat).ToArray(); r.forceMeshLod = 0;
                Vector3 pos = Vector3.Scale(p.pos, S), lo = Vector3.Scale(m.bounds.min, S), hi = Vector3.Scale(m.bounds.max, S); if (slide) lo.z = hi.z - 0.1f;
                var touch = leaf.gameObject.AddComponent<BoxCollider>(); touch.center = (lo + hi) * 0.5f; touch.size = hi - lo;
                ShelfView view = null; if (p.slots.Length > 0)
                {
                var inside = Child("Inside", slide ? leaf : frame, Vector3.zero); var mouth = inside.gameObject.AddComponent<BoxCollider>(); Vector3 face = Vector3.Scale(p.face, S) - pos, size = Vector3.Scale(p.faceSize, S);
                if (slide) { float low = Mathf.Min(p.slots.Min(s => s.at.y) * S.y - pos.y, face.y - 0.02f); mouth.center = new Vector3(face.x, (low + face.y) * 0.5f, face.z); mouth.size = new Vector3(size.x, face.y - low, size.z); }
                else { mouth.center = face; mouth.size = Vector3.Max(size, Vector3.one * 0.01f); }
                mouth.enabled = false; var box = inside.gameObject.AddComponent<Storage>(); box.title = p.title; box.verb = "꺼내기"; box.limit = p.carry; box.maxLength = p.maxLength; box.startsWith = Pick(p.title, rnd);
                view = inside.gameObject.AddComponent<ShelfView>(); view.mouth = mouth; view.holder = inside; view.slots = p.slots.Select(s => new ShelfView.Slot { at = Vector3.Scale(s.at, S) - pos, size = Vector3.Scale(s.size, S) }).ToArray();
                }
                var part = leaf.gameObject.AddComponent<OpenPart>(); part.kind = slide ? OpenPart.Kind.Slide : p.kind == "flip" ? OpenPart.Kind.Flip : OpenPart.Kind.Hinge; part.label = slide || p.title.EndsWith("뚜껑") || p.title.EndsWith("문") ? p.title : p.title + " 문"; part.amount = slide ? p.amount * S.z : t.name == "locker.415" && i == 0 ? 82f : t.name == "wall_plain.750" && i == 2 ? -80f : p.amount; /* 옆벽에 붙은 문은 덜 연다 */ part.seconds = slide ? 0.45f : 0.6f; part.inside = view; made[i] = part;
            }
            for (int i = 0; i < made.Length; i++) if (f.parts[i].twin >= 0) made[i].twin = made[f.parts[i].twin];
            return f.parts.Length;
        }

        /// <summary>배를 다 꾸민 뒤: 앞에 다른 설비가 있어 못 여는 벽 뚜껑은 손잡이 없는 볼트 고정판으로 바꾸고, 여는 길이 짧은 문은 닿기 전까지만 연다.</summary>
        public static void Settle(GameObject ship)
        {
            var meshes = ShipAssembler.Meshes(); var skins = ship.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.enabled && r.GetComponent<MeshFilter>()?.sharedMesh != null).Select(r => (r, m: r.GetComponent<MeshFilter>().sharedMesh)).ToArray(); var points = new Dictionary<Mesh, (Vector3[] v, int[] t)>();
            Collider[] solid = ship.GetComponentsInChildren<Collider>(true).Where(c => c.name != "Solid" && !c.isTrigger).ToArray(); int sealedUp = 0, shorter = 0, free = 0;
            foreach (OpenPart p in ship.GetComponentsInChildren<OpenPart>(true).ToArray())
            {
                if (p.kind == OpenPart.Kind.Slide) continue; Transform own = p.transform.parent.parent; BoxCollider b = p.GetComponent<BoxCollider>(); bool wall = own.name.StartsWith("wall_"); float ok = Mathf.Abs(p.amount);
                // 문짝을 조금씩 돌려 다른 충돌체에 닿는 각을 찾는다. 닫혔을 때부터 닿아 있던 것은 옆 벽이다
                Collider[] mine = solid.Where(c => c != null && !c.transform.IsChildOf(own) && (c.bounds.center == Vector3.zero || c.bounds.SqrDistance(p.transform.position) < 9f)).ToArray(); Vector3 was = b.size; b.size = Vector3.Scale(was, new Vector3(.9f, .9f, .6f));
                bool Hits(Collider c, float a) { Quaternion q = p.transform.rotation * Quaternion.AngleAxis(a * Mathf.Sign(p.amount), p.kind == OpenPart.Kind.Hinge ? Vector3.up : Vector3.left); return Physics.ComputePenetration(b, p.transform.position, q, c, c.transform.position, c.transform.rotation, out _, out float deep) && deep > .003f; }
                var ahead = mine.Where(c => !Hits(c, 0f)).ToArray(); for (float a = 15f; a <= Mathf.Abs(p.amount); a += 5f) if (ahead.Any(c => Hits(c, a))) { ok = a - 6f; break; } b.size = was;
                bool cover = false; if (wall) // 뚜껑 앞면에 배관이나 상자가 얹혀 있는가
                {
                    Vector3 lo = b.center - was * .5f, hi = b.center + was * .5f; lo += new Vector3(.03f, .03f, 0f); hi -= new Vector3(.03f, .03f, 0f); lo.z = -.01f; hi.z = .16f; var box = new Bounds((lo + hi) * .5f, hi - lo);
                    foreach (var (r, m) in skins) { if (cover) break; if (r == null || r.transform.IsChildOf(own)) continue; Matrix4x4 k = p.transform.worldToLocalMatrix * r.transform.localToWorldMatrix; if (!Near(k, m.bounds, box)) continue; if (!points.TryGetValue(m, out var g)) points[m] = g = (m.vertices, m.triangles); cover = Cuts(k, g.v, g.t, box); }
                }
                if (wall && (cover || ok < 60f || own.localScale.x < .4f)) { Seal(p, own, meshes); sealedUp++; }
                else if (ok < Mathf.Abs(p.amount)) { p.amount = Mathf.Max(ok, 35f) * Mathf.Sign(p.amount); shorter++; } else free++;
            }
            Debug.Log($"[Ship] 문: 다 열림 {free}, 덜 열림 {shorter}, 볼트로 막은 벽 뚜껑 {sealedUp}");
        }

        private static void Seal(OpenPart p, Transform own, Dictionary<string, Mesh> meshes) { var f = p.GetComponentInChildren<MeshFilter>(); f.sharedMesh = meshes[f.sharedMesh.name.Substring(2) + "s"]; UnityEngine.Object.DestroyImmediate(p); }
        private static bool Near(Matrix4x4 k, Bounds b, Bounds box) { Vector3 c = k.MultiplyPoint3x4(b.center), e = b.extents, x = k.MultiplyVector(new Vector3(e.x, 0, 0)), y = k.MultiplyVector(new Vector3(0, e.y, 0)), z = k.MultiplyVector(new Vector3(0, 0, e.z)); return box.Intersects(new Bounds(c, 2f * new Vector3(Mathf.Abs(x.x) + Mathf.Abs(y.x) + Mathf.Abs(z.x), Mathf.Abs(x.y) + Mathf.Abs(y.y) + Mathf.Abs(z.y), Mathf.Abs(x.z) + Mathf.Abs(y.z) + Mathf.Abs(z.z)))); }
        private static bool Cuts(Matrix4x4 k, Vector3[] v, int[] t, Bounds box)
        {
            var w = new Vector3[v.Length]; for (int i = 0; i < v.Length; i++) w[i] = k.MultiplyPoint3x4(v[i]);
            for (int i = 0; i < t.Length; i += 3) for (int j = 0; j < 3; j++) { Vector3 a = w[t[i + j]], b = w[t[i + (j + 1) % 3]]; if (box.Contains(a)) return true; float far = (b - a).magnitude; if (far > 1e-4f && box.IntersectRay(new Ray(a, b - a), out float d) && d <= far) return true; }
            return false;
        }

        private static Transform Child(string name, Transform parent, Vector3 at) { var c = new GameObject(name).transform; c.SetParent(parent, false); c.localPosition = at; return c; }
        private static ItemAmount[] Pick(string title, System.Random rnd)
        {
            var L = new List<ItemAmount>(); foreach ((string id, int most) in Goods[title].OrderBy(_ => rnd.Next())) if (L.Count < 2 && rnd.NextDouble() < 0.4) { ItemData d = ItemBook.Find(id); if (d == null) throw new InvalidOperationException("가구에 넣을 물건이 없다: " + id); L.Add(new ItemAmount { item = d, count = 1 + rnd.Next(most) }); } return L.ToArray();
        }
    }
}
