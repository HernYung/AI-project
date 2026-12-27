using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Interaction;
using RPG.Items;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 배 가구(IDEA-0062)의 문과 서랍을 모두 여닫는다: 눈길이 닿는지, 다른 것에 부딪히지 않는지, 든 것이 보이고 꺼내지고 저장되는지.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.OpenPlayCheck.Run. RPG_FILM=폴더면 가구마다 사진을 남긴다.
    /// </summary>
    public static class OpenPlayCheck
    {
        public static void Run() => CheckKit.Run("Open", () =>
        {
            SoundBankBuilder.Build(); GameObject go = Prop($"{ShipAssembler.Dir}/Ship.prefab", Vector3.zero); MakePlayer(go.transform.TransformPoint(ShipAssembler.Local(0f, 14f, ShipAssembler.UpperFloor + .08f)), 0f, PlayerKit.Arms.Owned); SaveSetup.Bake(go.scene);
        });

        private static Transform Root(OpenPart p) => p.transform.parent.parent;
        private static Vector3 Front(OpenPart p) { var b = p.GetComponent<BoxCollider>(); return b.transform.TransformPoint(b.center + (Ends(p) ? Vector3.zero : Vector3.forward * b.size.z * .5f)); }
        private static bool Ends(OpenPart p) => Root(p).name.StartsWith("container"); // 앞이 양 끝에 있다
        private static Vector3 Face(OpenPart p) => Ends(p) ? Root(p).right * Mathf.Sign(Root(p).InverseTransformPoint(p.transform.position).x) : Root(p).forward;

        internal static IEnumerator Script()
        {
            yield return 1f; OpenPart[] all = Object.FindObjectsByType<OpenPart>(FindObjectsSortMode.None).OrderBy(p => Root(p).name).ThenBy(p => p.transform.parent.name).ToArray(); Report("문과 서랍이 있다", all.Length >= 80, $"{all.Length}개, 가구 {all.Select(Root).Distinct().Count()}개");
            Report("처음에는 모두 닫혀 있다", all.All(p => !p.Opened && (p.inside == null || p.inside.Shown == 0))); Interactor hand = Man.GetComponent<Interactor>(); var blind = new List<string>(); var deaf = new List<string>(); var stuck = new List<string>(); var beside = new HashSet<(OpenPart, Collider)>();
            IEnumerable<Collider> Near(OpenPart p) { BoxCollider b = p.GetComponent<BoxCollider>(); return Physics.OverlapBox(b.transform.TransformPoint(b.center), Vector3.Scale(b.size, b.transform.lossyScale) * .4f, b.transform.rotation, ~0, QueryTriggerInteraction.Ignore).Where(c => !c.transform.IsChildOf(Root(p)) && c.transform.root != Man.root && c.name != "Solid"); } // Solid = 눈에 안 보이는 외피 상자
            foreach (OpenPart p in all) foreach (Collider c in Near(p)) beside.Add((p, c)); // 닫혀 있을 때부터 닿아 있던 옆 벽은 뺀다
            // ---- 앞에 서서 바라보면 문이 잡힌다
            string Name(OpenPart p) => $"{Root(p).name}/{p.transform.parent.name}({p.label})";
            bool Sees(OpenPart p, Vector3 at, Func<IInteractable, bool> want, out string got)
            {
                got = "없음"; foreach (float side in new[] { 0f, -.35f, .35f }) foreach (float far in new[] { 1.1f, .85f, 1.4f, .6f })
                    { Transform r = Root(p); Vector3 eye = at + Face(p) * far + Vector3.Cross(Vector3.up, Face(p)) * side; eye.y = Mathf.Max(at.y + .15f, r.position.y + 1.62f); if (!Area.Ray(eye, (at - eye).normalized, out RaycastHit h, 2.5f, Man.gameObject)) continue; var i = h.collider.GetComponentInParent<IInteractable>(); if (want(i)) return true; got = h.collider.name; }
                return false;
            }
            foreach (OpenPart p in all) if (!Sees(p, Front(p), i => (Object)i == p, out string got)) blind.Add(Name(p) + "←" + got); Report("닫힌 문이 모두 눈에 잡힌다", blind.Count == 0, string.Join(", ", blind.Take(6)));
            // ---- 모두 연다
            bool full = true; int most = all.Max(p => p.transform.parent.GetSiblingIndex()), least = all.Min(p => p.transform.parent.GetSiblingIndex());
            for (int turn = least; turn <= most; turn++) // 위 서랍이 아래를 가리므로 가구마다 하나씩 연다
            {
            OpenPart[] now = all.Where(p => p.transform.parent.GetSiblingIndex() == turn).ToArray(); if (now.Length == 0) continue; foreach (OpenPart p in now) if (!p.Opened) p.Interact(hand); yield return .8f; full &= now.All(p => p.Opened && p.Along == 1f); Physics.SyncTransforms();
            foreach (OpenPart p in now)
            {
                Collider mouth = p.inside != null ? p.inside.mouth : null; if (mouth != null && !Sees(p, mouth.bounds.center, i => i is Storage s && s.gameObject == p.inside.gameObject, out string got)) deaf.Add(Name(p) + "←" + got);
                foreach (Collider c in Near(p)) if (!beside.Contains((p, c))) { stuck.Add(Name(p) + "↔" + (c.transform.parent != null ? c.transform.parent.name + "/" : "") + c.name); break; }
            }
            foreach (OpenPart p in now) if (p.Opened) p.Interact(hand); yield return .8f;
            }
            foreach (OpenPart p in all) if (!p.Opened) p.Interact(hand); yield return 1f; Report("모두 끝까지 열린다", full && all.All(p => p.Opened && p.Along == 1f));
            Report("열린 안쪽이 모두 눈에 잡힌다", deaf.Count == 0, string.Join(", ", deaf)); Report("열린 문이 다른 것에 박히지 않는다", stuck.Count == 0, string.Join(", ", stuck));
            OpenPart[] every = all; all = all.Where(p => p.inside != null).ToArray(); int held = all.Sum(p => p.inside.GetComponent<Storage>().Store.stacks.Sum(s => s.count)), shown = all.Sum(p => p.inside.Shown); Report("든 것이 칸에 모두 보인다", held > 15 && shown == held, $"든 것 {held}, 보이는 것 {shown}: {string.Join(", ", all.Where(p => p.inside.Shown < p.inside.GetComponent<Storage>().Store.stacks.Sum(s => s.count)).Take(5).Select(p => Name(p) + " " + string.Join("+", p.inside.GetComponent<Storage>().Store.stacks.Select(s => s.item.id))))}");
            Report("무기와 탄은 없다", !all.Any(p => p.inside.GetComponent<Storage>().Store.stacks.Any(s => s.item.kind == ItemKind.Weapon || s.item.kind == ItemKind.Ammo || s.item.kind == ItemKind.Grenade))); yield return Photos(every);
            // ---- 꺼내고 넣기
            OpenPart one = all.First(p => p.inside.Shown > 0); Storage box = one.inside.GetComponent<Storage>(); Inventory bag = Inventory.I; int was = one.inside.Shown; Storage asked = null; void Heard(Storage s, Inventory _) => asked = s; Storage.Opened += Heard; box.Interact(hand); Storage.Opened -= Heard; yield return .3f; Report("안쪽을 누르면 창이 뜬다", asked == box); Man.GetComponent<ItemScreens>()?.Close(); yield return .3f;
            ItemData thing = box.Store.stacks[0].item; box.Store.Remove(thing, 1); yield return .1f; Report("꺼내면 칸에서 사라진다", one.inside.Shown == was - 1); box.Store.Add(thing, 1); yield return .1f; Report("넣으면 칸에 나타난다", one.inside.Shown == was);
            // ---- 닫기와 저장
            string kept = one.Capture(); foreach (OpenPart p in every) if (p.Opened) p.Interact(hand); yield return 1f; Report("모두 닫힌다", every.All(p => !p.Opened && p.Along == 0f && !p.enabled && (p.inside == null || !p.inside.mouth.enabled))); all = every; one.Restore(kept); yield return null; Report("열린 채로 저장된다", one.Opened && one.Along == 1f && one.inside.Shown == was);
            var ids = all.Select(p => p.GetComponent<RPG.Core.SaveId>()?.id).ToArray(); Report("저장 번호가 겹치지 않는다", ids.All(i => !string.IsNullOrEmpty(i)) && ids.Distinct().Count() == ids.Length);
        }

        private static IEnumerator Photos(OpenPart[] all)
        {
            string root = Environment.GetEnvironmentVariable("RPG_FILM"); if (string.IsNullOrEmpty(root)) yield break; Directory.CreateDirectory(root); var cam = new GameObject("Film").AddComponent<Camera>(); cam.enabled = false; cam.nearClipPlane = .05f; cam.fieldOfView = 62f; var target = new RenderTexture(960, 640, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = target; var page = new Texture2D(960, 640, TextureFormat.RGB24, false);
            int walls = 0; foreach (Transform t in all.Select(Root).Distinct())
            {
                if (t.name.StartsWith("wall_") && walls++ > 5) continue; if (t.name.StartsWith("container")) { cam.transform.position = t.position + t.right * 3.7f * (Physics.CheckSphere(t.position + t.right * 3.7f + Vector3.up * 1.7f, .3f) ? -1f : 1f) + Vector3.up * 1.7f; cam.transform.LookAt(t.position + Vector3.up); }
                float tall = t.name.StartsWith("cart") || t.name.StartsWith("crate") ? .5f : t.name.StartsWith("locker") ? 1.5f : 1.1f, far = t.name.StartsWith("cart") ? 1.5f : 2.3f; Vector3 look = t.position + Vector3.up * tall; Vector3 want = t.forward + t.right * .3f + Vector3.up * .25f; if (Physics.Raycast(look + t.forward * 1f, want, out RaycastHit h, far - 1f)) far = Mathf.Max(1.35f, 1f + h.distance - .15f);
                if (!t.name.StartsWith("container")) { cam.transform.position = look + want.normalized * far; cam.transform.LookAt(look); } if (t.name == "cart.387") { cam.transform.position = t.position + t.forward * 1.7f - t.right * 1.6f + Vector3.up * 1.7f; cam.transform.LookAt(look); } /* 앞에 다른 설비가 있어 비스듬히 본다 */ for (int i = 0; i < 6; i++) { cam.Render(); yield return null; }
                RenderTexture was = RenderTexture.active; RenderTexture.active = target; page.ReadPixels(new Rect(0, 0, 960, 640), 0, 0); RenderTexture.active = was; File.WriteAllBytes($"{root}/{t.name.Replace('.', '_')}.jpg", page.EncodeToJPG(90));
            }
        }
    }
}
