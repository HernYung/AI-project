using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.Core
{
    public enum SoundGroup { Master, Effects, Voice, Music }
    public enum ColorAid { Off, Red, Green, Blue }

    /// <summary>
    /// 사용자 설정. GameSettings.Now의 값을 바꾸고 Apply를 부르면 화면에 걸리고 파일(settings.json)에 남는다. 처음 켤 때 저절로 읽는다.
    /// 화질의 "높음"은 프로젝트에 저장된 그대로이고, 나머지는 렌더 설정의 복사본을 고쳐 끼운다(원본 에셋은 건드리지 않는다).
    /// </summary>
    public static class GameSettings
    {
        [Serializable]
        public class Data
        {
            [Tooltip("0 낮음, 1 보통, 2 높음, 3 최고")] public int quality = 2;
            [Tooltip("0이면 모니터 해상도")] public int width, height;
            public bool windowed, vsync = true;
            [Tooltip("세로 시야각(도)")] public float fov = 70f;
            [Tooltip("감도 배율")] public float mouse = 1f, stick = 1f;
            public bool invertY;
            public float[] volume = { 1f, 1f, 1f, 0.8f };
            [Tooltip("0 끔, 1 작게, 2 보통, 3 크게")] public int subtitle = 2;
            [Tooltip("0 한국어, 1 영어, 2 일본어, 3 중국어, -1 컴퓨터의 말")] public int language = -1;
            public ColorAid color = ColorAid.Off;
            [Tooltip("화면 흔들림 0~1")] public float shake = 1f;
            [Tooltip("맞혔는지 바이저에 짧게 보인다")] public bool hitMark = true;
            [Tooltip("헬멧 안쪽 테두리를 보인다")] public bool visor = true;
            [Tooltip("헬멧 유리의 김·물방울·먼지·금 0~1")] public float glass = 1f;
            [Tooltip("바꾼 조작 키")] public List<Key> keys = new List<Key>();
        }
        [Serializable] public class Key { public string id, path; }

        public const float MinFov = 55f, MaxFov = 100f;
        public static Data Now { get; private set; } = new Data();
        /// <summary>값이 걸린 뒤. 소리, 자막, 시점이 듣는다.</summary>
        public static event Action Changed;
        /// <summary>파일 자리. 검사는 다른 파일로 바꾼다.</summary>
        public static string File { get; set; }

        private static UniversalRenderPipelineAsset original, tuned;
        private static RenderPipelineAsset assigned;
        private static float lod; private static int mips, sync;
        private static bool known;
        private static VolumeProfile tint;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Now = new Data(); Changed = null; File = null; original = tuned = null; assigned = null; known = false; tint = null; Application.quitting -= PutBack; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin()
        {
            File ??= Path.Combine(Application.persistentDataPath, "settings.json"); Application.quitting += PutBack; Load();
        }

        public static void Load()
        {
            Data d = null;
            try { if (System.IO.File.Exists(File)) d = JsonUtility.FromJson<Data>(System.IO.File.ReadAllText(File)); } catch (Exception e) { Debug.LogWarning($"[Settings] 설정 파일을 읽지 못해 기본값을 쓴다: {e.Message}"); }
            Now = Check(d ?? new Data()); Use(Now.width > 0 || Now.windowed);
        }

        /// <summary>지금 값을 걸고 저장한다. screen은 해상도나 창 모드를 바꿨을 때만.</summary>
        public static void Apply(bool screen = false) { Check(Now); Use(screen); Save(); }
        public static void Save() { try { System.IO.File.WriteAllText(File, JsonUtility.ToJson(Now, true)); } catch (Exception e) { Debug.LogWarning($"[Settings] 설정을 저장하지 못했다: {e.Message}"); } }
        /// <summary>조작 키만 남기고 처음 값으로.</summary>
        public static void Defaults() { Now = new Data { keys = Now.keys, language = Now.language }; Apply(true); }

        /// <summary>그 갈래의 소리 크기 0~1. 전체 크기는 AudioListener에 이미 걸려 있으니 곱하지 않는다.</summary>
        public static float Volume(SoundGroup g) { float v = Now.volume[(int)g]; return v * v; } // 귀에는 제곱이 고르게 들린다

        private static Data Check(Data d) // 손으로 고친 파일이나 옛 파일
        {
            d.quality = Mathf.Clamp(d.quality, 0, 3); d.fov = Mathf.Clamp(d.fov, MinFov, MaxFov); d.mouse = Mathf.Clamp(d.mouse, 0.1f, 5f); d.stick = Mathf.Clamp(d.stick, 0.1f, 5f); d.subtitle = Mathf.Clamp(d.subtitle, 0, 3); d.shake = Mathf.Clamp01(d.shake); d.glass = Mathf.Clamp01(d.glass); d.color = (ColorAid)Mathf.Clamp((int)d.color, 0, 3); d.keys ??= new List<Key>();
            if (d.volume == null || d.volume.Length != 4) d.volume = new Data().volume; for (int i = 0; i < 4; i++) d.volume[i] = Mathf.Clamp01(d.volume[i]); return d;
        }

        private static void Use(bool screen)
        {
            Loc.Set(Now.language < 0 ? Loc.Native : (Language)Mathf.Min(Now.language, 3)); Remember(); AudioListener.volume = Volume(SoundGroup.Master); QualitySettings.vSyncCount = Now.vsync ? 1 : 0; Quality(Now.quality); Tint(Now.color);
            if (screen && !Application.isEditor)
            {
                Resolution native = Screen.currentResolution; int w = Now.width > 0 ? Now.width : native.width, h = Now.height > 0 ? Now.height : native.height;
                Screen.SetResolution(w, h, Now.windowed ? FullScreenMode.Windowed : FullScreenMode.FullScreenWindow);
            }
            Changed?.Invoke();
        }

        // ---------- 화질 ----------
        private static void Remember()
        {
            if (known) return; known = true; assigned = QualitySettings.renderPipeline; original = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset; lod = QualitySettings.lodBias; mips = Application.isEditor ? QualitySettings.globalTextureMipmapLimit : 0; /* 빌드할 때 메모리를 아끼려고 낮춘 값이 실행 파일에 남지 않게 */ sync = QualitySettings.vSyncCount;
        }

        private static void Quality(int level)
        {
            QualitySettings.lodBias = lod * Pick(level, 0.6f, 0.8f, 1f, 1.5f); QualitySettings.globalTextureMipmapLimit = mips + (level == 0 ? 1 : 0); if (original == null) return;
            if (level == 2) { if (tuned != null) QualitySettings.renderPipeline = assigned; }
            else
            {
                if (tuned == null) { tuned = Object.Instantiate(original); tuned.name = original.name + " (설정)"; }
                tuned.renderScale = original.renderScale * Pick(level, 0.75f, 0.9f, 1f, 1f); tuned.shadowDistance = original.shadowDistance * Pick(level, 0.4f, 0.7f, 1f, 1.4f); tuned.shadowCascadeCount = level == 0 ? 2 : original.shadowCascadeCount; tuned.maxAdditionalLightsCount = Mathf.Clamp(Mathf.RoundToInt(original.maxAdditionalLightsCount * Pick(level, 0.5f, 1f, 1f, 2f)), 1, 8);
                QualitySettings.renderPipeline = tuned;
            }
        }
        private static float Pick(int level, float a, float b, float c, float d) => level == 0 ? a : level == 1 ? b : level == 2 ? c : d;

        /// <summary>에디터에서는 화질 값이 프로젝트에 남으므로 끝날 때 되돌린다.</summary>
        private static void PutBack()
        {
            if (!known || !Application.isEditor) return; QualitySettings.renderPipeline = assigned; QualitySettings.lodBias = lod; QualitySettings.globalTextureMipmapLimit = mips; QualitySettings.vSyncCount = sync; AudioListener.volume = 1f;
        }

        // ---------- 색각 보정 ----------
        // 그 눈에 보이는 색(Machado 등 2009, 선형 RGB, 세기 1)과 원래 색의 차이를 잘 보이는 쪽으로 옮긴다. 무채색은 그대로다.
        private static readonly float[][] Seen =
        {
            new[] { 0.152286f, 1.052583f, -0.204868f, 0.114503f, 0.786281f, 0.099216f, -0.003882f, -0.048116f, 1.051998f },
            new[] { 0.367322f, 0.860646f, -0.227968f, 0.280085f, 0.672501f, 0.047413f, -0.011820f, 0.042940f, 0.968881f },
            new[] { 1.255528f, -0.076749f, -0.178779f, -0.078411f, 0.930809f, 0.147602f, 0.004733f, 0.691367f, 0.303900f },
        };
        private static readonly float[] ShiftRed = { 0f, 0f, 0f, 0.7f, 1f, 0f, 0.7f, 0f, 1f }, ShiftBlue = { 1f, 0f, 0.7f, 0f, 1f, 0.7f, 0f, 0f, 0f };

        /// <summary>보정 행렬(가로줄이 나오는 색). 채널 믹서에 넣는다.</summary>
        public static float[] Correction(ColorAid aid)
        {
            var m = new float[9]; for (int r = 0; r < 3; r++) m[r * 4] = 1f; if (aid == ColorAid.Off) return m; float[] seen = Seen[(int)aid - 1], shift = aid == ColorAid.Blue ? ShiftBlue : ShiftRed;
            for (int r = 0; r < 3; r++) for (int c = 0; c < 3; c++) for (int k = 0; k < 3; k++) m[r * 3 + c] += shift[r * 3 + k] * ((k == c ? 1f : 0f) - seen[k * 3 + c]);
            return m;
        }

        private static void Tint(ColorAid aid)
        {
            if (tint == null)
            {
                if (aid == ColorAid.Off) return; var go = new GameObject("ColorAid"); Object.DontDestroyOnLoad(go); var v = go.AddComponent<Volume>(); v.isGlobal = true; v.priority = 1000f; tint = v.profile; tint.Add<ChannelMixer>(true);
            }
            tint.TryGet(out ChannelMixer mix); mix.active = aid != ColorAid.Off; float[] m = Correction(aid);
            mix.redOutRedIn.value = m[0] * 100f; mix.redOutGreenIn.value = m[1] * 100f; mix.redOutBlueIn.value = m[2] * 100f; mix.greenOutRedIn.value = m[3] * 100f; mix.greenOutGreenIn.value = m[4] * 100f; mix.greenOutBlueIn.value = m[5] * 100f; mix.blueOutRedIn.value = m[6] * 100f; mix.blueOutGreenIn.value = m[7] * 100f; mix.blueOutBlueIn.value = m[8] * 100f;
        }
    }
}
