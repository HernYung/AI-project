using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>개척함 조작 지점(바라보고 E): 하강 램프, 이륙 준비(다리), 비상 정착 프로토콜, 외부 장비 점검, 승강기와 호출 조작대, 옆 에어록 바깥문.</summary>
    public class ShipButton : MonoBehaviour, IInteractable
    {
        public enum Kind { Door, Deploy, Test, Lift, CallLow, CallHigh, SideHatch, Gear }
        public ShipController ship;
        public ShipLift lift;
        public ShipSideHatch hatch;
        public Kind kind;

        public string Prompt => kind switch
        {
            Kind.Door => ship.cargo != null ? ship.cargo.Prompt : ship.GearMoving ? "격납고 옆문: 배가 멈춘 뒤에 쓴다" : ship.DoorMoving ? "격납고 옆문: 움직이는 중" : ship.WantOpen ? "격납고 옆문: 닫기" : "격납고 옆문: 열기",
            Kind.Deploy => ship.hab != null && ship.hab.Waiting ? "전개형 거주 모듈: 착륙 자리를 비워야 내려앉는다" : ship.DeployStarted ? "전개형 거주 모듈: 분리됨" : "비상 정착 프로토콜: 개시",
            Kind.Test => ship.rig.Testing ? "외부 장비: 점검 중" : "외부 장비 점검: 시작",
            Kind.Lift => lift.Moving ? "승강기: 움직이는 중" : lift.AtTop ? "승강기: 내려가기" : "승강기: 함교로 올라가기",
            Kind.SideHatch => hatch.PadPrompt,
            Kind.Gear => ship.GearMoving ? (ship.WantStand ? "착륙 다리: 배를 밀어 올리는 중" : "착륙 다리: 내려앉는 중") : !ship.Grounded && ship.Gear < 1f ? "착륙 다리: 쓰지 않음" : ship.Gear < 1f ? (ship.CanRaise ? "이륙 준비: 다리로 일어서기" : "이륙 준비: 고장 난 추진기를 먼저 고쳐야 한다") : ship.WantOpen ? "착륙 다리: 하강 램프를 먼저 올린다" : "착륙 다리: 내려앉기",
            _ => lift.Moving ? "승강기: 움직이는 중" : Here ? "승강기: 도착해 있음" : "승강기: 부르기",
        };

        private bool Here => lift.AtTop == (kind == Kind.CallHigh);

        public bool CanInteract => kind switch
        {
            Kind.Door => ship.cargo != null ? ship.cargo.CanInteract : !ship.GearMoving && !ship.DoorMoving,
            Kind.Deploy => !ship.DeployStarted,
            Kind.Test => !ship.rig.Testing,
            Kind.Lift => !lift.Moving,
            Kind.SideHatch => hatch.CanInteract && !ship.GearMoving,
            Kind.Gear => ship.hasSite && !ship.GearMoving && !ship.WantOpen && !ship.DoorMoving && (ship.Gear >= 1f || ship.CanRaise),
            _ => !lift.Moving && !Here,
        };

        public void Interact(Interactor interactor)
        {
            switch (kind)
            {
                case Kind.Door: ship.ToggleDoor(); break;
                case Kind.Deploy: ship.StartDeploy(); break;
                case Kind.Test: ship.rig.StartTest(); break;
                case Kind.Lift: lift.Toggle(); break;
                case Kind.CallLow: lift.Call(true); break;
                case Kind.SideHatch: hatch.Pad(); break;
                case Kind.Gear: ship.ToggleGear(); break;
                case Kind.CallHigh: lift.Call(false); break;
            }
        }
    }
}
