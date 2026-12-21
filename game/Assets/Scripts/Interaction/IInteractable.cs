namespace RPG.Interaction
{
    /// <summary>
    /// 플레이어가 바라보고 상호작용 키로 작동시킬 수 있는 대상.
    /// 콜라이더가 있는 오브젝트나 그 부모에 붙인다.
    /// </summary>
    public interface IInteractable
    {
        /// <summary>화면에 보일 안내 문구. 예: "해치 레버: 열기"</summary>
        string Prompt { get; }

        /// <summary>지금 작동시킬 수 있는가. 움직이는 중이면 false를 돌려준다.</summary>
        bool CanInteract { get; }

        void Interact(Interactor interactor);
    }
}
