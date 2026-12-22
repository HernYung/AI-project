using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.Effects
{
    /// <summary>
    /// 물체의 겉에 덧씌우는 효과: 질량 변환(층층이 차오름), 순간 전송, 삭아 사라짐, 그을음, 위장, 홀로그램, 그리고 군체·결정 겉모습.
    /// 그리기 재질을 효과용 사본으로 바꿔 끼우고 치우면 원래대로 돌린다. 투명한 재질(3000번 뒤)은 그대로 둔다. SurfaceFx.On(물체)로 붙인다.
    /// </summary>
    public class SurfaceFx : MonoBehaviour
    {
        /// <summary>겉모습: 군체(흐르는 생체광, 빛이 비치는 살, 젖은 윤), 결정(속에서 빛남), 젖은 살.</summary>
        public enum Look { Plain, Hive, Crystal, Wet }
        private enum Wear { Own, Surface, Cloak, Holo }
        private enum Play { None, Build, Leave, Arrive, Holo }

        private Renderer[] skins;
        private Material[][] own, dressed;
        private readonly List<Material> mine = new List<Material>();
        private Material cloak, holo;
        private Wear wear;
        private Look look;
        private Play play;
        private float playAt, playFor, flash, hide, hideTo, hideSpeed, hurt;

        private static readonly Dictionary<(Material, Look), Material> shared = new Dictionary<(Material, Look), Material>();
        private static readonly int BuildId = Shader.PropertyToID("_Build"), LowId = Shader.PropertyToID("_BuildLow"), HighId = Shader.PropertyToID("_BuildHigh"), MidXId = Shader.PropertyToID("_BuildX"), MidZId = Shader.PropertyToID("_BuildZ"), DissolveId = Shader.PropertyToID("_Dissolve"), KindId = Shader.PropertyToID("_DissolveKind"), EdgeId = Shader.PropertyToID("_EdgeColor"),
            RotId = Shader.PropertyToID("_Rot"), CharId = Shader.PropertyToID("_Char"), FlashId = Shader.PropertyToID("_Flash"), HideId = Shader.PropertyToID("_Hide"), HurtId = Shader.PropertyToID("_Hurt"), ShowId = Shader.PropertyToID("_Show"), ColorId = Shader.PropertyToID("_Color");

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { foreach (Material m in shared.Values) if (m != null) DestroyImmediate(m); shared.Clear(); }

        public static SurfaceFx On(GameObject root, Renderer[] skins = null)
        {
            if (!root.TryGetComponent(out SurfaceFx fx)) { fx = root.AddComponent<SurfaceFx>(); fx.enabled = false; } if (fx.skins == null) fx.Take(skins ?? root.GetComponentsInChildren<Renderer>()); return fx;
        }

        /// <summary>겉모습만 입힌다. 같은 재질끼리 사본을 나눠 쓰므로 여럿에게 입혀도 재질이 늘지 않는다.</summary>
        public static void Dress(Renderer[] skins, Look look)
        {
            if (look == Look.Plain || FxCore.I == null) return; foreach (Renderer r in skins) { if (r == null) continue; Material[] m = r.sharedMaterials; for (int i = 0; i < m.Length; i++) { if (!Fits(m[i])) continue; if (!shared.TryGetValue((m[i], look), out Material d) || d == null) shared[(m[i], look)] = d = Copy(m[i], look); m[i] = d; } r.sharedMaterials = m; }
        }

        private static bool Fits(Material m) => m != null && m.renderQueue < 3000 && m.HasProperty("_BaseMap");

        private static Material Copy(Material from, Look look)
        {
            var m = new Material(FxBank.I.surface) { name = from.name + "_fx", hideFlags = HideFlags.HideAndDontSave }; m.CopyPropertiesFromMaterial(from); Restore(m, from); m.renderQueue = -1; m.enableInstancing = false; if (from.shader == m.shader) return m;
            m.SetFloat("_HasMask", from.HasProperty("_MetallicGlossMap") && from.GetTexture("_MetallicGlossMap") != null ? 1f : 0f); m.SetFloat("_AlphaClip", from.IsKeywordEnabled("_ALPHATEST_ON") ? 1f : 0f); if (!from.IsKeywordEnabled("_EMISSION")) m.SetColor("_EmissionColor", Color.black);
            if (look == Look.Hive) { m.SetFloat("_Bio", 0.55f); m.SetFloat("_BioFlow", 0.5f); m.SetFloat("_Trans", 0.45f); m.SetFloat("_Wet", 0.55f); } else if (look == Look.Crystal) { m.SetFloat("_Crystal", 1f); m.SetFloat("_Wet", 0.2f); } else if (look == Look.Wet) { m.SetFloat("_Trans", 0.3f); m.SetFloat("_Wet", 0.8f); }
            return m;
        }

        /// <summary>원본에 없는 값은 베낄 때 0이 된다(_Build가 0이면 몸이 통째로 안 보인다). 효과 셰이더의 처음 값으로 되돌린다.</summary>
        private static void Restore(Material m, Material from)
        {
            Shader s = m.shader;
            for (int i = 0; i < s.GetPropertyCount(); i++)
            {
                int id = s.GetPropertyNameId(i); if (from.HasProperty(id)) continue; ShaderPropertyType type = s.GetPropertyType(i);
                if (type == ShaderPropertyType.Float || type == ShaderPropertyType.Range) m.SetFloat(id, s.GetPropertyDefaultFloatValue(i)); else if (type == ShaderPropertyType.Color) m.SetColor(id, s.GetPropertyDefaultVectorValue(i)); else if (type == ShaderPropertyType.Vector) m.SetVector(id, s.GetPropertyDefaultVectorValue(i));
            }
        }

        private void Take(Renderer[] all)
        {
            var keep = new List<Renderer>(all.Length); foreach (Renderer r in all) if (r is MeshRenderer || r is SkinnedMeshRenderer) keep.Add(r); skins = keep.ToArray(); own = new Material[skins.Length][]; for (int i = 0; i < skins.Length; i++) own[i] = skins[i].sharedMaterials;
        }

        private void OnDestroy() { foreach (Material m in mine) Destroy(m); if (cloak != null) Destroy(cloak); if (holo != null) Destroy(holo); }

        // ---------- 갈아입기 ----------
        private bool Change(Wear next)
        {
            if (wear == next) return true; if (next != Wear.Own && FxCore.I == null) return false; wear = next;
            if (next == Wear.Surface && dressed == null)
            {
                var made = new Dictionary<Material, Material>(); dressed = new Material[skins.Length][];
                for (int i = 0; i < skins.Length; i++) { dressed[i] = (Material[])own[i].Clone(); for (int k = 0; k < dressed[i].Length; k++) { Material f = dressed[i][k]; if (!Fits(f)) continue; if (!made.TryGetValue(f, out Material m)) { made[f] = m = Copy(f, look); mine.Add(m); } dressed[i][k] = m; } }
            }
            if (next == Wear.Cloak && cloak == null) cloak = new Material(FxBank.I.cloak) { hideFlags = HideFlags.HideAndDontSave }; if (next == Wear.Holo && holo == null) holo = new Material(FxBank.I.holo) { hideFlags = HideFlags.HideAndDontSave };
            for (int i = 0; i < skins.Length; i++)
            {
                if (skins[i] == null) continue; if (next == Wear.Own || next == Wear.Surface) { skins[i].sharedMaterials = next == Wear.Own ? own[i] : dressed[i]; continue; }
                var one = new Material[own[i].Length]; for (int k = 0; k < one.Length; k++) one[k] = next == Wear.Cloak ? cloak : holo; skins[i].sharedMaterials = one;
            }
            return true;
        }

        private void Set(int id, float v) { for (int i = 0; i < mine.Count; i++) mine[i].SetFloat(id, v); }

        public Bounds Box { get { Bounds b = default; bool first = true; for (int i = 0; i < skins.Length; i++) { if (skins[i] == null) continue; if (first) { b = skins[i].bounds; first = false; } else b.Encapsulate(skins[i].bounds); } return b; } }

        /// <summary>원래 재질로 돌린다.</summary>
        public void Clear() { play = Play.None; enabled = false; Change(Wear.Own); }

        // ---------- 질량 변환 ----------
        /// <summary>t(0~1)만큼 찬 모습. 바깥에서 진행을 아는 기계가 매 프레임 부른다. 1이면 원래대로 돌아온다.</summary>
        public void Build(float t)
        {
            if (t >= 1f) { if (wear == Wear.Surface) { Set(BuildId, 1f); Fx.MatterDone(Box); Clear(); } return; } if (!Change(Wear.Surface)) return; Bounds b = Box; Range(b); Set(BuildId, t); Fx.Matter(b, Mathf.Lerp(b.min.y, b.max.y, t), Time.deltaTime);
        }

        private void Range(Bounds b) { Set(LowId, b.min.y); Set(HighId, b.max.y); Set(MidXId, b.center.x); Set(MidZId, b.center.z); }

        /// <summary>저절로 seconds 동안 차오른다(건설, 설치).</summary>
        public void Materialize(float seconds) { if (!Change(Wear.Surface)) return; Set(BuildId, 0f); Range(Box); Go(Play.Build, seconds); }

        // ---------- 순간 전송 ----------
        /// <summary>arrive면 빛에서 나타나고, 아니면 빛으로 흩어져 사라진다(끝나면 그리기를 끈다).</summary>
        public void Teleport(bool arrive, float seconds = 0.7f)
        {
            Bounds b = Box; Fx.Teleport(new Vector3(b.center.x, b.min.y, b.center.z), Mathf.Max(0.5f, b.size.y), arrive); Seen(true); if (!Change(Wear.Surface)) { Seen(arrive); return; }
            Set(KindId, 0f); foreach (Material m in mine) m.SetColor(EdgeId, new Color(0.9f, 2.4f, 4f)); Set(DissolveId, arrive ? 1f : 0f); Go(arrive ? Play.Arrive : Play.Leave, seconds);
        }

        private void Seen(bool on) { for (int i = 0; i < skins.Length; i++) if (skins[i] != null) skins[i].enabled = on; }

        // ---------- 삭음, 그을음, 번쩍 ----------
        /// <summary>주검이 삭는다. 앞 절반은 빛깔이 죽고, 뒤 절반은 구멍이 나며 없어진다. t = 0~1. 밖에서 부른다.</summary>
        public void Rot(float t, Color blood)
        {
            if (wear != Wear.Surface) { if (!Change(Wear.Surface)) return; Set(KindId, 1f); foreach (Material m in mine) m.SetColor(EdgeId, new Color(0.10f, 0.07f, 0.04f)); } Set(RotId, Mathf.Clamp01(t * 2f)); Set(DissolveId, Mathf.Clamp01(t * 1.7f - 0.7f)); if (t > 0.15f && t < 0.95f && Time.frameCount % 5 == 0) Fx.Decay(Box, blood);
        }

        /// <summary>그을린 정도(0~1).</summary>
        public void Burn(float amount) { if (Change(Wear.Surface)) Set(CharId, amount); }
        /// <summary>한 번 번쩍인다(맞음, 고름).</summary>
        public void Blink(float power = 1f) { if (!Change(Wear.Surface)) return; flash = power; enabled = true; }
        public void Dress(Look to) { if (look == to) return; look = to; if (Change(Wear.Surface)) foreach (Material m in mine) { m.SetFloat("_Bio", to == Look.Hive ? 0.55f : 0f); m.SetFloat("_Trans", to == Look.Hive ? 0.45f : to == Look.Wet ? 0.3f : 0f); m.SetFloat("_Wet", to == Look.Hive ? 0.55f : to == Look.Wet ? 0.8f : to == Look.Crystal ? 0.2f : 0f); m.SetFloat("_Crystal", to == Look.Crystal ? 1f : 0f); } }

        // ---------- 위장, 홀로그램 ----------
        /// <summary>몸 뒤 풍경을 휘어 보이며 숨는다. 다 풀리면 원래 재질로 돌아온다.</summary>
        public void Cloak(bool on, float seconds = 0.5f)
        {
            if (on) { if (wear == Wear.Cloak && hideTo > 0f || !Change(Wear.Cloak)) return; hide = Mathf.Min(hide, 0.2f); } else if (wear != Wear.Cloak) return; hideTo = on ? 1f : 0f; hideSpeed = 1f / Mathf.Max(0.05f, seconds); cloak.SetFloat(HideId, hide); enabled = true;
        }
        public bool Cloaked => wear == Wear.Cloak;
        /// <summary>숨은 채 맞으면 지직거린다.</summary>
        public void Disturb() { if (wear != Wear.Cloak) return; hurt = 1f; enabled = true; }

        /// <summary>홀로그램으로 보인다. 끄면 원래 재질.</summary>
        public void Holo(bool on, Color color, float seconds = 0.4f) { if (!on) { if (wear == Wear.Holo) Clear(); return; } if (!Change(Wear.Holo)) return; holo.SetColor(ColorId, color); holo.SetFloat(ShowId, 0f); Go(Play.Holo, seconds); }

        // ---------- 돌기: 움직이는 것이 있을 때만 켜져 있다 ----------
        private void Go(Play next, float seconds) { play = next; playAt = Time.time; playFor = Mathf.Max(0.05f, seconds); enabled = true; }

        private void Update()
        {
            float dt = Time.deltaTime, t = play != Play.None ? Mathf.Clamp01((Time.time - playAt) / playFor) : 1f;
            switch (play)
            {
                case Play.Build: Build(t); if (t >= 1f) return; break;
                case Play.Leave: Set(DissolveId, t); if (t >= 1f) { Seen(false); Set(DissolveId, 0f); Clear(); return; } break;
                case Play.Arrive: Set(DissolveId, 1f - t); if (t >= 1f) { Clear(); return; } break;
                case Play.Holo: holo.SetFloat(ShowId, t); if (t >= 1f) play = Play.None; break;
            }
            if (flash > 0f) { flash = Mathf.Max(0f, flash - dt * 5f); Set(FlashId, flash); }
            if (wear == Wear.Cloak) { hide = Mathf.MoveTowards(hide, hideTo, dt * hideSpeed); hurt = Mathf.Max(0f, hurt - dt * 2f); cloak.SetFloat(HideId, hide); cloak.SetFloat(HurtId, hurt); if (hideTo <= 0f && hide <= 0f) { Clear(); return; } }
            if (play == Play.None && flash <= 0f && hurt <= 0f && (wear != Wear.Cloak || hide == hideTo)) enabled = false;
        }
    }
}
