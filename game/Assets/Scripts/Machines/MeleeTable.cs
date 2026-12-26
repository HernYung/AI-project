namespace RPG.Machines
{
    /// <summary>근접 무기의 때리는 느낌을 한곳에 모은 표. 여기만 고치면 되고, 실행할 때 읽으므로 카탈로그를 다시 굽지 않는다.</summary>
    public static class MeleeTable
    {
        public sealed class Row
        {
            public readonly string key; public readonly float reach, stop, burst, light; public readonly bool cold;
            public Row(string key, float reach, float stop, float burst, float light = 1f, bool cold = false) { this.key = key; this.reach = reach; this.stop = stop; this.burst = burst; this.light = light; this.cold = cold; }
        }

        // 이름, 눈에서 맞는 것의 겉면까지 닿는 거리(m), 닿는 순간 멈칫(초), 부스러기 크기(0이면 긁힌 선과 불티만), 쇠를 칠 때 불티 빛의 세기(0~1, 안 적으면 1), 불티가 청백색인가
        public static readonly Row[] Rows =
        {
            new Row("melee_knife", 1.8f, 0.045f, 0f),
            new Row("melee_baton", 2.0f, 0.06f, 0.8f, 1f, true),
            new Row("melee_shield", 2.0f, 0.06f, 0.6f, 0.1f),
            new Row("melee_chain", 2.1f, 0.06f, 0.6f), // 날 끝이 손잡이에서 0.67m로 망치만큼 길지만 두 손을 몸 앞에 붙여 들어 팔이 덜 뻗는다
            new Row("melee_hammer", 2.3f, 0.09f, 0.95f),
            new Row("melee_spear", 2.8f, 0.06f, 0.6f, 0.1f),
            // 때리는 데도 쓰는 도구
            new Row("tool_axe", 1.9f, 0.06f, 0.6f),
            new Row("tool_cutter", 2.1f, 0.06f, 0.6f),
            new Row("tool_breaker", 2.1f, 0.06f, 0.6f),
            new Row("tool_shovel", 2.3f, 0.06f, 0.6f),
        };

        public static float Shortest { get { float least = float.MaxValue; foreach (Row r in Rows) if (r.reach < least) least = r.reach; return least; } }
        public static Row Find(string name) { foreach (Row r in Rows) if (name.Contains(r.key)) return r; return null; }
    }
}
