using RPG.Effects;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>종마다 다른 몸의 버릇: 한쪽으로 치우친 갑옷, 배를 열 때만 드러나는 급소, 다치면 벗어 던지는 껍질. 수치는 CreatureData의 "버릇"에 있다.</summary>
    public partial class Creature
    {
        /// <summary>껍질을 버렸다. 갑옷이 없고 빠르다.</summary>
        public bool Shed { get; private set; }
        /// <summary>몸을 열어 급소가 드러나 있다(겁주거나 덤비는 동안).</summary>
        public bool Open => data.opens && !Dead && (Now == State.Attack || Now == State.Warn);
        /// <summary>드러난 살이 받는 피해 배율.</summary>
        private float Bare => (Shed || Open ? data.bare : 1f) * (Boss != null ? Boss.Bare : 1f);
        /// <summary>우두머리면 그 규칙.</summary>
        internal Boss Boss;
        /// <summary>다치지 않았을 때의 체력(함께 하는 사람 수만큼 늘어난다).</summary>
        public float FullHealth { get; private set; } = 1f;
        /// <summary>마지막으로 시작한 공격.</summary>
        internal CreatureAttack LastAttack => attacker?.Last;
        private float Haste => (Shed ? data.shedPace : 1f) * (Boss != null ? Boss.Haste : 1f);

        /// <summary>이쪽(몸에서 바깥으로)에서 온 것을 갑옷이 막는가. armorSide만큼 옆으로 돌려 잰다.</summary>
        private bool Armored(Vector3 from) => data.frontArmor > 0f && !Shed && !Open && (Boss == null || !Boss.Open) && from.sqrMagnitude > 0.01f && Vector3.Angle(from, Quaternion.Euler(0f, data.armorSide, 0f) * Mover.Heading) < data.frontAngle;

        /// <summary>많이 다쳤으면 껍질을 그 자리에 세워 두고 속몸만 튀어나온다.</summary>
        private void Molt(float now)
        {
            if (Shed || Dead || data.shedBelow <= 0f || Health > data.health * data.shedBelow) return; Shed = true;
            Transform husk = new GameObject($"Husk_{data.id}").transform; husk.SetPositionAndRotation(transform.position, transform.rotation); Bounds all = default; bool any = false;
            foreach (Renderer r in body.skins)
            {
                if (!IsShell(r.name) || r.name.Contains("_LOD") && !r.name.EndsWith("_LOD0") || !(r is SkinnedMeshRenderer s) || !r.enabled) continue; var mesh = new Mesh { name = "Husk" }; s.BakeMesh(mesh, true); var piece = new GameObject(r.name); piece.transform.SetParent(husk, false); piece.transform.SetPositionAndRotation(s.transform.position, s.transform.rotation); piece.transform.localScale = s.transform.lossyScale;
                piece.AddComponent<MeshFilter>().sharedMesh = mesh; piece.AddComponent<MeshRenderer>().sharedMaterials = r.sharedMaterials; Bounds b = piece.GetComponent<MeshRenderer>().bounds; if (any) all.Encapsulate(b); else { all = b; any = true; }
            }
            if (any) husk.gameObject.AddComponent<Husk>().Stand(all, CorpseSeconds); else Destroy(husk.gameObject);
            body.Drop(IsShell); Fx.Slam(transform.position + Vector3.up * data.height * 0.5f, data.radius * 1.5f); if (Now == State.Attack) { attacker.Cancel(); Fight(); } nextStagger = now + 3f; pauseUntil = now + 0.35f; body.Release(); if (body.Has(CreatureClip.Emerge)) pauseUntil = now + Mathf.Min(body.Play(CreatureClip.Emerge, 0.05f), 0.9f);
        }

        private static bool IsShell(string n) => n.StartsWith("Shell", System.StringComparison.Ordinal);
    }

    /// <summary>벗어 놓은 빈 껍질. 속몸이 빠져나간 뒤부터 부딪히고, 주검과 같은 때 가라앉는다.</summary>
    public sealed class Husk : MonoBehaviour
    {
        private float solidAt, sinkAt;
        private BoxCollider box;

        internal void Stand(Bounds size, float seconds)
        {
            box = gameObject.AddComponent<BoxCollider>(); box.enabled = false; box.center = transform.InverseTransformPoint(size.center); box.size = new Vector3(size.size.x, size.size.y, size.size.z) * 0.6f; solidAt = Time.time + 1.5f; sinkAt = Time.time + Mathf.Max(20f, seconds);
        }

        private void Update()
        {
            float now = Time.time; if (!box.enabled && now > solidAt && now < sinkAt && !Physics.CheckBox(transform.TransformPoint(box.center), box.size * 0.5f, transform.rotation, ~0, QueryTriggerInteraction.Ignore)) box.enabled = true;
            if (now < sinkAt) return; box.enabled = false; transform.position += Vector3.down * (Time.deltaTime * 0.5f); if (now > sinkAt + 6f) Destroy(gameObject);
        }

        private void OnDestroy() { foreach (MeshFilter f in GetComponentsInChildren<MeshFilter>(true)) if (f.sharedMesh != null) Destroy(f.sharedMesh); }
    }
}
