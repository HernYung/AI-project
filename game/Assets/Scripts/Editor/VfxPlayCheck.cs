using System;
using System.Collections.Generic;
using System.IO;
using RPG.Creatures;
using RPG.Effects;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 효과를 작은 장면에서 하나씩 터뜨려 본다: 은행과 셰이더에 오류가 없는가, 효과마다 화면에 보이는가, 상한을 지키는가, 자국을 다시 쓰는가, 부를 때 할당이 없는가, 오류 기록이 없는가.
    /// 효과마다 시간순 4장을 한 장(vfx_이름.png, 왼쪽 위부터)으로 모은다. 폴더: 환경 변수 RPG_SHOTS.
    /// 명령줄(-quit 없이, -nographics 없이): -executeMethod RPG.EditorTools.VfxPlayCheck.Run   VFX_ONLY=이름,이름 이면 그것만.
    /// </summary>
    [InitializeOnLoad]
    public static class VfxPlayCheck
    {
        private const string Key = "RPG.VfxPlayCheck"; private const int W = 640, H = 360;
        private sealed class Shot { public string name; public Vector3 eye, look; public Action begin; public Action<float> each; public float[] at; }
        private static readonly List<Shot> shots = new List<Shot>();
        private static readonly Vector3 Spot = new Vector3(0f, 0f, 0f);
        private static int index = -1, taken, errors, wait, limitAt;
        private static float began;
        private static bool failed, hooked, done;
        private static string firstError, dir;
        private static Camera cam;
        private static RenderTexture film;
        private static Texture2D sheet, frame;
        private static Color32[] before;
        private static float seen;
        private static Collider ground, rock, metal;
        private static GameObject prop, stage;
        private static ShieldFx shield;
        private static LaserFence fence;

        static VfxPlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run()
        {
            FxBuilder.Build(); EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        private static void Listen(string text, string trace, LogType type)
        {
            if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}";
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || done) return;
            if (!hooked)
            {
                hooked = true; Time.captureDeltaTime = 1f / 60f; dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/VfxShots"); Directory.CreateDirectory(dir);
                Shaders(); if (FxCore.I == null) { Report("효과 은행", false, "FxBank가 없거나 빠진 것이 있다"); Finish(); return; } Report("효과 은행", true, ""); Stage(); List(); FxCore.I.Drawn += Frame;
            }
        }

        private static void Shaders()
        {
            FxBank b = FxBank.I; if (b == null) return;
            foreach (Shader s in new[] { b.smoke, b.glow, b.distort, b.decal, b.debris, b.surface, b.cloak, b.shield, b.holo, b.membrane })
            {
                if (s == null) { Report("셰이더", false, "빠짐"); continue; } string note = ""; foreach (var m in ShaderUtil.GetShaderMessages(s)) if (m.severity == UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error) { note = $"{m.message} ({m.file}:{m.line})"; break; } Report(s.name, s.isSupported && !ShaderUtil.ShaderHasError(s), note);
            }
        }

        // ---------- 장면 ----------
        private static Material Paint(Color c, float smooth, float metalness = 0f) { var m = new Material(Shader.Find("Universal Render Pipeline/Lit")); m.SetColor("_BaseColor", c); m.SetFloat("_Smoothness", smooth); m.SetFloat("_Metallic", metalness); return m; }
        private static GameObject Solid(PrimitiveType type, string name, Vector3 at, Vector3 size, Material m) { GameObject g = GameObject.CreatePrimitive(type); g.name = name; g.transform.position = at; g.transform.localScale = size; g.GetComponent<Renderer>().sharedMaterial = m; g.transform.SetParent(stage.transform, true); return g; }

        private static void Stage()
        {
            stage = new GameObject("Stage"); RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(0.36f, 0.42f, 0.50f); RenderSettings.ambientEquatorColor = new Color(0.30f, 0.32f, 0.34f); RenderSettings.ambientGroundColor = new Color(0.16f, 0.14f, 0.12f); RenderSettings.fog = true; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = 0.004f; RenderSettings.fogColor = new Color(0.42f, 0.46f, 0.50f);
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.intensity = 1.4f; sun.color = new Color(1f, 0.93f, 0.84f); sun.shadows = LightShadows.Soft; sun.transform.rotation = Quaternion.Euler(32f, -58f, 0f);
            ground = Solid(PrimitiveType.Cube, "Ground", new Vector3(0f, -0.5f, 10f), new Vector3(80f, 1f, 80f), Paint(new Color(0.34f, 0.29f, 0.23f), 0.15f)).GetComponent<Collider>(); rock = Solid(PrimitiveType.Cube, "RockWall", new Vector3(-3f, 1f, 2f), new Vector3(2.4f, 2f, 0.6f), Paint(new Color(0.45f, 0.43f, 0.40f), 0.2f)).GetComponent<Collider>(); metal = Solid(PrimitiveType.Cube, "MetalWall", new Vector3(3f, 1f, 2f), new Vector3(2.4f, 2f, 0.3f), Paint(new Color(0.40f, 0.42f, 0.44f), 0.6f, 0.9f)).GetComponent<Collider>(); Solid(PrimitiveType.Cube, "BackWall", new Vector3(0f, 2f, 14f), new Vector3(40f, 4f, 0.5f), Paint(new Color(0.28f, 0.30f, 0.32f), 0.3f));
            cam = new GameObject("Eye") { tag = "MainCamera" }.AddComponent<Camera>(); cam.fieldOfView = 55f; cam.nearClipPlane = 0.05f; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = RenderSettings.fogColor; cam.allowHDR = true; film = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = film; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>(); Tonemapping tone = profile.Add<Tonemapping>(); tone.mode.Override(TonemappingMode.Neutral); Bloom bloom = profile.Add<Bloom>(); bloom.threshold.Override(1.2f); bloom.intensity.Override(0.25f); Volume v = new GameObject("Volume").AddComponent<Volume>(); v.isGlobal = true; v.sharedProfile = profile;
            sheet = new Texture2D(W * 2, H * 2, TextureFormat.RGB24, false); frame = new Texture2D(W, H, TextureFormat.RGB24, false); Physics.SyncTransforms();
        }

        private static GameObject Prop(PrimitiveType type, Vector3 at, Vector3 size, Color c, float metalness) { if (prop != null) Object.Destroy(prop); prop = Solid(type, "Prop", at, size, Paint(c, 0.5f, metalness)); return prop; }

        private static void Add(string name, Vector3 eye, Vector3 look, Action begin, Action<float> each, params float[] at) => shots.Add(new Shot { name = name, eye = eye, look = look, begin = begin, each = each, at = at });

        private static void List()
        {
            Vector3 near = new Vector3(0.7f, 1.5f, -1.6f), mid = new Vector3(0f, 1.7f, -7f), far = new Vector3(0f, 2.6f, -13f), chest = new Vector3(0f, 1.1f, 0f), wall = new Vector3(-3f, 1.1f, 1.69f), plate = new Vector3(3f, 1.1f, 1.84f); Vector3 back = Vector3.back;
            Add("muzzle_gauss", new Vector3(-0.8f, 1.4f, -0.9f), chest, () => Fx.Muzzle(chest, Vector3.right, 1f, false), null, 0.017f, 0.034f, 0.06f, 0.2f);
            Add("muzzle_launcher", new Vector3(0f, 1.4f, -2.4f), chest, () => { Fx.Muzzle(chest, Vector3.right, 1f, true); Fx.Backblast(chest - Vector3.right * 0.8f, Vector3.left); }, null, 0.017f, 0.08f, 0.3f, 0.9f);
            Add("tracer", new Vector3(0.4f, 1.6f, -3f), new Vector3(0f, 1.2f, 4f), () => Fx.Tracer(new Vector3(0f, 1.4f, -2.4f), new Vector3(1f, 1.3f, 13f), false, false), null, 0.017f, 0.034f, 0.06f, 0.15f);
            Add("tracer_rail", new Vector3(0.6f, 1.7f, -3f), new Vector3(0f, 1.2f, 4f), () => Fx.Tracer(new Vector3(0f, 1.4f, -2.4f), new Vector3(1f, 1.3f, 13f), true, false), null, 0.017f, 0.1f, 0.25f, 0.6f);
            Add("charging", new Vector3(0.3f, 1.3f, -0.9f), chest, null, t => Fx.Charging(chest, Mathf.Clamp01(t)), 0.1f, 0.4f, 0.7f, 1f);
            Add("impact_dirt", near, new Vector3(0f, 0.3f, 0f), () => Fx.Impact(Spot, Vector3.up, SurfaceKind.Dirt, 1.2f, ground), null, 0.034f, 0.15f, 0.4f, 1.1f);
            Add("impact_rock", new Vector3(-2.4f, 1.5f, -0.1f), wall, () => Fx.Impact(wall, back, Surfaces.Of(rock), 1.2f, rock), null, 0.034f, 0.12f, 0.35f, 1f);
            Add("impact_metal", new Vector3(3.6f, 1.5f, 0.1f), plate, () => Fx.Impact(plate, back, Surfaces.Of(metal), 1.2f, metal), null, 0.017f, 0.1f, 0.3f, 0.9f);
            Add("impact_flesh", new Vector3(0.6f, 1.4f, -2f), new Vector3(0f, 0.8f, 0f), () => Fx.Wound(chest, back, false, 1.5f, Fx.Blood), null, 0.034f, 0.12f, 0.3f, 0.8f);
            Add("impact_shell", new Vector3(0.6f, 1.4f, -2f), new Vector3(0f, 0.8f, 0f), () => Fx.Wound(chest, back, true, 1.5f, new Color(0.17f, 0.012f, 0.035f)), null, 0.034f, 0.12f, 0.3f, 0.8f);
            foreach (Payload p in Enum.GetValues(typeof(Payload))) { Payload q = p; Add("blast_" + p.ToString().ToLowerInvariant(), far, new Vector3(0f, 1.6f, 0f), () => Fx.Explosion(Spot + Vector3.up * 0.1f, 5f, q), null, 0.034f, 0.2f, 0.7f, 2f); }
            Add("arc", mid, chest, () => Fx.Arc(new Vector3(-3f, 1.3f, 0f), new Vector3(3f, 0.6f, 0.5f)), null, 0.017f, 0.05f, 0.1f, 0.2f);
            Add("flamejet", new Vector3(3f, 1.8f, -6f), new Vector3(1f, 1.2f, 1f), null, t => { if (Time.frameCount % 4 == 0 && t < 1.2f) Fx.FlameJet(new Vector3(-3f, 1.3f, 0f), Vector3.right, 8f); }, 0.1f, 0.4f, 1f, 1.7f);
            Add("zone_fire", mid, new Vector3(0f, 0.7f, 0f), null, t => { if (Time.frameCount % 3 == 0) Fx.FireZone(Spot, 3f, 6f - t); }, 0.4f, 1.5f, 3f, 5.5f);
            Add("zone_gas", mid, new Vector3(0f, 0.7f, 0f), null, t => { if (Time.frameCount % 3 == 0) Fx.GasZone(Spot, 3.5f, 9f - t); }, 0.8f, 2.5f, 5f, 8f);
            Add("zone_smoke", far, new Vector3(0f, 1.5f, 0f), null, t => { if (Time.frameCount % 3 == 0) Fx.SmokeZone(Spot, 4f, 9f - t); }, 0.8f, 2.5f, 5f, 8f);
            Add("body_fire", new Vector3(0.5f, 1.5f, -3.4f), chest, () => Prop(PrimitiveType.Capsule, new Vector3(0f, 0.95f, 0f), new Vector3(0.7f, 0.95f, 0.7f), new Color(0.3f, 0.26f, 0.22f), 0f), t => { SurfaceFx.On(prop).Burn(Mathf.Clamp01(t * 0.5f)); if (Time.frameCount % 4 == 0) Fx.BodyFire(prop.GetComponent<Renderer>().bounds); }, 0.2f, 0.7f, 1.4f, 2.2f);
            Add("body_shock_poison", new Vector3(0.5f, 1.5f, -3.4f), chest, () => Prop(PrimitiveType.Capsule, new Vector3(0f, 0.95f, 0f), new Vector3(0.7f, 0.95f, 0.7f), new Color(0.3f, 0.26f, 0.22f), 0f), t => { if (Time.frameCount % 4 == 0) { if (t < 1f) Fx.BodyShock(prop.GetComponent<Renderer>().bounds); else Fx.BodyPoison(prop.GetComponent<Renderer>().bounds); } }, 0.2f, 0.7f, 1.6f, 2.4f);
            Add("shield", new Vector3(1f, 1.7f, -5f), chest, () => { Prop(PrimitiveType.Cube, new Vector3(0f, 0.6f, 0f), new Vector3(0.8f, 1.2f, 0.8f), new Color(0.4f, 0.4f, 0.42f), 0.6f); shield = ShieldFx.Make(stage.transform, new Vector3(0f, 0.9f, 0f), 1.6f); }, t => { if (Time.frameCount % 24 == 0 && t > 0.5f) shield.Hit(new Vector3(UnityEngine.Random.Range(-1f, 1f), UnityEngine.Random.Range(0.5f, 2f), -3f)); }, 0.2f, 0.6f, 1.2f, 1.7f);
            Add("hologram", new Vector3(0.8f, 1.5f, -2.8f), chest, () => { Prop(PrimitiveType.Sphere, chest, Vector3.one, Color.gray, 0f); SurfaceFx.On(prop).Holo(true, new Color(0.25f, 1.3f, 1.8f)); }, null, 0.1f, 0.3f, 0.6f, 1.2f);
            Add("mass_build", new Vector3(1.4f, 1.7f, -3.4f), new Vector3(0f, 0.7f, 0f), () => { Prop(PrimitiveType.Cube, new Vector3(0f, 0.7f, 0f), new Vector3(1.2f, 1.4f, 1f), new Color(0.5f, 0.48f, 0.42f), 0.5f); SurfaceFx.On(prop).Materialize(3f); }, null, 0.5f, 1.4f, 2.4f, 3.15f);
            Add("teleport", new Vector3(0.5f, 1.6f, -4.4f), chest, () => { Prop(PrimitiveType.Capsule, new Vector3(0f, 0.95f, 0f), new Vector3(0.7f, 0.95f, 0.7f), new Color(0.35f, 0.37f, 0.4f), 0.3f); SurfaceFx.On(prop).Teleport(true); }, null, 0.05f, 0.2f, 0.45f, 0.9f);
            Add("cloak", new Vector3(0.6f, 1.5f, -2.8f), chest, () => { Prop(PrimitiveType.Capsule, new Vector3(0f, 0.95f, 0f), new Vector3(0.7f, 0.95f, 0.7f), new Color(0.35f, 0.37f, 0.4f), 0.3f); SurfaceFx.On(prop).Cloak(true, 0.8f); }, t => { if (t > 1.3f && t < 1.35f) SurfaceFx.On(prop).Disturb(); }, 0.1f, 0.5f, 1.2f, 1.45f);
            Add("laser_fence", new Vector3(1f, 1.7f, -4f), chest, () => { var g = new GameObject("Fence"); g.transform.SetParent(stage.transform); g.transform.position = new Vector3(-2f, 0f, 0f); fence = g.AddComponent<LaserFence>(); fence.reach = new Vector3(4f, 0f, 0f); }, t => { if (t > 0.8f && prop == null) { Prop(PrimitiveType.Cube, new Vector3(0.3f, 0.5f, 0f), new Vector3(0.5f, 1f, 0.5f), new Color(0.4f, 0.4f, 0.42f), 0.6f); Physics.SyncTransforms(); } }, 0.1f, 0.6f, 1.1f, 1.6f);
            Add("weld_cut", new Vector3(3.5f, 1.5f, 0.3f), plate, null, t => { if (Time.frameCount % 3 == 0) Fx.Weld(plate + new Vector3(-0.35f + t * 0.3f, 0f, 0f), back, t > 1f, Vector3.right); }, 0.1f, 0.8f, 1.4f, 2f);
            Add("footsteps", new Vector3(1.6f, 1.2f, -2.4f), new Vector3(0f, 0.2f, 0.4f), () => { Prop(PrimitiveType.Sphere, new Vector3(-2f, 0.01f, 0f), Vector3.one * 0.05f, Color.gray, 0f); Object.Destroy(prop.GetComponent<Collider>()); FootDust.On(prop, 0.7f, 0.11f, 1f); }, t => prop.transform.position = new Vector3(-2f + t * 5f, 0.01f, 0.3f), 0.25f, 0.5f, 0.8f, 1.2f);
            Add("crystal", new Vector3(0.8f, 1.5f, -2.8f), chest, () => { Prop(PrimitiveType.Cube, chest, new Vector3(0.5f, 1.4f, 0.5f), new Color(0.2f, 0.35f, 0.45f), 0f).transform.rotation = Quaternion.Euler(12f, 30f, 8f); SurfaceFx.Dress(prop.GetComponentsInChildren<Renderer>(), SurfaceFx.Look.Crystal); }, null, 0.1f, 0.6f, 1.2f, 1.8f);
            Add("hive_skin", new Vector3(0.8f, 1.5f, -2.4f), chest, () => { Prop(PrimitiveType.Sphere, chest, new Vector3(1.2f, 1f, 1.4f), new Color(0.12f, 0.03f, 0.04f), 0f); SurfaceFx.Dress(prop.GetComponentsInChildren<Renderer>(), SurfaceFx.Look.Hive); }, null, 0.1f, 0.6f, 1.2f, 1.8f);
            Add("corpse_rot", new Vector3(0.8f, 1.5f, -2.6f), new Vector3(0f, 0.4f, 0f), () => { Prop(PrimitiveType.Sphere, new Vector3(0f, 0.35f, 0f), new Vector3(1.4f, 0.8f, 0.9f), new Color(0.32f, 0.20f, 0.17f), 0f); Fx.BloodPool(Spot, 0.9f, Fx.Blood); }, t => SurfaceFx.On(prop).Rot(t / 4f, Fx.Blood), 0.6f, 1.8f, 2.9f, 3.7f);
            Add("burnt_body", new Vector3(0.8f, 1.5f, -2.6f), chest, () => { Prop(PrimitiveType.Sphere, chest, new Vector3(1.2f, 1f, 1.4f), new Color(0.5f, 0.42f, 0.32f), 0f); SurfaceFx.On(prop).Burn(0.5f); }, null, 0.1f, 0.4f, 0.7f, 1f); // 몸만 본다(핏자국·빛 없음)
            Add("acid_spit", new Vector3(1.4f, 1.7f, -4f), new Vector3(0f, 0.6f, 0f), null, t => { float k = t / 0.7f; Vector3 p = Vector3.Lerp(new Vector3(-3f, 1.6f, 0f), Spot, k) + Vector3.up * (k * (1f - k) * 3f); if (k < 1f) Fx.ShotFlight(p, new Vector3(4.3f, 3f - k * 7f, 0f), DamageType.Poison, true, Time.frameCount % 2 == 0); else if (k - Time.deltaTime / 0.7f < 1f) Fx.ShotLand(Spot, Vector3.up, DamageType.Poison, 1.5f, true); }, 0.4f, 0.75f, 1.1f, 2.4f);
            Add("bio_bolt", new Vector3(3f, 1.7f, -2f), new Vector3(3f, 1.1f, 1f), null, t => { float k = t / 0.4f; Vector3 v = new Vector3(0f, 0f, 14f); if (k < 1f) Fx.ShotFlight(plate + back * (5.6f * (1f - k)), v, DamageType.Shock, false, true); else if (k - Time.deltaTime / 0.4f < 1f) Fx.ShotLand(plate, back, DamageType.Shock, 0f, false); }, 0.25f, 0.42f, 0.55f, 1f);
            Add("spores", mid, chest, () => Fx.Spores(new Vector3(0f, 1f, 0f), 2f), null, 0.15f, 0.7f, 1.8f, 3.5f);
            Add("membrane", new Vector3(0f, 2.6f, -6f), new Vector3(0f, 0f, 0f), () => { Prop(PrimitiveType.Sphere, new Vector3(0f, 0.4f, 0f), new Vector3(2f, 1.6f, 2f), new Color(0.12f, 0.03f, 0.04f), 0f); NestMembrane.Make(stage.transform, Spot, 4f, 0.8f, 2f, 0.05f); }, null, 0.3f, 0.9f, 1.6f, 2.4f);
            string only = Environment.GetEnvironmentVariable("VFX_ONLY"); if (!string.IsNullOrEmpty(only)) { string[] want = only.Split(','); shots.RemoveAll(s => !Array.Exists(want, w => s.name.Contains(w))); }
        }

        // ---------- 한 프레임 ----------
        private static void Frame()
        {
            if (done) return; try { Next(); } catch (Exception e) { Debug.LogException(e); Finish(); }
        }

        private static void Next()
        {
            if (limitAt > 0) { Limits(); return; }
            if (index < 0 || taken == 4) { index++; taken = 0; seen = 0f; wait = 4; Clean(); if (index >= shots.Count) { limitAt = 1; return; } cam.transform.position = shots[index].eye; cam.transform.LookAt(shots[index].look); return; }
            Shot s = shots[index]; if (wait > 0) { if (--wait > 0) return; Snap(); before = frame.GetPixels32(); began = Time.time; s.begin?.Invoke(); return; }
            float t = Time.time - began; if (t + 0.001f >= s.at[taken])
            {
                Snap(); Color32[] now = frame.GetPixels32(); int changed = 0; for (int i = 0; i < now.Length; i++) if (Mathf.Abs(now[i].r - before[i].r) + Mathf.Abs(now[i].g - before[i].g) + Mathf.Abs(now[i].b - before[i].b) > 24) changed++; seen = Mathf.Max(seen, changed / (float)now.Length);
                sheet.SetPixels32(taken % 2 * W, (1 - taken / 2) * H, W, H, now); taken++; if (taken == 4) { sheet.Apply(); File.WriteAllBytes(Path.Combine(dir, $"vfx_{s.name}.png"), sheet.EncodeToPNG()); Report($"{s.name}이 보인다", seen > 0.002f, $"화면의 {seen * 100f:F1}%"); return; }
            }
            s.each?.Invoke(t);
        }

        private static void Clean() { FxCore.I.Clear(); if (prop != null) { Object.Destroy(prop); prop = null; } if (shield != null) Object.Destroy(shield.gameObject); if (fence != null) Object.Destroy(fence.gameObject); foreach (NestMembrane m in stage.GetComponentsInChildren<NestMembrane>()) Object.Destroy(m.gameObject); }

        private static void Snap() { cam.Render(); RenderTexture.active = film; frame.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = null; }

        // ---------- 상한 ----------
        private static void Limits()
        {
            FxCore c = FxCore.I;
            if (limitAt == 1)
            {
                cam.transform.position = new Vector3(0f, 2.6f, -13f); cam.transform.LookAt(new Vector3(0f, 1f, 0f)); for (int i = 0; i < 10; i++) Fx.Impact(Spot, Vector3.up, SurfaceKind.Dirt, 1f, ground); Report("같은 자리 탄흔은 하나로", c.MarkCount == 1, $"{c.MarkCount}개"); Fx.Explosion(Spot, 5f, Payload.Blast);
                Recorder r = Recorder.Get("GC.Alloc"); r.enabled = false; r.FilterToCurrentThread(); r.enabled = true; Fx.Explosion(Spot, 5f, Payload.Blast); Fx.Impact(Spot, Vector3.up, SurfaceKind.Dirt, 1f, ground); Fx.Tracer(Vector3.up, Vector3.forward * 9f, true, false); r.enabled = false; r.CollectFromAllThreads(); Report("효과를 부를 때 할당 없음", r.sampleBlockCount == 0, $"{r.sampleBlockCount}번");
                for (int i = 0; i < 60; i++) Fx.Explosion(new Vector3(i % 10 - 5f, 0.1f, i / 10), 5f, (Payload)(i % 3)); for (int i = 0; i < 400; i++) Fx.Impact(new Vector3(i % 20 - 10f, 0f, i / 20), Vector3.up, SurfaceKind.Dirt, 1f, ground);
                Report("입자·조각·자국 상한", c.SoftCount <= FxCore.MaxSoft && c.GlowCount <= FxCore.MaxGlow && c.BendCount <= FxCore.MaxBend && c.ChunkCount <= FxCore.MaxChunks && c.MarkCount <= FxCore.MaxMarks, $"연기 {c.SoftCount}, 빛 {c.GlowCount}, 휨 {c.BendCount}, 조각 {c.ChunkCount}, 자국 {c.MarkCount}");
                float near = c.Detail(cam.transform.position), far = c.Detail(cam.transform.position + Vector3.forward * 120f), none = c.Detail(cam.transform.position + Vector3.forward * 400f); Report("멀수록 줄인다", near > far && far > 0f && none == 0f, $"{near:F2} → {far:F2} → {none:F2}"); limitAt = 2; return;
            }
            if (++limitAt < 40) return; Report("겹쳐 그리기 재기", c.Covered > 0f, $"60발이 겹쳤을 때 화면 {c.Covered:F0}겹(줄이기 전), 상한 {FxCore.Cover:F0}겹"); Snap(); File.WriteAllBytes(Path.Combine(dir, "vfx_limit.png"), frame.EncodeToPNG()); Finish();
        }

        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[VfxCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            done = true; Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[VfxCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}, 사진 {dir}"); Time.captureDeltaTime = 0f;
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
