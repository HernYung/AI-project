using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 부품과 재료 50개를 1m, 3m, 8m, 15m에서(로봇 10종은 1m, 5m, 15m, 30m) 게임과 같은 화각과 해상도로 찍어, 거리별로 줄인 모양과 원래 모양을 나란히 본다(왼쪽이 줄인 것). 재생하지 않고 장면도 저장하지 않는다.
    /// 명령줄: -executeMethod RPG.EditorTools.PartsLodShots.Run 또는 RunRobots (사진 폴더 RPG_SHOTS)
    /// </summary>
    public static class PartsLodShots
    {
        private const int W = 1920, H = 1080, Tile = 200, Rows = 10; private static float[] Far;

        [MenuItem("RPG/점검/부품 거리별 모양")]
        public static void Run() => Do(Directory.GetFiles("Assets/Resources/Items/World", "*.prefab").Where(n => { string f = Path.GetFileName(n); return f.StartsWith("part_") || f.StartsWith("mat_"); }).ToArray(), "parts_lod", false, 1f, 3f, 8f, 15f);
        [MenuItem("RPG/점검/로봇 거리별 모양")]
        public static void RunRobots() => Do(Directory.GetDirectories($"{WeaponAssembler.Gear}/robots").Select(d => $"{d}/machines/{Path.GetFileName(d)}.prefab").Where(File.Exists).Where(p => !p.Contains("bot_sentry") && !p.Contains("mech_loader")).ToArray(), "robots_lod", true, 1f, 5f, 15f, 30f);

        private static void Do(string[] paths, string tag, bool skin, params float[] far)
        {
            Far = far; int code = 0; try { Shoot(paths.Select(p => p.Replace('\\', '/')).OrderBy(p => p, StringComparer.Ordinal).ToArray(), tag, skin); } catch (Exception e) { Debug.LogException(e); code = 1; }
            if (Application.isBatchMode) RunMany.Exit(code);
        }

        /// <summary>skin: 거리를 몸 가운데가 아니라 겉에서 잰다(큰 것).</summary>
        private static void Shoot(string[] ids, string tag, bool skin)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.Combine(Path.GetTempPath(), "rpg_shots"); Directory.CreateDirectory(dir);
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); CheckKit.Box("Ground", new Vector3(0f, -.5f, 0f), new Vector3(100f, 1f, 100f), new Color32(104, 96, 84, 255));
            var cam = new GameObject("Eye").AddComponent<Camera>(); cam.fieldOfView = 70f; cam.nearClipPlane = .05f; var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 }; var ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var read = new Texture2D(W, H, TextureFormat.RGB24, false); cam.targetTexture = hdr; cam.aspect = W / (float)H; hdr.hideFlags = ldr.hideFlags = read.hideFlags = HideFlags.HideAndDontSave; // 쪽마다 안 쓰는 자산을 치울 때 함께 지워지지 않게
            int sheets = 0; Debug.Log($"[PartsLod] 품질 {QualitySettings.names[QualitySettings.GetQualityLevel()]}, lodBias {QualitySettings.lodBias}, meshLodThreshold {QualitySettings.meshLodThreshold}");
            for (int from = 0; from < ids.Length; from += Rows)
            {
                var sheet = new Texture2D(Far.Length * 2 * Tile, Rows * Tile, TextureFormat.RGB24, false); sheet.SetPixels32(new Color32[sheet.width * sheet.height]);
                for (int row = 0; row < Rows && from + row < ids.Length; row++)
                {
                    string id = Path.GetFileNameWithoutExtension(ids[from + row]); var g = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(ids[from + row])); Bounds b = WeaponAssembler.BoundsOf(g.transform, null); g.transform.position -= new Vector3(b.center.x, b.min.y, b.center.z); b = WeaponAssembler.BoundsOf(g.transform, null);
                    var skins = g.GetComponentsInChildren<MeshRenderer>(); int most = skins.Max(r => r.GetComponent<MeshFilter>().sharedMesh.lodCount); var levels = new GameObject[most]; for (int l = 0; l < most; l++) { levels[l] = Object.Instantiate(g); foreach (MeshRenderer r in levels[l].GetComponentsInChildren<MeshRenderer>()) r.forceMeshLod = (short)Mathf.Min(l, r.GetComponent<MeshFilter>().sharedMesh.lodCount - 1); levels[l].SetActive(false); } // 단계마다 따로 둔다: 한 프레임 안에서 단계를 바꾸면 그림에 안 먹을 수 있다
                    int Faces(int level) => skins.Sum(r => { Mesh m = r.GetComponent<MeshFilter>().sharedMesh; int l = Mathf.Min(level, m.lodCount - 1), n = 0; for (int s = 0; s < m.subMeshCount; s++) n += (int)m.GetLod(s, l).indexCount / 3; return n; });
                    var say = new List<string>(); for (int f = 0; f < Far.Length; f++)
                    {
                        Vector3 look = new Vector3(.62f, .42f, 1f).normalized; cam.transform.position = b.center + look * (Far[f] + (skin ? b.extents.magnitude * .8f : 0f)); float away = (cam.transform.position - b.center).magnitude; cam.transform.LookAt(b.center); int half = Mathf.Clamp(Mathf.CeilToInt(b.extents.magnitude * 1.05f / (away * Mathf.Tan(35f * Mathf.Deg2Rad)) * H / 2f), 8, H / 2 - 1);
                        Color[] Snap(int level) { g.SetActive(level < 0); for (int i = 0; i < most; i++) levels[i].SetActive(i == level); cam.Render(); Graphics.Blit(hdr, ldr); RenderTexture.active = ldr; read.ReadPixels(new Rect(W / 2 - half, H / 2 - half, half * 2, half * 2), 0, 0); RenderTexture.active = null; return read.GetPixels(0, 0, half * 2, half * 2); }
                        float Gap(Color[] a, Color[] c) { float sum = 0f; for (int i = 0; i < a.Length; i++) sum += Mathf.Abs(a[i].r - c[i].r) + Mathf.Abs(a[i].g - c[i].g) + Mathf.Abs(a[i].b - c[i].b); return sum / a.Length / 3f; }
                        Color[] now = Snap(-1), full = Snap(0); int best = 0; float near = 9f; for (int l = 0; l < most; l++) { float d = Gap(now, Snap(l)); if (d < near - 1e-6f) { near = d; best = l; } } // 어느 단계로 그렸는지: 단계를 못 박은 사진과 같은 것
                        say.Add($"{Far[f]:F0}m 단계 {best} 면 {Faces(best)} 차이 {Gap(now, full) * 255f:F2} (끝 단계 {Gap(Snap(most - 1), full) * 255f:F2})"); foreach (var (px, side) in new[] { (now, 0), (full, 1) }) for (int y = 0; y < Tile; y++) for (int x = 0; x < Tile; x++) sheet.SetPixel((f * 2 + side) * Tile + x, (Rows - 1 - row) * Tile + y, x == 0 || y == 0 ? Color.black : px[y * half * 2 / Tile * (half * 2) + x * half * 2 / Tile]);
                    }
                    Debug.Log($"[PartsLod] {from / Rows}-{row} {id}: 단계 {most}, 면 {Faces(0)} | {string.Join(" | ", say)}"); Object.DestroyImmediate(g); foreach (GameObject x in levels) Object.DestroyImmediate(x);
                }
                sheet.Apply(); File.WriteAllBytes($"{dir}/{tag}_{sheets++}.jpg", sheet.EncodeToJPG(92)); Object.DestroyImmediate(sheet); EditorUtility.UnloadUnusedAssetsImmediate();
            }
            Debug.Log($"[PartsLod] 끝 {ids.Length}개, 모음 {sheets}장"); EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        }
    }
}
