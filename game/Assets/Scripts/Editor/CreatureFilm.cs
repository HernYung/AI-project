using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using RPG.Creatures;
using RPG.Player;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 생물의 걷기, 공격, 죽기를 실제 플레이에서 초당 60장으로 찍는다(생물 시험장, 진짜 AI와 이동). 폴더 RPG_SHOTS/film_이름, 종은 CREATURES(쉼표).
    /// 걷는 동안 발뼈가 땅에 닿아 있을 때 얼마나 미끄러지는지와 땅과의 높이도 잰다. 판정은 영상으로 한다.
    /// </summary>
    public static class CreatureFilm
    {
        [MenuItem("RPG/점검/생물 영상")] public static void Run() => RunIn("CreatureFilm", CreatureArenaBuilder.ScenePath);

        private static Camera cam; private static RenderTexture hdr, rt; private static Texture2D page; private static string dir; private static int frame; private static StringBuilder table; private static Creature who; private static string act;

        private static void Shoot()
        {
            cam.Render(); Graphics.Blit(hdr, rt); var old = RenderTexture.active; RenderTexture.active = rt; page.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{++frame:D5}.jpg", page.EncodeToJPG(90));
            if (who != null) { Vector3 p = who.transform.position; table.AppendLine($"{frame},{act},{who.Now},{who.Mover.Speed:F2},{p.x:F3},{p.y:F3},{p.z:F3}"); } // 장마다 빠르기와 자리(검수용)
        }

        internal static IEnumerator Script()
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(to)) to = Path.GetFullPath("Temp/Film"); string[] ids = (Environment.GetEnvironmentVariable("CREATURES") ?? "hive_runner,hive_spitter,hive_siege").Split(',');
            cam = new GameObject("Film").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.fieldOfView = 42f; cam.enabled = false; hdr = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); rt = new RenderTexture(1280, 720, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr; page = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            PlayerHealth me = PlayerHealth.I; /* 이동 코드를 끄면 사람이 땅에 내려앉지 못한다 */ me.maxHealth = 1e6f; me.regenPerSecond = 0f; me.Heal(1e6f); foreach (Creature c in CreatureWorld.All.ToArray()) Object.Destroy(c.gameObject); StepFilm.Dress(); Time.captureDeltaTime = 1f / 60f; Creature.ShowNumbers = false; // 숫자는 시험장에서만
            foreach (string id in ids)
            {
                CreatureData d = CreatureAssembler.Load(id); if (d == null || d.prefab == null || AssetDatabase.GetAssetPath(d.prefab).StartsWith(CreatureStandIn.Dir)) { Report($"{id}: 진짜 모델이 있다", false); continue; }
                dir = $"{to}/film_{id}"; if (Directory.Exists(dir)) Directory.Delete(dir, true); Directory.CreateDirectory(dir); frame = 0; table = new StringBuilder("장,장면,상태,빠르기,x,y,z\n"); float big = Mathf.Max(d.length, d.height); Vector3 spot = new Vector3(-180f, 0f, -120f);

                // ---------- 걷기: 어슬렁거리다가, 소리가 난 곳으로 빨리 간다. 카메라는 옆에서 나란히 간다(땅의 줄로 미끄러짐을 본다) ----------
                Marks(spot); int shotAt = frame; Creature one = null; float aside = Mathf.Max(big * 1.05f + .5f, d.height * 1.9f);
                string[] parts = (Environment.GetEnvironmentVariable("FILM_PARTS") ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries); bool Wanted(string p) => parts.Length == 0 || parts.Contains(p);
                foreach (string scene in new[] { "서기", "서기 앞", "걷기", "걷기 앞", "빠른 걸음", "빠른 걸음 앞", "달리기", "달리기 앞", "비탈", "방향 바꾸기" })
                {
                    if (!Wanted(scene)) continue;
                    bool front = scene.EndsWith(" 앞"); string part = front ? scene.Substring(0, scene.Length - 2) : scene;
                    bool hill = part == "비탈"; Vector3 begin = hill ? CreatureArenaBuilder.Hills - Vector3.right * 24f : spot - Vector3.right * 12f; if (CreatureWorld.Ground(begin, 60f, 80f, out RaycastHit soil)) begin = soil.point; Stand((hill ? begin : spot) - Vector3.right * 45f - Vector3.forward * 30f); /* 사람이 멀면 생물은 멈춰 쉰다 */ one = CreatureWorld.Spawn(d, begin, 90f); yield return .3f;
                    if (part == "걷기") { one.Settle(begin + Vector3.right * 60f, 0); float until = Time.time + 15f; while (Time.time < until && (one.Now != Creature.State.Wander || one.Mover.Speed < d.walkSpeed * .9f)) yield return null; }
                    else if (part == "달리기") { Stand(begin + Vector3.right * 48f); one.Rally(me.transform.position); float until = Time.time + 3f; while (Time.time < until && one.Mover.Speed < d.runSpeed * .85f) yield return null; }
                    else if (part != "서기") one.Hear(begin + Vector3.right * 40f, 1f);
                    who = one; act = scene; if (part == "서기") ShadowCheck.Feet($"{id}, {scene}", one.transform, true); shotAt = frame; string was = one.Now.ToString(); float top = 0f, begun = Time.time, long_ = part == "달리기" ? Mathf.Clamp(34f / d.runSpeed, 2.5f, 5f) : 5f; Vector3 beside = Vector3.zero; bool turned = false;
                    for (float end = Time.time + long_; Time.time < end && one != null;)
                    {
                        yield return null; if (part == "방향 바꾸기" && !turned && Time.time - begun > 1.6f) { turned = true; one.Hear(one.transform.position - Vector3.right * 20f + Vector3.forward * 22f, 1f); }
                        Vector3 at0 = one.transform.position, face = part == "방향 바꾸기" ? Vector3.right : one.Mover.Heading, wantSide = (front ? (face + Vector3.Cross(Vector3.up, face) * .25f).normalized * (aside * 1.15f) : Vector3.Cross(Vector3.up, face) * aside) + Vector3.up * (big * .16f + .2f); beside = beside == Vector3.zero ? wantSide : Vector3.Lerp(beside, wantSide, .05f); Vector3 eye0 = at0 + beside; if (CreatureWorld.Ground(eye0, 6f, 12f, out RaycastHit below)) eye0.y = Mathf.Max(eye0.y, below.point.y + .25f); cam.transform.position = eye0; cam.transform.LookAt(at0 + Vector3.up * d.height * .34f); Shoot(); top = Mathf.Max(top, one.Mover.Speed);
                    }
                    Debug.Log($"[Film] {id} {scene}: {was}, 장 {shotAt + 1}~{frame}, 가장 빠를 때 {top:F2}m/s"); if (one != null) Object.Destroy(one.gameObject); yield return .2f;
                }

                // ---------- 공격: 앞에 선 플레이어를 알아채고 친다. 카메라는 옆에서 따라간다 ----------
                if (Wanted("공격"))
                {
                float gap = id == "hive_spitter" ? 16f : big * .8f + 6f; one = CreatureWorld.Spawn(d, spot, 90f); yield return .3f; Stand(one.transform.position + Vector3.right * gap); one.Rally(me.transform.position); who = one; act = "공격"; shotAt = frame; var kinds = new HashSet<string>(); int hits = 0; float life = me.Health; Vector3 eye = Vector3.zero, look = Vector3.zero;
                for (float end = Time.time + 12f; Time.time < end && one != null && !one.Dead;)
                {
                    yield return null; Vector3 a = one.transform.position, b = me.transform.position, c = a + Vector3.ClampMagnitude(b - a, big * .5f), away = Vector3.Cross(Vector3.up, (b - a).normalized); float wide = big * 1.7f + 1f; Vector3 wantEye = c + away * wide + Vector3.up * (big * .3f + .5f), wantLook = c + Vector3.up * d.height * .4f; if (eye == Vector3.zero) { eye = wantEye; look = wantLook; } eye = Vector3.Lerp(eye, wantEye, .05f); look = Vector3.Lerp(look, wantLook, .08f); cam.transform.position = eye; cam.transform.LookAt(look); Shoot();
                    kinds.Add(one.Now.ToString()); if (me.Health < life - .5f) { hits++; } life = me.Health;
                }
                Debug.Log($"[Film] {id} 공격: 장 {shotAt + 1}~{frame}, 상태 {string.Join("·", kinds)}, 플레이어가 맞은 순간 {hits}번"); Report($"{id}: 공격한다", kinds.Contains("Attack")); ShadowCheck.Feet($"{id}, 공격 끝", one.transform, true); ShadowCheck.Feet("옆에 선 사람", me.GetComponentInChildren<RPG.FirstPerson.PlayerBody>().transform.Find("Body"), false);
                }

                // ---------- 맞기: 죽지 않을 만큼 앞, 옆, 뒤에서 한 번씩 ----------
                if (Wanted("맞기"))
                {
                    if (one != null) Object.Destroy(one.gameObject); Stand(spot - Vector3.right * 45f); one = CreatureWorld.Spawn(d, spot, 90f); yield return .3f; who = one; act = "맞기"; shotAt = frame; Vector3 at = one.transform.position; cam.transform.position = at + Vector3.back * (big * 1.7f + 1f) + Vector3.up * (big * .35f + .4f); cam.transform.LookAt(at + Vector3.up * d.height * .3f);
                    foreach (Vector3 from in new[] { Vector3.left, Vector3.forward, Vector3.right }) { one.TakeDamage(new DamageInfo { amount = d.health * .12f, type = DamageType.Pierce, point = one.body.Chest, direction = from }); for (int i = 0; i < 90 && one != null; i++) { yield return null; Shoot(); } }
                    Debug.Log($"[Film] {id} 맞기: 장 {shotAt + 1}~{frame}");
                }

                // ---------- 죽기 ----------
                if (Wanted("죽기")) foreach (int hand in new[] { 1, -1 }) // 다리 쪽과 등 쪽을 다 본다
                {
                    if (one == null || one.Dead) { one = CreatureWorld.Spawn(d, spot, 90f); yield return .3f; } Vector3 at = one.transform.position, side = Vector3.Cross(Vector3.up, one.Mover.Heading) * hand; cam.transform.position = hand > 0 ? at + side * (big * 1.7f + 1f) + Vector3.up * (big * .35f + .4f) : at + (side + one.Mover.Heading).normalized * (big * 1.5f + 1f) + Vector3.up * Mathf.Max(1.65f, big * .5f); /* 첫 번은 옆, 둘째는 비스듬히 앞의 사람 눈높이 */ cam.transform.LookAt(at + Vector3.up * d.height * (hand > 0 ? .3f : .15f)); who = one; act = "죽기"; ShadowCheck.Feet($"{id}, 죽기 전", one.transform, true); shotAt = frame;
                    for (int i = 0; i < 40; i++) { yield return null; Shoot(); } one.TakeDamage(new DamageInfo { amount = 1e6f, type = DamageType.Blast, point = one.body.Chest, direction = one.Mover.Heading * -1f }); bool dead = one.Dead; for (int i = 0; i < 300 && one != null; i++) { yield return null; Shoot(); }
                    Debug.Log($"[Film] {id} 죽기 {(hand > 0 ? "옆" : "비스듬히 앞")}: 장 {shotAt + 1}~{frame}"); Report($"{id}: 죽는다", dead); if (one != null) Object.Destroy(one.gameObject); Stand(spot - Vector3.right * 45f); yield return .3f;
                }
                if (one != null) Object.Destroy(one.gameObject); who = null; File.WriteAllText($"{dir}/speed.csv", table.ToString(), new UTF8Encoding(true));
            }
            Time.captureDeltaTime = 0f; Object.Destroy(cam.gameObject); hdr.Release(); rt.Release();
        }

        /// <summary>발이 미끄러지는지 보이게 땅에 0.5m마다 줄을 긋는다.</summary>
        private static void Marks(Vector3 spot)
        {
            if (GameObject.Find("FilmMarks") != null) return; var root = new GameObject("FilmMarks"); var m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(.32f, .28f, .22f) };
            for (int i = -60; i <= 160; i++) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.Destroy(g.GetComponent<Collider>()); g.transform.SetParent(root.transform); g.transform.position = new Vector3(spot.x + i * .5f, spot.y + .002f, spot.z); g.transform.localScale = new Vector3(i % 2 == 0 ? .05f : .025f, .006f, 14f); g.GetComponent<MeshRenderer>().sharedMaterial = m; }
        }
    }
}
