using RPG.Core;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>쏟아진 창을 저장하고 함께 하는 사람과 나눈다. WorldState가 곁에 붙인다.</summary>
    public class GlassMemory : MonoBehaviour, ISaved
    {
        private void Awake() => Glass.Forget();
        public string Capture() => Glass.Broken;
        public void Restore(string state) => Glass.Recall(state);
    }
}
