using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;
using Plan = RPG.EditorTools.CreatureCatalog.Plan;

namespace RPG.EditorTools
{
    /// <summary>
    /// 모델이 아직 없는 종의 대역: 도감 크기에 맞춘 상자 몸, 규격대로 이름 붙인 뼈와 기준점, 모든 동작. 행동 코드를 모델 없이 시험하려고 쓴다.
    /// 일부러 앞이 -X인 모델로 만들어 CreatureAssembler의 축 재기도 함께 시험한다.
    /// </summary>
    public static class CreatureStandIn
    {
        public const string Dir = "Assets/World/CreatureStandIn";

        private class Rig
        {
            public CreatureCatalog.Entry e; public GameObject go; public Material mat, glow; public readonly Dictionary<string, Transform> bones = new Dictionary<string, Transform>();
            /// <summary>앞, 위, 옆(m) → 모델 좌표.</summary>
            public static Vector3 V(float f, float u, float s) => new Vector3(-f, u, -s);

            public Transform Bone(string name, string parent, Vector3 at) { var t = new GameObject(name).transform; t.SetParent(parent == null ? go.transform : bones[parent], false); t.position = at; return bones[name] = t; }
            public void Point(string name, string bone, Vector3 at) { var t = new GameObject(name).transform; t.SetParent(bones[bone], false); t.position = at; }
            /// <summary>뼈에 붙은 살 한 덩이. 이름 Skin은 부모 뼈의 살이라는 뜻이다.</summary>
            public void Skin(string bone, Vector3 a, Vector3 b, float w, float d, bool bright = false)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = "Skin"; Object.DestroyImmediate(g.GetComponent<Collider>()); g.transform.SetParent(bones[bone], false); g.GetComponent<MeshRenderer>().sharedMaterial = bright ? glow : mat;
                Vector3 v = b - a; g.transform.position = (a + b) / 2f; g.transform.rotation = Quaternion.LookRotation(v, Mathf.Abs(v.normalized.y) > .9f ? Vector3.right : Vector3.up); g.transform.localScale = new Vector3(w, d, v.magnitude);
            }
        }

        public static GameObject Make(CreatureCatalog.Entry e)
        {
            var r = new Rig { e = e, go = new GameObject("Model"), mat = Mat(e.id.StartsWith("hive") ? "Hive" : "Wild", e.id.StartsWith("hive") ? new Color32(120, 28, 38, 255) : new Color32(140, 112, 84, 255)), glow = Mat("Glow", new Color32(110, 235, 215, 255)) };
            float h = e.height, l = e.length, w = e.radius; Vector3 V(float f, float u, float s) => Rig.V(f, u, s); r.Bone("Root", null, Vector3.zero);
            void Head(string neck, Vector3 at, float size) { r.Bone("Head", neck, at); r.Skin("Head", at + V(-size, 0, 0), at + V(size, 0, 0), size * 1.1f, size, false); r.Bone("Jaw", "Head", at + V(0, -size * .4f, 0)); r.Skin("Jaw", at + V(0, -size * .55f, 0), at + V(size * 1.1f, -size * .55f, 0), size * .8f, size * .25f); r.Skin("Head", at + V(size, size * .1f, 0), at + V(size * 1.04f, size * .1f, 0), size * .8f, size * .15f, true); r.Point("P_Head", "Head", at); r.Point("P_Mouth", "Head", at + V(size * 1.1f, -size * .3f, 0)); }
            void Leg(string name, string parent, float f, float s, float top, float thick)
            {
                Vector3 a = V(f, top, s), k = V(f + top * .12f, top * .5f, s * 1.15f), z = V(f, 0, s * 1.1f); r.Bone($"Leg_{name}_01", parent, a); r.Bone($"Leg_{name}_02", $"Leg_{name}_01", k); r.Skin($"Leg_{name}_01", a, k, thick, thick); r.Skin($"Leg_{name}_02", k, z, thick * .7f, thick * .7f); r.Point($"P_Foot_{name}", $"Leg_{name}_02", z);
            }
            switch (e.plan)
            {
                case Plan.Quad: case Plan.Hexa:
                    r.Bone("Hips", "Root", V(-l * .18f, h * .72f, 0)); r.Bone("Spine_01", "Hips", V(l * .05f, h * .74f, 0)); r.Skin("Hips", V(-l * .3f, h * .72f, 0), V(l * .05f, h * .74f, 0), w * 1.5f, h * .42f); r.Skin("Spine_01", V(l * .05f, h * .74f, 0), V(l * .25f, h * .74f, 0), w * 1.3f, h * .4f); r.Point("P_Chest", "Spine_01", V(l * .1f, h * .72f, 0));
                    r.Bone("Neck_01", "Spine_01", V(l * .25f, h * .78f, 0)); r.Skin("Neck_01", V(l * .25f, h * .78f, 0), V(l * .36f, h * .84f, 0), w * .6f, h * .2f); Head("Neck_01", V(l * .4f, h * .84f, 0), Mathf.Min(l * .1f, h * .2f)); r.Bone("Tail_01", "Hips", V(-l * .3f, h * .74f, 0)); r.Skin("Tail_01", V(-l * .3f, h * .74f, 0), V(-l * .5f, h * .6f, 0), w * .25f, h * .08f);
                    foreach (float s in new[] { -1f, 1f }) { string x = s < 0 ? "L" : "R"; Leg("F" + x, "Spine_01", l * .2f, s * w * .7f, h * .66f, h * .11f); if (e.plan == Plan.Hexa) Leg("M" + x, "Hips", -l * .02f, s * w * .8f, h * .66f, h * .11f); Leg("B" + x, "Hips", -l * .22f, s * w * .7f, h * .66f, h * .13f); }
                    break;
                case Plan.Biped:
                    r.Bone("Hips", "Root", V(0, h * .5f, 0)); r.Bone("Spine_01", "Hips", V(0, h * .6f, 0)); r.Skin("Hips", V(0, h * .46f, 0), V(0, h * .6f, 0), w * 1.1f, w * .8f); r.Skin("Spine_01", V(0, h * .6f, 0), V(w * .2f, h * .82f, 0), w * 1.4f, w * .9f); r.Point("P_Chest", "Spine_01", V(w * .1f, h * .7f, 0));
                    r.Bone("Neck_01", "Spine_01", V(w * .2f, h * .83f, 0)); r.Skin("Neck_01", V(w * .2f, h * .83f, 0), V(w * .35f, h * .88f, 0), w * .4f, w * .4f); Head("Neck_01", V(w * .5f, h * .92f, 0), h * .075f);
                    foreach (float s in new[] { -1f, 1f })
                    {
                        string x = s < 0 ? "L" : "R"; Leg("B" + x, "Hips", 0, s * w * .45f, h * .5f, h * .07f); Vector3 a = V(w * .1f, h * .79f, s * w * .85f), b = V(w * .3f, h * .6f, s * w), c = V(w * 1.1f, h * .52f, s * w * .7f); r.Bone($"Arm_{x}_01", "Spine_01", a); r.Bone($"Arm_{x}_02", $"Arm_{x}_01", b); r.Skin($"Arm_{x}_01", a, b, h * .05f, h * .05f); r.Skin($"Arm_{x}_02", b, c, h * .045f, h * .045f);
                        if (s > 0) r.Point("P_Fire", $"Arm_{x}_02", c + V(.05f, 0, 0));
                    }
                    break;
                case Plan.Worm: case Plan.Stem:
                    r.Bone("Hips", "Root", V(0, .05f, 0)); string last = "Hips"; for (int i = 1; i <= 4; i++) { Vector3 a = V(i > 1 ? h * .03f * i : 0, h * .2f * (i - 1), 0), b = V(h * .03f * (i + 1), h * .2f * i, 0); string n = i < 4 ? $"Spine_0{i}" : "Neck_01"; r.Bone(n, last, a); r.Skin(n, a, b, w * 1.2f, w * 1.2f); last = n; }
                    r.Point("P_Chest", "Spine_02", V(0, h * .45f, 0)); Head("Neck_01", V(h * .2f, h * .86f, 0), h * .11f); r.Point("P_Fire", "Head", V(h * .35f, h * .86f, 0));
                    for (int i = 0; i < 3; i++) { float a = i * 2.1f; Vector3 p = V(Mathf.Cos(a) * w, h * .1f, Mathf.Sin(a) * w), q = V(Mathf.Cos(a) * w * 2f, h * .5f, Mathf.Sin(a) * w * 2f); r.Bone($"Tent_0{i + 1}", "Hips", p); r.Skin($"Tent_0{i + 1}", p, q, w * .15f, w * .15f); }
                    break;
                case Plan.Wing:
                    r.Bone("Hips", "Root", V(-l * .1f, 0, 0)); r.Bone("Spine_01", "Hips", V(l * .05f, 0, 0)); r.Skin("Hips", V(-l * .25f, 0, 0), V(l * .05f, 0, 0), w * .5f, h * .5f); r.Skin("Spine_01", V(l * .05f, 0, 0), V(l * .2f, 0, 0), w * .5f, h * .5f); r.Point("P_Chest", "Spine_01", V(0, 0, 0)); r.Bone("Neck_01", "Spine_01", V(l * .2f, 0, 0)); Head("Neck_01", V(l * .3f, h * .05f, 0), l * .06f);
                    r.Bone("Tail_01", "Hips", V(-l * .25f, 0, 0)); r.Skin("Tail_01", V(-l * .25f, 0, 0), V(-l * .5f, 0, 0), .06f, .06f); foreach (float s in new[] { -1f, 1f }) { string x = s < 0 ? "L" : "R"; Vector3 a = V(0, 0, s * w * .25f), b = V(0, 0, s * w), c = V(-l * .1f, 0, s * w * 1.65f); r.Bone($"Wing_{x}_01", "Spine_01", a); r.Bone($"Wing_{x}_02", $"Wing_{x}_01", b); r.Skin($"Wing_{x}_01", a, b, l * .3f, .04f); r.Skin($"Wing_{x}_02", b, c, l * .2f, .03f); }
                    break;
                case Plan.Float:
                    r.Bone("Hips", "Root", V(0, h * .1f, 0)); r.Skin("Hips", V(-w * .7f, h * .15f, 0), V(w * .7f, h * .15f, 0), w * 1.4f, h * .6f); r.Point("P_Chest", "Hips", V(0, h * .1f, 0)); r.Bone("Neck_01", "Hips", V(w * .5f, 0, 0)); Head("Neck_01", V(w * .75f, 0, 0), w * .25f); for (int i = 0; i < 4; i++) { Vector3 p = V(((i & 1) - .5f) * w * .7f, -h * .15f, ((i >> 1) - .5f) * w * .7f); r.Bone($"Tent_0{i + 1}", "Hips", p); r.Skin($"Tent_0{i + 1}", p, p + V(0, -h * .33f, 0), .05f, .05f); }
                    break;
                case Plan.Lump: // 자람 덩어리: 아래는 넓고 위는 좁다
                    r.Bone("Hips", "Root", V(0, 0, 0)); r.Bone("Spine_01", "Hips", V(0, h * .4f, 0)); r.Skin("Hips", V(0, 0, 0), V(0, h * .45f, 0), w * 1.4f, w * 1.4f); r.Skin("Spine_01", V(0, h * .45f, 0), V(0, h, 0), w * .8f, w * .8f); r.Point("P_Chest", "Hips", V(0, h * .4f, 0)); r.Bone("Head", "Spine_01", V(0, h * .95f, 0)); r.Point("P_Head", "Head", V(w * .3f, h * .95f, 0)); r.Point("P_Mouth", "Head", V(w * .4f, h * .9f, 0)); break;
            }
            Animate(r); return r.go;
        }

        // ---------- 동작 ----------
        private static readonly Vector3 Across = Vector3.forward, Along = Vector3.right; // 모델 좌표: 좌우 축, 앞뒤 축

        private static void Animate(Rig r)
        {
            var clips = new List<AnimationClip>(); float h = r.e.height, big = Mathf.Clamp(Mathf.Sqrt(h), .7f, 1.8f); bool has(string n) => r.bones.ContainsKey(n); var legs = r.bones.Keys.Where(n => n.StartsWith("Leg_") && n.EndsWith("_01")).ToList(); var wings = r.bones.Keys.Where(n => n.StartsWith("Wing_")).ToList(); var hanging = r.bones.Keys.Where(n => n.StartsWith("Tent_")).ToList();
            AnimationClip Clip(string name, float length) { var c = new AnimationClip { legacy = true, name = $"{r.e.id}|{name}", frameRate = 30 }; clips.Add(c); return c; }
            string Path(string bone) => AnimationUtility.CalculateTransformPath(r.bones[bone], r.go.transform);
            void Turn(AnimationClip c, float length, string bone, Vector3 axis, Func<float, float> degrees)
            {
                if (!has(bone)) return; var k = new Keyframe[4][]; for (int i = 0; i < 4; i++) k[i] = new Keyframe[13]; Quaternion rest = r.bones[bone].localRotation;
                for (int i = 0; i < 13; i++) { float t = i / 12f; Quaternion q = Quaternion.AngleAxis(degrees(t), axis) * rest; for (int j = 0; j < 4; j++) k[j][i] = new Keyframe(t * length, q[j]); }
                for (int j = 0; j < 4; j++) c.SetCurve(Path(bone), typeof(Transform), "localRotation." + "xyzw"[j], new AnimationCurve(k[j])); c.EnsureQuaternionContinuity();
            }
            void Shift(AnimationClip c, float length, string bone, Func<float, Vector3> offset)
            {
                Vector3 rest = r.bones[bone].localPosition; for (int j = 0; j < 3; j++) { var k = new Keyframe[13]; for (int i = 0; i < 13; i++) k[i] = new Keyframe(i / 12f * length, rest[j] + offset(i / 12f)[j]); c.SetCurve(Path(bone), typeof(Transform), "localPosition." + "xyz"[j], new AnimationCurve(k)); }
            }
            float Wave(float t, float turns = 1f, float at = 0f) => Mathf.Sin((t * turns + at) * Mathf.PI * 2f); float Bump(float t, float peak) => t < peak ? Mathf.SmoothStep(0, 1, t / peak) : Mathf.SmoothStep(1, 0, (t - peak) / (1f - peak));

            AnimationClip idle = Clip("Idle", 3f); Turn(idle, 3f, "Spine_01", Across, t => Wave(t) * 2f); Turn(idle, 3f, "Head", Vector3.up, t => Wave(t, 1f, .2f) * 8f); Turn(idle, 3f, "Tail_01", Vector3.up, t => Wave(t) * 10f); foreach (string n in hanging) Turn(idle, 3f, n, Along, t => Wave(t) * 8f);
            void Gait(string name, float length, float swing)
            {
                AnimationClip c = Clip(name, length); for (int i = 0; i < legs.Count; i++) { float at = (i % 2 == 0 ? 0f : .5f) + (i / 2 % 2 == 0 ? 0f : .5f); Turn(c, length, legs[i], Across, t => Wave(t, 1f, at) * swing); Turn(c, length, legs[i].Replace("_01", "_02"), Across, t => Mathf.Max(0f, Wave(t, 1f, at + .25f)) * swing); }
                Shift(c, length, "Hips", t => Vector3.up * (Wave(t, 2f) * h * .015f)); Turn(c, length, "Tail_01", Vector3.up, t => Wave(t) * 14f);
            }
            if (legs.Count > 0) { Gait("Walk", .9f * big, 22f); Gait("Run", .45f * big, 38f); }
            if (r.e.centered)
            {
                float beat = wings.Count > 0 ? .8f : 2f; AnimationClip fly = Clip("Fly", beat), dive = Clip("Dive", 1f); Shift(fly, beat, "Hips", t => Vector3.up * (Wave(t) * h * .05f)); foreach (string n in hanging) Turn(fly, beat, n, Along, t => Wave(t) * 14f);
                foreach (string n in wings) { float s = n.Contains("_L_") ? 1f : -1f; Turn(fly, beat, n, Along, t => s * Wave(t, 1f, n.EndsWith("2") ? -.12f : 0f) * 24f); Turn(dive, 1f, n, Vector3.up, t => s * 28f); } if (wings.Count == 0) Shift(dive, 1f, "Hips", t => Vector3.zero);
            }
            void Strike(string name, float length, float deg, Vector3 axis) { AnimationClip c = Clip(name, length); float Hit(float t) => t < .25f ? -.4f * Mathf.SmoothStep(0, 1, t / .25f) : t < .4f ? Mathf.Lerp(-.4f, 1f, (t - .25f) / .15f) : Mathf.SmoothStep(1, 0, (t - .4f) / .6f); foreach (string n in new[] { "Spine_01", "Neck_01", "Head" }) Turn(c, length, n, axis, t => Hit(t) * deg); foreach (string n in hanging) Turn(c, length, n, axis, t => Hit(t) * deg * 2f); foreach (string n in new[] { "Arm_L_01", "Arm_R_01" }) Turn(c, length, n, axis, t => Hit(t) * deg * 2.5f); Turn(c, length, "Jaw", Across, t => Bump(t, .3f) * 28f); }
            Strike("Attack1", big, 16f, Across); Strike("Attack2", 1.3f * big, 22f, (Across + Vector3.up * .8f).normalized); // Across로 +는 앞으로 숙이기(앞이 -X)
            AnimationClip hit = Clip("Hit", .5f); Turn(hit, .5f, "Hips", Across, t => -Bump(t, .2f) * 9f); AnimationClip roar = Clip("Roar", 1.4f * big); foreach (string n in new[] { "Neck_01", "Head" }) Turn(roar, 1.4f * big, n, Across, t => -Bump(t, .4f) * 18f); Turn(roar, 1.4f * big, "Jaw", Across, t => Bump(t, .4f) * 35f);
            AnimationClip death = Clip("Death", 1.2f * big); if (r.e.structure) Shift(death, 1.2f * big, "Root", t => Vector3.down * (t * t * h * .55f)); else { Turn(death, 1.2f * big, "Root", Along, t => Mathf.SmoothStep(0, 1, t) * 86f); if (!r.e.centered) Shift(death, 1.2f * big, "Root", t => Vector3.up * (Mathf.SmoothStep(0, 1, t) * r.e.radius * .6f)); }
            if (r.e.plan == Plan.Worm || r.e.plan == Plan.Stem || r.e.plan == Plan.Lump) { AnimationClip up = Clip("Emerge", .6f), down = Clip("Hide", .8f); Shift(up, .6f, "Root", t => Vector3.down * ((1f - Mathf.SmoothStep(0, 1, t)) * h * .9f)); Shift(down, .8f, "Root", t => Vector3.down * (Mathf.SmoothStep(0, 1, t) * h * .9f)); }

            string path = $"{Dir}/{r.e.id}_clips.asset"; AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(new AnimationClip { legacy = true }, path); foreach (AnimationClip c in clips) AssetDatabase.AddObjectToAsset(c, path); // 주 에셋은 파일 이름으로 바뀌므로 빈 것을 둔다
            AnimationUtility.SetAnimationClips(r.go.AddComponent<Animation>(), clips.ToArray());
        }

        private static Material Mat(string name, Color32 color)
        {
            Directory.CreateDirectory(Dir); if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.Refresh(); string path = $"{Dir}/M_{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            m.SetColor("_BaseColor", color); m.SetFloat("_Smoothness", .25f); EditorUtility.SetDirty(m); return m;
        }
    }
}
