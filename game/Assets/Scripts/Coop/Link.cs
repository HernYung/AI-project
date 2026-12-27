using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading;

namespace RPG.Coop
{
    /// <summary>
    /// 방장과 들어온 사람 사이의 줄. 꼭 닿아야 하는 것은 TCP로, 자주 바뀌는 자리는 UDP로 보낸다. UDP가 막힌 곳에서는 저절로 TCP로 보낸다.
    /// 읽기와 쓰기는 다른 스레드에서 하고, 받은 것은 Next로 게임 스레드에서 꺼낸다. 나중에 Steam 접속으로 바꿀 때는 이 파일만 바꾼다.
    /// </summary>
    public sealed class Link : IDisposable
    {
        public const int Port = 27820, Host = 0;
        private const int MostFromGuest = 4 << 20, MostFromHost = 64 << 20, Datagram = 1200, MostWaiting = 32 << 20;
        public enum What { Data, Joined, Left }
        public struct Packet { public What what; public int from; public byte[] data; }

        private sealed class Peer
        {
            public int id; public TcpClient tcp; public NetworkStream line; public ulong token; public volatile IPEndPoint near; public int gone; public long waiting;
            public readonly BlockingCollection<byte[]> outbox = new BlockingCollection<byte[]>();
        }

        private readonly ConcurrentQueue<Packet> inbox = new ConcurrentQueue<Packet>();
        private readonly ConcurrentDictionary<int, Peer> peers = new ConcurrentDictionary<int, Peer>();
        private readonly bool host; private readonly int most;
        private TcpListener door; private Socket udp; private int lastId; private volatile bool closed;
        public bool IsHost => host;
        public int Count => peers.Count;
        /// <summary>열린 문 번호. 검사는 아무 번호나 쓴다.</summary>
        public int OpenPort { get; private set; }

        private Link(bool asHost, int guests) { host = asHost; most = guests; }

        /// <summary>방을 연다. local이면 이 컴퓨터 안에서만 들어올 수 있다.</summary>
        public static Link Open(int port, int guests, bool local)
        {
            var l = new Link(true, guests); IPAddress at = local ? IPAddress.Loopback : IPAddress.Any;
            try
            {
                l.door = new TcpListener(at, port); l.door.Start(); l.OpenPort = ((IPEndPoint)l.door.LocalEndpoint).Port; l.udp = Plain(); l.udp.Bind(new IPEndPoint(at, l.OpenPort)); l.Run(l.Welcome); l.Run(l.Hear); return l;
            }
            catch { l.Dispose(); throw; }
        }

        /// <summary>방에 들어간다. 이름풀이와 연결이 끝날 때까지 기다리므로 다른 스레드에서 부른다. 실패하면 예외.</summary>
        public static Link Join(string address, int port, int seconds = 8)
        {
            var l = new Link(false, 1); var tcp = new TcpClient(AddressFamily.InterNetwork) { NoDelay = true };
            try
            {
                IPAddress to = null; foreach (IPAddress a in Dns.GetHostAddresses(address)) if (a.AddressFamily == AddressFamily.InterNetwork) { to = a; break; } if (to == null) throw new SocketException((int)SocketError.HostNotFound);
                if (!tcp.ConnectAsync(to, port).Wait(seconds * 1000)) throw new TimeoutException(); var p = new Peer { id = Host, tcp = tcp, line = tcp.GetStream() }; byte[] first = Read(p.line, 8) ?? throw new IOException("방장이 줄을 끊었다");
                p.token = BitConverter.ToUInt64(first, 0); l.udp = Plain(); l.udp.Bind(new IPEndPoint(IPAddress.Any, 0)); p.near = null; l.far = new IPEndPoint(to, port); l.peers[Host] = p; l.Start(p); l.Run(l.Hear); l.Run(l.Knock); return l;
            }
            catch { tcp.Close(); l.Dispose(); throw; }
        }
        private IPEndPoint far;

        private static Socket Plain() { var s = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp) { ReceiveBufferSize = 1 << 20, SendBufferSize = 1 << 20 }; try { s.IOControl(-1744830452, new byte[] { 0 }, null); } catch (Exception) { } return s; } // 상대가 사라져도 받기가 끊기지 않게(Windows)
        private void Run(Action loop) => new Thread(() => { try { loop(); } catch (Exception) when (closed) { } catch (Exception e) { UnityEngine.Debug.LogWarning($"[Coop] 줄 스레드가 멈췄다: {e.Message}"); } }) { IsBackground = true, Name = "Coop" }.Start();

        // ---------- 방장 ----------
        private void Welcome()
        {
            var dice = System.Security.Cryptography.RandomNumberGenerator.Create();
            while (!closed)
            {
                TcpClient c; try { c = door.AcceptTcpClient(); } catch (Exception) when (closed) { return; } catch (SocketException) { Thread.Sleep(50); continue; }
                if (peers.Count >= most) { c.Close(); continue; } var raw = new byte[8]; dice.GetBytes(raw); var p = new Peer { id = Interlocked.Increment(ref lastId), tcp = c, token = BitConverter.ToUInt64(raw, 0) };
                try { c.NoDelay = true; c.SendTimeout = 15000; p.line = c.GetStream(); p.line.Write(raw, 0, 8); } catch (Exception) { c.Close(); continue; } peers[p.id] = p; inbox.Enqueue(new Packet { what = What.Joined, from = p.id }); Start(p);
            }
        }

        private void Start(Peer p)
        {
            Run(() => { try { while (!closed) { byte[] head = Read(p.line, 4); if (head == null) break; int n = BitConverter.ToInt32(head, 0); if (n <= 0 || n > (host ? MostFromGuest : MostFromHost)) break; byte[] body = Read(p.line, n); if (body == null) break; inbox.Enqueue(new Packet { from = p.id, data = body }); } } catch (Exception) { } Drop(p.id); });
            Run(() => { try { foreach (byte[] m in p.outbox.GetConsumingEnumerable()) { p.line.Write(BitConverter.GetBytes(m.Length), 0, 4); p.line.Write(m, 0, m.Length); Interlocked.Add(ref p.waiting, -m.Length); } } catch (Exception) { } Drop(p.id); });
        }

        private static byte[] Read(NetworkStream s, int n) { var b = new byte[n]; for (int at = 0; at < n;) { int got = s.Read(b, at, n - at); if (got <= 0) return null; at += got; } return b; }

        /// <summary>UDP 받기. 앞 8바이트의 표가 맞는 것만 받는다.</summary>
        private void Hear()
        {
            var b = new byte[2048]; EndPoint from = new IPEndPoint(IPAddress.Any, 0);
            while (!closed)
            {
                int n; try { n = udp.ReceiveFrom(b, ref from); } catch (SocketException) { if (closed) return; continue; } catch (ObjectDisposedException) { return; } if (n < 8) continue; ulong token = BitConverter.ToUInt64(b, 0);
                foreach (Peer p in peers.Values)
                {
                    if (p.token != token) continue; if (p.near == null || !p.near.Equals(from)) { var e = (IPEndPoint)from; p.near = new IPEndPoint(e.Address, e.Port); }
                    if (n == 8) { if (host) try { udp.SendTo(b, 8, SocketFlags.None, from); } catch (SocketException) { } } else { var m = new byte[n - 8]; Buffer.BlockCopy(b, 8, m, 0, m.Length); inbox.Enqueue(new Packet { from = p.id, data = m }); } break;
                }
            }
        }

        /// <summary>들어온 쪽이 UDP 길을 열어 두려고 가끔 두드린다. 방장이 답하면 그때부터 그 길로 보낸다.</summary>
        private void Knock()
        {
            while (!closed && peers.TryGetValue(Host, out Peer p)) { try { udp.SendTo(BitConverter.GetBytes(p.token), far); } catch (SocketException) { } Thread.Sleep(p.near == null ? 300 : 4000); }
        }

        // ---------- 보내고 꺼내기 ----------
        public bool Next(out Packet p) => inbox.TryDequeue(out p);

        /// <summary>sure = 꼭 닿아야 한다(차례도 지켜진다).</summary>
        public void Send(int to, byte[] data, bool sure)
        {
            if (closed || !peers.TryGetValue(to, out Peer p)) return; IPEndPoint near = p.near;
            if (!sure && near != null && data.Length + 8 <= Datagram) { var b = new byte[data.Length + 8]; Buffer.BlockCopy(BitConverter.GetBytes(p.token), 0, b, 0, 8); Buffer.BlockCopy(data, 0, b, 8, data.Length); try { udp.SendTo(b, near); } catch (SocketException) { } catch (ObjectDisposedException) { } return; }
            if (!sure && Interlocked.Read(ref p.waiting) > 65536) return; // 줄이 밀렸으면 자리 소식은 버린다
            if (Interlocked.Add(ref p.waiting, data.Length) > MostWaiting) { Drop(to); return; } try { p.outbox.Add(data); } catch (InvalidOperationException) { }
        }
        public void All(byte[] data, bool sure, int except = -1) { foreach (int id in peers.Keys) if (id != except) Send(id, data, sure); }
        public bool Has(int id) => peers.ContainsKey(id);

        public void Drop(int id)
        {
            if (!peers.TryRemove(id, out Peer p) || Interlocked.Exchange(ref p.gone, 1) != 0) return; p.outbox.CompleteAdding(); p.tcp.Close(); if (!closed) inbox.Enqueue(new Packet { what = What.Left, from = id });
        }

        public void Dispose() { if (closed) return; closed = true; try { door?.Stop(); } catch (SocketException) { } udp?.Close(); foreach (int id in new List<int>(peers.Keys)) Drop(id); }
    }
}
