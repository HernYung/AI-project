using System;
using System.Collections.Generic;
using RPG.Creatures;
using RPG.Weapons;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>도감: 생물과 군체 구조물의 기본 수치 표. 데이터 에셋을 처음 만들 때만 쓰인다. 크기는 모델 json이 없을 때 쓰는 값이다.</summary>
    public static class CreatureCatalog
    {
        /// <summary>대역 모델의 몸 꼴: 네발, 여섯발, 두발, 긴 벌레, 날개, 떠 있는 주머니, 줄기, 덩어리.</summary>
        public enum Plan { Quad, Hexa, Biped, Worm, Wing, Float, Stem, Lump }

        public class Entry
        {
            public string id, name; public Plan plan; public float height, length, radius; public bool centered;
            public Action<CreatureData> set;
            /// <summary>남는 구역: 뱉기·폭발에 붙는다. acid 또는 spore.</summary>
            public string zone;
            /// <summary>자세 검사: 몸이 원점(땅) 아래로 이만큼(m)까지는 괜찮다. 늘리는 종은 까닭을 Deep에 적는다.</summary>
            public float Sunk => Deep.TryGetValue(id, out float m) ? m : .15f;
            /// <summary>구조물이면 하는 일과 내보내는 종.</summary>
            public bool structure; public HiveStructure.Work work; public string[] brood = Array.Empty<string>(); public int most; public float every, reach;
        }

        /// <summary>땅속에 더 깊이 묻히는 것이 맞는 종.</summary>
        private static readonly Dictionary<string, float> Deep = new Dictionary<string, float>
        {
            ["wild_lurker"] = .45f, // 밑동을 묻고 사는 붙박이: 늘 0.18m, 쓰러지면 0.38m
        };

        public static readonly Entry[] All =
        {
            // ---------- 야생: 황무지 ----------
            Of("wild_stalker", "먼지추적자", Plan.Quad, .95f, 2f, .35f, d => { Wild(d, 110, 1.6f, 9f, Temper.Pack); Move(d, 20, 280); Sense(d, 55, 150, 90, 6); d.pack = new Vector2Int(3, 5); d.ring = 6f; d.attackers = 2; d.fleeBelow = .25f; d.callRadius = 45f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 14, 1.3f, 1.3f), A(AttackKind.Leap, 2, 20, 9f, 6f, a => { a.minRange = 3f; a.speed = 11f; a.push = 4f; a.weight = 1.6f; }) }; }),
            Of("wild_hulkback", "돌등수", Plan.Hexa, 3.2f, 6f, 1.5f, d => { Wild(d, 1800, 1f, 6.5f, Temper.Docile); Move(d, 5, 55, 30); Sense(d, 35, 220, 70, 4); Hide(d, .6f, 1.2f, .8f, .6f, .3f); d.headMultiplier = 1.6f; d.frontArmor = .35f; d.territory = 8f; d.warnSeconds = 4f; d.pack = new Vector2Int(1, 3); d.leash = 60f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 34, 2.2f, 3.5f, a => { a.type = DamageType.Blast; a.radius = 4f; a.push = 8f; }), A(AttackKind.Charge, 2, 48, 26f, 8f, a => { a.type = DamageType.Blast; a.minRange = 6f; a.speed = 9.5f; a.push = 12f; }) }; }),
            Of("wild_burrower", "모래잠복충", Plan.Worm, 3f, 1.6f, .5f, d => { Wild(d, 420, 2f, 7f, Temper.Ambush); Move(d, 14, 160, 38); Sense(d, 30, 360, 80, 8); Hide(d, .9f, 1.3f, 1.1f, .8f, .9f); d.stealth = Stealth.Burrow; d.territory = 22f; d.tilt = .3f; d.leash = 70f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 26, 2.4f, 1.8f), A(AttackKind.Melee, 1, 32, 2f, 1f, a => { a.clip = CreatureClip.Emerge; a.hitAt = .35f; a.type = DamageType.Blast; a.radius = 2.6f; a.push = 7f; }), A(AttackKind.Spit, 2, 14, 18f, 5f, a => { a.minRange = 4f; a.speed = 15f; a.type = DamageType.Poison; a.radius = 1.6f; }) }; }),
            Of("wild_skyray", "바람가오리", Plan.Wing, .7f, 3.2f, 1.2f, d => { Wild(d, 130, 6f, 13f, Temper.Hunter); Move(d, 14, 110); Sense(d, 90, 200, 60, 0); d.flies = true; d.altitude = 13f; d.tilt = 1f; d.ring = 17f; d.memory = 10f; d.leash = 160f; d.pack = new Vector2Int(1, 3);
                d.attacks = new[] { A(AttackKind.Charge, 1, 18, 45f, 6f, a => { a.hitAt = .25f; a.speed = 17f; a.push = 5f; }) }; }, true),
            Of("wild_scuttler", "청소벌레", Plan.Hexa, .3f, .45f, .16f, d => { Wild(d, 22, 1.2f, 5f, Temper.Pack); Move(d, 30, 420, 55); Sense(d, 16, 240, 40, 4); Hide(d, 1f, 1.5f, 1.6f, 1f, 1.2f); d.headMultiplier = 1f; d.pack = new Vector2Int(5, 9); d.ring = 2f; d.attackers = 5; d.fleeBelow = .4f; d.callRadius = 14f; d.leash = 35f; d.territory = 7f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 4, .5f, 1f) }; }),
            Of("wild_crystalback", "결정게", Plan.Hexa, 1.2f, 1.8f, .8f, d => { Wild(d, 480, .9f, 4.2f, Temper.Territorial); Move(d, 10, 130, 48); Sense(d, 30, 260, 60, 5); Hide(d, .55f, 1.1f, .7f, .4f, .7f); d.frontArmor = .5f; d.territory = 11f; d.leash = 45f; d.blood = new Color32(90, 130, 150, 170);
                d.attacks = new[] { A(AttackKind.Melee, 1, 24, 1.7f, 1.8f, a => a.push = 5f), A(AttackKind.Melee, 2, 18, 2f, 4f, a => { a.type = DamageType.Blast; a.radius = 2.8f; a.push = 6f; a.weight = .7f; }) }; }),
            Of("wild_longarm", "비탈등", Plan.Quad, 2.9f, 4.4f, 1f, d => { Wild(d, 760, 1.1f, 7f, Temper.Docile); Move(d, 7, 85, 36); Sense(d, 55, 300, 85, 5); Hide(d, .85f, 1f, 1f, 1f, 1f); d.pack = new Vector2Int(2, 4); d.territory = 7f; d.warnSeconds = 3f; d.leash = 90f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 26, 2f, 2.4f, a => a.push = 8f), A(AttackKind.Melee, 2, 34, 2.4f, 5f, a => { a.type = DamageType.Blast; a.radius = 3.2f; a.push = 9f; }) }; }),
            Of("wild_sheller", "껍질지기", Plan.Hexa, 1.6f, 3f, 1f, d => { Wild(d, 620, .9f, 4.8f, Temper.Territorial); Move(d, 8, 110, 45); Sense(d, 34, 280, 65, 5); Hide(d, .6f, 1.2f, .7f, .8f, .8f); d.frontArmor = .4f; d.frontAngle = 70f; d.territory = 13f; d.warnSeconds = 4.5f; d.leash = 40f; d.callRadius = 30f; d.pack = new Vector2Int(3, 5); d.ring = 5f; d.attackers = 2;
                d.attacks = new[] { A(AttackKind.Melee, 1, 20, 1.6f, 1.8f, a => a.push = 6f), A(AttackKind.Charge, 2, 28, 12f, 7f, a => { a.type = DamageType.Blast; a.minRange = 4f; a.speed = 7.5f; a.push = 9f; }) }; }),
            Of("wild_basker", "볕뱀", Plan.Worm, 2.2f, 7f, .5f, d => { Wild(d, 380, 1.4f, 5.5f, Temper.Territorial); Move(d, 14, 170, 46); Sense(d, 38, 250, 30, 8); Hide(d, 1f, 1.2f, .7f, .4f, 1.1f); d.tilt = .5f; d.territory = 12f; d.warnSeconds = 3.5f; d.leash = 40f; d.fleeBelow = .3f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 22, 2.6f, 1.6f, a => { a.status = StatusKind.Poisoned; a.statusSeconds = 5f; a.statusPerSecond = 3f; }), A(AttackKind.Leap, 2, 28, 8f, 5f, a => { a.minRange = 3f; a.speed = 12f; a.push = 4f; }) }; }),
            // ---------- 야생: 정글 ----------
            Of("wild_lurker", "덩굴매복수", Plan.Stem, 2.2f, 1.6f, .8f, d => { Wild(d, 360, 1f, 1f, Temper.Rooted); Sense(d, 14, 360, 30, 6); Hide(d, .9f, 1f, 1.9f, .3f, .8f); d.stealth = Stealth.Still; d.territory = 5f; d.memory = 7f; d.blood = new Color32(80, 110, 40, 170);
                d.attacks = new[] { A(AttackKind.Melee, 1, 19, 3.6f, 1.6f, a => a.push = 3f), A(AttackKind.Melee, 2, 28, 1.6f, 3.5f, a => { a.status = StatusKind.Poisoned; a.statusSeconds = 4f; a.statusPerSecond = 4f; }) }; }),
            Of("wild_sporebag", "포자풍선", Plan.Float, 2f, 1.4f, .7f, d => { Wild(d, 45, 1f, 2f, Temper.Hunter); Move(d, 3, 60); Sense(d, 15, 360, 25, 6); Hide(d, 1f, 1.5f, 2f, 0f, 1f); d.headMultiplier = 1f; d.flies = true; d.altitude = 2.4f; d.tilt = .15f; d.leash = 30f; d.blood = new Color32(150, 170, 70, 150); d.pack = new Vector2Int(2, 5);
                d.attacks = new[] { A(AttackKind.Burst, 1, 12, 1.4f, 1f, a => { a.type = DamageType.Poison; a.radius = 3.5f; a.status = StatusKind.Poisoned; a.statusSeconds = 5f; a.statusPerSecond = 5f; }) }; }, true, "spore"),
            Of("wild_brachiator", "가지습격자", Plan.Biped, 1.9f, 1.2f, .45f, d => { Wild(d, 190, 1.8f, 7.5f, Temper.Ambush); Move(d, 20, 300, 50); Sense(d, 40, 200, 80, 7); d.tilt = .3f; d.territory = 14f; d.fleeBelow = .2f; d.callRadius = 30f; d.pack = new Vector2Int(1, 2); d.ring = 5f; d.attackers = 1;
                d.attacks = new[] { A(AttackKind.Melee, 1, 20, 1.8f, 1.4f), A(AttackKind.Leap, 2, 26, 12f, 5f, a => { a.minRange = 3.5f; a.speed = 12f; a.push = 6f; a.weight = 1.8f; }) }; }),
            Of("wild_apex", "정글폭군", Plan.Biped, 5f, 11f, 1.7f, d => { Wild(d, 6500, 2f, 8.5f, Temper.Hunter); Move(d, 8, 80, 35); Sense(d, 90, 160, 140, 10); Hide(d, .75f, 1f, .7f, .5f, .3f); d.headMultiplier = 1.8f; d.tilt = .5f; d.leash = 160f; d.memory = 14f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 42, 3f, 2.2f, a => a.push = 9f), A(AttackKind.Melee, 2, 36, 4f, 6f, a => { a.type = DamageType.Blast; a.radius = 6f; a.push = 11f; }), A(AttackKind.Charge, 1, 50, 30f, 12f, a => { a.type = DamageType.Blast; a.minRange = 9f; a.hitAt = .9f; a.speed = 11f; a.push = 14f; }) }; }),
            // ---------- 군체 ----------
            Of("hive_runner", "돌격체", Plan.Quad, .8f, 1.5f, .3f, d => { Hive(d, 70, 2f, 10f, Temper.Pack); Move(d, 28, 340); Sense(d, 50, 170, 110, 7); d.pack = new Vector2Int(4, 8); d.ring = 3.5f; d.attackers = 4;
                d.attacks = new[] { A(AttackKind.Melee, 1, 9, 1f, .9f), A(AttackKind.Leap, 2, 13, 7f, 5f, a => { a.minRange = 2.5f; a.speed = 12f; a.weight = 1.2f; }) }; }),
            Of("hive_warrior", "전사체", Plan.Biped, 2.3f, 1.2f, .5f, d => { Hive(d, 260, 1.6f, 5f, Temper.Hunter); Move(d, 14, 200); Sense(d, 70, 140, 120, 5); Hide(d, .8f, 1f, 1.1f, .8f, .9f); d.tilt = .1f; d.ring = 15f; d.pack = new Vector2Int(1, 3); d.fleeBelow = .15f;
                d.attacks = new[] { A(AttackKind.Shoot, 1, 7, 45f, 2.4f, a => { a.minRange = 1.5f; a.shots = 4; a.interval = .14f; a.speed = 60f; a.spread = 3f; }), A(AttackKind.Melee, 2, 22, 1.5f, 1.8f, a => a.push = 6f) }; d.attackers = 0; }),
            Of("hive_spitter", "산포체", Plan.Quad, 2.6f, 3.2f, 1f, d => { Hive(d, 420, 1f, 3f, Temper.Hunter); Move(d, 8, 90, 36); Sense(d, 70, 150, 120, 5); Hide(d, .9f, 1.2f, 1.1f, .3f, .7f); d.ring = 28f; d.blood = new Color32(120, 150, 40, 170);
                d.attacks = new[] { A(AttackKind.Spit, 1, 28, 55f, 4.5f, a => { a.minRange = 7f; a.speed = 17f; a.type = DamageType.Poison; a.radius = 3f; a.spread = 2f; a.status = StatusKind.Poisoned; a.statusSeconds = 3f; a.statusPerSecond = 4f; }), A(AttackKind.Spit, 2, 12, 9f, 3f, a => { a.speed = 13f; a.shots = 3; a.interval = .15f; a.spread = 9f; a.type = DamageType.Poison; a.radius = 1.4f; }) }; }, false, "acid"),
            Of("hive_watcher", "감시체", Plan.Float, 1.6f, 1.4f, .6f, d => { Hive(d, 90, 2.5f, 5.5f, Temper.Hunter); Move(d, 8, 160); Sense(d, 85, 240, 140, 6); d.flies = true; d.altitude = 5.5f; d.tilt = .25f; d.ring = 18f; d.memory = 14f; d.callRadius = 30f;
                d.attacks = new[] { A(AttackKind.Call, 1, 0, 80f, 12f, a => a.radius = 110f) }; }, true),
            Of("hive_siege", "공성체", Plan.Quad, 4.5f, 7f, 1.9f, d => { Hive(d, 3600, 1.5f, 6f, Temper.Hunter); Move(d, 5, 50, 32); Sense(d, 60, 130, 110, 6); Hide(d, .6f, .9f, .8f, .6f, .3f); d.headMultiplier = 1.2f; d.frontArmor = .85f; d.frontAngle = 55f; d.leash = 140f;
                d.attacks = new[] { A(AttackKind.Charge, 2, 60, 40f, 7f, a => { a.type = DamageType.Blast; a.minRange = 7f; a.hitAt = 1.1f; a.speed = 12f; a.push = 14f; a.weight = 1.5f; }), A(AttackKind.Melee, 1, 40, 2.5f, 3f, a => { a.type = DamageType.Blast; a.radius = 5f; a.push = 10f; }) }; }),
            Of("hive_overseer", "지휘체", Plan.Biped, 3.4f, 1.6f, .7f, d => { Hive(d, 1200, 1.6f, 4f, Temper.Hunter); Move(d, 8, 140); Sense(d, 90, 200, 140, 8); Hide(d, .8f, .9f, .9f, .5f, .3f); d.tilt = .1f; d.ring = 18f; d.callRadius = 60f; d.memory = 14f; d.attackers = 0;
                d.attacks = new[] { A(AttackKind.Shoot, 1, 13, 50f, 3f, a => { a.minRange = 2f; a.shots = 3; a.interval = .28f; a.speed = 38f; a.spread = 1.5f; a.type = DamageType.Shock; a.radius = 1.2f; }), A(AttackKind.Melee, 1, 30, 2.4f, 5f, a => { a.type = DamageType.Shock; a.radius = 4f; a.push = 12f; }), A(AttackKind.Call, 2, 0, 80f, 22f, a => { a.radius = 90f; a.weight = 2f; }) }; }),
            Of("hive_builder", "일꾼체", Plan.Hexa, 1.1f, 1.3f, .45f, d => { Hive(d, 80, 1.4f, 5.5f, Temper.Docile); Move(d, 18, 260, 50); Sense(d, 30, 220, 70, 4); d.territory = 14f; d.fleeBelow = 1f; d.pack = new Vector2Int(1, 3); }),
            Of("hive_mimic", "침투체", Plan.Biped, 2f, 1.1f, .4f, d => { Hive(d, 170, 1.8f, 7f, Temper.Ambush); Move(d, 20, 320); Sense(d, 60, 200, 120, 8); Hide(d, 1f, 1.1f, 1.4f, 1f, 1.2f); d.tilt = .1f; d.stealth = Stealth.Cloak; d.territory = 35f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 24, 1.6f, 1.2f), A(AttackKind.Leap, 2, 38, 7f, 6f, a => { a.minRange = 1.5f; a.speed = 12f; a.push = 5f; a.weight = 2f; }) }; }),
            Of("hive_onearm", "외팔이", Plan.Quad, 3.2f, 4.3f, 1.2f, d => { Hive(d, 1700, 1.2f, 5.2f, Temper.Hunter); Move(d, 7, 62, 34); Sense(d, 55, 150, 100, 6); Hide(d, .8f, 1f, 1.3f, .5f, .6f); d.frontArmor = .75f; d.frontAngle = 62f; d.armorSide = -42f; d.leash = 110f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 38, 3.4f, 2.4f, a => { a.push = 12f; a.aim = -32f; a.arc = 62f; }), A(AttackKind.Melee, 2, 55, 3f, 5f, a => { a.type = DamageType.Blast; a.radius = 4.2f; a.push = 11f; a.aim = -26f; a.arc = 58f; a.weight = 1.2f; }) }; }),
            Of("hive_molter", "허물벗이", Plan.Hexa, 2.8f, 3.4f, 1.1f, d => { Hive(d, 900, 1.1f, 5f, Temper.Hunter); Move(d, 12, 120, 45); Sense(d, 50, 220, 100, 6); Hide(d, .7f, 1.1f, 1.2f, .5f, .8f); d.frontArmor = .6f; d.frontAngle = 110f; d.shedBelow = .5f; d.shedPace = 1.7f; d.bare = 1.7f; d.pack = new Vector2Int(1, 2);
                d.attacks = new[] { A(AttackKind.Melee, 1, 26, 2f, 1.5f, a => a.push = 4f), A(AttackKind.Leap, 2, 34, 9f, 5f, a => { a.minRange = 3.5f; a.speed = 12f; a.push = 6f; a.weight = 1.4f; }) }; }),
            Of("hive_gullet", "배열림뱀", Plan.Worm, 3.4f, 9f, .7f, d => { Hive(d, 1100, 1.6f, 6.2f, Temper.Hunter); Move(d, 14, 130, 46); Sense(d, 45, 260, 110, 9); Hide(d, .8f, 1f, 1.3f, .4f, .8f); d.tilt = .5f; d.frontArmor = .8f; d.frontAngle = 180f; d.opens = true; d.bare = 1.9f;
                d.attacks = new[] { A(AttackKind.Melee, 1, 34, 2.6f, 2.6f, a => a.push = 3f), A(AttackKind.Melee, 2, 52, 2.2f, 7f, a => { a.status = StatusKind.Poisoned; a.statusSeconds = 4f; a.statusPerSecond = 5f; a.weight = 1.3f; }) }; }),
            // ---------- 군체 구조물 ----------
            Structure("hive_egg", "알주머니", Plan.Lump, 1.2f, .5f, 60, HiveStructure.Work.Egg, 1, 0, 7f, d => { d.fire = 2f; }, "hive_runner"),
            Structure("hive_nest", "산란 둥지", Plan.Lump, 6f, 3f, 2600, HiveStructure.Work.Nest, 6, 9f, 75f, d => { d.fire = 1.6f; d.blast = 1.4f; d.pierce = .5f; }, "hive_runner", "hive_runner", "hive_runner", "hive_warrior"),
            Structure("hive_spire", "교신 첨탑", Plan.Lump, 24f, 2.5f, 4200, HiveStructure.Work.Spire, 0, 0, 220f, d => { d.blast = 1.5f; d.pierce = .4f; }),
            Structure("hive_wall", "갑각 방벽", Plan.Lump, 3f, 2f, 1500, HiveStructure.Work.None, 0, 0, 0f, d => { d.blast = 1.6f; d.pierce = .25f; d.fire = .6f; }),
            Of("hive_turret", "생체 포탑", Plan.Stem, 3.5f, 1.4f, .7f, d => { Hive(d, 520, 1f, 1f, Temper.Rooted); Sense(d, 65, 360, 80, 8); Hide(d, .8f, 1.4f, 1.2f, .5f, 1f); d.memory = 6f; d.territory = 60f;
                d.attacks = new[] { A(AttackKind.Shoot, 1, 9, 60f, 1.7f, a => { a.shots = 3; a.interval = .16f; a.speed = 55f; a.spread = 2f; }) }; }),
        };

        /// <summary>표를 고쳐 이미 있는 에셋에도 다시 넣으려면 올린다.</summary>
        public const int EcologyVersion = 1;
        /// <summary>새 방식으로 만든 몸: 겉모습을 그림에 구워 넣었고 빛줄기도 가늘고 어둡다.</summary>
        internal static bool OwnSkin(string id) => id == "hive_runner" || id == "hive_spitter" || id == "hive_siege" || id == "hive_onearm" || id == "hive_molter" || id == "hive_gullet";

        /// <summary>관계표: 먹이, 두려움, 적(갈래 이름 wild·hive는 그 갈래 전부). 그리고 시체 냄새를 맡는 거리, 나오는 때, 밤눈, 전술.</summary>
        public static void Ecology(CreatureData d)
        {
            string[] L(string s) => s.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries); d.nightSight = d.faction == Faction.Hive ? 1f : .7f;
            void Set(string prey, string fears, string foes, float night = 1f) { d.prey = L(prey); d.fears = L(fears); d.foes = L(foes); d.nightSight = night; }
            switch (d.id)
            {
                case "wild_stalker": Set("wild_scuttler", "wild_apex", "hive"); d.huntsWounded = true; d.hungerSeconds = 300f; break;
                case "wild_hulkback": Set("", "wild_apex", "", .7f); break;
                case "wild_burrower": d.nightSight = 1.2f; break;
                case "wild_skyray": Set("wild_scuttler", "", "", .4f); d.scent = 110f; d.hours = CreatureHabitat.Hours.Day; break;
                case "wild_scuttler": Set("", "wild_stalker wild_skyray wild_brachiator wild_apex hive_runner", ""); d.scent = 60f; d.hungerSeconds = 120f; break;
                case "wild_crystalback": Set("", "wild_apex", "hive", .7f); break;
                case "wild_brachiator": Set("wild_scuttler", "wild_apex", "hive", 1.3f); d.huntsWounded = true; d.hours = CreatureHabitat.Hours.Night; break;
                case "wild_apex": Set("wild_hulkback wild_stalker wild_brachiator", "", "hive"); d.hungerSeconds = 600f; break;
                case "wild_longarm": Set("", "wild_apex wild_stalker hive", "", .8f); break;
                case "wild_sheller": Set("", "wild_apex", "hive wild_stalker", .6f); break;
                case "wild_basker": Set("wild_scuttler", "wild_apex", "", .3f); d.hours = CreatureHabitat.Hours.Day; break;
                case "hive_onearm": case "hive_molter": case "hive_gullet": Set("", "", "wild"); d.hungerSeconds = 600f; break;
                case "hive_builder": Set("", "wild_stalker wild_brachiator wild_apex", ""); break;
                case "hive_runner": case "hive_warrior": case "hive_spitter": case "hive_siege": case "hive_overseer": Set("", "", "wild_stalker wild_brachiator wild_apex wild_crystalback"); break;
            }
            d.covers = d.id == "hive_warrior"; d.commands = d.id == "hive_overseer"; d.breaks = d.id == "hive_siege"; d.ownSkin = OwnSkin(d.id);
        }

        /// <summary>땅을 덮기만 하는 장식 조각(여러 개가 한 FBX에 든다).</summary>
        public static readonly string[] Pieces = { "hive_creep" };

        // ---------- 표를 짧게 쓰는 도우미 ----------
        private static Entry Of(string id, string name, Plan plan, float height, float length, float radius, Action<CreatureData> set, bool centered = false, string zone = null) => new Entry { id = id, name = name, plan = plan, height = height, length = length, radius = radius, set = set, centered = centered, zone = zone };

        private static Entry Structure(string id, string name, Plan plan, float height, float radius, float health, HiveStructure.Work work, int most, float every, float reach, Action<CreatureData> more, params string[] brood)
        {
            Entry e = Of(id, name, plan, height, radius * 2f, radius, d => { Hive(d, health, 1f, 1f, Temper.Rooted); d.poison = d.shock = .3f; d.headMultiplier = 1f; more(d); }); e.structure = true; e.work = work; e.most = most; e.every = every; e.reach = reach; e.brood = brood; return e;
        }

        private static CreatureAttack A(AttackKind kind, int clip, float damage, float range, float cooldown, Action<CreatureAttack> more = null)
        {
            var a = new CreatureAttack { kind = kind, clip = clip == 2 ? CreatureClip.Attack2 : CreatureClip.Attack1, damage = damage, range = range, cooldown = cooldown }; more?.Invoke(a); return a;
        }

        private static void Wild(CreatureData d, float health, float walk, float run, Temper temper) { d.faction = Faction.Wild; d.health = health; d.walkSpeed = walk; d.runSpeed = run; d.temper = temper; }
        /// <summary>군체는 불에 약하고 독에 강하다. 멀리까지 쫓고 오래 기억한다.</summary>
        private static void Hive(CreatureData d, float health, float walk, float run, Temper temper) { Wild(d, health, walk, run, temper); d.faction = Faction.Hive; d.fire = 1.3f; d.poison = .5f; d.leash = 130f; d.memory = 11f; d.callRadius = 40f; d.blood = new Color32(120, 16, 40, 180); }
        private static void Move(CreatureData d, float acceleration, float turn, float slope = 42f) { d.acceleration = acceleration; d.turnSpeed = turn; d.maxSlope = slope; }
        private static void Sense(CreatureData d, float sight, float angle, float hearing, float smell) { d.sight = sight; d.sightAngle = angle; d.hearing = hearing; d.smell = smell; }
        /// <summary>받는 피해 배율: 관통, 폭발, 불, 독, 전기.</summary>
        private static void Hide(CreatureData d, float pierce, float blast, float fire, float poison, float shock) { d.pierce = pierce; d.blast = blast; d.fire = fire; d.poison = poison; d.shock = shock; }
    }
}
