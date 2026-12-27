using System;
using System.Collections.Generic;
using RPG.Items;
using RPG.Weapons;

namespace RPG.EditorTools
{
    /// <summary>물건 표 한 줄. model = "폴더 이름" 또는 "세트:조각"(gear 아래 어느 갈래에 있든 찾는다).</summary>
    public class ItemRow
    {
        public string id, name, model, text; public ItemKind kind; public float kg; public int stack; public Action<ItemData> set;
        /// <summary>제작 표에 넣지 않는다.</summary>
        public bool found;
    }

    /// <summary>모든 물건의 이름·설명·무게·쓰임. 만들 때 드는 에너지는 여기 없고 Resources/Items/Recipes.csv에 있다. 급이나 희귀도는 두지 않는다(ITM-0001).</summary>
    public static class ItemTable
    {
        public static readonly List<ItemRow> Rows = new List<ItemRow>();
        private static ItemKind kind;
        private static void Add(string id, string name, float kg, int stack, string model, string text, Action<ItemData> set = null, bool found = false) => Rows.Add(new ItemRow { id = id, name = name, kind = kind, kg = kg, stack = stack, model = model, text = text, set = set, found = found });

        private static void Gun(string weapon, string name, float kg, string text) => Add(weapon, name, kg, 1, weapon, text, d => { d.use = ItemUse.Equip; d.weaponId = weapon; });
        private static void Round(string id, string name, float kg, int stack, string piece, AmmoType type, int rounds, string text) => Add(id, name, kg, stack, "ammo:" + piece, text, d => { d.ammo = type; d.rounds = rounds; d.use = rounds > 0 ? ItemUse.Load : ItemUse.None; });
        private static void Bomb(string id, string name, float kg, string text) => Add("grenade_" + id, name, kg, 6, "grenades:Grenade_" + id, text, d => { d.use = ItemUse.Throw; d.weaponId = id; });
        private static void Tool(string id, string name, float kg, string text) => Add(id, name, kg, 1, id, text, d => d.use = ItemUse.Hold);
        private static void Wear(string id, string name, float kg, WearSlot slot, string text, float carry = 0f, string model = null) => Add(id, name, kg, 1, model ?? id, text, d => { d.use = ItemUse.Wear; d.wear = slot; d.carryBonus = carry; });
        private static void Mod(string id, string name, float kg, string piece, ModSlot slot, string text, params (ModAxis axis, float value)[] effects) => Add("mod_" + id, name, kg, 4, piece, text, d => { d.mod = slot; d.effects = Array.ConvertAll(effects, e => new ModEffect { axis = e.axis, value = e.value }); });

        static ItemTable()
        {
            kind = ItemKind.Weapon;
            Gun("pistol_gauss", "가우스 제식 권총", 1.1f, "개척단 기본 지급품. 가볍고 좁은 곳에서 걸리지 않는다. 먼 표적에는 맞지 않는다.");
            Gun("smg_gauss", "가우스 기관단총", 2.4f, "짧은 거리에서 빠르게 쏜다. 탄 소모가 크다. 연사할수록 총구가 흔들린다.");
            Gun("shotgun_breach", "돌입 산탄총", 3.6f, "문과 통로용. 여덟 걸음 안에서 쓴다. 한 발씩 장전한다.");
            Gun("rifle_gauss", "가우스 제식 소총", 4.2f, "중거리 자동 소총. 부착물 자리가 가장 많다. 길어서 실내에서는 거추장스럽다.");
            Gun("carbine_scout", "정찰 소총", 3.3f, "세 발씩 끊어 쏜다. 가볍고 반동이 작다. 가까이 붙은 적에게는 느리다.");
            Gun("lmg_support", "지원 기관총", 9.5f, "오래 이어 쏘는 총. 무겁고 장전이 길다. 양각대를 권한다.");
            Gun("sniper_marksman", "지정사수 소총", 5.6f, "조준경이 달린 반자동 소총. 허리 사격은 권하지 않는다.");
            Gun("sniper_rail", "레일 저격총", 11f, "충전한 뒤 쏜다. 관통력이 높고 소리가 크다. 쏘고 나면 위치가 드러난다.");
            Gun("sniper_silent", "소음 저격총", 5.1f, "탄속을 낮춰 소리를 줄였다. 먼 표적은 탄이 떨어지는 만큼 올려 겨눈다.");
            Gun("launcher_grenade", "유탄 발사기", 5.8f, "40mm 유탄을 여섯 발 넣는다. 가까운 곳에 쏘지 않는다.");
            Gun("launcher_rocket", "로켓 발사기", 8.4f, "한 발씩 쏜다. 쏘기 전에 뒤쪽을 비운다.");
            Gun("flamethrower", "화염 방사기", 10.5f, "사거리 11m. 바람과 자기 발밑을 확인한다.");
            Gun("cannon_arc", "전기 마비포", 7.2f, "전기를 모아 쏜다. 맞은 대상은 잠시 멈춘다. 젖은 곳에서는 쓰지 않는다.");

            kind = ItemKind.Melee;
            Tool("melee_knife", "진동 칼", 0.6f, "참호용 짧은 칼. 날이 떨려서 가볍게 대도 베인다. 칼집에 넣어 보관한다.");
            Tool("melee_baton", "전기 봉", 1.2f, "두 마디로 뽑아 쓴다. 끝 집게가 닿아야 전기가 흐른다.");
            Tool("melee_hammer", "유압 망치", 8.5f, "두 손으로 쓴다. 때리는 순간 추가 튀어 나간다. 휘두르는 자리를 넓게 잡는다.");
            Tool("melee_chain", "회전 톱날", 6.4f, "두꺼운 날판에 이빨 사슬이 돈다. 앞 손잡이까지 잡고 켠다.");
            Tool("melee_spear", "접이 창", 3.1f, "펴면 1.8m, 접으면 1m. 거리를 두고 찌를 때 쓴다.");
            Tool("melee_shield", "접이 방패", 7.8f, "펴면 상체를 가린다. 드는 동안 다른 손만 쓸 수 있다.");

            kind = ItemKind.Ammo;
            Round("ammo_pistol", "권총탄", 0.012f, 120, "Ammo_Pistol", AmmoType.Light, 1, "권총과 기관단총에 쓰는 금속 탄자.");
            Round("ammo_rifle", "소총탄", 0.018f, 120, "Ammo_Rifle", AmmoType.Rifle, 1, "소총과 지원 기관총에 쓰는 날개 달린 탄자.");
            Round("ammo_shell", "산탄", 0.045f, 40, "Ammo_Shell", AmmoType.Shell, 1, "산탄총용. 구슬 여러 개가 퍼져 나간다.");
            Round("ammo_sniper", "저격탄", 0.05f, 40, "Ammo_Sniper", AmmoType.Heavy, 1, "길고 무거운 탄자. 저격총 세 종이 함께 쓴다.");
            Round("ammo_gl_blast", "40mm 폭발 유탄", 0.23f, 12, "Ammo_GL_HE", AmmoType.Grenade40, 1, "유탄 발사기용. 부딪히면 터진다.");
            Round("ammo_gl_fire", "40mm 화염 유탄", 0.23f, 12, "Ammo_GL_Fire", AmmoType.Grenade40, 0, "유탄 발사기 규격. 주황 머리가 화염탄 표시다.");
            Round("ammo_gl_gas", "40mm 가스 유탄", 0.23f, 12, "Ammo_GL_Gas", AmmoType.Grenade40, 0, "유탄 발사기 규격. 통에 구멍이 뚫린 것이 가스탄이다. 방독 장비를 먼저 쓴다.");
            Round("ammo_gl_shock", "40mm 전기 유탄", 0.23f, 12, "Ammo_GL_Shock", AmmoType.Grenade40, 0, "유탄 발사기 규격. 앞의 갈래가 박히면 방전한다.");
            Round("ammo_rocket", "로켓", 2.6f, 3, "Ammo_Rocket", AmmoType.Rocket, 1, "로켓 발사기용. 꼬리 날개가 휘었으면 쓰지 않는다.");
            Round("ammo_fuel", "화염 연료통", 3.2f, 4, "Ammo_Fuel", AmmoType.Fuel, 100, "화염 방사기용. 한 통에 100회분. 불 가까이에 두지 않는다.");
            Round("ammo_cell", "방전 전지", 1.8f, 6, "Ammo_Cell", AmmoType.Cell, 8, "전기 마비포용. 한 개로 여덟 번 쏜다.");
            Round("ammo_box_small", "권총탄 상자", 1.6f, 4, "Ammo_BoxS", AmmoType.Light, 100, "권총탄 100발. 손잡이가 달려 있다.");
            Round("ammo_box_large", "소총탄 상자", 5.2f, 2, "Ammo_BoxL", AmmoType.Rifle, 240, "소총탄 240발. 두 손으로 옮긴다.");

            kind = ItemKind.Grenade;
            Bomb("frag", "파편 수류탄", 0.45f, "던지고 3초 뒤 터진다. 8m 안은 위험하다. 엄폐하고 던진다.");
            Bomb("blast", "폭발 수류탄", 0.5f, "파편 대신 압력으로 부순다. 잔해와 광맥에도 듣는다.");
            Bomb("fire", "화염 수류탄", 0.55f, "부딪히면 깨져 바닥이 탄다. 9초쯤 이어진다.");
            Bomb("gas", "가스 수류탄", 0.5f, "낮게 깔리는 독가스. 14초쯤 남는다. 바람 부는 쪽을 본다.");
            Bomb("smoke", "연막 수류탄", 0.5f, "시야를 가린다. 피해는 없다.");
            Bomb("shock", "전기 수류탄", 0.6f, "둘레에 방전한다. 생물과 기계 모두 잠시 멈춘다.");
            Bomb("sticky", "부착 수류탄", 0.6f, "닿은 곳에 붙고 2초 뒤 터진다. 장갑에는 붙지 않는다.");
            Bomb("mine", "지뢰", 1.4f, "바닥에 놓으면 켜진다. 놓은 자리를 적어 둔다.");

            kind = ItemKind.Tool;
            Tool("tool_miner", "채광기", 7.5f, "세 단 굴착 머리로 광맥을 부순다. 두 손으로 든다.");
            Tool("tool_drill", "휴대용 천공기", 6.2f, "나사 날이 돌며 때린다. 좁은 틈의 광맥에 쓴다.");
            Tool("tool_axe", "다용도 손도끼", 1.4f, "날, 갈고리, 지렛대가 한 자루에 있다.");
            Tool("tool_shovel", "접이삽", 1.6f, "펴서 잠근 뒤 쓴다. 한쪽 날은 톱니다.");
            Tool("tool_breaker", "유압 벌림기", 9.2f, "끼인 문과 찌그러진 외판을 벌린다. 손가락을 턱에 넣지 않는다.");
            Tool("tool_cutter", "플라스마 절단기", 4.3f, "금속판을 자른다. 가스통은 뒤에서 꽂는다.");
            Tool("tool_welder", "수리 용접기", 4.8f, "부서진 기계를 고친다. 불꽃을 맨눈으로 보지 않는다.");
            Tool("tool_repair", "수리 건", 3.4f, "보수재를 쏘아 틈을 메운다. 굳을 때까지 만지지 않는다.");
            Tool("tool_builder", "건설 투사기", 5.6f, "구조물이 설 자리를 비추고 세운다. 등에 자재 통이 달려 있다.");
            Tool("tool_scanner", "손 스캐너", 1.3f, "가까이 움직이는 것을 표시한다. 벽 너머도 잡는다.");
            Tool("tool_binocular", "전술 쌍안경", 1.1f, "먼 곳을 크게 본다. 덮개는 쓸 때 저절로 열린다.");
            Tool("tool_sampler", "사이오닉 추출기", 2.7f, "쓰러진 생물과 샘물에서 사이오닉을 빨아들인다. 제작기에 대고 쓰면 붓는다.");
            Tool("tool_hacker", "해킹 단말", 1.8f, "잠긴 기계에 꽂아 켜고 끈다. 케이블이 닿는 거리에서만 된다.");
            Tool("tool_grapple", "갈고리 발사기", 4.9f, "갈고리를 쏘아 걸고 줄을 감는다. 걸린 곳이 버티는지 당겨 본다.");
            Tool("tool_flashlight", "ㄱ자 조명", 0.4f, "손에 쥐거나 멜빵에 끼운다. 머리가 끄덕인다.");
            Tool("tool_injector", "치료 주입기", 0.9f, "약병 다섯 칸짜리 주입기. 옷 위로도 놓을 수 있다.");
            Tool("tool_medbeam", "원격 치료기", 5.3f, "접시를 펴서 상처를 겨눈다. 끝날 때까지 움직이지 않는다.");
            Tool("tool_extinguisher", "소화·냉각 분사기", 4.6f, "불을 끄고 과열된 기계를 식힌다. 사람 얼굴에 쏘지 않는다.");

            kind = ItemKind.Wear;
            Wear("supply_helmet", "기본 헬멧", 1.5f, WearSlot.Head, "작업용 헬멧. 턱 가리개까지 잠근다.", 0f, "supplies:Sup_Helmet");
            Wear("helmet_scout", "정찰 헬멧", 0.9f, WearSlot.Head, "얇고 시야가 넓다. 막는 힘은 약하다.");
            Wear("helmet_heavy", "중장 헬멧", 3.8f, WearSlot.Head, "두꺼운 앞판에 감지기 셋이 박혔다. 무겁고 답답하다.");
            Wear("helmet_engineer", "정비 헬멧", 2.1f, WearSlot.Head, "안전모에 정화통, 용접 차광판, 이마등을 달았다.");
            Wear("chest_light", "경량 조끼", 4.5f, WearSlot.Chest, "앞뒤로 판 한 장씩. 뛰기 좋고 옆구리가 빈다.");
            Wear("chest_heavy", "중장 흉갑", 14f, WearSlot.Chest, "앞문 두 짝을 가운데 바퀴로 잠근다. 혼자 입는 데 1분쯤 걸린다.");
            Wear("shoulder_pair", "어깨 장갑", 3.2f, WearSlot.Shoulder, "겹판 셋이 팔을 따라 접힌다. 한 쌍으로 쓴다.");
            Wear("gauntlet_tool", "팔뚝 단말", 1.4f, WearSlot.ArmLeft, "왼팔에 찬다. 뚜껑을 열면 화면이 선다.");
            Wear("gauntlet_power", "유압 장갑", 4.2f, WearSlot.ArmRight, "오른손에 낀다. 주먹 앞 쇳덩이가 튀어 나간다. 악수하지 않는다.");
            Wear("belt_pouches", "장비 허리띠", 1.3f, WearSlot.Waist, "주머니 여섯 개와 물통, 권총집이 달려 있다.", 6f);
            Wear("cloak_unit", "위장 장치", 2.2f, WearSlot.LowBack, "등허리에 붙인다. 날개가 벌어지면 투사 렌즈가 켜진다.");
            Wear("pack_basic", "배낭", 2.4f, WearSlot.Back, "천 배낭. 위에 깔개를 말아 얹었다.", 20f, "supplies:Sup_Backpack");
            Wear("pack_cargo", "짐 지게", 9f, WearSlot.Back, "두 팔이 짐을 붙잡는다. 많이 지는 대신 몸놀림이 둔해진다.", 45f);
            Wear("pack_oxygen", "산소 배낭", 7.5f, WearSlot.Back, "흰 통 둘과 숨주머니. 공기 만드는 기계에 통째로 끼우면 오래 간다.");
            Wear("pack_jet", "분사 배낭", 16f, WearSlot.Back, "연료를 태워 몸을 띄운다. 착지할 자리를 먼저 본다.");
            Wear("pack_shield", "보호막 배낭", 13f, WearSlot.Back, "등 뒤 고리가 돌며 보호막을 만든다. 도는 동안 고리를 만지지 않는다.");
            Wear("pack_drone", "드론 거치대", 8f, WearSlot.Back, "소형 드론 한 대를 지고 다니며 띄운다.");
            Wear("exo_legs", "다리 외골격", 12f, WearSlot.Legs, "무릎 뒤 유압 막대가 짐 무게를 나눠 받친다.", 25f);
            Wear("boots_mag", "자석 장화", 3.4f, WearSlot.Feet, "밑창 집게가 금속 바닥을 문다. 흙바닥에서는 보통 장화다.");

            kind = ItemKind.Mod;
            Mod("reflex", "반사 조준기", 0.18f, "mods_optics:Mod_Reflex", ModSlot.Sight, "작은 고리에 점이 뜬다. 빨리 겨눌 때 쓴다.", (ModAxis.AimTime, 0.85f), (ModAxis.Zoom, 1.15f), (ModAxis.SpreadAim, 1.1f));
            Mod("ironsight", "접이 가늠자", 0.12f, "mods_optics:Mod_IronSight", ModSlot.Sight, "전기가 필요 없다. 쓰지 않을 때는 접는다.", (ModAxis.AimTime, 0.92f), (ModAxis.Zoom, 1.1f));
            Mod("scope2", "2배 조준경", 0.3f, "mods_optics:Mod_Scope2", ModSlot.Sight, "짧고 넓은 조준경. 가까운 곳도 볼 만하다.", (ModAxis.Zoom, 2f), (ModAxis.AimTime, 1.1f));
            Mod("scope4", "4배 조준경", 0.48f, "mods_optics:Mod_Scope4", ModSlot.Sight, "배율 손잡이가 달렸다. 겨누는 데 시간이 더 든다.", (ModAxis.Zoom, 4f), (ModAxis.SpreadAim, 0.8f), (ModAxis.AimTime, 1.3f), (ModAxis.SpreadHip, 1.1f));
            Mod("scope8", "8배 조준경", 0.85f, "mods_optics:Mod_Scope8", ModSlot.Sight, "긴 저격용 조준경. 앞뒤 덮개를 열고 쓴다. 가까운 적은 놓친다.", (ModAxis.Zoom, 8f), (ModAxis.SpreadAim, 0.6f), (ModAxis.AimTime, 1.6f), (ModAxis.SpreadHip, 1.25f));
            Mod("thermal", "열화상 조준기", 0.95f, "mods_optics:Mod_Thermal", ModSlot.Sight, "넓은 창에 열을 띄운다. 무겁고 옆으로 튀어나온다.", (ModAxis.Zoom, 1.8f), (ModAxis.AimTime, 1.35f));
            Mod("suppressor", "소음기", 0.55f, "mods_barrel:Mod_Suppressor", ModSlot.Muzzle, "긴 총용. 소리가 줄고 사거리도 준다.", (ModAxis.Loudness, 0.3f), (ModAxis.Range, 0.75f), (ModAxis.Speed, 0.8f), (ModAxis.Recoil, 0.9f));
            Mod("suppressor_light", "경량 소음기", 0.22f, "mods_barrel:Mod_SuppressorLight", ModSlot.Muzzle, "권총과 기관단총용 가는 소음기.", (ModAxis.Loudness, 0.35f), (ModAxis.Range, 0.7f), (ModAxis.Speed, 0.85f));
            Mod("compensator", "보정기", 0.32f, "mods_barrel:Mod_Compensator", ModSlot.Muzzle, "위로 가스를 뿜어 총구를 누른다. 소리가 커진다.", (ModAxis.Recoil, 0.7f), (ModAxis.Loudness, 1.35f));
            Mod("choke", "산탄 조임통", 0.4f, "mods_barrel:Mod_Choke", ModSlot.Muzzle, "산탄이 덜 퍼진다. 가까이서는 빗나가기 쉽다.", (ModAxis.Pellets, 0.55f), (ModAxis.Range, 1.2f), (ModAxis.SpreadHip, 1.2f));
            Mod("barrel_long", "연장 가속 총열", 1.3f, "mods_barrel:Mod_BarrelLong", ModSlot.Muzzle, "코일 일곱 개를 더 잇는다. 총이 길고 무거워진다.", (ModAxis.Speed, 1.25f), (ModAxis.Range, 1.35f), (ModAxis.AimTime, 1.3f), (ModAxis.SpreadHip, 1.3f));
            Mod("overcharge", "과충전 코일", 1.6f, "mods_barrel:Mod_Overcharge", ModSlot.Muzzle, "한 발에 전기를 더 싣는다. 느리게 쏘고 크게 튄다.", (ModAxis.Damage, 1.4f), (ModAxis.Rpm, 0.65f), (ModAxis.Recoil, 1.45f), (ModAxis.Loudness, 1.3f));
            Mod("grip_v", "수직 손잡이", 0.2f, "mods_under:Mod_GripV", ModSlot.Under, "앞을 세워 잡는다. 이어 쏠 때 덜 흔들린다.", (ModAxis.Recoil, 0.82f), (ModAxis.AimTime, 1.08f));
            Mod("grip_angled", "각진 손잡이", 0.18f, "mods_under:Mod_GripAngled", ModSlot.Under, "빨리 겨누기 좋다. 반동은 조금 더 온다.", (ModAxis.AimTime, 0.82f), (ModAxis.Recoil, 1.08f));
            Mod("laser", "레이저 표시기", 0.15f, "mods_under:Mod_Laser", ModSlot.Under, "겨누지 않아도 총구 방향을 안다. 상대도 점을 본다.", (ModAxis.SpreadHip, 0.65f));
            Mod("light", "총열 전등", 0.28f, "mods_under:Mod_Light", ModSlot.Under, "앞을 비춘다. 켜면 위치가 드러난다.");
            Mod("bipod", "양각대", 0.7f, "mods_under:Mod_Bipod", ModSlot.Under, "받치고 쏘면 안정된다. 달고 뛰면 무겁다.", (ModAxis.SpreadAim, 0.65f), (ModAxis.Recoil, 0.75f), (ModAxis.AimTime, 1.25f));
            Mod("launcher", "총열 밑 유탄 발사관", 1.5f, "mods_under:Mod_Launcher", ModSlot.Under, "40mm 유탄을 한 발 넣는다. 총 앞이 무거워진다.", (ModAxis.AimTime, 1.3f), (ModAxis.SpreadHip, 1.15f));
            Mod("shield", "총열 방패판", 2.8f, "mods_under:Mod_Shield", ModSlot.Under, "양옆으로 판이 펴진다. 좁은 곳에서는 걸린다.", (ModAxis.AimTime, 1.5f), (ModAxis.SpreadHip, 1.3f), (ModAxis.Recoil, 0.85f));
            Mod("mag_ext", "대용량 탄창", 0.6f, "mods_power:Mod_MagExt", ModSlot.Magazine, "제식 탄창보다 7cm 길다. 갈아 끼우는 데 더 걸린다.", (ModAxis.Magazine, 1.4f), (ModAxis.Reload, 1.2f));
            Mod("mag_ext_pistol", "권총용 긴 탄창", 0.25f, "mods_power:Mod_MagExtPistol", ModSlot.Magazine, "손잡이 밑으로 튀어나온다. 숨기기 어렵다.", (ModAxis.Magazine, 1.5f), (ModAxis.Reload, 1.15f));
            Mod("mag_drum", "드럼 탄창", 1.9f, "mods_power:Mod_MagDrum", ModSlot.Magazine, "둥근 통에 탄을 많이 담는다. 무겁고 장전이 길다.", (ModAxis.Magazine, 2.2f), (ModAxis.Reload, 1.6f), (ModAxis.AimTime, 1.25f));
            Mod("mag_clip", "빠른 장전 집게", 0.45f, "mods_power:Mod_MagClip", ModSlot.Magazine, "탄창 둘을 거꾸로 묶었다. 뒤집어 바로 끼운다.", (ModAxis.Reload, 0.65f), (ModAxis.AimTime, 1.1f));
            Mod("cooler", "옆 냉각기", 0.65f, "mods_power:Mod_Cooler", ModSlot.Side, "팬 두 개가 코일을 식힌다. 도는 소리가 난다.", (ModAxis.Rpm, 1.15f), (ModAxis.Loudness, 1.1f), (ModAxis.AimTime, 1.08f));
            Mod("battery", "보조 전지", 0.7f, "mods_power:Mod_Battery", ModSlot.Stock, "개머리판 옆에 문다. 탄속이 오르고 총이 뒤로 무거워진다.", (ModAxis.Speed, 1.12f), (ModAxis.AimTime, 1.1f));

            kind = ItemKind.Supply;
            Add("med_large", "대형 구급함", 3.6f, 2, "supplies:Sup_MedLarge", "여러 명이 쓰는 구급함. 뚜껑 안쪽에 순서가 적혀 있다.", d => { d.use = ItemUse.Heal; d.heal = 100f; });
            Add("med_small", "소형 구급함", 0.9f, 5, "supplies:Sup_MedSmall", "지혈대와 붕대, 소독제. 한 사람이 한 번 쓴다.", d => { d.use = ItemUse.Heal; d.heal = 50f; });
            Add("syringe", "응급 주사", 0.08f, 10, "supplies:Sup_Syringe", "허벅지에 놓는다. 잇달아 놓지 않는다.", d => { d.use = ItemUse.Heal; d.heal = 25f; });
            Add("ration", "전투 식량", 0.5f, 10, "supplies:Sup_Ration", "데우지 않아도 먹을 수 있다. 데우면 조금 낫다.", d => { d.use = ItemUse.Eat; d.heal = 15f; }); // 임시 값
            Add("water", "물통", 1.1f, 6, "supplies:Sup_Water", "마실 물 1리터. 빈 통은 버리지 않는다.", d => { d.use = ItemUse.Drink; d.heal = 5f; }); // 임시 값
            Add("oxygen", "산소통", 3.8f, 3, "supplies:Sup_Oxygen", "공기 만드는 기계에 끼우는 충전재. 바늘이 붉은 칸이면 바꾼다.");
            Add("fuel_can", "연료통", 9.5f, 2, "supplies:Sup_Fuel", "차량과 발전기용. 뚜껑을 끝까지 잠근다.");
            Add("battery_pack", "휴대 전지", 2.2f, 6, "supplies:Sup_Battery", "도구와 등에 꽂는 규격 전지.");
            Add("toolbox", "공구함", 6.8f, 1, "supplies:Sup_Toolbox", "렌치, 드라이버, 소켓. 쓴 공구는 제자리에 둔다.");
            Add("parts_box", "부품 상자", 4.4f, 4, "supplies:Sup_Parts", "코일, 축받이, 판을 칸마다 나눠 담았다.");
            Add("flares", "신호탄 통", 0.7f, 6, "supplies:Sup_Flares", "세 발 들이. 하늘로 쏜다.", d => { d.use = ItemUse.Place; d.rounds = 3; });
            Add("beacon", "표지등", 2.9f, 4, "supplies:Sup_Beacon", "세워 두면 주황 불이 돈다. 돌아올 길에 놓는다.", d => d.use = ItemUse.Place);
            Add("data_card", "데이터 카드", 0.03f, 20, "supplies:Sup_DataCard", "기록용 카드. 접점을 손으로 만지지 않는다.", null, true);
            Add("cable_drum", "케이블 드럼", 11f, 1, "supplies:Sup_CableDrum", "굵은 전선 30m. 손돌리개로 되감는다.");
            Add("chair_fold", "접이 의자", 2.6f, 2, "supplies:Sup_Chair", "천을 댄 야외 의자. 90kg까지 앉는다.", d => d.use = ItemUse.Place);
            Add("stove", "휴대 난로", 3.9f, 1, "supplies:Sup_Stove", "윗판에 냄비를 얹는다. 천막 안에서는 환기한다.", d => d.use = ItemUse.Place);

            Parts(); Rest();
        }

        private static void Parts()
        {
            kind = ItemKind.Part; void Part(string id, string name, float kg, int stack, string set, string piece, string text) => Add("part_" + id, name, kg, stack, $"parts_{set}:Part_{piece}", text);
            Part("motor", "전동기", 8.5f, 4, "mech", "Motor", "방열 날개가 달린 범용 전동기. 축에 이음 원판이 있다.");
            Part("gearbox", "감속기", 7.2f, 4, "mech", "Gearbox", "빠른 회전을 느리고 센 회전으로 바꾼다. 창으로 톱니를 살핀다.");
            Part("hydcyl", "유압 실린더", 6.8f, 4, "mech", "HydCyl", "밀고 당기는 힘을 낸다. 막대에 흠집이 나면 샌다.");
            Part("pump", "원심 펌프", 9.4f, 3, "mech", "Pump", "앞으로 빨아들여 위로 내보낸다. 마른 채로 돌리지 않는다.");
            Part("valve", "밸브", 4.1f, 6, "mech", "Valve", "붉은 손바퀴로 여닫는다. 오른쪽으로 돌리면 잠긴다.");
            Part("bearing", "베어링", 1.6f, 10, "mech", "Bearing", "축을 받치는 구슬 고리. 먼지가 들지 않게 싸 둔다.");
            Part("shock", "완충기", 5.3f, 4, "mech", "Shock", "굵은 용수철이 충격을 받는다. 눌린 채로 풀지 않는다.");
            Part("gearset", "유성 톱니", 3.4f, 6, "mech", "GearSet", "가운데 톱니 하나에 셋이 물려 돈다.");
            Part("actuator", "관절 구동기", 4.7f, 4, "mech", "Actuator", "로봇 팔과 다리에 들어가는 관절.");
            Part("fan", "축류 팬", 2.3f, 6, "mech", "Fan", "일곱 날개 팬. 화살표가 바람이 나가는 쪽이다.");
            Part("circuit", "회로판", 0.4f, 20, "elec", "Circuit", "방열판을 얹은 기판. 손잡이를 잡고 뽑는다.");
            Part("cpuframe", "연산 칩 틀", 1.9f, 6, "elec", "CpuFrame", "칩 판 넷을 꽂고 팬으로 식힌다.");
            Part("datacore", "데이터 심", 1.2f, 6, "elec", "DataCore", "기억 덩이를 기둥 사이에 띄웠다. 떨어뜨리지 않는다.");
            Part("cell", "전지 셀", 2.8f, 8, "elec", "Cell", "원통 셋을 구리판으로 묶었다. 두 극을 함께 만지지 않는다.");
            Part("capacitor", "축전기", 1.7f, 8, "elec", "Capacitor", "전기를 모았다가 한꺼번에 내보낸다. 떼기 전에 방전한다.");
            Part("coilpack", "가속 코일 묶음", 3.9f, 6, "elec", "CoilPack", "가우스 총에 들어가는 코일의 큰 규격.");
            Part("transformer", "변압기", 12f, 2, "elec", "Transformer", "전압을 바꾼다. 윙 소리가 나면 정상이다.");
            Part("sensor", "감지기 머리", 1.5f, 6, "elec", "Sensor", "큰 눈 하나와 작은 눈 둘. 렌즈는 마른 천으로 닦는다.");
            Part("antenna", "안테나 모듈", 1.8f, 6, "elec", "Antenna", "반사판 앞에 송신선을 감았다. 하늘을 보게 단다.");
            Part("cables", "배선 묶음", 1.4f, 10, "elec", "Cables", "여러 색 전선을 사려 묶었다. 색 순서를 바꾸지 않는다.");
            Part("display", "표시 화면", 1.6f, 6, "elec", "Display", "차양이 달린 야외용 화면.");
            Part("armorplate", "장갑판", 14f, 4, "struct", "ArmorPlate", "가운데가 솟은 두꺼운 판. 들고리로 옮긴다.");
            Part("beam", "뼈대 보", 11f, 4, "struct", "Beam", "구멍을 뚫어 무게를 던 보. 양 끝을 볼트로 잇는다.");
            Part("pipe_straight", "곧은 배관", 3.8f, 8, "struct", "PipeStraight", "이음판 규격이 밸브, 꺾임 배관과 같다.");
            Part("pipe_elbow", "꺾임 배관", 3.5f, 8, "struct", "PipeElbow", "직각으로 꺾인다.");
            Part("pipe_tee", "갈래 배관", 4.3f, 8, "struct", "PipeTee", "관 하나를 둘로 나눈다.");
            Part("coupling", "이음쇠", 3.1f, 8, "struct", "Coupling", "주름관이 조금 어긋난 관을 잇는다.");
            Part("boltbox", "볼트 상자", 5.5f, 4, "struct", "BoltBox", "볼트와 너트가 칸마다 들어 있다.");
            Part("rods", "용접봉 묶음", 2.4f, 6, "struct", "Rods", "젖으면 못 쓴다. 뚜껑을 닫아 둔다.");
            Part("glasspane", "창유리판", 9.8f, 4, "struct", "GlassPane", "두꺼운 유리. 흡착 손잡이를 잡고 세워서 옮긴다.");
            Part("insulation", "단열재", 3.2f, 4, "struct", "Insulation", "은박을 댄 솜 판. 은박이 바깥으로 간다.");
            Part("doordrive", "문 구동부", 8.9f, 3, "struct", "DoorDrive", "톱니 막대로 문을 민다.");
            Part("fusioncore", "핵융합 심", 38f, 1, "power", "FusionCore", "발전기에 들어가는 심. 혼자 옮기지 않는다.");
            Part("fuelrods", "연료 막대통", 27f, 1, "power", "FuelRods", "차폐통에 막대 일곱 개. 뚜껑을 열어 두지 않는다.");
            Part("coolant", "냉각재 통", 13f, 2, "power", "Coolant", "압력 바늘을 보고 연다. 맨손으로 만지지 않는다.");
            Part("gas_tall", "긴 가스통", 11f, 2, "power", "GasTall", "세워서 묶어 둔다. 꼭지 보호망을 떼지 않는다.");
            Part("gas_round", "둥근 가스통", 8.2f, 3, "power", "GasRound", "흰 몸통에 푸른 띠. 손잡이를 잡고 굴리지 않는다.");
            Part("crystalcharger", "결정 충전기", 6.5f, 2, "power", "CrystalCharger", "세 팔 사이에 결정을 띄워 놓는다.");
            Part("shieldcore", "보호막 발생 심", 9.6f, 2, "power", "ShieldCore", "방출판 여섯 장과 두 겹 고리. 켠 채로 분해하지 않는다.");
            Part("nozzle", "분사 노즐", 10.4f, 2, "power", "Nozzle", "방향을 바꿀 수 있는 분사구. 식은 뒤에 만진다.");

            kind = ItemKind.Material; void Mat(string id, string name, float kg, int stack, string piece, string text) => Add("mat_" + id, name, kg, stack, "parts_mats:Part_" + piece, text);
            Mat("iron", "철괴", 12f, 6, "IngotIron", "녹여서 부은 쇳덩이 셋.");
            Mat("copper", "구리괴", 9f, 6, "IngotCopper", "긴 구리 막대를 엇갈려 쌓은 묶음.");
            Mat("alloy", "합금판 묶음", 8f, 6, "AlloySheets", "가볍고 단단한 얇은 판. 모서리가 날카롭다.");
            Mat("pellets", "플라스틱 알갱이", 5f, 8, "Pellets", "녹여서 틀에 붓는 원료.");
            Mat("glass", "유리 원판", 6f, 6, "GlassDiscs", "렌즈와 창을 깎는 원판 다섯 장.");
            Mat("fabric", "섬유 두루마리", 5.5f, 6, "FabricRolls", "옷과 배낭에 쓰는 천 세 필.");
            Mat("chemicals", "화학 약품", 4.8f, 6, "Chemicals", "병 셋을 들것에 꽂았다. 섞지 않는다.");
            Mat("crystals", "정제 결정", 2.4f, 8, "Crystals", "불순물을 걷어 낸 결정 세 조각. 폭신한 상자에 담는다.");
            Mat("scrap", "고철 더미", 7.5f, 8, "Scrap", "잔해에서 떼어 낸 쇳조각. 장갑을 끼고 만진다.");
            Mat("oresacks", "광석 자루", 16f, 3, "OreSacks", "흙이 섞인 돌을 담았다.");
        }

        private static void Rest()
        {
            kind = ItemKind.Ore;
            Add("ore_crystal", "사이오닉 광석", 1.8f, 20, "ores:Ore_CrystalChunk", "푸른 결정이 박힌 돌. 제작기에 넣으면 에너지가 된다.", null, true);
            Add("ore_iron", "철광석", 3.2f, 20, "ores:Ore_IronChunk", "붉은 띠가 도는 무거운 돌.", null, true);
            Add("ore_copper", "구리 광석", 3f, 20, "ores:Ore_CopperChunk", "틈에 붉은 금속이 비친다.", null, true);
            Add("ore_ice", "얼음 덩이", 1.2f, 20, "ores:Ore_IceChunk", "흙 섞인 얼음. 끓이기 전에는 마시지 않는다.", null, true);

            kind = ItemKind.Living;
            Add("cup", "금속 컵", 0.2f, 6, "living_mess:Cup", "뜨거운 것을 담으면 손잡이만 잡는다.");
            Add("pot", "냄비", 1.6f, 2, "living_mess:Pot", "뚜껑이 있는 큰 냄비.");
            Add("food_tray", "식판", 0.6f, 6, "living_mess:Food_Tray", "칸을 나눈 식판. 먹고 나면 닦아 둔다.");
            Add("sleeping_bag", "침낭", 2.3f, 1, "living_quarters:SleepingBag", "깔개가 붙은 침낭. 아침에 말려서 접는다.", d => d.use = ItemUse.Place);
            Add("radio", "휴대 무전기", 1.1f, 1, "living_office:Radio", "손때가 묻은 무전기. 음악도 나온다.", d => d.use = ItemUse.Place);
            Add("guitar", "판자 기타", 2.2f, 1, "living_office:Guitar", "외판을 잘라 만든 기타. 줄 하나는 전선이다.", d => d.use = ItemUse.Place, true);
            Add("plant", "탄약통 화분", 4.5f, 1, "living_office:Plant", "탄약통에 심은 풀. 이틀에 한 번 물을 준다.", d => d.use = ItemUse.Place, true);
            Add("keepsakes", "개인 물품", 1.7f, 1, "living_office:Keepsakes", "책, 사진틀, 공. 주인에게 돌려준다.", d => d.use = ItemUse.Place, true);

            kind = ItemKind.Structure; void Set(string id, string name, float kg, string text) => Add(id, name, kg, 1, id, text, d => d.use = ItemUse.Place);
            Set("solar_array", "태양광판", 340f, "해를 따라 돈다. 판에 쌓인 먼지를 닦는다.");
            Set("generator_core", "발전기", 2200f, "거점의 주 전원. 둘레 2m를 비운다.");
            Set("battery_bank", "축전 설비", 900f, "남는 전기를 모아 둔다.");
            Set("comm_dish", "통신 접시", 520f, "하늘이 트인 곳에 세운다.");
            Set("radar_mast", "탐지 기둥", 380f, "둘레의 움직임을 훑는다.");
            Set("light_mast", "조명 기둥", 180f, "밤 작업용 조명. 네 발을 고정한다.");
            Set("siren_post", "경보 기둥", 120f, "소리와 불빛으로 알린다.");
            Set("drill_rig", "시추기", 3400f, "땅속 광맥을 판다. 도는 축에 다가가지 않는다.");
            Set("ore_crusher", "광석 분쇄기", 1800f, "큰 돌을 굴림대로 부순다.");
            Set("refinery", "정련로", 4200f, "광석을 녹인다. 바깥 장갑도 뜨겁다.");
            Set("smelter", "용해로", 2600f, "쇳물을 틀에 붓는다. 붓는 쪽에 서지 않는다.");
            Set("press_stamper", "압착기", 2900f, "판을 눌러 찍는다. 손을 넣기 전에 끈다.");
            Set("fabricator", "질량 변환 제작기", 1400f, "광석의 에너지를 물건으로 굳힌다. 작업판을 비우고 켠다.");
            Set("assembler_arm", "조립 팔", 1100f, "부품을 집어 맞춘다. 노란 줄 안에 들어가지 않는다.");
            Set("recycler", "재생기", 1600f, "버린 것을 눌러 재료로 나눈다.");
            Set("conveyor", "운반 벨트", 260f, "한 칸씩 이어서 깐다.");
            Set("chem_lab", "화학 작업대", 420f, "약품을 섞고 거른다. 환기한다.");
            Set("research_bench", "연구대", 380f, "시료를 가운데 띄워 놓고 잰다.");
            Set("weapon_bench", "총기 작업대", 310f, "총을 고정하고 부착물을 바꾼다.");
            Set("hydroponics", "수경 재배대", 450f, "흙 없이 채소를 기른다.");
            Set("water_condenser", "물 응축기", 640f, "공기에서 물을 모은다.");
            Set("med_pod", "치료 침대", 720f, "누우면 덮개가 닫힌다. 끝나면 저절로 열린다.");
            Set("repair_station", "정비대", 880f, "로봇과 차량을 고친다.");
            Set("charging_dock", "충전대", 210f, "로봇과 드론이 돌아와 붙는다.");
            Set("storage_crate_large", "대형 보관함", 430f, "비와 먼지가 들지 않는 큰 상자.");
            Set("landing_pad", "착륙판", 5200f, "내려앉기 전에 판을 비운다.");
            Set("teleport_relay", "전송 중계기", 1900f, "고리가 다 돌 때까지 안에 들어가지 않는다.");
            Set("shield_generator", "보호막 발생기", 1500f, "둘레를 보호막으로 덮는다.");
            Set("laser_fence", "레이저 울타리", 140f, "두 기둥 사이를 막는다. 켜기 전에 사람을 뺀다.");
            Set("decoy_projector", "허상 투사기", 95f, "가짜 모습을 띄워 주의를 끈다.");
            Set("turret_gauss", "가우스 포탑", 760f, "정면을 비워 두고 놓는다.");
            Set("turret_arc", "방전 포탑", 690f, "가까운 적에게 전기를 쏜다.");
            Set("turret_flame", "화염 포탑", 720f, "좁은 길목용. 앞에 탈 것을 두지 않는다.");
            Set("turret_missile", "유도탄 포탑", 940f, "멀리 있는 큰 표적용.");
            Set("turret_pop", "매립 포탑", 810f, "평소에는 땅속에 있다. 뚜껑 위에 짐을 두지 않는다.");
            Set("mortar_auto", "자동 박격포", 1050f, "지붕 없는 곳에 놓는다.");
            Set("drone_scout", "정찰 드론", 4f, "작고 조용하다. 바람이 세면 띄우지 않는다.");
            Set("drone_cargo", "운반 드론", 48f, "짐을 매달고 난다. 아래에 서지 않는다.");
            Set("drone_combat", "전투 드론", 36f, "켜기 전에 아군 표시를 확인한다.");
            Set("drone_repair", "수리 드론", 22f, "작은 팔로 용접하고 조인다.");
            Set("bot_mule", "짐꾼 로봇", 310f, "네 발로 험한 길을 걷는다.");
            Set("bot_crawler", "기는 로봇", 85f, "낮은 틈에 들어간다.");
            Set("bot_sentry", "경비 로봇", 420f, "정한 자리를 지킨다.");
            Set("bot_miner", "채광 로봇", 960f, "광맥 앞에 세우면 캔다.");
            Set("bot_builder", "건설 로봇", 880f, "뼈대를 세우고 용접한다.");
            Set("mech_loader", "적재 기체", 2400f, "사람이 타고 큰 짐을 옮긴다.");
            Set("bld_airlock", "에어록", 3800f, "바깥문이 닫혀야 안문이 열린다.");
            Set("bld_barracks", "막사", 9500f, "침대 열여섯 개가 들어간다.");
            Set("bld_workshop", "작업장", 14000f, "천장 크레인이 있다.");
            Set("bld_greenhouse", "온실", 11000f, "낮에 장갑 덮개를 연다.");
            Set("bld_command", "지휘소", 16000f, "2층이 관제실이다.");
            Set("bld_reactor", "동력로 건물", 32000f, "냉각 탑 넷이 모두 돌아야 한다.");
            Set("bld_silo", "저장탑", 12000f, "원통 셋에 나눠 담는다.");
            Set("bld_watchtower", "망루", 4600f, "세 단으로 솟는다. 사다리는 뒤쪽이다.");
            Set("bld_bunker", "진지", 18000f, "앞 세 면에 총안이 있다. 문은 뒤쪽이다.");
            Set("bld_comm_tower", "통신탑", 7800f, "높이 30m. 꼭대기 표시등을 끄지 않는다.");
            Set("bld_fuel_depot", "연료 저장소", 9200f, "불을 쓰지 않는다.");
        }
    }
}
