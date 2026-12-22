using RPG.Player;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 사격장을 실제 플레이 상태로 돌려 검사한다: 무기마다 과녁에 피해가 들어가는가, 쏜 만큼 탄이 줄고 표시등이 꺼지는가, 탄창이 빠졌다 들어오며 다시 차는가,
    /// 불탐·마비가 걸리는가. 수류탄마다 피해, 구역, 연막의 시야 가림이 나타나는가. 도는 동안 오류 기록이 없는가.
    /// 명령줄(-quit 없이, WeaponRangeBuilder.Build 뒤에): -executeMethod RPG.EditorTools.WeaponPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class WeaponPlayCheck
    {
        private const string Key = "RPG.WeaponPlayCheck";
        private enum Step { Start, Feet, FeetWait, Equip, Shoot, Settle, Reload, Toss, Watch }
        private static Step step;
        private static float mark, magFar;
        private static int item, rounds0, reserve0, carried0, errors;
        private static bool failed, sawFx;
        private static WeaponArsenal arsenal;
        private static CharacterController body;
        private static RangeTarget target;
        private static string firstError;

        static WeaponPlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return;
            EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run()
        {
            EditorSceneManager.OpenScene(WeaponRangeBuilder.ScenePath);
            SessionState.SetBool(Key, true);
            EditorApplication.EnterPlaymode();
        }

        private static void Listen(string text, string trace, LogType type)
        {
            if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}";
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1.5f) return;
            float t = Time.time - mark; Gun gun = arsenal != null ? arsenal.Current : null;
            switch (step)
            {
                case Step.Start:
                    arsenal = Object.FindFirstObjectByType<WeaponArsenal>(); body = arsenal.GetComponent<CharacterController>(); arsenal.GetComponent<FirstPersonController>().enabled = false; arsenal.Scripted = true;
                    Debug.Log($"[WeaponCheck] 무기 {arsenal.WeaponCount}, 수류탄 {arsenal.GrenadeKinds}"); Report("효과 물체가 장면에 있다", WeaponFx.I != null && Ballistics.I != null && AreaZones.I != null, ""); Report("눈높이 1.65m", Mathf.Abs(arsenal.View.Eye.localPosition.y - 1.65f) < 0.001f, $"{arsenal.View.Eye.localPosition.y:F2}m"); item = 0;
                    body.enabled = false; body.transform.SetPositionAndRotation(new Vector3(60f, 0.05f, -60f), Quaternion.identity); body.enabled = true; target = WeaponRangeBuilder.Target("FeetTarget", new Vector3(60f, -1.15f, -59.4f)); target.maxHealth = 1e6f; Physics.SyncTransforms(); arsenal.Equip(3); Go(Step.Feet); break;

                case Step.Feet: // 발 바로 앞을 내려다보고 쏜다: 레이가 제 몸 캡슐에 막히면 안 된다
                    if (arsenal.Switching || t < 1.2f) return; Vector3 low = target.transform.position + Vector3.up * 1.62f - arsenal.View.Eye.position; arsenal.View.Eye.localRotation = Quaternion.LookRotation(low); arsenal.ScriptFire = true; Go(Step.FeetWait); break;
                case Step.FeetWait:
                    if (t < 0.25f) return; arsenal.ScriptFire = false; if (t < 0.6f) return; Report("발밑을 보고 쏴도 과녁에 맞는다", target.Taken > 0f, $"내려다본 각 {Mathf.DeltaAngle(0f, arsenal.View.Eye.localEulerAngles.x):F0}도, 피해 {target.Taken:F0}"); arsenal.Refill(); Begin(); break;

                case Step.Equip: // 빈 땅에 과녁 하나를 세우고 조준한다
                    if (arsenal.Switching || arsenal.Index != item) { if (t > 5f) { Report(Name + ": 들기", false, "무기가 바뀌지 않는다"); NextWeapon(); } return; }
                    if (t < 0.6f) return; // 옮긴 자리와 과녁이 물리에 반영된 뒤
                    AimAt(target.transform.position + Vector3.up * 1.15f, gun.data.projectile); rounds0 = gun.Rounds; reserve0 = arsenal.Ammo(gun.data.ammo); shots0 = gun.ShotsFired; hot = false; arsenal.ScriptAim = true; Go(Step.Shoot); break;

                case Step.Shoot:
                    if (t < 0.7f) return; // 조준이 끝나기를 기다린다
                    bool hold = gun.data.mode == FireMode.Auto || gun.data.mode == FireMode.Spray; arsenal.ScriptFire = hold || Mathf.Repeat(t - 0.7f, 1.4f) < 1.1f; hot |= target.Status != null && target.Status.Has(gun.data.status);
                    int fired = gun.ShotsFired - shots0; bool enough = target.Taken > 0f && fired >= Mathf.Min(3, gun.data.magazine);
                    if (!enough && t < 9f && gun.Rounds > 0) return;
                    arsenal.ScriptFire = false; Go(Step.Settle); break;

                case Step.Settle: // 날아가는 탄이 닿을 때까지
                    hot |= target.Status != null && target.Status.Has(gun.data.status); if (t < 1.2f && !(gun.Rounds == 0 && target.Taken > 0f)) return;
                    DamageType type = gun.data.damageType; float hurt = target.ByType[(int)type]; int used = gun.ShotsFired - shots0;
                    Report($"{Name}: 과녁 피해", hurt > 0f, $"{used}발, {type} {hurt:F0}, 전부 {target.Taken:F0}, 거리 {Range(gun.data):F0}m"); Report($"{Name}: 탄약 감소", used > 0 && gun.Rounds == rounds0 - used, $"{rounds0} → {gun.Rounds}");
                    if (gun.data.status != StatusKind.None) Report($"{Name}: {gun.data.status}", hot, "");
                    if (gun.model.pips.Length > 0) { int lit = 0; foreach (Renderer r in gun.model.pips) if (r.sharedMaterial == gun.model.pipOn) lit++; int want = gun.Rounds == 0 ? 0 : Mathf.Clamp(Mathf.CeilToInt(gun.model.pips.Length * gun.Rounds / (float)gun.data.magazine), 1, gun.model.pips.Length); Report($"{Name}: 잔탄 막대등", lit == want, $"{lit}/{gun.model.pips.Length}"); }
                    arsenal.ScriptAim = false; rounds0 = lastRounds = gun.Rounds; loaded = 0; magFar = 0f; arsenal.Reload(); Go(Step.Reload); break;

                case Step.Reload:
                    magFar = Mathf.Max(magFar, gun.model.MagazineOffset.magnitude); if (gun.Rounds > lastRounds) loaded++; lastRounds = gun.Rounds; if (gun.Reloading && t < gun.data.reloadTime + 3f) return;
                    int need = gun.data.magazine - rounds0; Report($"{Name}: 재장전", gun.Rounds == gun.data.magazine && arsenal.Ammo(gun.data.ammo) == reserve0 - need, $"{rounds0} → {gun.Rounds}, 가진 탄 {reserve0} → {arsenal.Ammo(gun.data.ammo)}, {t:F1}초");
                    if (gun.data.singleLoad) Report($"{Name}: 한 발씩 채운다", loaded >= need, $"{loaded}번");
                    if (gun.model.magazine != null) Report($"{Name}: 탄창이 빠졌다 들어온다", magFar > gun.model.magOut.magnitude * 0.8f && gun.model.MagazineOffset.magnitude < 0.001f && gun.model.magazine.gameObject.activeSelf, $"최대 {magFar:F2}m");
                    NextWeapon(); break;

                case Step.Toss:
                    if (t < 0.6f) return; GrenadeData g = arsenal.Grenade; carried0 = arsenal.GrenadeCount; hot = sawFx = false; Vector3 at = target.transform.position;
                    TossAt(g.fuse == Fuse.Stick ? at + Vector3.up * 1.1f : at + new Vector3(0, 0, g.fuse == Fuse.Mine ? -0.7f : -1f), g); arsenal.Throw(); Go(Step.Watch); break;

                case Step.Watch:
                    GrenadeData d = arsenal.Grenade; hot |= target.Status != null && target.Status.Has(d.status); Vector3 eye = arsenal.View.Eye.position, chest = target.transform.position + Vector3.up * 1.1f; sawFx |= AreaZones.I.Blocks(eye, chest);
                    bool smoke = d.payload == Payload.Smoke, done = smoke ? sawFx : target.Taken > 0f && (d.status == StatusKind.None || hot) && (d.zoneRadius <= 0f || target.Taken > d.damage + 5f); if (!done && t < 9f) return;
                    string what = $"[수류탄] {d.displayName}"; Report($"{what}: 개수 감소", arsenal.GrenadeCount == carried0 - 1, $"{carried0} → {arsenal.GrenadeCount}");
                    if (smoke) Report($"{what}: 시야 가림", sawFx && target.Taken == 0f, $"{t:F1}초 만에 가려짐");
                    else { DamageType kind = d.payload == Payload.Gas ? DamageType.Poison : d.damageType; Report($"{what}: 피해", target.ByType[(int)kind] > 0f, $"{kind} {target.ByType[(int)kind]:F0}, {t:F1}초"); }
                    if (d.status != StatusKind.None) Report($"{what}: {d.status}", hot, ""); if (d.zoneRadius > 0f) Report($"{what}: 구역이 남는다", AreaZones.I.Count > 0, $"구역 {AreaZones.I.Count}");
                    item++; Begin(); break;
            }
        }

        private static int shots0, lastRounds, loaded; private static bool hot;
        private static string Name => arsenal.DataAt(item).displayName;
        /// <summary>검사할 거리: 사거리에 맞춘다.</summary>
        private static float Range(WeaponData d) => d.shot == ShotKind.Flame ? 5f : d.shot == ShotKind.Arc ? 12f : d.shot == ShotKind.Launch ? 24f : d.pellets > 1 ? 8f : d.range < 100f ? 15f : 40f;

        private static void NextWeapon() { arsenal.Refill(); item++; Begin(); }

        /// <summary>item번째를 준비한다: 무기를 다 보면 수류탄, 그다음 끝.</summary>
        private static void Begin()
        {
            arsenal.ScriptFire = arsenal.ScriptAim = false; int n = arsenal.WeaponCount; if (item >= n + arsenal.GrenadeKinds) { Finish(); return; }
            int mine = -1; for (int i = n; i < n + arsenal.GrenadeKinds; i++) { arsenal.SelectGrenade(i - n); if (arsenal.Grenade.fuse == Fuse.Mine) mine = i; } // 지뢰는 멀리 못 던진다
            bool gun = item < n; Vector3 spot = gun ? new Vector3(60f + item * 6f, 0.05f, -20f) : new Vector3(-150f + (item - n) * 40f, 0.05f, -100f); // 앞 시험의 불과 연기가 닿지 않게 자리를 옮긴다
            body.enabled = false; body.transform.SetPositionAndRotation(spot, Quaternion.identity); body.enabled = true; if (target != null) Object.Destroy(target.gameObject);
            target = WeaponRangeBuilder.Target("CheckTarget", new Vector3(spot.x, 0f, spot.z + (gun ? Range(arsenal.DataAt(item)) : item == mine ? 4.5f : 9f))); target.maxHealth = 1e6f; target.ResetCount(); Physics.SyncTransforms();
            if (gun) { arsenal.Equip(item); Go(Step.Equip); } else { arsenal.SelectGrenade(item - n); Go(Step.Toss); }
        }

        /// <summary>눈을 과녁으로 돌린다. 떨어지는 탄이면 그만큼 위를 본다.</summary>
        private static void AimAt(Vector3 at, GrenadeData round)
        {
            Transform eye = arsenal.View.Eye; Vector3 d = at - eye.position; float flat = new Vector2(d.x, d.z).magnitude, pitch = Mathf.Atan2(d.y, flat) * Mathf.Rad2Deg; if (round != null && round.thrustSpeed <= 0f) pitch += 0.5f * Mathf.Asin(Mathf.Clamp01(-Physics.gravity.y * flat / (round.speed * round.speed))) * Mathf.Rad2Deg;
            body.transform.rotation = Quaternion.LookRotation(new Vector3(d.x, 0, d.z)); eye.localRotation = Quaternion.Euler(-pitch, 0, 0);
        }

        /// <summary>던진 것이 at에 떨어질 고개 각을 찾는다(WeaponArsenal.Release의 던지는 속도와 같은 식).</summary>
        private static void TossAt(Vector3 at, GrenadeData g)
        {
            Transform eye = arsenal.View.Eye; Vector3 d = at - eye.position; float flat = new Vector2(d.x, d.z).magnitude - 0.45f, best = 0f, miss = float.MaxValue;
            for (float p = -60f; p <= 35f; p += 0.25f) { float vx = Mathf.Cos(p * Mathf.Deg2Rad) * g.speed, vy = Mathf.Sin(p * Mathf.Deg2Rad) * g.speed + g.speed * 0.12f, s = flat / vx, y = vy * s + 0.5f * Physics.gravity.y * s * s; if (Mathf.Abs(y - d.y) < miss) { miss = Mathf.Abs(y - d.y); best = p; } }
            body.transform.rotation = Quaternion.LookRotation(new Vector3(d.x, 0, d.z)); eye.localRotation = Quaternion.Euler(-best, 0, 0);
        }

        private static void Go(Step next) { step = next; mark = Time.time; }
        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[WeaponCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[WeaponCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}");
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false);
            if (Application.isBatchMode) EditorApplication.Exit(failed ? 3 : 0);
            else EditorApplication.ExitPlaymode();
        }
    }
}
