using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Coop
{
    internal enum Msg : byte { Hello = 1, Refuse, Wait, Welcome, Ready, Man, Gone, State, Lost, Loose, Taken, Beasts, BeastAct, BeastDie, BeastHit, Hurt, Push, Shot, Burst, Clock, Event, Car, Own, Raise }

    /// <summary>주고받는 글을 짧게 쓰고 읽는다.</summary>
    internal sealed class Pack
    {
        private readonly MemoryStream m = new MemoryStream(256); private readonly BinaryWriter w;
        public Pack(Msg kind) { w = new BinaryWriter(m, Encoding.UTF8); w.Write((byte)kind); }
        public int Length => (int)m.Length;
        public Pack B(byte v) { w.Write(v); return this; }
        public Pack B(bool v) { w.Write(v); return this; }
        public Pack I(int v) { w.Write(v); return this; }
        public Pack F(float v) { w.Write(v); return this; }
        public Pack H(float v) { w.Write(Mathf.FloatToHalf(v)); return this; }
        public Pack S(string v) { w.Write(v ?? ""); return this; }
        public Pack V(Vector3 v) { w.Write(v.x); w.Write(v.y); w.Write(v.z); return this; }
        public Pack Small(Vector3 v) => H(v.x).H(v.y).H(v.z);
        public Pack Q(Quaternion q) => H(q.x).H(q.y).H(q.z).H(q.w);
        public Pack Blob(byte[] b) { w.Write(b.Length); w.Write(b); return this; }
        public Pack Hit(in DamageInfo d) => F(d.amount).B((byte)d.type).V(d.point).Small(d.direction);
        public byte[] Done() { w.Flush(); return m.ToArray(); }

        public static byte[] Zip(string s) { using var o = new MemoryStream(); using (var z = new GZipStream(o, System.IO.Compression.CompressionLevel.Fastest)) { byte[] b = Encoding.UTF8.GetBytes(s); z.Write(b, 0, b.Length); } return o.ToArray(); }
        /// <summary>풀면 터무니없이 커지는 것은 받지 않는다.</summary>
        public static string Unzip(byte[] b, int most = 128 << 20)
        {
            using var z = new GZipStream(new MemoryStream(b), CompressionMode.Decompress); using var o = new MemoryStream(); var part = new byte[65536]; int n; while ((n = z.Read(part, 0, part.Length)) > 0) { o.Write(part, 0, n); if (o.Length > most) throw new InvalidDataException("받은 세상이 너무 크다"); } return Encoding.UTF8.GetString(o.ToArray());
        }
    }

    internal sealed class Read
    {
        private readonly BinaryReader r; private readonly MemoryStream m;
        public Read(byte[] b) { m = new MemoryStream(b, false); r = new BinaryReader(m, Encoding.UTF8); }
        public bool End => m.Position >= m.Length;
        public byte B() => r.ReadByte();
        public bool Yes() => r.ReadBoolean();
        public int I() => r.ReadInt32();
        public float F() => Sane(r.ReadSingle());
        public float H() => Sane(Mathf.HalfToFloat(r.ReadUInt16()));
        public string S() => r.ReadString();
        public Vector3 V() => new Vector3(F(), F(), F());
        public Vector3 Small() => new Vector3(H(), H(), H());
        public Quaternion Q() { var q = new Quaternion(H(), H(), H(), H()); float n = Mathf.Sqrt(Quaternion.Dot(q, q)); return n < 0.5f ? Quaternion.identity : new Quaternion(q.x / n, q.y / n, q.z / n, q.w / n); }
        public byte[] Blob() { int n = r.ReadInt32(); if (n < 0 || n > m.Length - m.Position) throw new InvalidDataException("길이가 맞지 않는다"); return r.ReadBytes(n); }
        public DamageInfo Hit() => new DamageInfo { amount = Mathf.Clamp(F(), 0f, 1e5f), type = (DamageType)Mathf.Clamp(B(), 0, 4), point = V(), direction = Small() };
        private static float Sane(float v) => float.IsNaN(v) || float.IsInfinity(v) ? throw new InvalidDataException("수가 아니다") : v;
    }
}
