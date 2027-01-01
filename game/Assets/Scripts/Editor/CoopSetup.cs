using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Coop;
using RPG.FirstPerson;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>함께 하는 사람의 몸, 동작, 생물 목록(Resources/Coop/CoopBank)을 만든다. 0은 방장의 우주복, 1~4는 승무원. 명령줄: CoopSetup.BuildFromCommandLine</summary>
    public static class CoopSetup
    {
        private const string BankFile = "Assets/Resources/Coop/CoopBank.asset", People = "Assets/World/Characters", Out = "Assets/World/Coop";
        private static readonly string[] Ids = { "suit_player", "astro_engineer", "astro_medic", "astro_miner", "astro_pilot" }; 
        /// <summary>번호 = 동면 장치의 글자 차례(a~d)와 같다.</summary>
        internal static string IdOf(int number) => Ids[number];
        private static readonly string[] Motions = { "Idle", "Walk", "WalkBack", "StrafeL", "StrafeR", "Run", "Sprint", "CrouchIdle", "CrouchWalk", "JumpAir", "RifleIdle", "RifleAim", "RifleWalk", "RifleRun", "RifleReload", "DeathBack", "SitIdle" };

        [MenuItem("RPG/함께 하는 사람의 몸 만들기")]
        public static void Build()
        {
            foreach (string d in new[] { "Assets/Resources/Coop", Out }) Directory.CreateDirectory(d); AssetDatabase.Refresh(); var bank = AssetDatabase.LoadAssetAtPath<CoopBank>(BankFile); if (bank == null) { bank = ScriptableObject.CreateInstance<CoopBank>(); AssetDatabase.CreateAsset(bank, BankFile); }
            var human = (Dictionary<string, object>)ViewSetup.Read($"{People}/Human/Human.json"); var told = (Dictionary<string, object>)human["clips"]; ViewSetup.Rig($"{People}/Human/Human.fbx"); var bodies = new List<GameObject>(); var tall = new List<float>(); HashSet<string> shape = null;
            foreach (string id in Ids)
            {
                string dir = $"{People}/{id}"; GameObject inst = Object.Instantiate(ViewSetup.Rig($"{dir}/{id}.fbx")); inst.name = "Model"; var root = new GameObject("Coop_" + id);
                try
                {
                    WeaponAssembler.Paint(inst, dir, id); inst.transform.SetPositionAndRotation(Vector3.zero, inst.transform.rotation); Dictionary<string, Transform> bones = ViewSetup.Bones(inst); Transform top = bones["Hips"]; while (top.parent != inst.transform) top = top.parent; top.name = "Body"; /* 맨 위 마디 이름이 몸마다 달라 동작이 붙지 않는다 */ Vector3 toe = bones["Toe_L"].position - bones["Foot_L"].position; toe.y = 0f; inst.transform.rotation = Quaternion.Euler(0f, -Mathf.Round(Mathf.Atan2(toe.x, toe.z) * Mathf.Rad2Deg / 90f) * 90f, 0f) * inst.transform.rotation;
                    var mine = new HashSet<string>(bones.Values.Select(b => AnimationUtility.CalculateTransformPath(b, inst.transform))); tall.Add(bones["Hips"].localPosition.magnitude); if (shape == null) { shape = mine; bank.motions = Motions.Select(m => { ViewBank.Motion made = ViewSetup.Motion(inst, bones, $"{People}/Human/Human.fbx", m, Speed(told, m), $"{Out}/Coop_{m}.anim"); return made == null ? null : new CoopBank.Motion { name = m, clip = made.clip, speed = made.speed }; }).Where(m => m != null).ToArray(); } else { string[] gone = bank.motions.SelectMany(m => AnimationUtility.GetCurveBindings(m.clip)).Select(b => b.path).Distinct().Where(b => !mine.Contains(b)).ToArray(); if (gone.Length > 0) Debug.LogError($"[Coop] {id}: 동작이 쓰는 뼈 {gone.Length}개가 없다: {string.Join(", ", gone.Take(5))}"); }
                    inst.transform.SetParent(root.transform, true); var animator = inst.TryGetComponent(out Animator had) ? had : inst.AddComponent<Animator>(); animator.avatar = null; animator.runtimeAnimatorController = null; animator.applyRootMotion = false; animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                    Renderer[] skins = inst.GetComponentsInChildren<Renderer>(true), far = skins.Where(r => r.name.EndsWith("_LOD1")).ToArray(), near = skins.Except(far).ToArray(); var g = root.AddComponent<LODGroup>(); g.SetLODs(far.Length > 0 ? new[] { new LOD(.2f, near), new LOD(.012f, far) } : new[] { new LOD(.012f, near) }); g.RecalculateBounds(); foreach (Renderer r in skins) if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = false;
                    bodies.Add(PrefabUtility.SaveAsPrefabAsset(root, $"{Out}/Coop_{id}.prefab")); Debug.Log($"[Coop] {id}: 목 높이 {bones["Neck"].position.y:F2}m, 골반 {bones["Hips"].position.y:F2}m, 손가락 {bones["Hand_R"].Cast<Transform>().Select(t => $"{t.name}{t.localPosition.normalized}").FirstOrDefault()}");
                }
                finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
            }
            var gun = (Dictionary<string, object>)human["weapon"]; bank.gunAt = V(gun["origin"]); bank.gunAhead = V(gun["forward"]); bank.gunUp = V(gun["up"]); bank.bodies = bodies.ToArray(); bank.hips = tall.Select(t => t / tall[0]).ToArray(); bank.bare = new GameObject[Ids.Length]; bank.bareHips = new float[Ids.Length]; bank.tied = new GameObject[Ids.Length]; for (int k = 0; k < Ids.Length; k++) { bank.bare[k] = CrewBare.Prefab(CrewBare.Who[k], "Body", false, out float high); bank.bareHips[k] = high / tall[0]; bank.tied[k] = CrewBare.Prefab(CrewBare.Who[k], "Body", false, out _, true); } bank.creatures = BossSetup.With(CreatureAssembler.AllCreatures()); if (bank.creatures.Length > 255) throw new InvalidOperationException("생물이 너무 많다");
            ArmorSetup.Fill(bank); EditorUtility.SetDirty(bank); AssetDatabase.SaveAssets(); Debug.Log($"[Coop] 끝: 몸 {bank.bodies.Length}, 동작 {bank.motions.Length}/{Motions.Length}, 생물 {bank.creatures.Length}");
        }
        public static void BuildFromCommandLine() { try { Build(); RunMany.Exit(0); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }

        private static float Speed(Dictionary<string, object> told, string m) => told.TryGetValue(m, out object o) && o is Dictionary<string, object> d && d.TryGetValue("speed", out object v) ? Convert.ToSingle(v) : 0f;
        private static Vector3 V(object o) { var l = ((System.Collections.IEnumerable)o).Cast<object>().Select(Convert.ToSingle).ToArray(); return new Vector3(-l[0], l[1], l[2]); }
    }
}
