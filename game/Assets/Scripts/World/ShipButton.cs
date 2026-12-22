using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>개척함 조작 지점(바라보고 E): 하강 램프, 비상 정착 프로토콜, 외부 장비 점검, 승강기와 호출 조작대, 옆 에어록 바깥문.</summary>
    public class ShipButton : MonoBehaviour, IInteractable
    {
        public enum Kind { Door, Deploy, Test, Lift, CallLow, CallHigh, SideHatch }
        public ShipController ship;
        public ShipLift lift;
        public ShipSideHatch hatch;
        public Kind kind;

        public string Prompt => kind switch
        {
            Kind.Door => ship.DoorMoving ? "하강 램프: 움직이는 중" : ship.WantOpen ? "하강 램프: 올리기" : "하강 램프: 내리기",
            Kind.Deploy => ship.hab != null && ship.hab.Waiting ? "전개형 거주 모듈: 착륙 자리를 비워야 내려앉는다" : ship.DeployStarted ? "전개형 거주 모듈: 분리됨" : "비상 정착 프로토콜: 개시",
            Kind.Test => ship.rig.Testing ? "외부 장비: 점검 중" : "외부 장비 점검: 시작",
            Kind.Lift => lift.Moving ? "승강기: 움직이는 중" : lift.AtTop ? "승강기: 내려가기" : "승강기: 함교로 올라가기",
            Kind.SideHatch => hatch.PadPrompt,
            _ => lift.Moving ? "승강기: 움직이는 중" : Here ? "승강기: 도착해 있음" : "승강기: 부르기",
        };

        private bool Here => lift.AtTop == (kind == Kind.CallHigh);

        public bool CanInteract => kind switch
        {
            Kind.Door => !ship.DoorMoving,
            Kind.Deploy => !ship.DeployStarted,
            Kind.Test => !ship.rig.Testing,
            Kind.Lift => !lift.Moving,
            Kind.SideHatch => !hatch.Moving,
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
                case Kind.CallHigh: lift.Call(false); break;
            }
        }
    }
}
