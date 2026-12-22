using RPG.Creatures;
using RPG.UI;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace RPG.Growth
{
    /// <summary>감각이 좋아져 달라지는 것과 능력 표시. 어두운 부분만 밝혀 보이고(DarkSight), 움직이는 생물의 기척이 들리는 쪽에 눈금이 뜬다(HearRange). 고른 능력의 이름과 남은 재사용 시간도 여기서 그린다.</summary>
    public class GrowthSenses : MonoBehaviour
    {
        private const int Marks = 6;
        private const float LookEvery = 0.1f, Ring = 170f, SaySeconds = 2.2f;
        private readonly VisualElement[] marks = new VisualElement[Marks];
        private readonly Creature[] heard = new Creature[Marks];
        private readonly float[] gaps = new float[Marks];
        private Volume volume;
        private VolumeProfile profile;
        private ShadowsMidtonesHighlights shade;
        private AbilityUser abilities;
        private VisualElement root, box, bar, cast;
        private bool on;
        private Label title, say;
        private AbilityDef shown;
        private float nextLook, sayUntil, cooled = -1f;

        /// <summary>지금 들리는 생물의 수.</summary>
        public int Heard { get; private set; }

        private void Start()
        {
            abilities = GetComponent<AbilityUser>(); var hud = new GameObject("GrowthHud"); hud.transform.SetParent(transform, false); root = Ui.Root(hud, 0); on = true;
            for (int i = 0; i < Marks; i++) { VisualElement m = marks[i] = Ui.Box(root, "sense-mark"); m.pickingMode = PickingMode.Ignore; m.style.position = Position.Absolute; m.style.left = Length.Percent(50f); m.style.top = Length.Percent(50f); Ui.Show(m, false); }
            box = Ui.Box(root, "ability strip"); title = Ui.Text(box, "", "text"); bar = Ui.Bar(box, "thin"); say = Ui.Text(root, "", "text strip ability-say"); cast = Ui.Bar(root, "thin ability-cast"); Ui.Show(box, false); Ui.Show(say, false); Ui.Show(cast.parent, false);
            AbilityUser.Said += Say; StatSheet.Player.Changed += Shade; Shade();
        }

        private void OnDestroy() { AbilityUser.Said -= Say; StatSheet.Player.Changed -= Shade; if (profile != null) Destroy(profile); }

        private void Shade()
        {
            float k = StatSheet.Player[Stat.DarkSight]; if (k <= 0f) { if (volume != null) volume.weight = 0f; return; }
            if (volume == null)
            {
                volume = new GameObject("DarkSight").AddComponent<Volume>(); volume.transform.SetParent(transform, false); volume.gameObject.layer = 0; volume.isGlobal = true; volume.priority = 5f; profile = ScriptableObject.CreateInstance<VolumeProfile>(); volume.sharedProfile = profile; shade = profile.Add<ShadowsMidtonesHighlights>();
            }
            volume.weight = 1f; shade.shadows.Override(new Vector4(1f, 1f, 1f, Mathf.Min(k, 1.5f) * 1.2f)); shade.shadowsEnd.Override(0.25f); // 밝은 곳은 그대로 둔다
        }

        private void Say(string text) { say.text = text; Ui.Show(say, true); sayUntil = Time.time + SaySeconds; }

        private void Update()
        {
            float now = Time.time; bool want = RPG.Player.PlayerState.CanAct && !Hud.Hidden; if (want != on) { on = want; Ui.Show(root, on); Ui.Show(box, false); shown = null; } if (!on) return; // 창, 연출, 승차, 쓰러짐. 다시 보일 때 단추 이름도 새로 읽는다
            if (sayUntil > 0f && now >= sayUntil) { sayUntil = 0f; Ui.Show(say, false); }
            AbilityDef a = abilities.Current; if (a != shown) { shown = a; cooled = -1f; Ui.Show(box, a != null); if (a != null) title.text = $"[{RPG.Core.GameInput.Label("Ability")}] {a.name}"; }
            if (a != null) { float c = abilities.Cooling(a); if (Mathf.Abs(c - cooled) > 0.01f || c == 0f && cooled != 0f) { cooled = c; Ui.Fill(bar, 1f - c); } }
            float hold = abilities.Casting; bool busy = hold > 0f; if (busy) Ui.Fill(cast, hold); if (busy != casting) { casting = busy; Ui.Show(cast.parent, busy); }
            if (now >= nextLook) { nextLook = now + LookEvery; Listen(); }
        }
        private bool casting;

        /// <summary>가까운 것부터 Marks개. 가만히 있는 것과 죽은 것은 소리가 없다. 땅속에서 다가오는 것은 들린다.</summary>
        private void Listen()
        {
            float range = StatSheet.Player[Stat.HearRange]; int n = 0; var all = CreatureWorld.All; Vector3 me = transform.position;
            if (range > 0f)
                for (int i = 0; i < all.Count; i++)
                {
                    Creature c = all[i]; if (c.Dead || c.Mover == null || c.Mover.Speed < 0.4f) continue; float d = (c.transform.position - me).sqrMagnitude; if (d > range * range || n == Marks && d >= gaps[n - 1]) continue;
                    int k = n < Marks ? n++ : n - 1; while (k > 0 && gaps[k - 1] > d) { gaps[k] = gaps[k - 1]; heard[k] = heard[k - 1]; k--; } gaps[k] = d; heard[k] = c;
                }
            for (int i = 0; i < Marks; i++)
            {
                if (i >= n) { if (i < Heard) Ui.Show(marks[i], false); continue; }
                Vector3 to = heard[i].transform.position - me; to.y = 0f; float angle = Vector3.SignedAngle(transform.forward, to, Vector3.up), r = angle * Mathf.Deg2Rad; IStyle s = marks[i].style;
                s.translate = new Translate(new Length(Mathf.Sin(r) * Ring), new Length(-Mathf.Cos(r) * Ring)); s.rotate = new Rotate(new Angle(angle)); s.opacity = Mathf.Lerp(1f, 0.25f, Mathf.Sqrt(gaps[i]) / range); if (i >= Heard) Ui.Show(marks[i], true);
            }
            Heard = n;
        }
    }
}
