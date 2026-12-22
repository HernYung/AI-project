using System.Collections;
using UnityEngine;

namespace RPG.Core
{
    /// <summary>저장 체계의 시계: 자동 저장, 플레이 시간, 불러온 상태 입히기. Save가 스스로 만든다.</summary>
    public class SaveRunner : MonoBehaviour
    {
        internal static SaveRunner I { get; private set; }
        private void Awake() => I = this;
        private void Update() { Save.PlaySeconds += Time.deltaTime; Save.Tick(); }
        private void OnApplicationQuit() => Save.Finish();
        internal void RestoreSoon() => StartCoroutine(Later());
        private static IEnumerator Later() { yield return null; Save.RestoreAll(); } // 모든 Start가 돈 다음
    }
}
