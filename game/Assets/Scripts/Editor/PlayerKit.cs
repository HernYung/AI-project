using RPG.Creatures;
using RPG.Growth;
using RPG.Items;
using RPG.Weapons;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>플레이어에게 붙는 것을 정하는 한 곳. 몸(CharacterController, 카메라, FirstPersonController, Interactor)을 만든 빌더가 부른다. 이미 있는 것은 다시 붙이지 않는다.</summary>
    public static class PlayerKit
    {
        /// <summary>None = 총도 손도 없다, All = 모든 총을 들고 시작한다(시험장), Owned = 주운 총만 든다.</summary>
        public enum Arms { None, All, Owned }

        /// <summary>mortal = 체력과 성장을 붙인다. 사격장은 제 폭발에 쓰러지지 않게 뺀다.</summary>
        public static void Add(GameObject player, Arms arms, bool mortal = true)
        {
            if (arms != Arms.None)
            {
                Need<ViewModel>(player).Configure(player.GetComponentInChildren<Camera>(), AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab)); Need<WeaponArsenal>(player).Configure(WeaponAssembler.AllWeapons(), WeaponAssembler.AllGrenades());
            }
            if (mortal) { Need<PlayerHealth>(player); Need<PlayerGrowth>(player); } // 능력과 감각은 PlayerGrowth가 데려온다
            var so = new SerializedObject(Need<Inventory>(player)); so.FindProperty("ownedOnly").boolValue = arms == Arms.Owned; so.ApplyModifiedPropertiesWithoutUndo(); Need<ItemScreens>(player); Need<RPG.FirstPerson.PlayerView>(player); // 몸, 투구, 손목 단말기, 조종석
        }

        private static T Need<T>(GameObject on) where T : Component => on.TryGetComponent(out T had) ? had : on.AddComponent<T>();
    }
}
