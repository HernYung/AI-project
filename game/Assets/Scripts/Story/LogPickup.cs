using RPG.Core;
using RPG.Interaction;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>줍는 기록. 주우면 사라지고 기록 모음(Journal)에 들어간다. 음성 기록이면 재생된다.</summary>
    public class LogPickup : MonoBehaviour, IInteractable, ISaved
    {
        [Tooltip("Resources/Story의 기록 이름")] public string logId;
        private string prompt;
        public string Prompt => prompt ??= $"{(string.IsNullOrEmpty(StoryData.Log(logId)?.talk) ? "기록" : "음성 기록")} 줍기: {StoryData.Log(logId)?.title}";
        public bool CanInteract => true;
        public void Interact(Interactor interactor) { Journal.Add(logId); gameObject.SetActive(false); }

        public string Capture() => gameObject.activeSelf ? "0" : "1";
        public void Restore(string state) => gameObject.SetActive(state != "1");
    }
}
