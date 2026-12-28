using System;
using System.Collections;
using System.IO;
using System.Linq;
using RPG.Coop;
using RPG.FirstPerson;
using RPG.Player;
using RPG.Story;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>감압실과 탈의실(IDEA-0069): 두 문이 함께 열리지 않고, 공기가 빠지고 차며, 우주복을 벗으면 맨몸으로 다닌다. RPG_PHOTOS=1이면 RPG_SHOTS 폴더에 사진을 남긴다.</summary>
    public static class LockPlayCheck
    {
        private static ShipController ship; private static bool both; private static Camera film;
        [MenuItem("RPG/점검/감압실과 탈의실")] public static void Run() => CheckKit.Run("Lock", () =>
        {
            GameObject go = Prop($"{ShipAssembler.Dir}/Ship.prefab", Vector3.zero); ship = go.GetComponent<ShipController>(); MakePlayer(go.transform.TransformPoint(ShipAssembler.Local(4.9f, 17.2f, ShipAssembler.UpperFloor + .08f)), 0f, PlayerKit.Arms.Owned);
            GameObject mast = Box("Relay", new Vector3(150f, 1f, 150f), Vector3.one, new Color32(120, 120, 120, 255)); mast.name = WreckPlacer.NearName; VehicleAssembler.Park(ship); StorySetup.Place(ship, new Vector3(150f, 0f, 150f), new Vector3(0f, 25f, -290f)); SkySetup.Rooms(ship); SaveSetup.Bake(go.scene);
        });

        private static Vector3 At(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
        private const float FL = ShipAssembler.LowerFloor, FU = ShipAssembler.UpperFloor;
        private static float Yaw(float dx, float dy) { Vector3 v = ship.transform.TransformDirection(UseSetup.Way(dx, dy)); return Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg; }
        private static bool Outer(ShipAirlock a) => a.hatch != null ? a.hatch.Fold > .02f : ship.DoorPhase > .02f;
        /// <summary>기다리는 동안 안쪽과 바깥쪽이 함께 열린 순간이 있는지 본다.</summary>
        private static IEnumerator Watch(ShipAirlock a, Func<bool> done, float seconds) { float end = Time.time + seconds; while (!done() && Time.time < end) { if (Outer(a) && (!a.Sealed || a.Level > .01f)) both = true; yield return null; } }

        internal static IEnumerator Shot(string name, Vector3? from = null, Vector3? look = null, float fov = 62f)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (Environment.GetEnvironmentVariable("RPG_PHOTOS") != "1" || string.IsNullOrEmpty(dir)) yield break; Directory.CreateDirectory(dir); Camera eye = Camera.main, cam = eye;
            if (from.HasValue) { if (film == null) { film = Object.Instantiate(eye.gameObject).GetComponent<Camera>(); foreach (Transform t in film.transform.Cast<Transform>().ToArray()) Object.Destroy(t.gameObject); foreach (MonoBehaviour b in film.GetComponents<MonoBehaviour>()) if (b.GetType().Namespace != null && b.GetType().Namespace.StartsWith("RPG")) Object.Destroy(b); if (film.TryGetComponent(out AudioListener l)) Object.Destroy(l); film.tag = "Untagged"; film.enabled = false; film.nearClipPlane = .05f; } cam = film; cam.transform.SetPositionAndRotation(from.Value, Quaternion.LookRotation(look.Value - from.Value)); cam.fieldOfView = fov; }
            const int W = 1280, H = 720; var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); RenderTexture was = cam.targetTexture; cam.targetTexture = hdr; for (int i = 0; i < 6; i++) { cam.Render(); yield return null; } cam.Render(); Graphics.Blit(hdr, ldr); cam.targetTexture = was;
            var t2 = new Texture2D(W, H, TextureFormat.RGB24, false); RenderTexture old = RenderTexture.active; RenderTexture.active = ldr; t2.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/lock_{name}.jpg", t2.EncodeToJPG(92)); Object.Destroy(t2); hdr.Release(); ldr.Release();
        }

        /// <summary>맨몸 사격: 권총은 그대로, 무거운 총은 몸이 밀리고 조준이 풀리고 반동이 커진다. 입고 쏜 것과 견준다.</summary>
        private static IEnumerator Guns(WeaponArsenal arms)
        {
            if (Ballistics.I == null) Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab)); var had = arms.Allowed; arms.Allowed = null; Vector3 spot = At(0f, 11.6f, FL + .05f); var found = new System.Collections.Generic.Dictionary<string, (float back, float aim, float up)>(); WeaponData[] all = Enumerable.Range(0, arms.WeaponCount).Select(arms.WeaponAt).ToArray();
            foreach (bool worn in new[] { true, false }) { BodySuit.Set(worn); foreach (string id in new[] { "pistol_gauss", "rifle_gauss", "shotgun_breach", "sniper_rail" })
            {
                int i = Array.FindIndex(all, w => w.id == id); if (i < 0) continue; Stand(spot, Yaw(0f, 1f)); arms.Equip(i); arms.SetRounds(i, all[i].magazine); yield return Until(() => arms.Index == i && !arms.Switching, 4f); arms.Scripted = true; arms.ScriptAim = true; yield return 1.2f; if (!worn) yield return Shot("arms_aim_" + id); arms.ScriptAim = false; yield return .7f; if (!worn) yield return Shot("arms_" + id); arms.ScriptAim = true; yield return 1.2f; Vector3 from = Man.position; float low = 1f, pitch = 0f, end = Time.time + 1.6f; Transform eye = Camera.main.transform; float level = eye.forward.y; arms.ScriptFire = true;
                while (Time.time < end) { low = Mathf.Min(low, arms.View.Aiming); pitch = Mathf.Max(pitch, eye.forward.y - level); if (all[i].mode == FireMode.Semi && Time.time > end - 1.5f) arms.ScriptFire = false; if (all[i].mode == FireMode.Charge && Time.time > end - .5f) arms.ScriptFire = false; yield return null; } arms.ScriptFire = arms.ScriptAim = false; yield return .3f; found[id + worn] = (Vector3.ProjectOnPlane(Man.position - from, Vector3.up).magnitude, low, pitch); arms.Scripted = false;
            } }
            string all2 = string.Join(" / ", found.Select(f => $"{f.Key} 밀림 {f.Value.back:F2} 조준 {f.Value.aim:F2} 들림 {f.Value.up:F2}")); bool Heavier(string id) => found[id + "False"].back > found[id + "True"].back + .08f && found[id + "False"].aim < found[id + "True"].aim - .15f && found[id + "False"].up > found[id + "True"].up * 1.2f;
            Report("맨몸이면 소총·산탄총·레일건이 밀리고 처지고 튄다", Heavier("rifle_gauss") && Heavier("shotgun_breach") && Heavier("sniper_rail"), all2); Report("권총은 맨몸이어도 같다", found["pistol_gaussFalse"].back < .05f && found["pistol_gaussFalse"].aim > .9f); arms.Allowed = had; arms.EquipBare(); Stand(At(5.64f, 17.4f, FU + .05f), Yaw(0f, 1f)); yield return .8f;
        }

        internal static IEnumerator Script()
        {
            var film0 = Object.FindFirstObjectByType<Opening>(); if (film0 != null) { film0.Skip(); yield return .6f; } BodySuit.Set(true); /* 이야기는 점프슈트로 시작한다. 여기서는 입은 데서부터 본다 */
            ship = Object.FindFirstObjectByType<ShipController>(); both = false; ship.side.needsPower = false; WeaponArsenal arms = Man.GetComponent<WeaponArsenal>(); SuitBay[] bays = Object.FindObjectsByType<SuitBay>(FindObjectsSortMode.None).OrderBy(b => b.owner).ToArray(); ShipAirlock side = ship.side.chamber, cargo = ship.cargo;
            Report("감압실 둘과 걸이 다섯 칸", side != null && cargo != null && bays.Length == 5, $"걸이 {bays.Length}"); if (side == null || cargo == null || bays.Length != 5) yield break; yield return .6f;
            Report("입고 있으면 내 걸이는 비어 있고 승무원 옷은 걸려 있다", BodySuit.Worn && !bays[0].suit.activeSelf && bays.Skip(1).All(b => b.suit.activeSelf)); Report("남의 우주복은 못 입는다", bays.Skip(1).All(b => !b.CanInteract) && bays[0].CanInteract, bays[1].Prompt);
            yield return Shot("room_worn", At(6.25f, 16.2f, FU + 1.75f), At(4.2f, 18.3f, FU + 1.05f), 74f); yield return Shot("room_back", At(5.9f, 17.75f, FU + 1.75f), At(4.4f, 15.9f, FU + 1.05f), 74f);

            // ---------- 벗기 ----------
            Stand(At(5.64f, 17.4f, FU + .05f), Yaw(0f, 1f)); yield return .4f; bays[0].Interact(null); yield return .2f; Report("갈아입는 동안 걸음이 막힌다", BodySuit.Changing && !PlayerState.CanAct); yield return Until(() => !BodySuit.Changing, 8f); yield return .3f;
            Transform body = Man.Find("Body"); Report("벗으면 걸이에 걸리고 맨몸이 된다", !BodySuit.Worn && bays[0].suit.activeSelf && body != null && body.name == "Body" && Man.GetComponent<PlayerView>().Bank.bareBody != null, $"몸 뼈 {body?.GetComponentsInChildren<SkinnedMeshRenderer>().Length}");
            Report("헬멧은 우주복에 있고 무기는 쓸 수 있다", arms.enabled && SuitHelmet.Bare && !Man.GetComponent<SuitHelmet>().Toggle()); yield return Guns(arms); string saved = Object.FindFirstObjectByType<WorldState>().Capture(); Report("저장에 남는다", saved.Contains("\"unsuited\":true"));
            Camera eye = Camera.main; Quaternion was = eye.transform.localRotation; var legs = Man.GetComponent<FirstPersonController>(); legs.enabled = false; eye.transform.localRotation = Quaternion.Euler(62f, 0f, 0f); yield return .5f; yield return Shot("look_down"); eye.transform.localRotation = Quaternion.Euler(4f, 0f, 0f); yield return .2f; yield return Shot("own_eye"); eye.transform.localRotation = was; legs.enabled = true;
            yield return Shot("room_bare", At(6.3f, 16.3f, FU + 1.75f), At(4.2f, 18.0f, FU + 1.0f), 74f);

            // ---------- 벗은 채로는 못 나간다 ----------
            Stand(At(7.2f, 17.1f, FU + .05f), Yaw(1f, 0f)); yield return .2f; Report("벗은 사람이 있으면 감압하지 않는다", !side.Ask(true) && !side.Want); VehicleController rover = Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None).First(v => v.name.Contains("rover")); rover.Board(legs, Man.GetComponent<RPG.Interaction.Interactor>()); Report("벗은 채로는 차를 못 탄다", PlayerState.Riding == null);
            Air.Force = Air.Kind.None; float hp = RPG.Creatures.PlayerHealth.I.Health; yield return 5.2f; Report("공기 없는 곳에서는 숨이 막힌다", RPG.Creatures.PlayerHealth.I.Health < hp, $"{hp:F0} → {RPG.Creatures.PlayerHealth.I.Health:F0}"); Air.Force = null; RPG.Creatures.PlayerHealth.I.Heal(100f);
            BodySuit.Change(true, bays[0].transform); yield return Until(() => !BodySuit.Changing, 8f); yield return .2f; Report("다시 입는다", BodySuit.Worn && arms.enabled && !bays[0].suit.activeSelf);

            // ---------- 사람용 감압 ----------
            Stand(At(7.2f, 17.1f, FU + .05f), Yaw(-1f, 0f)); yield return .3f; AirlockPanel panel = Object.FindObjectsByType<AirlockPanel>(FindObjectsSortMode.None).First(p => p.airlock == side); panel.Interact(null); yield return 1.6f; Report("안쪽 문이 잠기고 공기가 빠진다", side.inner[0].Held && side.inner[0].Phase == 0f && side.Level < 1f && side.Level > 0f && ship.side.Fold == 0f, $"공기 {side.Level:F2}");
            yield return Shot("side_pump", At(6.85f, 17.75f, FU + 1.7f), At(7.3f, 16.2f, FU + 1.2f), 78f); yield return Watch(side, () => ship.side.Open, 25f); Report("공기가 다 빠진 뒤 바깥문이 열린다", side.Vented && ship.side.Open); Report("감압실 안은 숨 쉴 수 없고 탈의실은 괜찮다", Air.At(At(7.2f, 17.1f, FU + 1.6f)) == Air.Kind.None && Air.At(At(5f, 17.2f, FU + 1.6f)) == Air.Kind.Ship);
            yield return .8f; panel.Interact(null); yield return Watch(side, () => side.Ready, 30f); yield return .6f; Report("닫으면 공기가 차고 안쪽 문이 풀린다", side.Ready && ship.side.Shut && !side.inner[0].Held && Air.At(At(7.2f, 17.1f, FU + 1.6f)) == Air.Kind.Ship);
            ship.side.Pad(); yield return 1f; panel.Interact(null); yield return Until(() => side.Ready, 12f); Report("빼는 중에 누르면 되돌린다", side.Ready && ship.side.Fold == 0f);

            // ---------- 격납고 ----------
            Vector3 hall = At(-2.4f, 9.6f, FL + 3.0f); yield return Shot("gate_open", hall, At(.6f, 0f, FL + 2.6f), 78f); Stand(At(1.2f, Wall, FL + .05f)); yield return .2f; ship.ToggleDoor(); yield return 2f; Report("격벽 아래에 사람이 있으면 기다린다", cargo.Want && cargo.Gate > .95f); Stand(At(1.6f, 8.8f, FL + .05f), Yaw(0f, -1f)); yield return 2.6f; yield return Shot("gate_mid", hall, At(.6f, 0f, FL + 2.6f), 78f);
            yield return Until(() => cargo.Sealed, 8f); yield return 1.8f; Report("격벽이 다 내려오고 공기가 빠진다", cargo.Gate == 0f && cargo.Level < 1f && ship.DoorPhase == 0f && cargo.inner[0].Held); yield return Shot("gate_shut", hall, At(.6f, 0f, FL + 2.6f), 78f); yield return Shot("gate_inside", At(3.4f, -8.8f, FL + 2.4f), At(-1.4f, 3f, FL + 2.6f), 76f);
            Report("격벽이 막는다", Physics.Linecast(At(0f, 5f, FL + 4.8f), At(0f, 1f, FL + 4.8f)) && Physics.Linecast(At(4.6f, 5f, FU + 1f), At(4.6f, 1f, FU + 1f)) && Physics.Linecast(At(-4.6f, 5f, FL + 1f), At(-4.6f, 1f, FL + 1f)));
            yield return Watch(cargo, () => ship.DoorPhase >= 1f, 30f); Report("그 뒤에 옆문이 열린다", cargo.Vented && ship.DoorPhase >= 1f); Report("앞쪽은 숨 쉴 수 있고 뒤쪽은 아니다", Air.At(At(0f, 7f, FL + 1.6f)) == Air.Kind.Ship && Air.At(At(0f, -4f, FL + 1.6f)) == Air.Kind.None); yield return Shot("gate_vented", At(3.6f, -7.6f, FL + 2.2f), At(-4.4f, -1.2f, FL + 1.8f), 78f);
            ship.ToggleDoor(); yield return Watch(cargo, () => cargo.Ready, 40f); Report("닫으면 공기가 차고 격벽이 올라간다", cargo.Ready && ship.DoorPhase == 0f && cargo.Gate == 1f && !Physics.Linecast(At(0f, 2.2f, FL + 4.8f), At(0f, 3.8f, FL + 4.8f)));

            // ---------- 차 ----------
            rover.Board(legs, Man.GetComponent<RPG.Interaction.Interactor>()); yield return .5f; Report("차를 탄다", PlayerState.Riding == rover); rover.RemoteRamp(); yield return .3f; Report("앞쪽에서는 받지 않는다", !cargo.Want); rover.Command = new Vector3(0f, .45f, 0f); float Y() => -ship.transform.InverseTransformPoint(rover.transform.position).z; yield return Until(() => Y() < -2.4f, 20f); rover.Command = Vector3.zero; yield return 1.2f; Report("격벽을 지나 감압실에 선다", cargo.Contains(rover.transform.position, -4.4f), $"y {Y():F1}");
            rover.RemoteRamp(); yield return Watch(cargo, () => ship.DoorPhase >= 1f, 35f); Report("차 안에서 감압하고 연다", cargo.Vented && ship.DoorPhase >= 1f); yield return Shot("rover_lock", At(4.4f, 2.2f, FU + 1.6f), At(-1.5f, -3.4f, FL + 1f), 80f); yield return 2f; Report("나가려는 차 뒤에서 저절로 닫지 않는다", cargo.Want);
            var rb = rover.GetComponent<Rigidbody>(); Vector3 keep = rover.transform.position; Quaternion turn = rover.transform.rotation; rover.transform.SetPositionAndRotation(At(-26f, -3f, 1.4f), turn); rb.position = rover.transform.position; Physics.SyncTransforms(); yield return .3f; rover.transform.SetPositionAndRotation(keep, turn); rb.position = keep; rb.linearVelocity = Vector3.zero; Physics.SyncTransforms(); yield return 3.5f; Report("밖에서 들어와 서면 저절로 닫는다", !cargo.Want);
            yield return Watch(cargo, () => cargo.Ready, 40f); Report("공기가 차면 앞으로 갈 수 있다", cargo.Ready); rover.Command = null; Report("내린다", rover.Leave()); yield return .5f; Report("안쪽과 바깥쪽이 함께 열린 적이 없다", !both);

            // ---------- 승무원 ----------
            foreach (CryoPod p in Object.FindObjectsByType<CryoPod>(FindObjectsSortMode.None)) if (p.awake != null) p.Restore("{\"awake\":true}"); yield return 1f; CrewIdle[] crew = Object.FindObjectsByType<CrewIdle>(FindObjectsSortMode.None).OrderBy(c => c.number).ToArray(); Report("깨어난 네 명이 작업복 차림으로 선다", crew.Length == 4 && crew.All(c => c.GetComponentsInChildren<SkinnedMeshRenderer>().Any(s => s.name.StartsWith("Mesh_Wear"))), $"{crew.Length}명");
            CoopBank bank = CoopBank.I; var clothes = bank.bare; /* 마지막 한 바퀴는 우주복, 다섯째는 첫 사람 자리에 선 주인공이다 */ for (int how = 1; how >= -1; how--) foreach (int k in new[] { 0, 1, 2, 3, 4 }) { CrewIdle c = crew[k % 4]; c.number = k == 4 ? 0 : k + 1; if (how < 0) bank.bare = clothes.Take(0).ToArray(); c.Wear(Mathf.Max(0, how)); bank.bare = clothes; yield return .4f; string n = (how > 0 ? "tied_" : how == 0 ? "zip_" : "suit_") + c.number; legs.enabled = false; Man.GetComponent<CharacterController>().enabled = false; Man.position = c.transform.position - c.transform.forward * 2.5f; Physics.SyncTransforms(); yield return 1.2f; /* 방의 등은 사람 가까이에서만 켜진다 */ Vector3 up = c.transform.position + Vector3.up; Vector3 best = c.transform.forward; float room = 0f; foreach (float a in new[] { 15f, -20f, 40f, -45f, 65f, -70f }) { Vector3 way = Quaternion.AngleAxis(a, Vector3.up) * c.transform.forward; float free = Physics.SphereCast(up + way * .4f + Vector3.up * .1f, .15f, way, out RaycastHit wall, 2.4f) ? wall.distance + .3f : 2.6f; if (free > room + .25f) { room = free; best = way; } }
                yield return Shot("body_" + n, up + best * room + Vector3.up * .25f, up + Vector3.up * .12f, Mathf.Min(70f, 2f * Mathf.Atan(.62f / room) * Mathf.Rad2Deg)); yield return Shot("crew_" + n, up + c.transform.forward * 1.7f + c.transform.right * .5f + Vector3.up * .45f, up + Vector3.up * .05f, 62f); yield return Shot("back_" + n, up - c.transform.forward * 1.6f + Vector3.up * .3f, up, 62f); yield return Shot("face_" + n, up + c.transform.forward * .75f + Vector3.up * .62f, up + Vector3.up * .55f, 40f); }
        }
        private const float Wall = 3.1f;
    }
}
