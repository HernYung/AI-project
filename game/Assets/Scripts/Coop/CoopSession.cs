using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using RPG.Core;
using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;

namespace RPG.Coop
{
    /// <summary>
    /// 함께 하기 한 판(PRJ-0004). 방장의 컴퓨터가 세상과 생물을 움직이고, 들어온 사람은 제 몸만 움직인다. 최대 5명.
    /// 방장은 주인공, 들어온 사람은 승무원의 몸을 차례로 쓴다. 들어온 사람의 소지품과 성장은 방장의 저장에 사람마다 따로 남는다.
    /// 세상 맞추기는 CoopWorld, 생물은 CoopBeasts가 맡는다.
    /// </summary>
    public class CoopSession : MonoBehaviour, ISaved
    {
        /// <summary>주고받는 글의 판. 바뀌면 옛 판과 함께 할 수 없다.</summary>
        internal const int Edition = 4;
        public enum Stage { Joining, Waiting, Loading, Playing }

        public static CoopSession I { get; private set; }
        public Stage Now { get; private set; }
        public int Number { get; private set; }
        public int OpenPort => link != null ? link.OpenPort : 0;
        public IReadOnlyDictionary<int, CoopMan> Men => men;
        /// <summary>검사용: 이 컴퓨터 안에서만 들어온다(방화벽이 묻지 않는다).</summary>
        public static bool Local { get; set; }
        /// <summary>끊긴 까닭. 화면에 보인다.</summary>
        public static event Action<string> Ended;

        internal static bool Quiet { get; private set; }
        /// <summary>남이 한 일을 여기서 되풀이하는 동안. 다시 알리지 않는다.</summary>
        internal static void Quietly(Action act) { bool was = Quiet; Quiet = true; try { act(); } finally { Quiet = was; } }

        private sealed class Guest { public int peer, number; public string name, key; public bool ready, told; }
        [Serializable] private class Kept { public List<string> keys = new List<string>(), states = new List<string>(); public List<int> numbers = new List<int>(); }

        private Link link; private CoopWorld world; private CoopBeasts beasts; private Task<Link> joining; private string myName;
        private readonly Dictionary<int, CoopMan> men = new Dictionary<int, CoopMan>(); private readonly Dictionary<int, string> names = new Dictionary<int, string>(); private readonly List<Guest> guests = new List<Guest>(); private Kept kept = new Kept();
        private float nextLook, nextClock, nextOwn, nextTry; private Vector3 spot; private float spotYaw; private bool ended;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Quiet = false; Ended = null; Local = false; }

        // ---------- 열고 들어가기 ----------
        /// <summary>지금 하던 세상을 방으로 연다. 실패하면 까닭을 돌려준다.</summary>
        public static string Host(string name, int port = Link.Port)
        {
            if (I != null) return "이미 함께 하는 중입니다."; if (PlayerHealth.I == null) return "게임을 시작한 뒤에 방을 열 수 있습니다."; Link l; try { l = Link.Open(port, Party.Most - 1, Local); } catch (Exception e) { Debug.LogWarning($"[Coop] 방을 열지 못했다: {e.Message}"); return "방을 열지 못했습니다. 다른 프로그램이 같은 문을 쓰고 있을 수 있습니다."; }
            CoopSession s = Make(name); s.link = l; Party.Hosting = true; s.Now = Stage.Playing; s.names[0] = s.myName; Save.Register("coop", s); s.Begin(); return null;
        }
        public static string Join(string address, string name, int port = Link.Port)
        {
            if (I != null) return "이미 함께 하는 중입니다."; address = (address ?? "").Trim(); int colon = address.LastIndexOf(':'); if (colon > 0 && int.TryParse(address.Substring(colon + 1), out int p) && p > 0 && p < 65536) { port = p; address = address.Substring(0, colon); } if (address.Length == 0) return "방장의 주소를 넣어 주세요.";
            CoopSession s = Make(name); Party.Guest = true; s.Now = Stage.Joining; string to = address; int at = port; s.joining = Task.Run(() => Link.Join(to, at)); return null;
        }
        private static CoopSession Make(string name) { var go = new GameObject("Coop"); DontDestroyOnLoad(go); I = go.AddComponent<CoopSession>(); name = (name ?? "").Trim(); I.myName = name.Length == 0 ? "대원" : name.Length > 16 ? name.Substring(0, 16) : name; Application.runInBackground = true; return I; }

        private static string MyKey { get { string k = PlayerPrefs.GetString("coop.key", ""); if (k.Length != 32) { k = Guid.NewGuid().ToString("N"); PlayerPrefs.SetString("coop.key", k); PlayerPrefs.Save(); } return Key ?? k; } }
        /// <summary>검사용: 이 창만의 이름표.</summary>
        internal static string Key { get; set; }

        private void Begin()
        {
            SuitBay.MateWears = n => men.TryGetValue(n, out CoopMan m) && m != null ? !m.Now.bare : n == 0 && Party.Guest ? true : (bool?)null; ShipAirlock.BareMate = a => { foreach (CoopMan m in men.Values) if (m != null && m.Now.bare && !m.Now.armor && a.Contains(m.transform.position + Vector3.up)) return true; return false; };
            world = new CoopWorld(this); beasts = new CoopBeasts(this); PlayerHealth.RemoteHurt += Hurt; PlayerHealth.RemotePush += Pushed; Grenade.Burst += Burst; Resize(); gameObject.AddComponent<CoopTags>(); UnityEngine.SceneManagement.SceneManager.sceneLoaded += Moved;
        }
        /// <summary>함께 하는 중에 다른 장면으로 가면 끝난다.</summary>
        private void Moved(UnityEngine.SceneManagement.Scene scene, UnityEngine.SceneManagement.LoadSceneMode mode) { if (mode == UnityEngine.SceneManagement.LoadSceneMode.Single) End(""); }

        public static void Leave() { if (I != null) I.End(null); }
        private void End(string why)
        {
            if (ended) return; ended = true; UnityEngine.SceneManagement.SceneManager.sceneLoaded -= Moved; if (Party.Guest && Now == Stage.Playing && link != null) SendOwn(); if (Party.Hosting) Save.Unregister("coop"); world?.Dispose(); beasts?.Dispose(); PlayerHealth.RemoteHurt -= Hurt; PlayerHealth.RemotePush -= Pushed; Grenade.Burst -= Burst;
            bool guest = Party.Guest; foreach (CoopMan m in men.Values) if (m != null) Destroy(m.gameObject); men.Clear(); foreach (Guest g in guests) Pod(g.number, false); Link l = link; link = null; if (l != null) Task.Run(async () => { await Task.Delay(300); l.Dispose(); }); // 마지막 말이 나갈 틈
            SuitBay.MateWears = null; ShipAirlock.BareMate = null; Party.Guest = Party.Hosting = false; Party.Size = 1; Save.Release(this); I = null; Destroy(gameObject); if (!string.IsNullOrEmpty(why)) { Hud.Notice(why, true, 6f); Ended?.Invoke(why); }
            if (guest && why != "" && Application.CanStreamedLevelBeLoaded(GameMenu.TitleScene)) { Time.timeScale = 1f; UnityEngine.SceneManagement.SceneManager.LoadScene(GameMenu.TitleScene); }
        }
        private void OnDestroy() { if (!ended) { ended = true; UnityEngine.SceneManagement.SceneManager.sceneLoaded -= Moved; Save.Loaded -= Opened; world?.Dispose(); beasts?.Dispose(); PlayerHealth.RemoteHurt -= Hurt; PlayerHealth.RemotePush -= Pushed; Grenade.Burst -= Burst; link?.Dispose(); if (I == this) I = null; } }

        // ---------- 돌기 ----------
        private void Update()
        {
            if (joining != null)
            {
                if (!joining.IsCompleted) return; Task<Link> t = joining; joining = null; if (t.IsFaulted || t.IsCanceled) { Debug.LogWarning($"[Coop] 들어가지 못했다: {t.Exception?.GetBaseException().Message}"); End("방에 들어가지 못했습니다. 주소와 방장의 방화벽을 확인하세요."); return; }
                link = t.Result; Now = Stage.Waiting; Send(new Pack(Msg.Hello).I(Edition).I(SaveDisk.Version).S(Application.version).S(myName).S(MyKey));
            }
            for (int i = 0; i < 400 && link != null && link.Next(out Link.Packet p); i++)
            {
                if (p.what == Link.What.Joined) continue; if (p.what == Link.What.Left) { Gone(p.from); continue; }
                try { Hear(p.from, p.data); } catch (Exception e) { Debug.LogWarning($"[Coop] {p.from}의 글을 읽지 못했다({(p.data.Length > 0 ? ((Msg)p.data[0]).ToString() : "빈 글")}): {e}"); if (Party.Hosting) link?.Drop(p.from); }
            }
            if (link == null || Now != Stage.Playing || PlayerHealth.I == null) return; float now = Time.unscaledTime;
            if (now >= nextLook) { nextLook = now + 0.05f; SendLook(); } if (Party.Hosting) { if (now >= nextTry) { nextTry = now + 1f; Admit(); } if (now >= nextClock) { nextClock = now + 5f; SendClock(); } } else if (now >= nextOwn) { nextOwn = now + 30f; SendOwn(); }
            world.Tick(); beasts.Tick(); foreach (CoopMan m in men.Values) if (m.Number > 0) Pod(m.Number, true); if (Number > 0) Pod(Number, true);
        }

        internal void Send(Pack p, bool sure = true) => link?.Send(Link.Host, p.Done(), sure);
        internal void All(Pack p, bool sure = true, int except = -1) { if (link == null) return; byte[] b = p.Done(); if (Party.Hosting) { foreach (Guest g in guests) if (g.ready && g.peer != except) link.Send(g.peer, b, sure); } else link.Send(Link.Host, b, sure); }
        internal void To(int number, Pack p, bool sure = true) { foreach (Guest g in guests) if (g.ready && g.number == number) link.Send(g.peer, p.Done(), sure); }
        internal void Relay(byte[] data, int except, bool sure) { foreach (Guest g in guests) if (g.ready && g.peer != except) link.Send(g.peer, data, sure); }
        /// <summary>세상을 받아 여는 중인 사람이 있는가.</summary>
        internal bool Pending => guests.Exists(g => g.told && !g.ready);
        internal IEnumerable<CoopMan> Others => men.Values;

        // ---------- 글 읽기 ----------
        private void Hear(int from, byte[] data)
        {
            var r = new Read(data); var kind = (Msg)r.B(); Guest g = Party.Hosting ? guests.Find(x => x.peer == from) : null;
            if (Party.Hosting && (g == null || !g.ready) && kind != Msg.Hello && kind != Msg.Ready) return; // 들어오는 중인 사람은 인사와 준비만 한다
            if (Party.Guest && Now != Stage.Playing && kind != Msg.Refuse && kind != Msg.Wait && kind != Msg.Welcome) return;
            switch (kind)
            {
                case Msg.Hello: if (Party.Hosting && g == null) Greet(from, r); break;
                case Msg.Refuse: if (Party.Guest) End(r.S()); break;
                case Msg.Wait: if (Party.Guest) Hud.Notice("방장이 연출을 보는 중입니다. 끝나면 들어갑니다.", false, 2f); break;
                case Msg.Welcome: if (Party.Guest && Now == Stage.Waiting) Enter(r); break;
                case Msg.Ready: if (g != null && g.told && !g.ready) Came(g); break;
                case Msg.Man: HearMan(from, g, r); break;
                case Msg.Gone: if (Party.Guest) Remove(r.I()); break;
                case Msg.State: case Msg.Lost: case Msg.Loose: case Msg.Taken: case Msg.Car: world.Hear(kind, from, g != null ? g.number : 0, r, data); break;
                case Msg.Beasts: case Msg.BeastAct: case Msg.BeastDie: case Msg.Shot: if (Party.Guest) beasts.Hear(kind, r, null); break;
                case Msg.BeastHit: if (g != null && men.TryGetValue(g.number, out CoopMan shooter)) beasts.Hear(kind, r, shooter); break;
                case Msg.Hurt: if (Party.Guest) { DamageInfo d = r.Hit(); d.source = beasts.Thing(r.I()); PlayerHealth.I.TakeDamage(d); } break;
                case Msg.Push: if (Party.Guest) PlayerHealth.I.Push(Vector3.ClampMagnitude(r.V(), 20f)); break;
                case Msg.Burst: { string id = r.S(); Vector3 at = r.V(); Quietly(() => ShowBurst(id, at)); if (g != null) All(new Pack(Msg.Burst).S(id).V(at), true, from); break; }
                case Msg.Clock: if (Party.Guest) { SetClock(r.I(), r.F(), r.I()); bool on = r.Yes(), told = r.Yes(); Vector3 at = r.V(); Marches.Mirror(on ? at : (Vector3?)null, told); } break;
                case Msg.Event: world.HearEvent(r, from); break;
                case Msg.Raise: { int down = r.I(); if (g != null) { if (men.TryGetValue(g.number, out CoopMan helper)) Help(down, helper.transform.position); } else if (Party.Guest) PlayerHealth.I.Raise(RaiseShare); break; }
                case Msg.Own: if (g != null) Keep(g, Pack.Unzip(r.Blob(), 8 << 20)); break;
            }
        }

        /// <summary>쓰러진 동료를 일으킨 뒤의 체력 비율.</summary>
        internal const float RaiseShare = 0.35f;
        /// <summary>내가 그 사람을 다 일으켰다.</summary>
        internal void Lift(CoopMan man) { if (Party.Hosting) Help(man.Number, PlayerHealth.I.transform.position); else Send(new Pack(Msg.Raise).I(man.Number)); }
        /// <summary>방장이 거리와 쓰러짐을 확인하고 일으킨다. 0번은 방장 자신.</summary>
        private void Help(int down, Vector3 from)
        {
            if (down == 0) { if (PlayerHealth.I.Dead && (PlayerHealth.I.transform.position - from).sqrMagnitude < 16f) PlayerHealth.I.Raise(RaiseShare); return; }
            if (men.TryGetValue(down, out CoopMan man) && man.Now.dead && (man.transform.position - from).sqrMagnitude < 16f) To(down, new Pack(Msg.Raise).I(down));
        }

        // ---------- 방장: 맞이하기 ----------
        private void Greet(int peer, Read r)
        {
            int edition = r.I(), save = r.I(); string version = r.S(), name = r.S().Trim(), key = r.S(); void No(string why) { link.Send(peer, new Pack(Msg.Refuse).S(why).Done(), true); int gone = peer; Task.Run(async () => { await Task.Delay(500); link?.Drop(gone); }); }
            if (edition != Edition || save != SaveDisk.Version || version != Application.version) { No("방장과 게임 판이 다릅니다."); return; } if (key.Length != 32) { No("알 수 없는 접속입니다."); return; } if (guests.Count >= Party.Most - 1) { No("방이 찼습니다."); return; } if (guests.Exists(x => x.key == key)) { No("이미 들어와 있습니다."); return; }
            var g = new Guest { peer = peer, name = name.Length == 0 ? "대원" : name.Length > 16 ? name.Substring(0, 16) : name, key = key }; int had = kept.keys.IndexOf(key), old = had >= 0 ? kept.numbers[had] : 0; if (old > 0 && !guests.Exists(x => x.number == old)) g.number = old; // 쓰던 몸이 비어 있으면 그 몸으로
            else for (int n = 1; n < Party.Most && g.number == 0; n++) if (!guests.Exists(x => x.number == n) && !(kept.numbers.Contains(n) && kept.keys.Count < Party.Most - 1)) g.number = n; if (g.number == 0) for (int n = 1; n < Party.Most && g.number == 0; n++) if (!guests.Exists(x => x.number == n)) g.number = n; guests.Add(g); Admit();
        }

        /// <summary>기다리는 사람에게 세상을 보낸다. 연출 중이면 끝날 때까지 기다리게 한다.</summary>
        private void Admit()
        {
            foreach (Guest g in guests)
            {
                if (g.told) continue; world.TagAll(); SaveData d = Save.Snapshot(); if (d == null) { link.Send(g.peer, new Pack(Msg.Wait).Done(), true); return; }
                Transform me = PlayerHealth.I.transform; int i = kept.keys.IndexOf(g.key); var p = new Pack(Msg.Welcome).I(g.number).V(Beside(me)).F(me.eulerAngles.y).S(i >= 0 ? kept.states[i] : "").Blob(Pack.Zip(JsonUtility.ToJson(d))); p.I(guests.FindAll(x => x.ready).Count + 1).I(0).S(names[0]); foreach (Guest o in guests) if (o.ready) p.I(o.number).S(o.name);
                link.Send(g.peer, p.Done(), true); g.told = true; world.Mark(g.number);
            }
        }

        /// <summary>방장 곁의 빈자리.</summary>
        private static Vector3 Beside(Transform me)
        {
            foreach (float far in new[] { 1.4f, 2.2f, 1f }) foreach (float turn in new[] { 180f, 135f, 225f, 90f, 270f, 45f, 315f, 0f }) { Vector3 at = me.position + Quaternion.Euler(0f, me.eulerAngles.y + turn, 0f) * Vector3.forward * far; if (Physics.CheckCapsule(at + Vector3.up * 0.5f, at + Vector3.up * 1.5f, 0.33f, ~0, QueryTriggerInteraction.Ignore) || Physics.Linecast(me.position + Vector3.up, at + Vector3.up, ~0, QueryTriggerInteraction.Ignore) || !Physics.Raycast(at + Vector3.up * 0.5f, Vector3.down, out RaycastHit h, 1.2f, ~0, QueryTriggerInteraction.Ignore)) continue; return h.point + Vector3.up * 0.05f; }
            return me.position;
        }

        private void Came(Guest g)
        {
            g.ready = true; names[g.number] = g.name; Pod(g.number, true); Resize(); foreach (Guest o in guests) if (o != g && o.ready) link.Send(o.peer, new Pack(Msg.Man).I(-1).I(g.number).S(g.name).Done(), true); world.SendAllTo(g.number); Hud.Notice($"{g.name} 님이 들어왔습니다.");
        }

        private void Gone(int peer)
        {
            if (Party.Guest) { End("방장과 연결이 끊겼습니다."); return; } Guest g = guests.Find(x => x.peer == peer); if (g == null) return; guests.Remove(g); if (!g.ready) return; Remove(g.number); All(new Pack(Msg.Gone).I(g.number)); Hud.Notice($"{g.name} 님이 나갔습니다.");
        }
        private void Remove(int number) { if (men.TryGetValue(number, out CoopMan m)) { men.Remove(number); if (m != null) Destroy(m.gameObject); } world.Release(number); Pod(number, false); names.Remove(number); Resize(); }
        private void Resize() { Party.Size = Party.Hosting ? 1 + guests.FindAll(g => g.ready).Count : names.Count + 1; }

        // ---------- 들어온 사람: 세상 열기 ----------
        private void Enter(Read r)
        {
            Number = Mathf.Clamp(r.I(), 1, Party.Most - 1); spot = r.V(); spotYaw = r.F(); string own = r.S(); var d = JsonUtility.FromJson<SaveData>(Pack.Unzip(r.Blob())); int n = r.I(); names.Clear(); for (int i = 0; i < n && i < Party.Most; i++) { int k = r.I(); names[k] = r.S(); }
            d.entries.RemoveAll(e => e.id.EndsWith(":PlayerHealth") || e.id.EndsWith(":FirstPersonController") || e.id == "coop"); foreach (SaveData.Entry e in d.entries) if (e.id.EndsWith(":WorldState")) e.state = WorldState.Visit(e.state, own);
            Now = Stage.Loading; GameMenu.Resume(); Save.Loaded += Opened; if (!Save.Enter(d)) { Save.Loaded -= Opened; End("방장의 세상을 열지 못했습니다."); }
        }
        private void Opened()
        {
            Save.Loaded -= Opened; if (ended) return; Save.Hold(this); PlayerHealth me = PlayerHealth.I; if (me == null) { End("방장의 세상을 열지 못했습니다."); return; }
            var c = me.GetComponent<CharacterController>(); c.enabled = false; me.transform.SetPositionAndRotation(spot, Quaternion.Euler(0f, spotYaw, 0f)); c.enabled = true; me.SetStart(spot, Quaternion.Euler(0f, spotYaw, 0f)); Physics.SyncTransforms(); Begin(); beasts.Clear(); Now = Stage.Playing; Send(new Pack(Msg.Ready)); nextOwn = Time.unscaledTime + 30f; Hud.Notice($"{names[0]} 님의 방에 들어왔습니다.");
        }

        // ---------- 모습 ----------
        private void SendLook()
        {
            if (Party.Hosting && guests.Count == 0) return; PlayerHealth me = PlayerHealth.I; Transform t = me.transform; WeaponArsenal arms = me.GetComponent<WeaponArsenal>(); var body = me.GetComponent<FirstPersonController>(); Gun gun = arms != null && arms.enabled ? arms.Current : null; Vector3 look = me.Looking;
            var l = new CoopMan.Look { at = t.position, velocity = PlayerState.Riding != null || body == null ? Vector3.zero : body.Velocity, yaw = Mathf.Atan2(look.x, look.z) * Mathf.Rad2Deg, pitch = -Mathf.Asin(Mathf.Clamp(look.y, -1f, 1f)) * Mathf.Rad2Deg, health = me.Health, grounded = body == null || body.IsGrounded, crouch = body != null && body.Crouching, aim = gun != null && arms.View.Aiming > 0.4f, reload = gun != null && gun.Reloading, dead = me.Dead, riding = PlayerState.Riding != null, bare = !RPG.FirstPerson.BodySuit.Worn, armor = RPG.FirstPerson.PowerSuit.Worn, gun = gun != null ? (byte)arms.Index : CoopMan.NoGun, shots = gun != null ? (byte)gun.ShotsFired : (byte)0 };
            var p = new Pack(Msg.Man).I(Number); l.Write(p); All(p, false);
        }
        private void HearMan(int from, Guest g, Read r)
        {
            int n = r.I(); if (n == -1) { if (Party.Guest) { int k = r.I(); names[k] = r.S(); Resize(); Hud.Notice($"{names[k]} 님이 들어왔습니다."); } return; } if (g != null) n = g.number; else if (n == Number || !names.ContainsKey(n)) return;
            CoopMan.Look l = CoopMan.Look.From(r); if (!men.TryGetValue(n, out CoopMan m) || m == null) men[n] = m = CoopMan.Make(n, names.TryGetValue(n, out string who) ? who : "대원", l.at, l.yaw); m.Hear(l); if (g != null) { var p = new Pack(Msg.Man).I(n); l.Write(p); All(p, false, from); }
        }

        // ---------- 피해, 폭발, 시각 ----------
        private int NumberOf(PlayerHealth body) { foreach (CoopMan m in men.Values) if (m != null && m.Body == body) return m.Number; return -1; }
        private void Hurt(PlayerHealth body, DamageInfo hit) { if (!Party.Hosting) return; int tag = hit.source != null && hit.source.TryGetComponent(out Creature c) ? c.Tag : -1; To(NumberOf(body), new Pack(Msg.Hurt).Hit(hit).I(tag)); }
        private void Pushed(PlayerHealth body, Vector3 v) { if (Party.Hosting) To(NumberOf(body), new Pack(Msg.Push).V(v)); }
        private void Burst(GrenadeData d, Vector3 at, GameObject by) { if (!Quiet && PlayerHealth.I != null && by == PlayerHealth.I.gameObject) All(new Pack(Msg.Burst).S(d.id).V(at)); }
        private static void ShowBurst(string id, Vector3 at)
        {
            WeaponArsenal arms = PlayerHealth.I.GetComponent<WeaponArsenal>(); GrenadeData d = null; if (arms != null) { for (int i = 0; i < arms.GrenadeKinds; i++) if (arms.GrenadeAt(i).id == id) d = arms.GrenadeAt(i); for (int i = 0; d == null && i < arms.WeaponCount; i++) if (arms.DataAt(i).projectile != null && arms.DataAt(i).projectile.id == id) d = arms.DataAt(i).projectile; } if (d == null) return;
            WeaponSounds.Play(d.payload == Payload.Smoke || d.payload == Payload.Gas ? SoundCue.Hiss : d.payload == Payload.Fire ? SoundCue.Ignite : d.payload == Payload.Shock ? SoundCue.Zap : SoundCue.Explosion, at, d.payload == Payload.Smoke || d.payload == Payload.Gas ? 0.4f : 3f, d); if (WeaponFx.I != null) WeaponFx.I.Explosion(at, d.radius, d.payload);
        }
        internal void SendClock() { if (Party.Hosting && DayCycle.I != null) { Vector3? march = Marches.Now; All(new Pack(Msg.Clock).I(DayCycle.I.Day).F(DayCycle.I.Hour).I(Weather.I != null ? (int)Weather.I.Kind : -1).B(march.HasValue).B(Marches.Told).V(march ?? Vector3.zero)); } }
        private static void SetClock(int day, float hour, int weather)
        {
            if (DayCycle.I != null && (DayCycle.I.Day != day || Mathf.Abs(Mathf.DeltaAngle(DayCycle.I.Hour * 15f, hour * 15f)) > 0.3f)) DayCycle.I.Restore(day, hour); if (Weather.I != null && weather >= 0 && (int)Weather.I.Kind != weather) Weather.I.Set((WeatherKind)weather);
        }

        // ---------- 몸과 저장 ----------
        private CryoPod[] pods;
        private void Pod(int number, bool on) { if (pods == null || pods.Length == 0 || pods[0] == null) pods = FindObjectsByType<CryoPod>(FindObjectsInactive.Include, FindObjectsSortMode.None); string who = ((char)('a' + number - 1)).ToString(); foreach (CryoPod p in pods) if (p != null && p.crew == who) p.Lend(on); }
        private void SendOwn() { WorldState w = FindFirstObjectByType<WorldState>(); if (w != null) Send(new Pack(Msg.Own).Blob(Pack.Zip(w.Own()))); }
        private void Keep(Guest g, string own) { int i = kept.keys.IndexOf(g.key); if (i < 0) { kept.keys.Add(g.key); kept.states.Add(own); kept.numbers.Add(g.number); } else { kept.states[i] = own; kept.numbers[i] = g.number; } }
        public string Capture() => JsonUtility.ToJson(kept);
        public void Restore(string state) => kept = JsonUtility.FromJson<Kept>(state) ?? new Kept();
    }
}
