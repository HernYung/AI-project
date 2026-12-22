using System.Collections.Generic;
using RPG.Creatures;
using RPG.Items;
using RPG.Machines;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 먹기, 마시기, 산소통 끼우기, 조명탄, 신호기를 손에 들고 쓴다. 동작이 정한 때에 물건이 쓰이고(Inventory.Use), 끝나면 들고 있던 것을 다시 든다.
    /// 그 전에 맞거나 무기를 꺼내거나 창을 열면 그만두고 물건은 줄지 않는다. 손에 들 수 없는 때(차 안, 도구를 못 내려놓을 때)는 전처럼 바로 쓴다.
    /// </summary>
    [DefaultExecutionOrder(80)]
    public class ItemHands : MonoBehaviour
    {
        private const float Hit = 0.5f, DrawLimit = 2.5f;
        private sealed class Way { public HandClip clip; public float does, gone; } // does = 쓰이는 때, gone = 손을 떠나는 때(0이면 끝까지 든다)

        /// <summary>쓰는 중인 물건. 없으면 null.</summary>
        public ItemData Using => stack?.item;

        private readonly Dictionary<string, Way> ways = new Dictionary<string, Way>
        {
            ["ration"] = new Way { does = 2.2f, clip = new HandClip("Item.ration", 2.9f).W(0, 0, 0, 0, stop: true).W(.30f, -8, 3, -6, 6, -8, 6).W(1.05f, -8, 3, -6, 4, -6, 4).W(1.80f, -10, 7, -20, -34, 0, 0, true).W(2.10f, -10, 5, -16, -20, 0, 0).W(2.35f, -10, 7, -20, -32, 0, 0, true).W(2.9f, 0, 0, 0, stop: true)
                .LE(0, -26, -50, 18, 0, 0, 40).LE(.28f, -5, -13, 45, -10, -30, 60, "Grab", true).LE(.75f, -13, -11, 42, -10, -40, 50, "Grab").LE(1.2f, -28, -48, 20, 0, 0, 40).B(.45f, "Tear", -.08f, .05f, 0, 0, 0, 10).B(2.15f, "Bite", 0, .10f, 0, -10) },
            ["water"] = new Way { does = 2.0f, clip = new HandClip("Item.water", 2.9f).W(0, 0, 0, 0, stop: true).W(.35f, -7, 2, -6, 6, -8, 0).W(.70f, -7, 2, -6, 4, -8, 0).W(1.10f, -11, 5, -20, -50, 0, 0, true).W(1.90f, -11, 6, -20, -66, 0, 0, true).W(2.35f, -7, 1, -8, 0, -6, 0).W(2.9f, 0, 0, 0, stop: true)
                .LE(0, -26, -50, 18, 0, 0, 40).LE(.24f, -4, -4, 45, 10, -30, 70, "Point", true).LE(.45f, -10, -2, 42, 0, -36, 60, "Point").LE(.8f, -28, -48, 20, 0, 0, 40).B(1.3f, "Gulp", 0, .06f, 0, -6).B(1.65f, "Gulp", 0, .06f, 0, -6) },
            ["oxygen"] = new Way { does = 2.05f, clip = new HandClip("Item.oxygen", 3.0f).W(0, 0, 0, 0, stop: true).W(.30f, -9, 3, -8, 10, -14, 4, true).W(.78f, -9, 3, -8, 10, -14, 6).W(1.35f, -9, -2, -10, 16, -14, 4).W(2.02f, -9, 3, -8, 8, -14, 4, true).W(2.55f, -9, 3, -8, 8, -14, 4).W(3f, 0, 0, 0, stop: true)
                .LE(0, -26, -50, 18, 0, 0, 40).LE(.14f, -7, -2, 36, -12, -60, 50, "Hook", true).LE(.40f, -7, -3.5f, 35.5f, -12, -60, 50, "Hook", true).LE(.78f, -7, -3.5f, 35.5f, -12, -60, 50, "Hook").LE(1.35f, -7, -8.5f, 33.5f, -12, -60, 50, "Hook").LE(2.02f, -7, -3.5f, 35.5f, -12, -60, 50, "Hook", true).LE(2.62f, -7, -2, 36, -12, -60, 50, "Hook", true).LE(3f, -28, -50, 20, 0, 0, 40).B(.38f, "Lever", 0, -.08f, 0, 10).B(2.02f, "Seat", 0, -.30f, 0, 24).B(2.62f, "Lever", 0, .08f, 0, -10) },
            ["flares"] = new Way { does = 2.15f, gone = 2.15f, clip = new HandClip("Item.flares", 2.6f).W(0, 0, 0, 0, stop: true).W(.30f, -8, 2, -5, 8, -8, 0).W(.92f, -8, 2, -5, 6, -8, 2).W(1.25f, 2, 9, 4, -8, 0, -6).W(1.55f, 2, 8, 4, -6, 0, -6).W(1.92f, 10, 10, -16, -52, 6, -8, true).W(2.15f, -4, 7, 20, 34, 0, 4).W(2.6f, -4, -40, 0, 50, 0, 0, true)
                .LE(0, -26, -50, 18, 0, 0, 40).LE(.26f, -4, -5, 45, 0, -34, 70, "Grab", true).LE(.62f, -8, 0, 42, 0, -34, 60, "Grab").LE(.90f, -5, -4, 44, 0, -34, 70, "Grab", true).LE(1.2f, -28, -48, 20, 0, 0, 40).B(.92f, "Strike", .10f, .06f, 0, -8, 10, 0).B(2.15f, "Toss", 0, 0, .3f, 26) },
            ["beacon"] = new Way { does = 2.2f, gone = 2.2f, clip = new HandClip("Item.beacon", 2.7f).W(0, 0, 0, 0, stop: true).W(.30f, -7, 3, -4, 6, -8, 0).W(1.55f, -7, 3, -4, 6, -8, 0, true).W(2.20f, -8, -34, 8, 26, 0, 0, true).W(2.7f, 0, -50, 0, 20, 0, 0, true).B(1.2f, "On", 0, .03f, 0, -4).B(2.2f, "Down", 0, -.2f, 0, 14) },
        };

        private PlayerView view;
        private Inventory bag;
        private readonly Dictionary<string, GameObject> made = new Dictionary<string, GameObject>();
        private Stack stack, tool;
        private Way way;
        private GameObject held, shape;
        private PartMotion motion;
        private int before;
        private float clock, health;
        private bool acting, done;

        public void Setup(PlayerView v, Inventory b) { view = v; bag = b; Inventory.Perform = Begin; }
        private void OnDisable() { if (stack != null) End(false); if (Inventory.Perform == Begin) Inventory.Perform = null; }
        private void OnEnable() { if (view != null) Inventory.Perform = Begin; }

        /// <summary>손에 들고 쓰기 시작한다. false면 부른 쪽이 바로 쓴다.</summary>
        private bool Begin(Stack s)
        {
            if (stack != null) return true; ItemData item = s.item; GameObject prefab = view.Bank.PropOf(item.id); PlayerHealth hp = PlayerHealth.I; WeaponArsenal a = view.Arsenal; if (prefab == null || !ways.TryGetValue(item.id, out Way w) || !view.OnFoot || !a.isActiveAndEnabled) return false;
            if (item.use == ItemUse.Eat || item.use == ItemUse.Drink ? hp == null || hp.Dead || hp.Health >= hp.maxHealth : !view.CanUse(item)) return false; // 쓸모없으면 Inventory가 까닭을 말한다
            if (TryGetComponent(out ItemScreens screens)) screens.Close(); if (UiFocus.Busy) return false; tool = bag.InHand; before = a.Index; if (tool != null) bag.Stow(); if (HeldTool.InHand != null) { if (tool != null) bag.Use(tool); return false; }
            if (!made.TryGetValue(item.id, out held) || held == null) { held = Instantiate(prefab, a.View.Mount, false); held.name = item.id; made[item.id] = held; foreach (Renderer r in held.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; }
            motion = held.GetComponent<PartMotion>(); shape = held.transform.GetChild(0).gameObject; shape.SetActive(true); held.SetActive(false); motion.Sample("Use", 0f); stack = s; way = w; clock = 0f; acting = done = false; health = hp != null ? hp.Health : 0f; a.EquipItem(held); return true;
        }

        private void LateUpdate()
        {
            if (stack == null) return; WeaponArsenal a = view.Arsenal; PlayerHealth hp = PlayerHealth.I; float now = hp != null ? hp.Health : 0f; bool hurt = now < health - Hit; health = now; clock += Time.deltaTime;
            if (hurt || !view.OnFoot || UiFocus.Busy || held == null) { End(false); return; }
            if (!acting)
            {
                if (a.Switching || a.Index >= 0 || !held.activeInHierarchy) { if (clock > DrawLimit) End(false); return; }
                acting = true; clock = 0f; motion.Play("Use", PartMotion.Action, 1f, true, 0f, true); a.View.Act(way.clip); return;
            }
            if (a.Index >= 0 || a.Switching || clock < way.clip.length - 0.1f && a.View.Acting != way.clip.name) { End(false); return; } // 무기를 골랐거나 다른 동작이 끼어들었다
            if (!done && clock >= way.does) { done = true; if (way.gone > 0f) shape.SetActive(false); if (bag.Store.stacks.Contains(stack)) bag.Use(stack); }
            if (clock >= way.clip.length) End(true);
        }

        /// <summary>끝났거나 그만둔다. 다른 무기를 고른 것이 아니면 들고 있던 것으로 돌아간다.</summary>
        private void End(bool whole)
        {
            Stack back = tool; stack = null; tool = null; WeaponArsenal a = view.Arsenal; if (motion != null) motion.Stop(PartMotion.Action, 0f); if (a == null || a.View.Mount == null) return; if (acting && a.View.Acting == way.clip.name) a.View.StopAct();
            if (a.Index >= 0 && acting || a.Index < 0 && acting && a.Switching) return; // 고른 무기로 바뀌는 중
            if (back != null && bag.Store.stacks.Contains(back)) bag.Use(back); else if (before >= 0) a.Equip(before); else a.EquipBare();
        }
    }
}
