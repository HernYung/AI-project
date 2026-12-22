using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>생물이 노릴 수 있는 것: 플레이어와 다른 생물. 공격 코드는 이것만 본다.</summary>
    public interface ICreatureTarget : IDamageable
    {
        Vector3 Feet { get; }
        Vector3 Center { get; }
        Vector3 Eye { get; }
        Vector3 Velocity { get; }
        bool Dead { get; }
        float BodyRadius { get; }
        float BodyHeight { get; }
        GameObject Thing { get; }
        void Push(Vector3 velocity);
    }
}
