using System.Text;

namespace RPG.Story
{
    /// <summary>
    /// 잡음에 깨진 교신. 글자는 하나씩이 아니라 뭉텅이로 끊긴다(잡음은 몰려온다). 끊긴 자리는 첫소리만 남거나 줄임표가 된다.
    /// 들은 글자는 known에 쌓인다. 같은 교신을 여러 번 받으면 조각이 맞춰진다.
    /// </summary>
    public static class Garble
    {
        /// <summary>아직 못 들은 글자.</summary>
        public const char Unknown = '\u25A1';
        private const string First = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";

        /// <summary>quality 0~1. 들린 글자의 비율을 heard로 준다. 같은 seed는 같은 결과.</summary>
        public static string Break(string text, float quality, uint seed, ref string known, out float heard)
        {
            var said = new StringBuilder(text.Length); var keep = new StringBuilder(known != null && known.Length == text.Length ? known : Hide(text)); uint r = seed * 2654435761u | 1u; int letters = 0, clear = 0;
            float Next() { r ^= r << 13; r ^= r >> 17; r ^= r << 5; return (r >> 8) / 16777216f; }
            // 두 상태(들림, 끊김)를 오간다. 끊긴 비율은 bad, 한 번 끊기면 평균 run 글자
            float bad = quality >= 0.97f ? 0f : quality <= 0.02f ? 1f : 1f - quality, run = 2.5f + 5f * bad, heal = 1f / run, fail = bad >= 1f ? 1f : System.Math.Min(1f, bad * heal / (1f - bad)); for (int k = 0; k < 4; k++) Next(); bool lost = Next() < bad;
            for (int i = 0; i < text.Length; i++)
            {
                char c = text[i]; if (!char.IsLetterOrDigit(c)) { if (!lost || c == ' ') said.Append(c); continue; }
                letters++; lost = bad > 0f && (lost ? bad >= 1f || Next() >= heal : Next() < fail);
                if (!lost) { clear++; said.Append(c); keep[i] = c; continue; }
                if (c >= '가' && c <= '힣' && Next() < 0.35f) said.Append(First[(c - '가') / 588]);
                else if (said.Length == 0 || said[said.Length - 1] != '…') said.Append('…');
            }
            known = keep.ToString(); heard = letters == 0 ? 1f : (float)clear / letters; return said.ToString();
        }

        public static string Hide(string text) { var s = new StringBuilder(text); for (int i = 0; i < s.Length; i++) if (char.IsLetterOrDigit(s[i])) s[i] = Unknown; return s.ToString(); }
        /// <summary>지금까지 알아들은 비율.</summary>
        public static float Share(string known) { int all = 0, open = 0; foreach (char c in known) if (c == Unknown) all++; else if (char.IsLetterOrDigit(c)) { all++; open++; } return all == 0 ? 1f : (float)open / all; }
        /// <summary>기록 화면에 보일 글: 못 들은 곳은 줄임표 하나로 묶는다.</summary>
        public static string Read(string known) { var s = new StringBuilder(known.Length); foreach (char c in known) if (c != Unknown) s.Append(c); else if (s.Length == 0 || s[s.Length - 1] != '…') s.Append('…'); return s.ToString(); }
    }
}
