using RPG.World;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>날씨가 교신을 흐린다. 맑음 0, 비바람은 조금, 모래폭풍과 전기 폭풍은 많이(임시 값).</summary>
    public class StorySky : MonoBehaviour
    {
        private void Update()
        {
            if (Weather.I == null) return; float to = Weather.I.Kind switch { WeatherKind.Wind => 0.15f, WeatherKind.JungleRain => 0.35f, WeatherKind.Sandstorm => 0.8f, WeatherKind.ElectricStorm => 1f, _ => 0f };
            Comms.Storm = Mathf.MoveTowards(Comms.Storm, to, Time.deltaTime * 0.05f);
        }
    }
}
