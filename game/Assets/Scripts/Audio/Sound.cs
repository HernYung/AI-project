using RPG.Core;
using RPG.Creatures;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>
    /// 소리를 내는 곳. Sound.Play(열쇠, 자리)는 한 번, Sound.Keep(주인, 열쇠, 물체)은 부르는 동안만 이어진다(부르기를 멈추면 0.35초 뒤 잦아든다).
    /// 거리에 따라 작아지고 먹먹해지며, 벽에 가리면 더 그렇다. 먼 소리는 소리의 빠르기만큼 늦게 온다. 소리 표가 없으면 아무것도 하지 않는다.
    /// </summary>
    public class Sound : MonoBehaviour
    {
        private const int Count = 40;
        private const float SpeedOfSound = 343f, Hold = 0.35f, Open = 22000f;

        private class Voice
        {
            public AudioSource source;
            public AudioLowPassFilter filter;
            public SoundBank.Entry entry;
            public Transform follow;
            public Vector3 at;
            public int owner;
            public float gain, want, pitch, wantPitch, wall, wallNow, nextWall, seen, until, heard;
            public bool on, loop, flat;
        }

        private static Sound i;
        private readonly Voice[] voices = new Voice[Count];
        private SoundBank bank;
        private Transform ear;
        private AudioReverbZone room;
        private float nextEar;

        public static SoundBank Bank => i != null ? i.bank : null;
        public static bool Ready => i != null && i.ear != null;
        public static Vector3 Ear => Ready ? i.ear.position : Vector3.zero;
        /// <summary>듣는 이가 실내에 있는 정도 0~1. AmbienceMixer가 정한다.</summary>
        public static float Inside { get; set; }
        /// <summary>지금 울리는 소리 수(검사용).</summary>
        public static int Playing { get { int n = 0; if (i != null) foreach (Voice v in i.voices) if (v.on) n++; return n; } }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { i = null; Inside = 0f; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Make()
        {
            var b = Resources.Load<SoundBank>("Audio/SoundBank"); if (b == null) return;
            var go = new GameObject("Sound"); DontDestroyOnLoad(go); i = go.AddComponent<Sound>(); i.bank = b;
            go.AddComponent<WeaponAudio>(); go.AddComponent<Footsteps>(); go.AddComponent<PlayerVoice>(); go.AddComponent<AmbienceMixer>(); go.AddComponent<CreatureVoice>(); go.AddComponent<WorldAudio>(); go.AddComponent<UiSounds>(); go.AddComponent<GrowthAudio>();
        }

        private void Awake()
        {
            for (int k = 0; k < Count; k++)
            {
                var go = new GameObject("Voice"); go.transform.SetParent(transform, false); AudioSource s = go.AddComponent<AudioSource>(); voices[k] = new Voice { source = s, filter = go.AddComponent<AudioLowPassFilter>() };
                s.playOnAwake = false; s.rolloffMode = AudioRolloffMode.Linear; s.minDistance = 100000f; s.maxDistance = 100001f; s.dopplerLevel = 0f; // 거리 감쇠는 직접 한다
            }
            var r = new GameObject("Reverb"); r.transform.SetParent(transform, false); room = r.AddComponent<AudioReverbZone>(); room.minDistance = 5000f; room.maxDistance = 5001f; room.reverbPreset = AudioReverbPreset.User; Room();
        }

        // ---------- 부르는 쪽 ----------
        /// <summary>한 번 낸다. gain은 표의 크기에 곱한다.</summary>
        public static bool Play(string key, Vector3 at, float gain = 1f, float pitch = 1f, Transform follow = null)
        {
            if (!Ready) return false; SoundBank.Entry e = i.bank.Find(key); return e != null && i.Begin(e, at, gain, pitch, follow, 0, false);
        }

        /// <summary>자리가 없는 소리(화면 조작).</summary>
        public static bool Flat(string key, float gain = 1f) { if (i == null) return false; SoundBank.Entry e = i.bank.Find(key); return e != null && i.Begin(e, Vector3.zero, gain, 1f, null, 0, true); }

        /// <summary>이어지는 소리. 0.3초보다 자주 부른다. owner는 0이 아닌 수(물체의 GetInstanceID).</summary>
        public static void Keep(int owner, string key, Transform on, float gain = 1f, float pitch = 1f) => Keep(owner, key, on.position, gain, pitch, on);
        public static void Keep(int owner, string key, Vector3 at, float gain = 1f, float pitch = 1f, Transform follow = null)
        {
            if (!Ready) return; SoundBank.Entry e = i.bank.Find(key); if (e == null) return;
            foreach (Voice v in i.voices) if (v.on && v.loop && v.owner == owner && v.entry == e) { v.at = at; v.follow = follow; v.want = gain; v.wantPitch = pitch; v.seen = Time.time; return; }
            i.Begin(e, at, gain, pitch, follow, owner, false);
        }

        // ---------- 고르기 ----------
        private bool Begin(SoundBank.Entry e, Vector3 at, float gain, float pitch, Transform follow, int owner, bool flat)
        {
            bool loop = owner != 0; float d = flat ? 0f : Vector3.Distance(at, ear.position), heard = e.volume * gain * (flat ? 1f : Fade(e, d)); if (heard < 0.0015f) return false;
            Voice free = null, weak = null, same = null; int count = 0;
            foreach (Voice v in voices)
            {
                if (!v.on) { free ??= v; continue; }
                if (v.entry == e) { count++; if (same == null || v.heard < same.heard) same = v; }
                if (weak == null || v.heard < weak.heard) weak = v;
            }
            Voice pick = free;
            if (count >= Mathf.Max(1, e.limit)) { if (loop && same.heard >= heard) return false; pick = same; } // 같은 소리가 많으면 가장 작은 것을 바꾼다
            else if (pick == null) { if (weak.heard > heard) return false; pick = weak; }

            AudioClip clip = e.Pick(); if (clip == null) return false; AudioSource s = pick.source; s.Stop(); float now = Time.time;
            pick.entry = e; pick.at = at; pick.follow = follow; pick.owner = owner; pick.loop = loop; pick.flat = flat; pick.want = gain; pick.gain = loop ? 0f : gain; pick.seen = now; pick.on = true;
            pick.pitch = pick.wantPitch = loop ? pitch : pitch * Random.Range(1f - e.vary, 1f + e.vary); pick.wall = pick.wallNow = flat ? 0f : Wall(at, d, follow); pick.nextWall = now + 0.25f;
            s.clip = clip; s.loop = loop; s.ignoreListenerPause = flat; s.reverbZoneMix = flat ? 0f : 1f; s.priority = flat ? 0 : 128;
            float late = loop || flat || d < 30f ? 0f : Mathf.Min(d / SpeedOfSound, 4f); pick.until = now + late + clip.length / Mathf.Max(0.1f, pick.pitch) + 0.1f; Set(pick, d);
            if (late > 0f) s.PlayDelayed(late); else { s.Play(); if (loop) s.timeSamples = Random.Range(0, clip.samples); } // 같은 소리 여럿이 한 박자로 울지 않게
            return true;
        }

        private static float Fade(SoundBank.Entry e, float d) { if (e.far <= 0f) return 1f; return d >= e.far ? 0f : e.near / Mathf.Max(d, e.near) * Mathf.Clamp01((1f - d / e.far) * 4f); }

        /// <summary>듣는 이와 소리 사이가 막혔는가(1). 소리가 난 물체 자신과 바로 곁의 것은 뺀다.</summary>
        private float Wall(Vector3 at, float d, Transform follow)
        {
            if (d < 1.8f || d > 250f) return 0f; Vector3 to = (at - ear.position) / d; if (!Physics.Raycast(ear.position + to * 0.5f, to, out RaycastHit hit, d - 1.2f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) return 0f;
            return follow != null && (hit.transform.IsChildOf(follow) || follow.IsChildOf(hit.transform)) ? 0f : 1f;
        }

        private static void Set(Voice v, float d)
        {
            v.heard = v.entry.volume * v.gain * (v.flat ? 1f : Fade(v.entry, d)) * (1f - 0.6f * v.wallNow); v.source.volume = v.heard * GameSettings.Volume(SoundGroup.Effects); v.source.pitch = v.pitch;
            if (v.flat) { v.source.spatialBlend = 0f; v.filter.cutoffFrequency = Open; return; }
            v.source.transform.position = v.at; v.source.spatialBlend = Mathf.Lerp(0.35f, 1f, Mathf.InverseLerp(0.4f, 3f, d)); v.filter.cutoffFrequency = Mathf.Max(300f, Open * Mathf.Exp(-d / 260f) * Mathf.Lerp(1f, 0.05f, v.wallNow)); // 공기는 높은 소리부터 먹는다
        }

        // ---------- 매 프레임 ----------
        private void LateUpdate()
        {
            if (ear == null || !ear.gameObject.activeInHierarchy) FindEar(); float dt = Time.deltaTime, now = Time.time; Vector3 here = ear != null ? ear.position : Vector3.zero; room.transform.position = here; Room();
            foreach (Voice v in voices)
            {
                if (!v.on) continue; if (v.flat) { if (!v.source.isPlaying) v.on = false; continue; }
                if (ear == null || AudioListener.pause) continue; if (v.follow != null) v.at = v.follow.position; float d = Vector3.Distance(v.at, here);
                if (v.loop)
                {
                    float to = now - v.seen > Hold || d > v.entry.far ? 0f : v.want; v.gain = Mathf.MoveTowards(v.gain, to, dt * 3.5f * Mathf.Max(0.3f, v.want)); v.pitch = Mathf.Lerp(v.pitch, v.wantPitch, 1f - Mathf.Exp(-6f * dt));
                    if (to <= 0f && v.gain <= 0f) { v.source.Stop(); v.on = false; continue; }
                }
                else if (now > v.until) { v.source.Stop(); v.on = false; continue; }
                if (now >= v.nextWall) { v.nextWall = now + 0.25f; v.wall = Wall(v.at, d, v.follow); }
                v.wallNow = Mathf.MoveTowards(v.wallNow, v.wall, dt * 5f); Set(v, d);
            }
        }

        private void FindEar()
        {
            ear = null; if (Time.unscaledTime < nextEar) return; nextEar = Time.unscaledTime + 0.5f; AudioListener l = FindFirstObjectByType<AudioListener>(); if (l != null) ear = l.transform;
        }

        /// <summary>실내는 짧고 단단한 쇠 방, 바깥은 옅고 긴 메아리.</summary>
        private void Room()
        {
            float k = Inside; room.room = (int)Mathf.Lerp(-2300f, -900f, k); room.roomHF = (int)Mathf.Lerp(-1400f, -500f, k); room.decayTime = Mathf.Lerp(1.7f, 0.75f, k); room.decayHFRatio = Mathf.Lerp(0.35f, 0.7f, k);
            room.reflections = (int)Mathf.Lerp(-2600f, -500f, k); room.reflectionsDelay = Mathf.Lerp(0.06f, 0.008f, k); room.reverb = (int)Mathf.Lerp(-900f, 0f, k); room.reverbDelay = Mathf.Lerp(0.08f, 0.012f, k); room.diffusion = Mathf.Lerp(45f, 90f, k); room.density = Mathf.Lerp(60f, 100f, k);
        }
    }
}
