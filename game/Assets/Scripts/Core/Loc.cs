using System;
using System.Collections.Generic;
using System.Text;
using System.Text.RegularExpressions;
using UnityEngine;

namespace RPG.Core
{
    /// <summary>놀이의 말. 바탕은 한국어다.</summary>
    public enum Language { Korean, English, Japanese, Chinese }

    /// <summary>
    /// 번역. 코드와 자료는 한국어로 쓰고, 화면에 나가는 마지막 자리에서 T를 거친다(Ui.Text와 Ui.Button은 저절로 거친다).
    /// 표: Resources/Lang/*.tsv, 한 줄에 "한국어⇥영어⇥일본어⇥중국어". 글 속의 {0} {1}은 바뀌는 자리이고, 그 자리의 말도 다시 번역한다. 줄바꿈은 \n으로 적는다.
    /// 표에 없는 글은 한국어 그대로 나오고 Missing에 남는다(편집기 점검이 읽는다).
    /// </summary>
    public static class Loc
    {
        private class Rule { public Regex match; public string[] to; public int plain; }

        public static Language Now { get; private set; }
        /// <summary>말이 바뀌었다. 떠 있는 글이 스스로 고쳐 쓴다.</summary>
        public static event Action Changed;
        public static readonly HashSet<string> Missing = new HashSet<string>();

        private static readonly Dictionary<string, string[]> table = new Dictionary<string, string[]>();
        private static readonly Dictionary<char, List<Rule>> rules = new Dictionary<char, List<Rule>>(); // 첫 글자로 나눈다. 0은 바뀌는 자리로 시작하는 것
        private static readonly Dictionary<string, string> done = new Dictionary<string, string>();
        private static readonly string[] Joints = { "\n", "    ", "   ", "  ", " · ", " / ", ", " };
        private static bool loaded;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Changed = null; loaded = false; table.Clear(); rules.Clear(); done.Clear(); Missing.Clear(); Now = Language.Korean; }

        /// <summary>컴퓨터의 말에 맞는 첫 값. 네 언어가 아니면 영어.</summary>
        public static Language Native => Application.systemLanguage switch
        {
            SystemLanguage.Korean => Language.Korean, SystemLanguage.Japanese => Language.Japanese, SystemLanguage.Chinese => Language.Chinese, SystemLanguage.ChineseSimplified => Language.Chinese, SystemLanguage.ChineseTraditional => Language.Chinese, _ => Language.English
        };
        /// <summary>제 말로 적은 이름. 어느 말에서든 이대로 보인다.</summary>
        public static readonly string[] Names = { "한국어", "English", "日本語", "简体中文" };

        public static void Set(Language to) { if (to == Now) return; Now = to; done.Clear(); Changed?.Invoke(); }

        /// <summary>지금 말로 바꾼 글.</summary>
        public static string T(string text)
        {
            if (Now == Language.Korean || string.IsNullOrEmpty(text) || !Korean(text)) return text; if (done.TryGetValue(text, out string had)) return had;
            if (!loaded) Load(); string made = Turn(text, 0) ?? text; if (done.Count > 3000) done.Clear(); done[text] = made; return made;
        }

        private static bool Korean(string s) { foreach (char c in s) if (c >= '\uac00' && c <= '\ud7a3') return true; return false; }

        private static string Turn(string text, int depth)
        {
            if (!Korean(text)) return text; int at = (int)Now - 1; if (table.TryGetValue(text, out string[] to)) return to[at]; if (depth > 6) return null;
            string trimmed = text.Trim(); if (trimmed.Length != text.Length && trimmed.Length > 0) { string inner = Turn(trimmed, depth + 1); return inner == null ? null : text.Replace(trimmed, inner); }
            foreach (char key in new[] { text[0], '\0' })
            {
                if (!rules.TryGetValue(key, out List<Rule> list)) continue;
                foreach (Rule r in list)
                {
                    Match m = r.match.Match(text); if (!m.Success) continue; var b = new StringBuilder(r.to[at]); bool whole = true;
                    for (int i = 1; i < m.Groups.Count && whole; i++) { string part = m.Groups[i].Value, turned = part.Length < text.Length ? Turn(part, depth + 1) : null; whole = turned != null; if (whole) b.Replace("{" + (i - 1) + "}", turned); } if (whole) return b.ToString();
                }
            }
            foreach (string j in Joints) // 이어 붙인 글은 토막마다 옮긴다
            {
                int cut = text.IndexOf(j, StringComparison.Ordinal); if (cut <= 0 || cut >= text.Length - j.Length) continue; string a = Turn(text.Substring(0, cut), depth + 1), c = Turn(text.Substring(cut + j.Length), depth + 1); if (a != null && c != null) return a + j + c;
            }
            Missing.Add(text); return null;
        }

        private static void Load()
        {
            loaded = true; TextAsset[] files = Resources.LoadAll<TextAsset>("Lang"); Array.Sort(files, (a, b) => string.CompareOrdinal(a.name, b.name));
            foreach (TextAsset f in files) foreach (string raw in f.text.Split('\n'))
            {
                string line = raw.TrimEnd('\r'); if (line.Length == 0 || line[0] == '#') continue; string[] c = line.Split('\t'); if (c.Length < 4) { Debug.LogWarning($"[Loc] {f.name}: 칸이 넷이 아니다: {line}"); continue; }
                for (int i = 0; i < 4; i++) c[i] = c[i].Replace("\\n", "\n"); var to = new[] { c[1], c[2], c[3] }; if (!c[0].Contains("{0}")) { table[c[0]] = to; continue; }
                string p = Regex.Replace(Regex.Escape(c[0]), @"\\\{(\d)}", "(.+?)"); int plain = Regex.Replace(c[0], @"\{\d\}", "").Length; char key = c[0][0] == '{' ? '\0' : c[0][0]; if (!rules.TryGetValue(key, out List<Rule> list)) rules[key] = list = new List<Rule>();
                list.Add(new Rule { match = new Regex("^" + p + "$", RegexOptions.CultureInvariant | RegexOptions.Singleline), to = to, plain = plain });
            }
            foreach (List<Rule> list in rules.Values) list.Sort((a, b) => b.plain.CompareTo(a.plain)); // 정해진 글이 긴 것부터 맞춘다
        }
    }
}
