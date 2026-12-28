using System;
using RPG.Core;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 그 자리에서 헬멧 없이 숨 쉴 수 있는가(SYS-0008). 처음에는 우주선과 거주 모듈 안뿐이고, 공기 만드는 기계 둘레와 몸의 적응이 더해진다.
    /// 실내 판정은 안개를 막는 Indoor 상자를 그대로 쓴다. 공기는 줄지 않는다.
    /// </summary>
    public static class Air
    {
        public enum Kind { None, Ship, Module, Maker, Body }
        /// <summary>검사 장면에서 판정을 정해 놓는다. null이면 제대로 판정한다.</summary>
        public static Kind? Force { get; set; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => Force = null;

        /// <summary>공기가 어디서 오는가. 몸의 적응은 보지 않는다.</summary>
        public static Kind At(Vector3 p)
        {
            if (Force.HasValue) return Force.Value; Indoor room = Indoor.Room(p);
            if (room != null) { if (room.GetComponentInParent<HabModule>() != null) return Kind.Module; if (room.GetComponentInParent<ShipController>() != null) return ShipAirlock.Thin(p) ? Kind.None : Kind.Ship; } // 모듈은 배에 매달려 있을 때도 모듈이다
            return AirMaker.Covers(p) ? Kind.Maker : Kind.None;
        }
        /// <summary>주인공이 여기서 숨 쉴 수 있는가.</summary>
        public static bool Breathable(Vector3 p) => StatSheet.Player[Stat.BreatheAny] > 0f || At(p) != Kind.None;
    }
}
