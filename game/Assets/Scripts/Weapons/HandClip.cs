using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 손동작 하나의 자료: 든 물건·움직이는 부품·두 손의 열쇠 자리와 그 사이 잇기. 손은 물건 위의 '잡는 자리'(Handholds)를 이름으로 가리키므로 무기가 바뀌어도 맞는다.
    /// 자리는 cm, 회전은 도. 물건(Body)은 들고 있는 자리에서 벗어난 양(눈 축), 부품은 제자리에서 벗어난 양(물건 축) 또는 눈 기준 자리다.
    /// </summary>
    public sealed class HandClip
    {
        /// <summary>열쇠 하나. at = "Rest"(평소 자리), "Eye"(눈 기준 손목 자리), "Gun"(부품의 제자리), "Feed"(탄이 들어가는 곳), 나머지는 잡는 자리 이름.</summary>
        public sealed class Key
        {
            public float t; public string at; public Vector3 pos, rot;
            /// <summary>손: 자리에서 손등 쪽으로 물러난 거리(m).</summary>
            public float off;
            /// <summary>손 모양 이름. 비우면 그 자리에 맞춘 모양.</summary>
            public string fingers;
            /// <summary>여기서 멈춘다(닿는 자리). 아니면 속도를 지키며 지나간다.</summary>
            public bool stop;
            /// <summary>부품: 이 열쇠부터 보이는가.</summary>
            public bool show = true;
            /// <summary>다음 열쇠까지 기다렸다가 건너뛴다(화면 밖에서 새것으로 바꿀 때).</summary>
            public bool jump;
        }

        /// <summary>그 순간에 나는 소리와 손에 오는 충격. push = m/s(눈 축), turn = 도/s.</summary>
        public sealed class Beat { public float t; public string name; public Vector3 push, turn; }

        public readonly string name;
        /// <summary>갈래를 뺀 동작 이름. Shield.Block이면 Block.</summary>
        public readonly string kind;
        /// <summary>적어 둔 길이(초). 실제 길이는 부르는 쪽이 정한다.</summary>
        public readonly float length;
        public bool loop;
        /// <summary>끝 자세로 버틴다(막기). ViewModel.StopAct로 끝낸다.</summary>
        public bool hold;
        /// <summary>떨림(뚫기, 자르기). 1 = 손목이 덜덜 떨리는 정도.</summary>
        public float shake;
        public readonly List<Key> body = new List<Key>(), right = new List<Key>(), left = new List<Key>();
        public readonly Dictionary<string, List<Key>> parts = new Dictionary<string, List<Key>>();
        public readonly List<Beat> beats = new List<Beat>();
        /// <summary>몸통이 도는 느낌: 시점이 따라 도는 각도(도).</summary>
        private readonly List<(float t, Vector3 turn)> head = new List<(float, Vector3)>();
        /// <summary>손에 드는 소품(탄, 수류탄) 이름.</summary>
        public string prop;

        public HandClip(string name, float length) { this.name = name; this.length = length; kind = name.Substring(name.LastIndexOf('.') + 1); }

        // ---------- 적기 ----------
        public HandClip Loop() { loop = true; return this; }
        public HandClip Stay() { hold = true; return this; }
        public HandClip Shake(float s) { shake = s; return this; }
        public HandClip Prop(string id) { prop = id; return this; }
        public HandClip W(float t, float x, float y, float z, float pitch = 0, float yaw = 0, float roll = 0, bool stop = false) { body.Add(new Key { t = t, at = "Gun", pos = new Vector3(x, y, z) * 0.01f, rot = new Vector3(pitch, yaw, roll), stop = stop }); return this; }
        public HandClip Hand(bool isLeft, float t, string at, string fingers = null, float off = 0f, bool stop = true, float x = 0, float y = 0, float z = 0, float rx = 0, float ry = 0, float rz = 0)
        {
            (isLeft ? left : right).Add(new Key { t = t, at = at, fingers = fingers, off = off * 0.01f, stop = stop, pos = new Vector3(x, y, z) * 0.01f, rot = new Vector3(rx, ry, rz) }); return this;
        }
        public HandClip L(float t, string at, string fingers = null, float off = 0f, bool stop = true, float x = 0, float y = 0, float z = 0) => Hand(true, t, at, fingers, off, stop, x, y, z);
        public HandClip R(float t, string at, string fingers = null, float off = 0f, bool stop = true, float x = 0, float y = 0, float z = 0) => Hand(false, t, at, fingers, off, stop, x, y, z);
        /// <summary>왼손을 눈 기준 자리에. 회전은 오른손 기준으로 적고 거울상으로 쓴다: rx + = 손끝이 아래로, ry + = 손끝이 바깥으로, rz + = 손바닥이 아래로.</summary>
        public HandClip LE(float t, float x, float y, float z, float rx, float ry, float rz, string fingers = "Relax", bool stop = false) => Hand(true, t, "Eye", fingers, 0, stop, x, y, z, rx, ry, rz);
        public HandClip RE(float t, float x, float y, float z, float rx, float ry, float rz, string fingers = "Relax", bool stop = false) => Hand(false, t, "Eye", fingers, 0, stop, x, y, z, rx, ry, rz);
        /// <summary>손을 펴서 다가가 t에 쥔다.</summary>
        public HandClip Reach(bool isLeft, float t, string at, float off = 5f, float lead = 0.11f, string open = "Open") { Hand(isLeft, t - lead, at, open, off, false); Hand(isLeft, t, at); return this; }
        /// <summary>쥔 것을 놓고 물러난다.</summary>
        public HandClip Leave(bool isLeft, float t, string at, float off = 5f, float after = 0.10f, string open = "Open") { Hand(isLeft, t, at); Hand(isLeft, t + after, at, open, off, false); return this; }
        public HandClip P(string part, float t, string at = "Gun", float x = 0, float y = 0, float z = 0, float rx = 0, float ry = 0, float rz = 0, bool stop = true, bool show = true, bool jump = false)
        {
            if (!parts.TryGetValue(part, out var list)) parts[part] = list = new List<Key>(); list.Add(new Key { t = t, at = at, pos = new Vector3(x, y, z) * 0.01f, rot = new Vector3(rx, ry, rz), stop = stop, show = show, jump = jump }); return this;
        }
        public HandClip B(float t, string beat, float px = 0, float py = 0, float pz = 0, float rx = 0, float ry = 0, float rz = 0) { beats.Add(new Beat { t = t, name = beat, push = new Vector3(px, py, pz), turn = new Vector3(rx, ry, rz) }); return this; }

        public HandClip H(float t, float pitch, float yaw, float roll) { head.Add((t, new Vector3(pitch, yaw, roll))); return this; }

        // ---------- 읽기 ----------
        public Vector3 Head(float t)
        {
            for (int i = 1; i < head.Count; i++) if (t < head[i].t) return Vector3.Lerp(head[i - 1].turn, head[i].turn, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(head[i - 1].t, head[i].t, t))); return Vector3.zero;
        }

        /// <summary>t가 놓인 구간의 첫 열쇠 번호. 첫 열쇠 전이면 0, 마지막 뒤면 끝.</summary>
        public static int Find(List<Key> k, float t) { int i = 0; while (i < k.Count - 1 && k[i + 1].t <= t) i++; return i; }

        /// <summary>구간 안의 진행 0~1. 멈추는 열쇠 쪽은 기울기 0, 지나가는 열쇠 쪽은 1.</summary>
        public static float Along(Key a, Key b, float t)
        {
            if (a.jump) return 0f; float u = Mathf.Clamp01((t - a.t) / Mathf.Max(1e-4f, b.t - a.t)), m0 = a.stop ? 0f : 1f, m1 = b.stop ? 0f : 1f, u2 = u * u, u3 = u2 * u; return (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) + (u3 - u2) * m1;
        }

        /// <summary>물건이 벗어난 양. 멈추지 않는 열쇠는 앞뒤 열쇠를 이은 기울기로 부드럽게 지난다.</summary>
        public void Body(float t, out Vector3 pos, out Vector3 rot)
        {
            pos = rot = Vector3.zero; if (body.Count == 0) return; int i = Find(body, t); Key a = body[i]; if (i == body.Count - 1 || t <= a.t) { pos = a.pos; rot = a.rot; return; }
            Key b = body[i + 1]; float h = b.t - a.t, u = (t - a.t) / h; pos = Hermite(a.pos, Slope(i, false) * h, b.pos, Slope(i + 1, false) * h, u); rot = Hermite(a.rot, Slope(i, true) * h, b.rot, Slope(i + 1, true) * h, u);
        }

        private Vector3 Slope(int i, bool turn)
        {
            if (body[i].stop || i == 0 || i == body.Count - 1) return Vector3.zero; Key p = body[i - 1], k = body[i], n = body[i + 1]; Vector3 a = turn ? (k.rot - p.rot) / (k.t - p.t) : (k.pos - p.pos) / (k.t - p.t), b = turn ? (n.rot - k.rot) / (n.t - k.t) : (n.pos - k.pos) / (n.t - k.t);
            return new Vector3(Mean(a.x, b.x), Mean(a.y, b.y), Mean(a.z, b.z));
        }

        /// <summary>두 기울기의 조화 평균. 방향이 바뀌면 0이라 지나치지 않는다.</summary>
        private static float Mean(float a, float b) => a * b <= 0f ? 0f : 2f * a * b / (a + b);
        private static Vector3 Hermite(Vector3 p0, Vector3 m0, Vector3 p1, Vector3 m1, float u) { float u2 = u * u, u3 = u2 * u; return p0 * (2 * u3 - 3 * u2 + 1) + m0 * (u3 - 2 * u2 + u) + p1 * (-2 * u3 + 3 * u2) + m1 * (u3 - u2); }
    }
}
