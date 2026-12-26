using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Player;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>사람이 평지, 계단, 경사로를 걷고 뛰고 멈추는 연속 장면(초당 60장)과 장마다의 발 높이, 몸을 내린 거리. 사진 폴더는 RPG_SHOTS 아래 film_steps.</summary>
    public static class StepFilm
    {
        [MenuItem("RPG/점검/사람 발 영상")] public static void Run() => RunIn("StepFilm", CreatureArenaBuilder.ScenePath);

        /// <summary>1인칭 몸에는 머리가 없다(눈앞을 가리지 않게). 밖에서 찍을 때만 온몸 모형의 헬멧을 목에 씌우고 눈앞의 헬멧 테두리를 끈다.</summary>
        internal static void Dress()
        {
            PlayerBody body = Man.GetComponentInChildren<PlayerBody>(); Transform root = body.transform.Find("Body"), neck = Bone(root, "Neck"); if (Man.GetComponentInChildren<Visor>() is Visor v) v.enabled = false; if (neck.Find("Outside Helmet") != null) return;
            GameObject full = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>("Assets/World/Characters/suit_player/suit_player.fbx")); Transform from = Bone(full.transform, "Neck"); var skin = full.GetComponentsInChildren<Renderer>().First(r => r.name == "Helmet"); Mesh mesh; Matrix4x4 place;
            if (skin is SkinnedMeshRenderer s) { mesh = new Mesh(); s.BakeMesh(mesh, true); place = s.transform.localToWorldMatrix; } else { mesh = skin.GetComponent<MeshFilter>().sharedMesh; place = skin.transform.localToWorldMatrix; }
            Matrix4x4 local = from.worldToLocalMatrix * place; var g = new GameObject("Outside Helmet"); g.transform.SetParent(neck, false); g.transform.localPosition = local.GetColumn(3); g.transform.localRotation = local.rotation; g.transform.localScale = local.lossyScale; g.AddComponent<MeshFilter>().sharedMesh = mesh; var r2 = g.AddComponent<MeshRenderer>(); r2.sharedMaterials = root.GetComponentsInChildren<SkinnedMeshRenderer>().First(k => k.name == "Mesh").sharedMaterials; r2.shadowCastingMode = ShadowCastingMode.Off; Object.Destroy(full);
        }
        private static Transform Bone(Transform root, string name) => root.GetComponentsInChildren<Transform>(true).First(t => t.name == name);

        internal static IEnumerator Script()
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"), dir = (string.IsNullOrEmpty(to) ? Path.GetFullPath("Temp/Film") : to) + "/film_steps"; if (Directory.Exists(dir)) Directory.Delete(dir, true); Directory.CreateDirectory(dir);
            var cam = new GameObject("Film").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.fieldOfView = 34f; cam.enabled = false; var hdr = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(1280, 720, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr; var page = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            PlayerHealth me = PlayerHealth.I; me.maxHealth = 1e6f; me.Heal(1e6f); foreach (Creature c in CreatureWorld.All.ToArray()) Object.Destroy(c.gameObject); Vector3 spot = new Vector3(-180f, 0f, -120f); if (CreatureWorld.Ground(spot, 60f, 80f, out RaycastHit soil)) spot = soil.point;
            var stone = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(.45f, .44f, .42f) }; GameObject Box(Vector3 at, Vector3 size, float tilt = 0f) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.transform.SetPositionAndRotation(at, Quaternion.Euler(tilt, 0f, 0f)); g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = stone; return g; }
            // 계단: 높이 18cm, 디딤 30cm, 열 단(1.8m)을 올라 평평한 곳을 지나 내려간다. 경사로: 25도로 오르고 내린다
            Vector3 stairs = spot + new Vector3(20f, 0f, 0f), ramp = spot + new Vector3(40f, 0f, 0f); for (int i = 1; i <= 10; i++) { float h = .18f * i; Box(stairs + new Vector3(0f, h / 2f, i * .3f), new Vector3(3f, h, .3f)); Box(stairs + new Vector3(0f, h / 2f, 8.3f - i * .3f + .3f), new Vector3(3f, h, .3f)); } Box(stairs + new Vector3(0f, .9f, 4.3f), new Vector3(3f, 1.8f, 2.3f));
            float up = Mathf.Sin(25f * Mathf.Deg2Rad) * 5f, along = Mathf.Cos(25f * Mathf.Deg2Rad) * 5f; Box(ramp + new Vector3(0f, up / 2f, along / 2f) + Quaternion.Euler(-25f, 0f, 0f) * Vector3.down * .1f, new Vector3(3f, .2f, 5f), -25f); Box(ramp + new Vector3(0f, up - .1f, along + 1f), new Vector3(3f, .2f, 2f)); Box(ramp + new Vector3(0f, up / 2f, along * 1.5f + 2f) + Quaternion.Euler(25f, 0f, 0f) * Vector3.down * .1f, new Vector3(3f, .2f, 5f), 25f); Physics.SyncTransforms();
            yield return 1f; Dress(); PlayerBody body = Man.GetComponentInChildren<PlayerBody>(); Transform root = body.transform.Find("Body"); var skins = root.GetComponentsInChildren<SkinnedMeshRenderer>().Where(s => s.name == "Boots").ToArray(); Transform[] feet = { Bone(root, "Foot_L"), Bone(root, "Foot_R") }; var baked = new Mesh(); Time.captureDeltaTime = 1f / 60f; int frame = 0; var table = new StringBuilder("장,장면,사람높이,내린거리cm,왼발cm,오른발cm,빠르기\n"); Report("장화를 찾았다", skins.Length == 1);
            (float left, float right) Gaps()
            {
                float l = 9f, r = 9f; foreach (var s in skins) { s.BakeMesh(baked, true); foreach (Vector3 v in baked.vertices) { Vector3 p = s.transform.TransformPoint(v); bool isLeft = (p - feet[0].position).sqrMagnitude < (p - feet[1].position).sqrMagnitude; float now = isLeft ? l : r; if (p.y - Man.position.y > .5f || !Physics.Raycast(p + Vector3.up * .45f, Vector3.down, out RaycastHit h, 1.6f, ~(1 << Man.gameObject.layer) | 1, QueryTriggerInteraction.Ignore) || h.collider.transform.IsChildOf(Man)) continue; float g = p.y - h.point.y; if (g < now) { if (isLeft) l = g; else r = g; } } } return (l * 100f, r * 100f);
            }
            foreach (var (id, start, seconds, held) in new (string, Vector3, float, Key[])[] { ("평지 걷기", spot, 3f, new[] { Key.W }), ("평지 달리기", spot + Vector3.right * 6f, 2f, new[] { Key.W, Key.LeftShift }), ("계단 걷기", stairs + new Vector3(0f, 0f, -1.5f), 4f, new[] { Key.W }), ("계단 달리기", stairs + new Vector3(0f, 0f, -2.5f), 2.6f, new[] { Key.W, Key.LeftShift }), ("계단에 서기", stairs + new Vector3(0f, 0f, -.6f), .45f, new[] { Key.W }), ("경사로 걷기", ramp + new Vector3(0f, 0f, -1.5f), 4.5f, new[] { Key.W }), ("경사로 달리기", ramp + new Vector3(0f, 0f, -2.5f), 3f, new[] { Key.W, Key.LeftShift }) })
            {
                Press(); Stand(start); yield return .8f; Press(held); int first = frame + 1; float lastDrop = body.Drop, jump = 0f; Vector3 last = Man.position; var low = new List<float>(); float stop = id == "계단에 서기" ? 1f : .7f;
                for (float t = 0f; t < seconds + stop; t += 1f / 60f)
                {
                    if (t >= seconds) Press(); yield return null; Vector3 at = Man.position; cam.transform.position = at + new Vector3(5.2f, .9f, 0f); cam.transform.LookAt(at + Vector3.up * .8f); cam.Render(); Graphics.Blit(hdr, rt); RenderTexture.active = rt; page.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{++frame:D5}.jpg", page.EncodeToJPG(90));
                    var (l, r) = Gaps(); low.Add(Mathf.Min(l, r)); jump = Mathf.Max(jump, Mathf.Abs(body.Drop - lastDrop)); lastDrop = body.Drop; table.AppendLine($"{frame},{id},{at.y:F3},{body.Drop * 100f:F1},{l:F1},{r:F1},{(at - last).magnitude * 60f:F2}"); last = at;
                }
                low.Sort(); Debug.Log($"[Step] {id}: 장 {first}~{frame}, 낮은 발과 바닥 cm 가장 깊이 {low[0]:F1} 10% {low[low.Count / 10]:F1} 가운데 {low[low.Count / 2]:F1} 90% {low[low.Count * 9 / 10]:F1}, 내린 거리가 한 장에 바뀐 최대 {jump * 100f:F2}cm");
            }
            Press(); Time.captureDeltaTime = 0f; File.WriteAllText($"{dir}/steps.csv", table.ToString(), new UTF8Encoding(true));
            // 그림자에 머리가 있는지: 해를 40도로 두고 그림자를 위에서 찍는다
            Light sun = RenderSettings.sun; Quaternion turn = sun.transform.rotation; sun.transform.rotation = Quaternion.Euler(40f, 60f, 0f); Stand(spot, 60f); yield return 1f; Vector3 way = Vector3.ProjectOnPlane(sun.transform.forward, Vector3.up).normalized; cam.fieldOfView = 40f; cam.transform.position = Man.position + way * 1.2f + Vector3.up * 5f; cam.transform.rotation = Quaternion.LookRotation(Vector3.down, way); cam.Render(); Graphics.Blit(hdr, rt); RenderTexture.active = rt; page.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/head_shadow.jpg", page.EncodeToJPG(92)); sun.transform.rotation = turn;
            Report("영상을 찍었다", frame > 600, $"{frame}장");
        }
    }
}
