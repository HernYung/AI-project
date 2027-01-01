using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.Story;
using RPG.Weapons;
using RPG.World;
using Unity.Collections;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>손맛과 위험: 결을 따라 캐기, 과열, 덩이 빨아들이기, 공명과 몰려오는 무리, 명중 표시, 반동, 강화가 손에 닿는가. RPG_FEEL에 폴더를 주면 소리까지 담은 화면을 남긴다.</summary>
    public static class FeelPlayCheck
    {
        [MenuItem("RPG/점검/손맛")] public static void Run() => RunIn("Feel", "Assets/Scenes/Region01.unity");

        // ---------- 화면과 소리를 담는다 ----------
        private const int Wide = 1280, High = 720, Rate = 30;
        private static string folder; private static int frame; private static RenderTexture ui, world, panelWas; private static PanelSettings panel; private static Texture2D top, back; private static FileStream sound; private static bool rolling, clearWas; private static Color clearColor;
        private static readonly float[] linear = Enumerable.Range(0, 256).Select(i => Mathf.GammaToLinearSpace(i / 255f)).ToArray(); private static readonly byte[] gamma = Enumerable.Range(0, 4096).Select(i => (byte)Mathf.RoundToInt(255f * Mathf.LinearToGammaSpace(i / 4095f))).ToArray();

        internal static void Roll(string name)
        {
            string root = Environment.GetEnvironmentVariable("RPG_FEEL"); if (string.IsNullOrEmpty(root)) return; folder = Path.Combine(root, name); Directory.CreateDirectory(folder); frame = 0;
            if (world == null) { panel = Resources.Load<PanelSettings>("UI/Panel"); panelWas = panel.targetTexture; clearWas = panel.clearColor; clearColor = panel.colorClearValue; ui = new RenderTexture(Wide, High, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); world = new RenderTexture(Wide, High, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); top = new Texture2D(Wide, High, TextureFormat.RGBA32, false); back = new Texture2D(Wide, High, TextureFormat.RGBA32, false); }
            panel.targetTexture = ui; panel.clearColor = true; panel.colorClearValue = Color.clear; Camera.main.targetTexture = world; Time.captureFramerate = Rate; sound = File.Create(Path.Combine(folder, "sound.f32")); rolling = AudioRenderer.Start(); Debug.Log($"[FeelCheck] 녹화 {name}: 소리 {(rolling ? "담음" : "못 담음")} {AudioSettings.outputSampleRate}Hz {AudioSettings.speakerMode}");
        }
        internal static void Take()
        {
            if (folder == null) return;
            if (rolling) { int n = AudioRenderer.GetSampleCountForCaptureFrame(), ch = AudioSettings.speakerMode == AudioSpeakerMode.Mono ? 1 : 2; if (n > 0) { var b = new NativeArray<float>(n * ch, Allocator.Temp); if (AudioRenderer.Render(b)) sound.Write(b.Reinterpret<byte>(4).ToArray(), 0, n * ch * 4); b.Dispose(); } }
            void Grab(RenderTexture r, Texture2D to) { RenderTexture was = RenderTexture.active; RenderTexture.active = r; to.ReadPixels(new Rect(0, 0, Wide, High), 0, 0); RenderTexture.active = was; } Grab(ui, top); Grab(world, back); var u = top.GetPixelData<Color32>(0); var v = back.GetPixelData<Color32>(0);
            byte Mix(byte a, byte b, float k) => gamma[(int)(Mathf.Min(1f, linear[a] + linear[b] * k) * 4095f)];
            for (int k = 0; k < u.Length; k++) { Color32 p = u[k]; if (p.a == 0) continue; Color32 q = v[k]; float a = 1f - p.a / 255f; v[k] = new Color32(Mix(p.r, q.r, a), Mix(p.g, q.g, a), Mix(p.b, q.b, a), 255); } File.WriteAllBytes($"{folder}/{frame++:00000}.jpg", back.EncodeToJPG(90));
        }
        internal static void Cut() { if (folder == null) return; folder = null; Time.captureFramerate = 0; if (rolling) AudioRenderer.Stop(); rolling = false; sound?.Dispose(); sound = null; }
        internal static void Wrap() { Cut(); if (world == null) return; panel.targetTexture = panelWas; panel.clearColor = clearWas; panel.colorClearValue = clearColor; if (Camera.main != null) Camera.main.targetTexture = null; ui.Release(); world.Release(); ui = world = null; }

        // ---------- 사람처럼 겨눈다 ----------
        private static Transform eye; private static float yaw, pitch; private static Vector3 seen;
        /// <summary>좌우는 몸이, 위아래는 눈이. 한 번에 딱 붙지 않고 따라간다.</summary>
        internal static void Aim(Vector3 at, float quick = 9f)
        {
            Vector3 e = Quaternion.LookRotation(at - eye.position).eulerAngles; float k = quick <= 0f ? 1f : 1f - Mathf.Exp(-quick * Time.deltaTime); yaw = Mathf.LerpAngle(yaw, e.y, k); pitch = Mathf.LerpAngle(pitch, Mathf.DeltaAngle(0f, e.x), k); Man.rotation = Quaternion.Euler(0f, yaw, 0f); eye.localRotation = Quaternion.Euler(Mathf.Clamp(pitch, -85f, 85f), 0f, 0f);
        }
        internal static Vector3 Eye => eye.position;
        /// <summary>다른 점검이 눈을 빌려 쓴다.</summary>
        internal static void Begin(Vector3 at) { eye = Camera.main.transform; Aim(at, 0f); }
        internal static IEnumerator Hold(float seconds, Func<Vector3> at) { for (float end = Time.time + seconds; Time.time < end;) { Aim(at()); Take(); yield return null; } }
        private static Bounds Hull(OreVein v) { var all = v.GetComponentsInChildren<Collider>(); Bounds b = all[0].bounds; foreach (Collider c in all) b.Encapsulate(c.bounds); return b; }

        /// <summary>광맥 앞에서 몸이 들어가고 겉이 보이는 자리.</summary>
        private static bool Front(OreVein v)
        {
            Bounds b = Hull(v); Vector3 mid = b.center; for (float far = 1.3f; far < 3.6f; far += .2f) for (int a = 0; a < 360; a += 15)
            {
                Vector3 p = mid + Quaternion.Euler(0f, a, 0f) * Vector3.forward * (Mathf.Min(b.extents.x, b.extents.z) * .6f + far); if (!Physics.Raycast(p + Vector3.up * 4f, Vector3.down, out RaycastHit g, 9f, ~0, QueryTriggerInteraction.Ignore) || g.normal.y < .8f || g.collider.GetComponentInParent<OreVein>() != null) continue;
                if (Physics.CheckCapsule(g.point + Vector3.up * .5f, g.point + Vector3.up * 1.5f, .36f, ~0, QueryTriggerInteraction.Ignore)) continue; Vector3 look = g.point + Vector3.up * 1.68f, to = new Vector3(mid.x, Mathf.Clamp(g.point.y + 1.1f, b.min.y, b.max.y), mid.z) - look;
                if (!Physics.Raycast(look, to, out RaycastHit h, 2.4f, ~0, QueryTriggerInteraction.Ignore) || h.collider.GetComponentInParent<OreVein>() != v) continue; Stand(g.point); seen = h.point; Aim(h.point, 0f); return true;
            }
            return false;
        }
        private static int Loose(string id) => Pickup.Loose.Count(p => p.Stack != null && p.Stack.item.id == id);

        internal static IEnumerator Script()
        {
            yield return Until(() => Object.FindFirstObjectByType<Opening>() != null && Camera.main != null, 20f); Object.FindFirstObjectByType<Opening>()?.Skip(); yield return 1.5f; eye = Camera.main.transform; Man.GetComponent<FirstPersonController>().enabled = false; WeaponArsenal arms = Man.GetComponent<WeaponArsenal>(); Inventory bag = Inventory.I; PlayerHealth me = PlayerHealth.I; PlayerGrowth growth = PlayerGrowth.I;
            BodySuit.Set(true); me.Invulnerable = true; /* 둘레의 벌레가 점검을 끊지 않게 */ if (DayCycle.I != null) DayCycle.I.SetHour(15.5f); if (Weather.I != null) Weather.I.Set(WeatherKind.Clear, true); ItemData crystal = Of("ore_crystal"); bag.Store.Add(Of("tool_miner"), 1); bag.Use(bag.Store.Find(Of("tool_miner"))); yield return 2f; HeldTool drill = HeldTool.InHand; Report("채광기를 든다", drill != null && drill.kind == HeldTool.Kind.Miner); if (drill == null) yield break;

            // 결을 벗어나 한 곳만 대고 캐면
            var veins = Object.FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item == crystal).ToList(); OreVein First(string site, int least) => veins.Where(v => v != null && v.name.Contains(site) && v.Left >= least).OrderByDescending(v => v.Left).FirstOrDefault(Front); drill.Scripted = true; Suction.InScript = true;
            OreVein plain = First("farm", 4); Report("멀리 큰 광맥이 있다", plain != null); if (plain == null) yield break; yield return .6f; plain.toughness *= 2f; /* 작은 광맥이 과열 전에 다 깨지지 않게 단단히 한다 */ Vector3 dull = Vector3.zero; drill.ScriptUse = true; float from = Time.time; int had = plain.Left; bool jam = false; float jammed = 0f;
            while (Time.time < from + 11f && plain != null) { if (plain.Seam != null) { if (dull == Vector3.zero || Vector3.Distance(dull, plain.Seam.transform.position) < plain.Seam.Reach * 1.6f || !Hits(plain, dull)) dull = Away(plain); Aim(dull); } if (DrillHeat.Jammed && !jam) { jam = true; jammed = Time.time - from; } if (jam) break; yield return null; }
            drill.ScriptUse = false; float slow = plain != null && had > plain.Left ? (Time.time - from) / (had - plain.Left) / 2f : 99f; if (plain != null) plain.toughness /= 2f; Report("한 곳만 대고 캐면 달아올라 멈춘다", jam && jammed > 5f && jammed < 10f, $"{jammed:F1}초, 한 덩이에 {slow:F2}초"); yield return 2.6f; Report("식으면 다시 돈다", !DrillHeat.Jammed && DrillHeat.Level < .3f, $"{DrillHeat.Level:F2}");

            // 결을 따라 캐면: 큰 광맥을 통째로
            OreVein big = First("mine", 6) ?? First("relay", 6); Report("광산 길목의 큰 광맥", big != null, big != null ? $"{big.name}, {big.Left}덩이" : ""); if (big == null) yield break; StatSheet.Player.Set("check", new[] { new StatMod { key = Stat.Resonance, mul = .01f } }); int before = bag.Store.Count(crystal), count = big.Left, best = 0, clean = 0; bool broke = false; float hottest = 0f; void Broke(OreVein v) { if (v == big) broke = true; } void Clean(OreVein v) { if (v == big) clean++; } OreVein.Broken += Broke; OreVein.Clean += Clean;
            Bounds box = Hull(big); yield return .3f; Roll("mine"); yield return Hold(.9f, () => box.center); drill.ScriptUse = true; from = Time.time; Vector3 last = box.center;
            while (!broke && Time.time < from + 40f) { foreach (Creature c in CreatureWorld.All.ToArray()) if (c != null && !c.data.Rooted && Vector3.Distance(c.transform.position, Man.position) < 30f) Object.Destroy(c.gameObject); /* 땅속에서 나온 것에 물려 눈이 가리면 캐기를 잴 수 없다 */ if (big != null && big.Seam != null) last = big.Seam.transform.position; Aim(last, 8f); best = Mathf.Max(best, big != null ? big.Streak : 0); hottest = Mathf.Max(hottest, DrillHeat.Level); if (big != null && Time.time - from > 15f && Time.frameCount % 120 == 0) Debug.Log($"[FeelCheck] 늦다: {big.Left}덩이 남음, 결 {(big.Seam != null ? $"{Vector3.Distance(eye.position, big.Seam.transform.position):F2}m 보임 {big.Seam.InSight()}, 앞에 {(Area.Ray(eye.position, (big.Seam.transform.position - eye.position).normalized, out RaycastHit w, 4f, Man.gameObject) ? $"{w.collider.name}({w.collider.transform.root.name}) {w.distance:F2}m" : "-")}" : "없음")}, 맞는 중 {big.OnSeam}"); Take(); yield return null; }
            float took = Time.time - from; drill.ScriptUse = false; yield return Hold(2.2f, () => last); Cut(); OreVein.Broken -= Broke; OreVein.Clean -= Clean; int got = bag.Store.Count(crystal) - before;
            Report("결을 따라 끝까지 캔다", broke, $"{count}덩이에 {took:F1}초"); Report("결을 맞히면 훨씬 빠르다", broke && took / count < slow * .7f, $"한 덩이 {took / count:F2}초 (그냥 {slow:F2}초)"); Report("이어 맞힌 수가 는다", best >= 4, $"{best}"); Report("결을 따라가면 덜 뜨겁다", hottest < .95f, $"{hottest:F2}"); Report("깨끗하게 떼면 하나 더", clean == 1, $"{clean}번"); Report("덩이가 저절로 들어온다", got >= count - 1 && got <= count + 1, $"{got}개 (짐 {bag.Load:F0}/{bag.Limit:F0}kg)");

            // 공명: 더 캐면 몰려온다
            bag.Store.Remove(crystal, bag.Store.Count(crystal)); StatSheet.Player.Remove("check"); for (float end = Time.time + 1f; Time.time < end;) yield return null; float Open(OreVein v) { Vector3 o = Hull(v).center + Vector3.up * 2.2f; int free = 0; for (int a = 0; a < 360; a += 15) if (!Physics.Raycast(o, Quaternion.Euler(0f, a, 0f) * Vector3.forward, 38f, ~0, QueryTriggerInteraction.Ignore)) free++; if (DayCycle.I != null && !Physics.Raycast(o, DayCycle.I.SunDirection, 400f, ~0, QueryTriggerInteraction.Ignore)) free += 12; return free; } // 볕이 드는 트인 자리라야 화면으로 판정할 수 있다
            OreVein Wide() => veins.Where(v => v != null && v.Left >= 5 && !CreatureLand.Safe(v.transform.position)).OrderByDescending(v => Open(v) + (v.name.Contains("nest") || v.name.Contains("relay") ? 4f : 0f)).FirstOrDefault(Front); OreVein loud = Wide(); Report("군체 둥지 쪽 광맥", loud != null, loud != null ? $"{loud.name}, 트인 정도 {Open(loud)}/36" : ""); if (loud == null) yield break; int called = StoryEvents.Count(Resonance.Call), won = StoryEvents.Count(Resonance.Survived); foreach (Creature c in CreatureWorld.All.ToArray()) if (Vector3.Distance(c.transform.position, loud.transform.position) < 80f && !c.data.Rooted) Object.Destroy(c.gameObject); StatSheet.Player.Set("check", new[] { new StatMod { key = Stat.Resonance, mul = 2.2f } }); me.Invulnerable = true;
            foreach (WeaponData w in Enumerable.Range(0, arms.WeaponCount).Select(arms.WeaponAt).ToArray()) if (w.id == "rifle_gauss" && arms.Allowed != null && !arms.Allowed(w)) bag.Store.Add(Of("rifle_gauss"), 1); arms.AddAmmo(AmmoType.Rifle, 400);
            last = seen; yield return .4f; Roll("swarm"); drill.ScriptUse = true; from = Time.time; while (StoryEvents.Count(Resonance.Call) == called && Time.time < from + 45f) { if (loud == null) { drill.ScriptUse = false; loud = Wide(); if (loud == null) break; last = seen; drill.ScriptUse = true; } OreVein now = OreVein.Working != null ? OreVein.Working : loud; if (now.Seam != null) last = now.Seam.transform.position; else if (now == loud && !Hits(loud, last)) last = seen; Aim(last, 8f); Take(); yield return null; }
            drill.ScriptUse = false; Report("공명이 터진다", StoryEvents.Count(Resonance.Call) > called, $"{Time.time - from:F0}초"); yield return Hold(.4f, () => last); var pack = Resonance.Swarm.ToList(); Report("둘레에 사는 것들이 무리로 온다", pack.Count >= 2 || pack.Count == 1 && pack[0].data.health >= 1000f, $"{pack.Count}마리 {string.Join("·", pack.Select(c => c.data.displayName).Distinct())}, {(pack.Count > 0 ? Vector3.Distance(pack[0].transform.position, Man.position) : 0f):F0}m"); if (pack.Count == 0) { Wrap(); yield break; } float rang = Time.time, met = 0f;

            // 총: 반동은 튀었다 돌아오고, 맞히면 표시가 뜬다
            int rifle = Enumerable.Range(0, arms.WeaponCount).First(i => arms.WeaponAt(i).id == "rifle_gauss"); arms.Equip(rifle); int kills = 0, hits = 0; void Told(HitKind k) { if (k == HitKind.Kill) kills++; else hits++; } HitFeedback.Landed += Told; arms.Scripted = true; Creature foe = null; float burst = 0f, fight = Time.time + 110f; var most = new HashSet<Creature>(pack); bool second = false; Creature led = null; Vector3 wasAt = Vector3.zero, pace = Vector3.zero; float tell = 0f, pick = 0f;
            while (Resonance.Swarming && Time.time < fight)
            {
                foreach (Creature c in Resonance.Swarm) if (c != null && most.Add(c)) second = true;
                if (foe == null || foe.Dead || Time.time > pick) { pick = Time.time + 2f; Creature was = foe; foe = CreatureWorld.All.Where(c => c != null && !c.Dead && (Resonance.Swarm.Contains(c) || c.Busy && Vector3.Distance(c.transform.position, Man.position) < 20f)).OrderBy(c => Vector3.Distance(c.transform.position, Man.position) + (Physics.Linecast(eye.position, c.body.Chest, 1, QueryTriggerInteraction.Ignore) ? 30f : 0f) - (c == was ? 3f : 0f)).FirstOrDefault(); } /* 가린 것만 붙들고 있지 않는다 */ if (foe == null) { Take(); yield return null; continue; }
                Vector3 chest = foe.body.Chest; if (led == foe && Time.deltaTime > 0f) pace = Vector3.Lerp(pace, (chest - wasAt) / Time.deltaTime, .3f); else pace = Vector3.zero; led = foe; wasAt = chest; Aim(chest + pace / 16f, 16f); /* 도는 것을 눈이 뒤늦게 따라가지 않게 앞을 본다 */ if (Time.time > tell) { tell = Time.time + 8f; Debug.Log($"[FeelCheck] 싸움 {Time.time - rang:F0}초: " + string.Join(", ", Resonance.Swarm.Where(c => c != null).Select(c => $"{c.data.displayName} {Vector3.Distance(c.transform.position, Man.position):F0}m {(Physics.Linecast(eye.position, c.body.Chest, 1, QueryTriggerInteraction.Ignore) ? "가림" : "보임")}"))); } float far = Vector3.Distance(chest, eye.position); bool close = far < foe.data.radius + 2.2f; /* 발밑에 붙은 것은 가릴 것이 없다 */ if (met == 0f && far < 14f) met = Time.time - rang; bool on = Vector3.Angle(eye.forward, chest - eye.position) < Mathf.Clamp(Mathf.Atan2(foe.data.radius * .7f, far) * Mathf.Rad2Deg, 2f, 14f) && (close || !Physics.Linecast(eye.position, chest - (chest - eye.position).normalized * (foe.data.radius + .6f), 1, QueryTriggerInteraction.Ignore)); arms.ScriptAim = far > 12f; if (Time.time > burst + .9f) burst = Time.time; arms.ScriptFire = on && far < 45f && Time.time < burst + .5f; Gun g = arms.Current; if (g != null && g.Rounds == 0 && !g.Reloading) arms.Reload(); Take(); yield return null;
            }
            arms.ScriptFire = arms.ScriptAim = false; yield return Hold(2f, () => eye.position + Man.forward * 10f); Cut(); HitFeedback.Landed -= Told; Report("맞힐 때마다 알려 준다", hits > 0 && kills >= 1, $"맞힘 {hits}, 쓰러뜨림 {kills}"); Report("둘째 무리가 옆에서 온다", second, $"모두 {most.Count}마리"); Report("부른 지 20초 안에 닿는다", met > 0f && met < 20f, $"{met:F0}초"); Report("버텨 내면 목표가 닫힌다", StoryEvents.Count(Resonance.Survived) > won, $"{Time.time - rang:F0}초, {Resonance.Swarm.Count}마리 남음");
            Gun gun = arms.Current; if (gun != null) { gun.SetRounds(gun.data.magazine); yield return .8f; Vector3 dry = Man.forward; Man.GetComponent<FirstPersonController>().enabled = false; eye.localRotation = Quaternion.identity; yield return .2f; float rest = Pitch(), up = 0f; arms.ScriptFire = true; for (float end = Time.time + .7f; Time.time < end;) { up = Mathf.Max(up, rest - Pitch()); yield return null; } arms.ScriptFire = false; int run = arms.View.Streak; yield return 1.3f; Report("이어 쏘면 위로 튀고 놓으면 돌아온다", up > .5f && up < 12f && Mathf.Abs(rest - Pitch()) < .5f && run >= 4, $"위로 {up:F1}도, 남은 {rest - Pitch():F2}도, 이어 쏨 {run}"); }

            // 강화가 손에 닿는다
            me.Invulnerable = false; StatSheet.Player.Remove("check"); growth.AddStock("ore_energy", 30000); growth.AddStock("ore_iron", 60); growth.AddStock("ore_copper", 60); growth.AddStock(PsiTank.Specimen, 60); string stuck = ""; GrowthData d = GrowthData.I; float load = bag.Limit; foreach (WareDef w in d.wares) growth.Equip(w); foreach (BodyDef b in d.body) while (growth.Raise(b)) { } bool more = true; while (more) { more = false; foreach (SkillDef s in d.skills) if (!growth.Learned(s) && growth.Learn(s)) more = true; } foreach (SkillDef s in d.skills) if (!growth.Learned(s)) stuck += $"{s.name}({growth.BlockLearn(s)}) ";
            Report("모든 갈래의 끝까지 배울 수 있다", stuck == "", stuck); Report("짐이 는다", bag.Limit > load * 1.2f, $"{load:F0} → {bag.Limit:F0}kg"); StatSheet z = StatSheet.Player; Report("다 배워도 한계를 넘지 않는다", z[Stat.ReloadTime] > .4f && z[Stat.MineSpeed] < 3f && z[Stat.Cooldown] > .4f && z[Stat.DamageTaken] > .4f, $"장전 {z[Stat.ReloadTime]:F2}, 캐기 {z[Stat.MineSpeed]:F2}, 재사용 {z[Stat.Cooldown]:F2}, 피해 {z[Stat.DamageTaken]:F2}"); Report("갈래마다 기술이 다섯 넘게 있다", d.roots.All(r => d.skills.Count(s => s.root == r.id) >= 5)); Suction.InScript = false; Wrap();
        }
        private static float Pitch() => Mathf.DeltaAngle(0f, eye.localEulerAngles.x);
        private static bool Hits(OreVein v, Vector3 at) => Physics.Raycast(eye.position, at - eye.position, out RaycastHit h, 2.6f, ~0, QueryTriggerInteraction.Ignore) && h.collider.GetComponentInParent<OreVein>() == v;
        private static Vector3 Away(OreVein v) { Bounds b = Hull(v); Vector3 best = seen; float far = 0f; for (int i = 0; i < 40; i++) { Vector3 p = b.center + Vector3.Scale(UnityEngine.Random.insideUnitSphere, b.extents * .8f); if (!Physics.Raycast(eye.position, p - eye.position, out RaycastHit h, 2.6f, ~0, QueryTriggerInteraction.Ignore) || h.collider.GetComponentInParent<OreVein>() != v) continue; float d = Vector3.Distance(h.point, v.Seam.transform.position); if (d > far) { far = d; best = h.point; } } return best; }
    }
}
