using System;
using System.Collections;
using RPG.Audio;
using RPG.Coop;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Interaction;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 격납고의 강화복 정비대(SYS-0014). 강화복은 처음부터 세워져 있지만 꺼져 있다. 사이오닉 광석을 한 번 넣으면 깨어나고(Q-0015), 그 뒤로는 제 배터리로 계속 움직인다.
    /// 입으면 어깨 집게와 멍에가 풀려 그 자리에서 걸어 나온다. 벗을 때도 여기로 돌아온다. 강화복은 주인공의 것이라 함께 하는 사람은 보기만 한다.
    /// </summary>
    public class ArmorDock : MonoBehaviour, IInteractable, ISaved
    {
        public enum State { Cold, Waking, Ready }

        [Tooltip("드는 사이오닉 광석. 크루 한 사람(5)보다 많고, 한 번에 지고 올 수 있는 만큼")] public int cost = 8;
        public string fuel = "ore_crystal";
        [Tooltip("세워 둔 강화복")] public GameObject suit;
        public Collider suitSolid;
        public Transform armL, armR, yoke, drawer;
        [Tooltip("서랍에 얹히는 광석. 평소에는 꺼 둔다")] public GameObject ore;
        [Tooltip("깨어나면 켜지는 줄등")] public Renderer lights;
        public Light glow;
        [Tooltip("입고 서는 자리와 벗고 서는 자리")] public Transform inside, outside;

        public State Now { get; private set; }
        public bool Changing { get; private set; }
        /// <summary>강화복이 정비대에 없다.</summary>
        public bool Away { get; private set; }
        private const float WakeSeconds = 5.2f, ArmTurn = 78f, YokeLift = 0.19f, DrawerOut = 0.30f, VeilSeconds = 0.35f;
        private static readonly int Emission = Shader.PropertyToID("_EmissionColor");
        private float clock, open, power, full; private bool fed; private Vector3 yokeAt, drawerAt; private Renderer[] skins; private Color[] shine; private MaterialPropertyBlock block; private float shown = -1f;

        private static bool Mine => CoopSession.I == null || CoopSession.I.Number == 0;
        private int Have => GrowthStock.InBag(fuel);
        public string Prompt => !Mine ? "주인공의 강화복" : Now == State.Waking ? "강화복: 깨어나는 중" : Now == State.Cold ? (Have >= cost ? $"강화복 깨우기: 사이오닉 광석 {cost}" : $"강화복: 꺼져 있다. 사이오닉 광석 {Have}/{cost}") : Away ? (PowerSuit.Worn ? "강화복: 세우고 벗기" : "강화복 정비대: 비어 있음") : "강화복: 입기";
        public bool CanInteract => Mine && !Changing && (Now == State.Cold ? Have >= cost : Now == State.Ready && Away == PowerSuit.Worn);
        public void Interact(Interactor who)
        {
            if (!CanInteract) return;
            if (Now == State.Cold) { if (GrowthStock.Pull(fuel, cost) < cost) return; Now = State.Waking; clock = 0f; fed = false; Sound.Play("machine/drawer_open", drawer.position); return; }
            if (PowerSuit.Worn && !BodySuit.Worn && !Air.Breathable(outside.position + Vector3.up * 1.6f)) { Hud.Notice("여기는 공기가 없다. 감압실에 공기를 채운 뒤 벗는다", true); Sound.Flat("ui/deny"); return; }
            StartCoroutine(Change(!PowerSuit.Worn));
        }

        private void Awake()
        {
            yokeAt = yoke.localPosition; drawerAt = drawer.localPosition; if (glow != null) { full = glow.intensity; glow.intensity = 0f; } block = new MaterialPropertyBlock(); skins = suit.GetComponentsInChildren<Renderer>(true);
            shine = Array.ConvertAll(skins, r => r.sharedMaterial != null && r.sharedMaterial.HasProperty(Emission) ? r.sharedMaterial.GetColor(Emission) : Color.black); if (ore != null) ore.SetActive(false); Pose();
        }

        private IEnumerator Change(bool wear)
        {
            Changing = true; float move = PlayerFeel.Move, look = PlayerFeel.Look; PlayerFeel.Move = 0f; PlayerFeel.Look = 0.15f; Vector3 at = inside.position + Vector3.up * 1.4f;
            try
            {
                Sound.Play("machine/latch", at, 0.9f, 0.8f); for (float t = 0f; t < 1f; t += Time.deltaTime / VeilSeconds) { Hud.Veil = t; yield return null; } Hud.Veil = 1f; Sound.Play("machine/steam", at, 0.6f, 0.9f); yield return new WaitForSeconds(0.9f);
                if (PlayerState.Down) yield break; if (wear) { Hide(true); PowerSuit.Set(true); Place(inside); } else { Place(outside); PowerSuit.Set(false); Hide(false); }
                Sound.Play(wear ? "machine/power_on" : "machine/power_off", at, 0.8f); yield return new WaitForSeconds(0.9f); for (float t = 1f; t > 0f; t -= Time.deltaTime / VeilSeconds) { Hud.Veil = t; yield return null; } Hud.Veil = 0f;
                if (wear) { while (open < 0.98f) yield return null; } // 집게가 풀린 뒤에 걷는다
            }
            finally { Hud.Veil = 0f; PlayerFeel.Move = move; PlayerFeel.Look = look; Changing = false; }
            Hud.Notice(wear ? "강화복을 입었다" : BodySuit.Worn ? "강화복을 벗었다" : "강화복을 벗었다. 점프슈트 차림이다");
        }
        private void Hide(bool away) { Away = away; suit.SetActive(!away); if (suitSolid != null) suitSolid.enabled = !away; }
        private static void Place(Transform spot)
        {
            PlayerHealth me = PlayerHealth.I; if (me == null) return; var c = me.GetComponent<CharacterController>(); c.enabled = false; me.transform.SetPositionAndRotation(spot.position, Quaternion.Euler(0f, spot.eulerAngles.y, 0f)); c.enabled = true; Physics.SyncTransforms();
        }

        private void Update()
        {
            if (Now == State.Waking)
            {
                float was = clock; clock += Time.deltaTime; Vector3 p = drawer.position;
                if (ore != null) { ore.SetActive(clock > 0.7f && clock < 2.6f); } if (!fed && clock >= 1.7f) { fed = true; Sound.Play("machine/drawer_close", p); }
                if (clock > 2.2f) Sound.Keep(GetInstanceID(), "machine/electric_loop", drawer, 0.7f); if (was < 3.1f && clock >= 3.1f) Sound.Play("machine/power_on", suit.transform.position + Vector3.up * 1.4f);
                if (clock >= WakeSeconds) { Now = State.Ready; Hud.Notice("강화복이 깨어났다. 이제 제 배터리로 계속 움직인다"); StoryEvents.Raise("armor.awake"); }
            }
            if (open != (Away ? 1f : 0f)) Sound.Keep(GetInstanceID() ^ 1, "machine/servo_loop", yoke, 0.6f); open = Mathf.MoveTowards(open, Away ? 1f : 0f, Time.deltaTime / 1.1f); power = Now == State.Ready ? 1f : Now == State.Waking ? Mathf.Clamp01((clock - 2.4f) / 2f) * (clock < 4.2f ? 0.55f + 0.45f * Mathf.PerlinNoise(clock * 11f, 3f) : 1f) : 0f; Pose();
        }

        private void Pose()
        {
            float k = Mathf.SmoothStep(0f, 1f, open), pull = Now == State.Waking ? Mathf.Clamp01(clock / 0.6f) * (1f - Mathf.Clamp01((clock - 1.7f) / 0.6f)) : 0f;
            armL.localRotation = Quaternion.Euler(0f, ArmTurn * k, 0f); armR.localRotation = Quaternion.Euler(0f, -ArmTurn * k, 0f); yoke.localPosition = yokeAt + Vector3.up * (YokeLift * k); drawer.localPosition = drawerAt + Vector3.forward * (DrawerOut * Mathf.SmoothStep(0f, 1f, pull));
            if (Mathf.Abs(power - shown) < 0.002f) return; shown = power; if (lights != null) lights.enabled = power > 0.05f; if (glow != null) { glow.intensity = full * power; glow.enabled = power > 0.01f; }
            for (int i = 0; i < skins.Length; i++) { if (skins[i] == null) continue; if (power >= 1f) { skins[i].SetPropertyBlock(null); continue; } block.SetColor(Emission, shine[i] * power); skins[i].SetPropertyBlock(block); }
        }

        [Serializable] private struct Saved { public bool awake, away; }
        /// <summary>깨우는 도중에 저장하면 광석은 이미 들어갔으므로 깨어난 것으로 적는다.</summary>
        public string Capture() => JsonUtility.ToJson(new Saved { awake = Now != State.Cold, away = Away });
        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); Now = s.awake ? State.Ready : State.Cold; Hide(s.away); open = s.away ? 1f : 0f; if (Mine) PowerSuit.Set(s.away); power = s.awake ? 1f : 0f; Pose();
        }
    }
}
