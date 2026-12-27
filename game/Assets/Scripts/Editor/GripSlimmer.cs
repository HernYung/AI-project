using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 권총과 소총의 손잡이는 앞뒤 7cm, 너비 5cm로 구워져 장갑 낀 손가락이 다 감기지 않는다. 가져올 때 손잡이 둘레의 점만 축 쪽으로 당겨 5cm, 3.5cm로 줄인다.
    /// 방아쇠울과 몸통은 이어진 채 매끈하게 따라온다. 원본 FBX와 그림은 그대로다. 값을 고치면 GripSlimmer.Run으로 두 모델만 다시 가져온다.
    /// </summary>
    public class GripSlimmer : AssetPostprocessor
    {
        // 손잡이 축이 y = -45mm에서 지나는 앞뒤 자리, 기울기, 반 깊이, 앞뒤 배율, 너비 배율, 방아쇠울 높이 배율(손이 위로 올라붙게), 손잡이 길이 배율(뿌리 = 손잡이 윗면, 앞 +Z)
        private static readonly Dictionary<string, (float z, float slope, float half, float deep, float wide, float guard, float tall)> Grips = new Dictionary<string, (float, float, float, float, float, float, float)> { ["pistol_gauss"] = (-.016f, .31f, .036f, .74f, .70f, .74f, 1.10f), ["rifle_gauss"] = (-.014f, .27f, .036f, .74f, .68f, .78f, 1f) };

        private void OnPostprocessModel(GameObject root)
        {
            string id = Path.GetFileNameWithoutExtension(assetPath); if (!assetPath.Contains("/gear/arms/") || !Grips.TryGetValue(id, out var g)) return; var all = root.GetComponentsInChildren<Transform>(true); Vector3 At(string n) => all.First(t => t.name == n).position;
            Vector3 breech = At("P_Breech"), ahead = (At("P_Muzzle") - breech).normalized, up = Vector3.ProjectOnPlane(breech, ahead).normalized; Quaternion turn = Quaternion.Inverse(Quaternion.LookRotation(ahead, up)), back = Quaternion.Inverse(turn); var done = new HashSet<Mesh>(); int moved = 0;
            foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>(true))
            {
                Mesh m = f.sharedMesh; if (m == null || !done.Add(m)) continue; Vector3[] v = m.vertices; bool any = false;
                for (int i = 0; i < v.Length; i++)
                {
                    Vector3 p = turn * f.transform.TransformPoint(v[i]); float w = p.z - (g.z + g.slope * (p.y + .045f)), front = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(g.half - .004f, g.half + .010f, w)) * (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.074f, .088f, p.z))), inside = w > -g.half - .006f && w < g.half + .010f ? 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(g.half - .004f, g.half + .010f, w)) : 0f;
                    if (p.y < -.024f && front > 0f && p.y > -.105f) p.y = Mathf.Lerp(p.y, -.024f + (p.y + .024f) * g.guard, front); else if (p.y < -.050f) p.y = Mathf.Lerp(p.y, -.050f + (p.y + .050f) * g.tall, inside);
                    float low = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-.016f, -.040f, p.y)); if (low <= 0f) continue; float u = p.z - (g.z + g.slope * (p.y + .045f)), over = Mathf.Abs(u) - g.half, near = over <= 0f ? 1f : 1f - Mathf.SmoothStep(0f, 1f, over / .038f); if (near <= 0f) continue;
                    p.z -= (over <= 0f ? u * (1f - g.deep) : Mathf.Sign(u) * g.half * (1f - g.deep) * near) * low; p.x *= Mathf.Lerp(1f, g.wide, low * (over <= 0f ? 1f : 1f - Mathf.SmoothStep(0f, 1f, over / .012f))); v[i] = f.transform.InverseTransformPoint(back * p); any = true; moved++;
                }
                if (any) { m.vertices = v; m.RecalculateBounds(); }
            }
            Debug.Log($"[Grip] {id}: 손잡이 점 {moved}개를 당겼다");
        }

        public static void Run() { try { foreach (string id in Grips.Keys) AssetDatabase.ImportAsset($"{WeaponAssembler.Gear}/arms/{id}/{id}.fbx", ImportAssetOptions.ForceUpdate); RunMany.Exit(0); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }
    }
}
