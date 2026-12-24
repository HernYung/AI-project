using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

namespace RPG.Core
{
    /// <summary>
    /// 조작 키 한 표. 설정 화면이 이 표를 보여 주고, 스크립트는 GameInput.Make("Jump")처럼 이름으로 만들어 쓴다. 사용자가 바꾼 키는 이미 만든 동작에도 바로 걸린다.
    /// 새 조작이 필요하면 All에 한 줄을 더한다. 만든 쪽이 평소처럼 Enable, Disable, Dispose 한다.
    /// </summary>
    public static class GameInput
    {
        [Flags] public enum Where { Foot = 1, Vehicle = 2, Both = 3 }

        public class Entry
        {
            public readonly string id, label, key, pad; public readonly Where where;
            internal string myKey, myPad;
            internal readonly List<WeakReference<InputAction>> live = new List<WeakReference<InputAction>>();
            public Entry(string id, string label, Where where, string key, string pad) { this.id = id; this.label = label; this.where = where; this.key = key; this.pad = pad; }
            /// <summary>지금 걸린 키. 없으면 null.</summary>
            public string Path(bool gamepad) => gamepad ? myPad ?? pad : myKey ?? key;
        }

        private const string K = "<Keyboard>/", P = "<Gamepad>/", M = "<Mouse>/";
        public static readonly Entry[] All =
        {
            new Entry("Forward", "앞으로", Where.Both, K + "w", null), new Entry("Back", "뒤로", Where.Both, K + "s", null), new Entry("Left", "왼쪽", Where.Both, K + "a", null), new Entry("Right", "오른쪽", Where.Both, K + "d", null),
            new Entry("Interact", "상호작용 · 타고 내리기", Where.Both, K + "e", P + "buttonWest"), new Entry("Bag", "소지품", Where.Both, K + "tab", P + "select"),
            new Entry("Jump", "점프", Where.Foot, K + "space", P + "buttonSouth"), new Entry("Sprint", "달리기", Where.Foot, K + "leftShift", P + "leftStickPress"), new Entry("Crouch", "앉기 · 일어서기", Where.Foot, K + "c", P + "dpad/left"),
            new Entry("Fire", "발사 · 도구 쓰기", Where.Foot, M + "leftButton", P + "rightTrigger"), new Entry("Aim", "조준 · 막기", Where.Foot, M + "rightButton", P + "leftTrigger"), new Entry("Reload", "장전", Where.Foot, K + "r", P + "dpad/down"), new Entry("Next", "다음 무기", Where.Foot, null, P + "buttonNorth"),
            new Entry("Grenade", "수류탄 던지기", Where.Foot, K + "g", P + "rightShoulder"), new Entry("GrenadeKind", "수류탄 종류", Where.Foot, K + "t", P + "dpad/up"), new Entry("Bash", "근접 공격", Where.Foot, K + "v", P + "rightStickPress"), new Entry("Inspect", "살펴보기", Where.Foot, K + "b", null), new Entry("Bare", "맨손", Where.Foot, K + "h", null), new Entry("ToolDrop", "도구 내려놓기", Where.Foot, K + "q", P + "buttonEast"),
            new Entry("Slot1", "무기 칸 1", Where.Foot, K + "1", null), new Entry("Slot2", "무기 칸 2", Where.Foot, K + "2", null), new Entry("Slot3", "무기 칸 3", Where.Foot, K + "3", null), new Entry("Slot4", "무기 칸 4", Where.Foot, K + "4", null), new Entry("Slot5", "무기 칸 5", Where.Foot, K + "5", null), new Entry("Slot6", "무기 칸 6", Where.Foot, K + "6", null),
            new Entry("Quick0", "빠른 칸 1", Where.Foot, K + "7", null), new Entry("Quick1", "빠른 칸 2", Where.Foot, K + "8", null), new Entry("Quick2", "빠른 칸 3", Where.Foot, K + "9", null), new Entry("Quick3", "빠른 칸 4", Where.Foot, K + "0", null),
            new Entry("Helmet", "헬멧 쓰기 · 벗기", Where.Foot, K + "n", null), new Entry("Map", "지도", Where.Both, K + "m", null),
            new Entry("Ability", "능력 쓰기", Where.Foot, K + "x", P + "leftShoulder"), new Entry("NextAbility", "다음 능력", Where.Foot, K + "z", P + "dpad/right"),
            new Entry("Crab", "옆걸음", Where.Vehicle, K + "leftShift", P + "leftShoulder"), new Entry("Brake", "멈추기 · 떠오르기", Where.Vehicle, K + "space", P + "buttonSouth"), new Entry("Sink", "내려가기(비행)", Where.Vehicle, K + "leftCtrl", P + "rightShoulder"), new Entry("Lamp", "전조등", Where.Vehicle, K + "l", P + "dpad/up"), new Entry("Ramp", "우주선 램프 원격", Where.Vehicle, K + "f", P + "buttonNorth"), new Entry("Arms", "작업 팔 · 차량 작업", Where.Vehicle, K + "r", P + "buttonEast"),
        };

        /// <summary>키가 바뀌었거나 키보드와 게임패드를 번갈아 잡았을 때. 키 표시를 새로 쓴다.</summary>
        public static event Action Changed;
        /// <summary>마지막으로 만진 것이 게임패드인가.</summary>
        public static bool Pad { get; private set; }

        private static readonly Dictionary<string, Entry> byId = new Dictionary<string, Entry>();
        private static InputActionRebindingExtensions.RebindingOperation asking;
        public static bool Asking => asking != null;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { byId.Clear(); foreach (Entry e in All) { byId[e.id] = e; e.live.Clear(); e.myKey = e.myPad = null; } Changed = null; Pad = false; asking?.Dispose(); asking = null; InputSystem.onEvent -= Watch; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Begin() { InputSystem.onEvent += Watch; ReadSaved(); }

        /// <summary>설정에 저장된 키를 다시 읽는다.</summary>
        public static void ReadSaved()
        {
            foreach (Entry e in All) e.myKey = e.myPad = null;
            foreach (var k in GameSettings.Now.keys) { if (k == null || string.IsNullOrEmpty(k.id) || k.id.Length < 3 || !byId.TryGetValue(k.id.Substring(0, k.id.Length - 2), out Entry e)) continue; if (k.id.EndsWith("/p")) e.myPad = k.path; else e.myKey = k.path; }
            foreach (Entry e in All) Push(e); Changed?.Invoke();
        }

        public static Entry Find(string id) => byId.TryGetValue(id, out Entry e) ? e : throw new ArgumentException($"조작 표에 없는 이름: {id}");

        /// <summary>표에 있는 조작 하나. 묶음 0은 키보드·마우스, 1은 게임패드.</summary>
        public static InputAction Make(string id)
        {
            Entry e = Find(id); var a = new InputAction(id, InputActionType.Button); a.AddBinding(e.key ?? ""); a.AddBinding(e.pad ?? ""); Track(e, a); return a;
        }

        /// <summary>네 방향 이동(Forward, Back, Left, Right와 왼쪽 스틱).</summary>
        public static InputAction MakeMove()
        {
            var a = new InputAction("Move", InputActionType.Value); a.AddCompositeBinding("2DVector").With("Up", K + "w").With("Down", K + "s").With("Left", K + "a").With("Right", K + "d"); a.AddBinding(P + "leftStick");
            foreach (string id in Moves) Track(byId[id], a); return a;
        }
        private static readonly string[] Moves = { "Forward", "Back", "Left", "Right" };

        private static void Track(Entry e, InputAction a) { e.live.RemoveAll(w => !w.TryGetTarget(out _)); e.live.Add(new WeakReference<InputAction>(a)); Put(e, a); }
        private static void Push(Entry e) { foreach (var w in e.live) if (w.TryGetTarget(out InputAction a)) Put(e, a); }
        private static void Put(Entry e, InputAction a)
        {
            int move = Array.IndexOf(Moves, e.id); if (move >= 0) { a.ApplyBindingOverride(move + 1, new InputBinding { overridePath = e.myKey }); return; } // 0은 묶음 자체
            a.ApplyBindingOverride(0, new InputBinding { overridePath = e.myKey }); a.ApplyBindingOverride(1, new InputBinding { overridePath = e.myPad });
        }

        // ---------- 바꾸기 ----------
        /// <summary>다음에 누르는 키를 이 조작에 건다. done(바뀌었는가, 키를 맞바꾼 조작 또는 null). Esc나 5초 지나면 그만둔다.</summary>
        public static void Ask(Entry e, bool gamepad, Action<bool, Entry> done)
        {
            Stop(); string got = null;
            asking = new InputActionRebindingExtensions.RebindingOperation().WithExpectedControlType("Button").WithCancelingThrough("<Keyboard>/escape").WithTimeout(5f).OnMatchWaitForAnother(0.05f).WithMatchingEventsBeingSuppressed()
                .WithControlsExcluding("<Keyboard>/anyKey").WithControlsExcluding("<Gamepad>/start").WithControlsExcluding("<Gamepad>/select").WithControlsExcluding("<Pointer>/press").WithControlsExcluding("<Mouse>/scroll")
                .OnApplyBinding((op, path) => got = path)
                .OnComplete(op => { Stop(); done(true, Set(e, gamepad, got)); }).OnCancel(op => { Stop(); done(false, null); });
            if (gamepad) asking.WithControlsHavingToMatchPath("<Gamepad>"); else asking.WithControlsHavingToMatchPath("<Keyboard>").WithControlsHavingToMatchPath("<Mouse>");
            asking.Start();
        }
        private static void Stop() { var op = asking; asking = null; op?.Dispose(); }

        /// <summary>키를 건다. 같은 때 쓰는 다른 조작이 그 키를 쓰고 있으면 서로 맞바꾸고 그 조작을 돌려준다.</summary>
        public static Entry Set(Entry e, bool gamepad, string path)
        {
            string old = e.Path(gamepad); Entry other = null; if (old == path) return null;
            foreach (Entry o in All) if (o != e && (o.where & e.where) != 0 && o.Path(gamepad) == path) { Store(o, gamepad, old ?? ""); other ??= o; }
            Store(e, gamepad, path); Keep(); return other;
        }
        private static void Store(Entry e, bool gamepad, string path) { if (gamepad) e.myPad = path == e.pad ? null : path; else e.myKey = path == e.key ? null : path; Push(e); }

        public static void ResetAll() { foreach (Entry e in All) { e.myKey = e.myPad = null; Push(e); } Keep(); }

        private static void Keep()
        {
            var list = GameSettings.Now.keys; list.Clear(); foreach (Entry e in All) { if (e.myKey != null) list.Add(new GameSettings.Key { id = e.id + "/k", path = e.myKey }); if (e.myPad != null) list.Add(new GameSettings.Key { id = e.id + "/p", path = e.myPad }); }
            GameSettings.Save(); Changed?.Invoke();
        }

        // ---------- 키 이름 ----------
        /// <summary>안내에 쓸 키 이름. 지금 잡고 있는 장치의 것. 예: "E", "X".</summary>
        public static string Label(string id) => Label(Find(id), Pad);
        public static string Label(Entry e, bool gamepad)
        {
            string path = e.Path(gamepad); if (string.IsNullOrEmpty(path)) return "없음"; int cut = path.IndexOf('/'); string name = path.Substring(cut + 1);
            if (Names.TryGetValue(name, out string n)) return n; if (name.Length == 1) return name.ToUpperInvariant();
            return InputControlPath.ToHumanReadableString(path, InputControlPath.HumanReadableStringOptions.OmitDevice);
        }
        private static readonly Dictionary<string, string> Names = new Dictionary<string, string>
        {
            { "leftButton", "왼쪽 클릭" }, { "rightButton", "오른쪽 클릭" }, { "middleButton", "휠 클릭" }, { "forwardButton", "마우스 앞" }, { "backButton", "마우스 뒤" },
            { "space", "스페이스" }, { "leftShift", "왼쪽 Shift" }, { "rightShift", "오른쪽 Shift" }, { "leftCtrl", "왼쪽 Ctrl" }, { "rightCtrl", "오른쪽 Ctrl" }, { "leftAlt", "왼쪽 Alt" }, { "rightAlt", "오른쪽 Alt" }, { "tab", "Tab" }, { "enter", "Enter" }, { "backspace", "Backspace" }, { "capsLock", "Caps Lock" },
            { "upArrow", "↑" }, { "downArrow", "↓" }, { "leftArrow", "←" }, { "rightArrow", "→" },
            { "buttonSouth", "A" }, { "buttonEast", "B" }, { "buttonWest", "X" }, { "buttonNorth", "Y" }, { "leftShoulder", "LB" }, { "rightShoulder", "RB" }, { "leftTrigger", "LT" }, { "rightTrigger", "RT" }, { "leftStickPress", "왼쪽 스틱 누르기" }, { "rightStickPress", "오른쪽 스틱 누르기" },
            { "dpad/up", "십자 위" }, { "dpad/down", "십자 아래" }, { "dpad/left", "십자 왼쪽" }, { "dpad/right", "십자 오른쪽" },
        };

        // ---------- 어느 장치를 쓰는가 ----------
        private static void Watch(InputEventPtr e, InputDevice device)
        {
            bool pad = device is Gamepad; if (pad == Pad || !pad && !(device is Keyboard || device is Mouse) || !e.IsA<StateEvent>() && !e.IsA<DeltaStateEvent>()) return;
            if (device is Mouse mouse) { if (mouse.delta.ReadUnprocessedValueFromEvent(e, out Vector2 moved) && moved.sqrMagnitude < 9f && !e.HasButtonPress()) return; } // 책상이 흔들린 것은 뺀다
            else if (!e.HasButtonPress() && !(pad && Pushed((Gamepad)device, e))) return;
            Pad = pad; Changed?.Invoke();
        }
        private static bool Pushed(Gamepad g, InputEventPtr e) => g.leftStick.ReadUnprocessedValueFromEvent(e, out Vector2 l) && l.sqrMagnitude > 0.16f || g.rightStick.ReadUnprocessedValueFromEvent(e, out Vector2 r) && r.sqrMagnitude > 0.16f;
    }
}
