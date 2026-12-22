using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Audio;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// tools/audio가 만든 소리(Assets/World/Audio/갈래/이름_번호)와 sounds.json을 모아 Resources/Audio/SoundBank를 만든다. 음량과 거리는 json이 정한다(python table.py).
    /// 메뉴 RPG/소리 표 만들기, 명령줄 -executeMethod RPG.EditorTools.SoundBankBuilder.Build
    /// </summary>
    public class SoundBankBuilder : AssetPostprocessor
    {
        private const string Root = "Assets/World/Audio", BankPath = "Assets/Resources/Audio/SoundBank.asset";

        [Serializable] private class Row { public string key; public float volume = 0.5f, near = 3f, far = 60f, vary = 0.04f; public int limit = 4; public bool loop; }
        [Serializable] private class Table { public Row[] sounds; }

        /// <summary>짧은 소리는 가볍게 눌러 메모리에, 긴 배경은 디스크에서 흘려 읽는다.</summary>
        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Root + "/")) return; var a = (AudioImporter)assetImporter; bool bed = assetPath.Contains("/ambience/"), voice = assetPath.EndsWith(".ogg"); a.forceToMono = false; a.loadInBackground = true; AudioImporterSampleSettings s = a.defaultSampleSettings;
            s.loadType = bed ? AudioClipLoadType.Streaming : AudioClipLoadType.CompressedInMemory; s.compressionFormat = voice ? AudioCompressionFormat.Vorbis : AudioCompressionFormat.ADPCM; s.quality = 0.75f; s.preloadAudioData = !bed; s.sampleRateSetting = AudioSampleRateSetting.PreserveSampleRate; a.defaultSampleSettings = s;
        }

        [MenuItem("RPG/소리 표 만들기")]
        public static void Build()
        {
            AssetDatabase.ImportAsset(Root, ImportAssetOptions.ImportRecursive | ImportAssetOptions.ForceUpdate); var rows = JsonUtility.FromJson<Table>(File.ReadAllText(Root + "/sounds.json")).sounds.ToDictionary(r => r.key); var found = new SortedDictionary<string, List<AudioClip>>(StringComparer.Ordinal);
            foreach (string path in AssetDatabase.FindAssets("t:AudioClip", new[] { Root }).Select(AssetDatabase.GUIDToAssetPath).Distinct().OrderBy(p => p, StringComparer.Ordinal))
            {
                string key = path.Substring(Root.Length + 1); key = key.Substring(0, key.LastIndexOf('_')); if (!found.TryGetValue(key, out List<AudioClip> clips)) found[key] = clips = new List<AudioClip>(); clips.Add(AssetDatabase.LoadAssetAtPath<AudioClip>(path));
            }
            SoundBank bank = AssetDatabase.LoadAssetAtPath<SoundBank>(BankPath); if (bank == null) { Directory.CreateDirectory(Path.GetDirectoryName(BankPath)); bank = ScriptableObject.CreateInstance<SoundBank>(); AssetDatabase.CreateAsset(bank, BankPath); }
            bank.sounds = found.Select(f => { if (!rows.TryGetValue(f.Key, out Row r)) { Debug.LogWarning("[Sound] sounds.json에 없다: " + f.Key); r = new Row(); } return new SoundBank.Entry { key = f.Key, clips = f.Value.ToArray(), volume = r.volume, near = r.near, far = r.far, vary = r.vary, limit = r.limit, loop = r.loop }; }).ToArray();
            EditorUtility.SetDirty(bank); AssetDatabase.SaveAssets(); Debug.Log($"[Sound] 소리 표: {bank.sounds.Length}가지, 파일 {bank.sounds.Sum(e => e.clips.Length)}개");
        }
    }
}
